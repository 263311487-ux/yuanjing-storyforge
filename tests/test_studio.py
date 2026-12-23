import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from ai_comic_drama.captions import inspect_srt
from ai_comic_drama.costs import ledger
from ai_comic_drama.providers import Job, MockProvider
from ai_comic_drama.runner import run_manifest, BudgetExceeded
from ai_comic_drama.studio import build, render, add_boards
from ai_comic_drama.subtitles import segments, timestamp, srt_for_manifest

ROOT = Path(__file__).resolve().parents[1]


class StudioTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / "state.json"
        self.m = json.loads((ROOT / "examples/episode.json").read_text(encoding="utf8"))

    def run_shots(self, **kwargs):
        return run_manifest(self.m, MockProvider(), self.path, **kwargs)

    def test_revise_one_shot(self):
        original = self.run_shots()
        self.m["shots"][1]["action"] = "Switch on the lamp"
        preview = self.run_shots(dry_run=True)
        self.assertEqual(preview["plan"]["S02"]["action"], "revise")
        self.assertEqual(self.run_shots()["status"], "needs-review")
        self.assertEqual(json.loads(self.path.read_text(encoding="utf8")), original)
        result = self.run_shots(approve_revisions=True)
        self.assertEqual(result["attempts"], 3)
        self.assertEqual(result["shots"]["S01"], original["shots"]["S01"])
        self.assertEqual(result["history"]["S02"], [original["shots"]["S02"]])
        self.assertEqual(result["shots"]["S02"]["revision"], 2)

    def test_cast_change(self):
        self.m["shots"][1]["roles"] = ["other"]
        self.run_shots()
        self.m["assets"]["characters"][0]["wardrobe"] = "blue"
        result = self.run_shots(dry_run=True)["plan"]
        self.assertEqual(result["S01"]["action"], "revise")
        self.assertEqual(result["S02"]["action"], "reuse")

    def test_caption_only(self):
        self.run_shots()
        self.m["shots"][0]["subtitle"] = "new caption"
        self.assertIn("new caption", srt_for_manifest(self.m))
        self.assertEqual(self.run_shots()["attempts"], 2)

    def test_legacy_state_blocks_even_on_approval(self):
        self.path.write_text('{"shots":{"S01":{"status":"succeeded"}}}', encoding="utf8")
        self.assertEqual(self.run_shots(approve_revisions=True)["plan"]["S01"]["action"],
                         "verify-legacy")

    def test_lost_acknowledgement(self):
        class Lost(MockProvider):
            def submit_shot(self, shot, run_id):
                raise TimeoutError()
        with self.assertRaises(TimeoutError):
            run_manifest(self.m, Lost(), self.path)
        self.m["shots"][0]["duration"] = 7
        state = self.run_shots(approve_revisions=True)
        self.assertEqual(state["plan"]["S01"]["action"], "resolve-job")
        self.assertEqual(state["attempts"], 1)

    def test_revision_does_not_reset_episode_limit(self):
        self.m["budget"]["max_attempts"] = 2
        self.run_shots()
        self.m["shots"][0]["duration"] = 7
        with self.assertRaises(BudgetExceeded):
            self.run_shots(approve_revisions=True)

    def test_duplicate_id_rejected_before_submit(self):
        self.m["shots"][1]["id"] = "S01"
        with self.assertRaises(ValueError):
            self.run_shots()
        self.assertFalse(self.path.exists())

    def test_revision_download_and_assembly(self):
        class Download(MockProvider):
            def submit_shot(self, shot, run_id):
                return Job(shot["id"], run_id, "submitted", self.name, {})

            def download(self, job_id, output):
                output.write_text(job_id, encoding="utf8")
                return {"status": "succeeded", "path": str(output)}
        self.path.write_text(json.dumps(dict(output_dir=str(self.root), shots={},
                                             events=[], attempts=0)), encoding="utf8")
        self.m["shots"] = self.m["shots"][:1]
        def assemble(name):
            src = self.root / (name + ".json")
            dest = self.root / (name + "-out.json")
            src.write_text(json.dumps(self.m), encoding="utf8")
            subprocess.run([sys.executable, str(ROOT / "scripts/assemble_plan.py"),
                            str(src), "--state", str(self.path), "--out", str(dest)],
                           check=True, capture_output=True)
            return json.loads(dest.read_text(encoding="utf8"))
        for _ in range(2):
            run_manifest(self.m, Download(), self.path)
        old = (self.root / "S01.mp4").read_bytes()
        self.m["shots"][0]["duration"] = 9
        self.assertEqual(assemble("edited")["status"], "blocked")
        for _ in range(2):
            run_manifest(self.m, Download(), self.path, approve_revisions=True)
        result = assemble("revised")
        self.assertEqual(result["status"], "ready")
        self.assertTrue(result["clips"][0]["path"].endswith("S01.v2.mp4"))
        self.assertEqual((self.root / "S01.mp4").read_bytes(), old)

    def test_ledger_round_per_shot(self):
        m = {"shots": [dict(id=str(i), duration=d) for i, d in enumerate([23, 23, 22, 22])]}
        result = ledger(m, "0.588", cap="58.19", receipts={"0": 0, "1": "13.51"})
        self.assertTrue(result["over_budget"])
        self.assertEqual(result["totals"], dict(estimate="52.92", reserved="58.20",
                                                reported="13.51", pending=2))

    def test_minimum_and_missing_receipt(self):
        self.assertEqual(ledger(self.m, "0.588", 6)["totals"]["estimate"], "7.06")
        with self.assertRaises(ValueError):
            ledger(self.m, -1)
        with self.assertRaises(ValueError):
            ledger(self.m, 1, receipts={"unknown": 4})

    def test_subtitle_bounds(self):
        self.assertEqual(timestamp(59.9999), "00:01:00,000")
        self.assertEqual(len(segments("abcdefghij", 3, max_chars=4)), 3)
        cues = inspect_srt("1\n00:00:00,000 --> 00:00:00,400\nVery fast.\n\n"
                           "2\n00:00:00,300 --> 00:00:10,000\nSlow\n")
        self.assertEqual(cues[0]["flags"], ["short", "fast"])
        self.assertEqual(cues[1]["flags"], ["overlap", "long"])

    def test_reservation_guard(self):
        self.m["budget"].update(video_pricing={"rate": "1.00"}, max_reserved="5.50")
        with self.assertRaises(BudgetExceeded):
            self.run_shots()
        state = json.loads(self.path.read_text(encoding="utf8"))
        self.assertEqual(state["reserved_total"], "5.50")
        self.assertEqual(state["attempts"], 1)
        self.m["budget"]["max_reserved"] = "12.10"
        self.assertEqual(self.run_shots()["reserved_total"], "12.10")
        del self.m["budget"]["video_pricing"]
        del self.m["budget"]["max_reserved"]
        with self.assertRaises(BudgetExceeded):
            self.run_shots()

    def test_local_stills(self):
        (self.root / "S01.jpg").write_bytes(b"sample")
        data = build(self.m)
        add_boards(data, self.root)
        self.assertTrue(data["shots"][0]["still"].startswith("data:image/jpeg;base64,"))
        self.assertNotIn("still", data["shots"][1])
        data["shots"][0]["id"] = "../other"
        with self.assertRaises(ValueError):
            add_boards(data, self.root)

    def test_portable_html(self):
        self.m["title"] = "</script><img>"
        self.m["provider"]["private"] = "never-export-this"
        page = render(build(self.m))
        self.assertNotIn(self.m["title"], page)
        self.assertNotIn("never-export-this", page)
        self.assertNotIn("%%DATA%%", page)
        self.assertIn("application/json", page)
