import contextlib
import copy
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from ai_comic_drama.receipts import main, reconcile


def plan():
    return dict(format="storyforge-revision-1", unit="minor (1/100)", source="a" * 64,
                currency="CNY", pricing=dict(rate="0.588", minimum="6", reserve="0.10"),
                summary=dict(selected=2, estimate=823, reserved=905, full=1176),
                shots=[dict(episode="EP01", id="S02", selected=True, kind="redraw",
                            price=dict(estimate=470, reserved=517)),
                       dict(episode="EP02", id="S02", selected=True, kind="review",
                            price=dict(estimate=353, reserved=388)),
                       dict(episode="EP03", id="S02", selected=False, kind="keep",
                            price=dict(estimate=353, reserved=388))])


def receipt(attempt_id, paid=None, episode="EP01", **extra):
    return dict(episode=episode, id="S02", attempt_id=attempt_id, currency="CNY",
                paid=paid, pending=paid is None, **extra)


class Receipts(unittest.TestCase):
    def test_retries_count_once_per_attempt_and_compare_once_per_shot(self):
        first = receipt("one", "3.528", charged_seconds="6")
        retry = receipt("two", "3.528", charged_seconds=6.5)
        rows = [first, retry, dict(first, paid="3.5280"), receipt("three", episode="EP02")]
        source = plan()
        before = copy.deepcopy((source, rows))
        report = reconcile(source, rows)
        self.assertEqual(before, (source, rows))
        self.assertEqual(report["source"], source["source"])
        self.assertEqual(report["comparison"], dict(shots=1, paid="7.056", estimate="4.70",
                         reserved="5.17", paid_minus_estimate="2.356", paid_minus_reserved="1.886"))
        totals = report["totals"]
        self.assertEqual(totals["estimate"], "8.23")
        self.assertEqual(totals["reserved"], "9.05")
        self.assertEqual(totals["attempts"], 3)
        self.assertEqual(totals["retries"], 1)
        self.assertEqual(totals["duplicates_ignored"], 1)
        self.assertEqual(totals["pending_attempts"], 1)
        self.assertIsNone(totals["charged_seconds"])
        first_shot, second_shot = report["shots"]
        self.assertEqual(first_shot["status"], "finalized")
        self.assertEqual(first_shot["charged_seconds"], "12.5")
        self.assertEqual([a["attempt_id"] for a in first_shot["attempts"]], ["one", "two"])
        self.assertEqual(second_shot["status"], "pending")
        self.assertIsNone(second_shot["known_paid"])
        self.assertIsNone(second_shot["paid_minus_estimate"])
        json.dumps(report, allow_nan=False)

    def test_partial_and_missing_never_create_a_saving(self):
        report = reconcile(plan(), [receipt("one", "0.12"), receipt("two")])
        self.assertEqual([s["status"] for s in report["shots"]], ["partial", "missing"])
        self.assertEqual(report["totals"]["missing_shots"], 1)
        self.assertEqual(report["totals"]["known_paid"], "0.12")
        self.assertIsNone(report["shots"][0]["paid_minus_reserved"])
        self.assertEqual(report["comparison"]["shots"], 0)
        self.assertIsNone(report["comparison"]["paid"])
        self.assertIsNone(report["comparison"]["paid_minus_estimate"])

    def test_source_only_copies_a_well_formed_fingerprint(self):
        doc = plan()
        del doc["source"]
        self.assertIsNone(reconcile(doc, [])["source"])
        for value in ("private note", "x" * 64, "0" * 63, ["bad"]):
            with self.subTest(source=value):
                self.assertIsNone(reconcile(dict(doc, source=value), [])["source"])

    def test_explicit_zero_and_no_receipts_are_distinct(self):
        empty = reconcile(plan(), [])
        self.assertIsNone(empty["totals"]["known_paid"])
        self.assertEqual(empty["totals"]["missing_shots"], 2)
        self.assertIsNone(empty["shots"][0]["charged_seconds"])
        free = reconcile(plan(), [receipt("free", "0", charged_seconds=0)])
        self.assertEqual(free["totals"]["known_paid"], "0.00")
        self.assertEqual(free["comparison"]["paid_minus_estimate"], "-4.70")
        self.assertEqual(free["shots"][0]["charged_seconds"], "0")

    def test_known_charges_outside_the_budget_are_visible_and_separate(self):
        report = reconcile(plan(), [receipt("a", "1.20", "EP03"),
                                    receipt("b", "0.05", "EP04"), receipt("c", "0.14")])
        self.assertEqual([s["scope"] for s in report["shots"]],
                         ["selected", "selected", "unplanned", "unmatched"])
        totals = report["totals"]
        self.assertEqual(totals["known_paid"], "1.39")
        self.assertEqual(totals["unplanned_paid"], "1.20")
        self.assertEqual(totals["unmatched_paid"], "0.05")
        self.assertEqual(report["comparison"]["paid"], "0.14")
        self.assertIsNone(report["shots"][2]["estimate"])

    def test_no_rate_still_reports_paid(self):
        doc = plan()
        doc["pricing"] = None
        doc["summary"].update(estimate=None, reserved=None, full=None)
        for row in doc["shots"]:
            del row["price"]
        report = reconcile(doc, [receipt("one", "0.10"), receipt("two", "0.20")])
        self.assertEqual(report["totals"]["known_paid"], "0.30")
        self.assertIsNone(report["totals"]["estimate"])
        self.assertIsNone(report["comparison"]["paid_minus_estimate"])

    def test_conflicting_attempt_rejected_even_across_episodes(self):
        first = receipt("a", "3.53")
        for change in (dict(paid="3.54"), dict(episode="EP02"), dict(charged_seconds="1"),
                       dict(pending=True, paid=None)):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "attempt_id"):
                reconcile(plan(), [first, dict(first, **change)])

    def test_all_selected_receipts_are_finalized(self):
        report = reconcile(plan(), [receipt("a", "4.70", charged_seconds="8"),
                                    receipt("b", "3.53", "EP02", charged_seconds=6)])
        self.assertEqual(report["totals"]["charged_seconds"], "14")
        self.assertEqual(report["comparison"], dict(shots=2, paid="8.23", estimate="8.23",
                         reserved="9.05", paid_minus_estimate="0.00", paid_minus_reserved="-0.82"))

    def test_no_selection_can_still_have_unplanned_charges(self):
        doc = plan()
        for row in doc["shots"]:
            row["selected"] = False
        doc["summary"].update(selected=0, estimate=0, reserved=0)
        report = reconcile(doc, [receipt("a", "0.20"), receipt("b", episode="EP09")])
        self.assertEqual(report["totals"]["selected_shots"], 0)
        self.assertEqual(report["totals"]["unplanned_paid"], "0.20")
        self.assertEqual(report["totals"]["unmatched_shots"], 1)
        self.assertIsNone(report["totals"]["unmatched_paid"])
        self.assertIsNone(report["comparison"]["paid_minus_estimate"])

    def test_bad_receipts_rejected(self):
        row = receipt("ok", "1")
        invalid = [[], None, {}, dict(row, currency="USD"), dict(row, episode=""),
                   dict(row, id=1), dict(row, attempt_id=" "), dict(row, pending=True),
                   dict(row, pending=0), dict(row, charged_seconds=-1),
                   dict(row, charged_seconds=True), dict(row, pendingg=True)]
        invalid += [dict(row, paid=v) for v in (None, 0, 1.25, "-1", "1e2", "NaN", "Infinity")]
        for item in invalid:
            with self.subTest(item=item), self.assertRaises(ValueError):
                reconcile(plan(), [item])
        with self.assertRaises(ValueError):
            reconcile(plan(), {"S02": "0.12"})

    def test_bad_plans_rejected(self):
        for change in (dict(format="v2"), dict(unit="yuan"), dict(summary={}), dict(shots=[]),
                       dict(summary=dict(plan()["summary"], estimate=824)),
                       dict(shots=plan()["shots"] * 2), dict(pricing=None)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                reconcile(dict(plan(), **change), [])
        for change in (dict(selected=1), dict(price=None), dict(price={"estimate": True}),
                       dict(price={"estimate": -1, "reserved": 0})):
            doc = plan()
            doc["shots"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                reconcile(doc, [])

    def test_cli_outputs_json_without_story_text_and_refuses_existing_output(self):
        doc = dict(plan(), changes=[dict(patch={"action": "PRIVATE"})])
        rows = [dict(episode="EP01", id="S02", attempt_id="a", currency="CNY", paid="4.70"),
                dict(episode="EP02", id="S02", attempt_id="b", currency="CNY", pending=True)]
        inputs = [json.dumps(doc), json.dumps(rows)]
        args = ["retakes.json", "receipts.json"]
        with patch.object(Path, "read_text", side_effect=inputs), contextlib.redirect_stdout(
                io.StringIO()) as output:
            self.assertEqual(main(args), 0)
        self.assertNotIn("PRIVATE", output.getvalue())
        self.assertEqual(json.loads(output.getvalue())["totals"]["known_paid"], "4.70")
        with patch.object(Path, "read_text", side_effect=inputs), patch.object(
                Path, "open", side_effect=FileExistsError("already exists")) as write:
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as err:
                main(args + ["--out", "report.json"])
            self.assertEqual(err.exception.code, 2)
            self.assertEqual(write.call_args.args[0], "x")

    def test_duplicate_json_field_rejected(self):
        with patch.object(Path, "read_text", side_effect=[json.dumps(plan()),
                          '[{"paid": "0", "paid": "1"}]']):
            with contextlib.redirect_stderr(io.StringIO()) as error, self.assertRaises(SystemExit):
                main(["retakes.json", "receipts.json"])
            self.assertIn("Duplicate JSON field", error.getvalue())
