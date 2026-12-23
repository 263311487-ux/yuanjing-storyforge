import copy
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from ai_comic_drama.retakes import view, export_draft, render, main
from ai_comic_drama.revisions import fingerprint

ROOT = Path(__file__).resolve().parents[1]


class Retakes(unittest.TestCase):
    def setUp(self):
        self.source = json.loads((ROOT / "ai_comic_drama/season.json").read_text(encoding="utf8"))
        self.data = view(self.source, rate="0.588", minimum=6)
        self.change = dict(episode="EP01", id="S02", patch={"sets": {"钥匙.持有人": "林"}})
        self.doc = dict(format="storyforge-revision-1", source=self.data["source"],
                        changes=[self.change])

    def test_pricing_and_alignment(self):
        rows = [s for e in self.data["episodes"] for s in e["shots"]]
        self.assertEqual(len(rows), 8)
        self.assertEqual(rows[1]["price"], dict(estimate=470, reserved=517))
        self.assertEqual(sum(r["price"]["estimate"] for r in rows), 3293)
        self.assertEqual(sum(s["price"]["estimate"] for s in (rows[1], rows[3])), 823)

    def test_source_and_other_episodes_preserved(self):
        before = copy.deepcopy(self.source)
        result = export_draft(self.source, self.doc)
        self.assertEqual(before, self.source)
        self.assertEqual(result[1:], before[1:])
        self.assertEqual(result[0]["shots"][0], before[0]["shots"][0])
        self.assertEqual(result[0]["shots"][1]["sets"]["钥匙.持有人"], "林")

    def test_subtitle_does_not_change_video(self):
        self.change["patch"] = {"subtitle": "等一下。"}
        revised = export_draft(self.source, self.doc)
        digest = lambda eps: fingerprint(eps[0], eps[0]["shots"][1], "mock")
        self.assertEqual(digest(self.source), digest(revised))
        self.change["patch"] = {"dialogue": "等一下。"}
        self.assertNotEqual(digest(self.source), digest(export_draft(self.source, self.doc)))

    def test_caption_off_and_follow_dialogue(self):
        from ai_comic_drama.subtitles import srt_for_manifest
        shot = self.source[0]["shots"][1]
        self.change["patch"] = {"subtitle": ""}
        silent = export_draft(self.source, self.doc)
        self.assertNotIn(shot["dialogue"], srt_for_manifest(silent[0]))
        self.doc["source"] = view(silent)["source"]
        self.change["patch"] = {"subtitle": None}
        restored = export_draft(silent, self.doc)
        self.assertEqual(restored, self.source)
        self.assertIn(shot["dialogue"], srt_for_manifest(restored[0]))

    def test_mismatched_version(self):
        self.source[0]["shots"][1]["action"] = "different"
        with self.assertRaises(ValueError):
            export_draft(self.source, self.doc)

    def test_reject_outside_editable_fields(self):
        for patch in ({"provider": {}}, {"sets": {"new": "yes"}}, {"action": " "},
                      {"duration": 0}, {"dialogue": []}, []):
            self.change["patch"] = patch
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                export_draft(self.source, self.doc)

    def test_ambiguous_ids(self):
        with self.assertRaises(ValueError):
            view([self.source[0]] * 2)
        self.source[0]["shots"][0]["id"] = "S02"
        with self.assertRaises(ValueError):
            view(self.source)

    def test_private_settings_omitted(self):
        self.source[0]["provider"]["private"] = "DO-NOT-EMBED"
        self.source[0]["shots"][0]["prompt"] = "DO-NOT-EMBED"
        self.source[0]["shots"][0]["action"] = "</script><p>"
        page = render(view(self.source))
        for text in ("DO-NOT-EMBED", "</script><p>", "%%ENGINE%%", "%%DATA%%"):
            self.assertNotIn(text, page)

    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "edits.json"
            path.write_text(json.dumps(self.doc), encoding="utf8")
            out = Path(tmp) / "draft"
            self.assertEqual(main(["--apply", str(path), "--out", str(out)]), 0)
            self.assertEqual(len(list(out.glob("*.json"))), 3)
            self.assertEqual(json.loads((out / "episode-02.json").read_text(encoding="utf8")),
                             self.source[1])
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(["--apply", str(path), "--out", str(out)])
