import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from ai_comic_drama.caption_review import compare, render
from ai_comic_drama.studio import main


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples" / "captions"


def cue(text, start="00:00:01,000", end="00:00:03,000"):
    return f"1\n{start} --> {end}\n{text}\n"


class CaptionReview(unittest.TestCase):
    def test_reordered_timing_and_repetition(self):
        old, new = [(EXAMPLES / f).read_text(encoding="utf8")
                    for f in ("current.srt", "revised.srt")]
        result = compare(old, new)
        self.assertEqual([r["status"] for r in result["rows"]],
                         ["moved", "moved", "repeated", "check", "matched"])
        first, second, repeat = result["rows"][:3]
        self.assertEqual(first["overlap"], [0])
        self.assertEqual(first["matches"], [1])
        self.assertEqual([first["delta"], second["delta"]], [-1.9, 1.9])
        self.assertIsNone(repeat["delta"])
        self.assertEqual(repeat["matches"], [2, 3])
        self.assertEqual(result["unpaired"], [])

    def test_no_silent_guess_when_repeated_in_draft(self):
        result = compare(cue("回家"), cue("回家") + "\n" + cue("回家！"))
        self.assertEqual([r["status"] for r in result["rows"]], ["repeated", "repeated"])
        self.assertIsNone(result["rows"][0]["delta"])
        self.assertIn("overlap", result["rows"][1]["cue"]["flags"])

    def test_punctuation_and_line_breaks(self):
        old = "\ufeff" + cue("ＡＢＣ 雨停了。").replace("\n", "\r\n")
        edit = cue("abc\n雨停了！")
        row = compare(old, edit)["rows"][0]
        self.assertEqual(row["status"], "matched")
        self.assertEqual(row["cue"]["text"], "abc\n雨停了！")
        self.assertEqual(compare(cue("……"), cue("？！"))["rows"][0]["status"], "check")

    def test_unpaired_cut_and_end_drift(self):
        old = cue("turn") + "\n" + cue("gone", "00:00:03,000", "00:00:04,000")
        result = compare(old, cue("turn", end="00:00:03,750"))
        self.assertEqual(result["rows"][0]["status"], "moved")
        self.assertEqual(result["rows"][0]["overlap"], [0, 1])
        self.assertEqual(result["unpaired"], [1])
        self.assertEqual(compare(old, cue("turn"))["rows"][0]["overlap"], [0])
        self.assertEqual(compare(old, cue("turn", end="00:00:03,600"))["rows"][0]["status"], "matched")

    def test_bad_input_and_invalid_clocks(self):
        for bad in ("", "plain text", cue("x", start="00:64:00,000")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                compare(bad, cue("line"))
        for threshold in (-1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                compare(cue("x"), cue("x"), tolerance=threshold)
        result = compare(cue("x"), cue("x", start="00:00:04,000"))
        self.assertIn("invalid", result["rows"][0]["cue"]["flags"])

    def test_self_contained_html(self):
        html = render(compare(cue("hello"), cue("</script>hello")))
        self.assertNotIn("</script>hello", html)
        self.assertNotIn("%%DATA%%", html)
        self.assertIn("media-src data:", html)

    def test_cli_does_not_overwrite_or_export_audio_in_json(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            folder = Path(folder)
            current, revised = EXAMPLES / "current.srt", EXAMPLES / "revised.srt"
            args = ["captions", str(current), str(revised), "--no-open", "--out"]
            html, report, wav = folder / "page.html", folder / "report.json", folder / "tone.wav"
            wav.write_bytes(b"test-only")
            self.assertEqual(main(args + [str(html), "--audio", str(wav)]), 0)
            self.assertIn("data:audio/wav;base64,", html.read_text(encoding="utf8"))
            self.assertEqual(main(args + [str(report), "--json"]), 0)
            before = report.read_bytes()
            self.assertNotIn("audio", json.loads(before))
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(args + [str(report)])
            self.assertEqual(before, report.read_bytes())
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(args + [str(folder / "other"), "--audio", str(wav), "--json"])
            self.assertFalse((folder / "other").exists())
