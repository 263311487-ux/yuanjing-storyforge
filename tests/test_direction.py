import copy
import json
from pathlib import Path
import unittest

from ai_comic_drama.direction import track_story, direction, edit_impact
from ai_comic_drama.soundtrack import beacon_score
from ai_comic_drama.studio import build


class DirectionTests(unittest.TestCase):
    def setUp(self):
        self.demo = json.loads((Path(__file__).parents[1] / "ai_comic_drama" /
                                "demo.json").read_text(encoding="utf8"))
        self.draft = copy.deepcopy(self.demo)

    def test_plan(self):
        result = build(self.demo)
        self.assertEqual(result["story"]["issues"], [])
        self.assertEqual(result["story"]["final"]["main"]["小船"], "安全")
        self.assertEqual(result["shots"][1]["direction"]["move"], "push")

    def test_missing_handoff(self):
        self.draft["shots"][0]["sets"]["灯芯"] = "亮"
        issues = track_story(self.draft)["issues"]
        self.assertEqual([x["shot"] for x in issues], ["S02", "S03"])
        self.assertEqual(issues[0]["source"], "S01")
        self.assertEqual(issues[0]["actual"], "亮")
        self.assertEqual(issues[0]["expected"], "熄灭")

    def test_flashback(self):
        self.draft["shots"].insert(1, dict(id="past", timeline="past",
                                           requires={"林.位置": "门口"}, sets={"灯芯": "亮"}))
        story = track_story(self.draft)
        self.assertEqual(len(story["issues"]), 1)
        self.assertEqual(story["issues"][0]["type"], "unestablished")

    def test_rewrite(self):
        self.draft["shots"][1]["action"] = "The boat leaves"
        result = edit_impact(self.demo, self.draft)
        self.assertEqual(result["changed"], ["S02"])
        self.assertEqual(result["review"], {"S03": ["S02"], "S04": ["S03"]})

    def test_subtitle_edit(self):
        self.draft["shots"][2]["subtitle"] = "看见了。"
        result = edit_impact(self.demo, self.draft)
        self.assertEqual(result["changed"], [])
        self.assertEqual(result["caption_edits"], ["S03"])

    def test_remove_and_reorder(self):
        self.draft["shots"].pop(1)
        self.draft["shots"].reverse()
        result = edit_impact(self.demo, self.draft)
        self.assertEqual(result["removed"], ["S02"])
        self.assertTrue(result["reordered"])
        self.assertIn("S03", result["review"])

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            direction({"direction": {"move": "fly"}})
        with self.assertRaises(ValueError):
            track_story({"shots": [{"id": "A", "sets": {"lamp": None}}]})
        with self.assertRaises(ValueError):
            edit_impact(self.demo, dict(self.demo, episode_id="next"))

    def test_score(self):
        self.assertTrue(beacon_score().startswith("data:audio/wav;base64,UklGR"))
