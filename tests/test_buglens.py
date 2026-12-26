import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from buglens.analyze import analyze
from buglens.cli import main
from buglens.evaluate import run as evaluate_run
from buglens.export import html_text, issue_markdown, json_text
from buglens.ingest import from_mapping, from_transcript, parse_time
from buglens.models import Refusal
from buglens.redact import redact
from buglens.sample import COSMETIC, SAMPLE


def report(data):
    return analyze(from_mapping(data))


class IngestTests(unittest.TestCase):
    def test_parse_time_forms(self):
        self.assertEqual(parse_time(12), 12.0)
        self.assertEqual(parse_time("01:30"), 90.0)
        self.assertEqual(parse_time("1:02:03"), 3723.0)
        self.assertEqual(parse_time("45s"), 45.0)
        self.assertIsNone(parse_time("soon"))

    def test_aliases_and_sorting(self):
        recording = from_mapping({"events": [
            {"t": 5, "kind": "tap", "text": "Pay"},
            {"t": 0, "kind": "nav", "text": "Checkout"},
        ]})
        self.assertEqual([e.kind for e in recording.events], ["navigation", "click"])

    def test_all_problems_listed(self):
        with self.assertRaises(Refusal) as caught:
            from_mapping({"events": [
                {"t": "x", "kind": "click", "text": "Pay"},
                {"t": 1, "kind": "nope", "text": "Pay"},
                {"t": 2, "kind": "click", "text": ""},
            ]})
        self.assertEqual(len(caught.exception.problems), 3)

    def test_empty_refused(self):
        with self.assertRaises(Refusal):
            from_mapping({"events": []})

    def test_beyond_duration_refused(self):
        with self.assertRaises(Refusal):
            from_mapping({"duration": 5, "events": [{"t": 9, "kind": "note", "text": "late"}]})

    def test_transcript_meta_and_lines(self):
        recording = from_transcript(
            "app: Shopfront\nversion: 1.0\n[00:00] navigation: home page\n"
            "[00:04] click: Save button\n[00:06] error: Save failed\n")
        self.assertEqual(recording.environment["app"], "Shopfront")
        self.assertEqual(len(recording.events), 3)

    def test_transcript_bad_line_refused(self):
        with self.assertRaises(Refusal):
            from_transcript("no timestamp here\n")


class RedactTests(unittest.TestCase):
    def test_email_card_token_phone(self):
        text, count = redact("mail a@b.com card 4111 1111 1111 1111 token=abc123 call 415-555-0132")
        self.assertGreaterEqual(count, 4)
        for raw in ["a@b.com", "4111", "abc123", "415-555-0132"]:
            self.assertNotIn(raw, text)

    def test_sample_exports_have_no_raw_secrets(self):
        body = issue_markdown(report(SAMPLE)) + json_text(report(SAMPLE)) + html_text(report(SAMPLE))
        self.assertNotIn("ajay@example.com", body)
        self.assertNotIn("4111", body)


class AnalyzeTests(unittest.TestCase):
    def test_sample_steps(self):
        result = report(SAMPLE)
        self.assertEqual(len(result.steps), 3)
        self.assertEqual(result.steps[2].action, "Click Pay now button")
        self.assertEqual(result.steps[2].stamp, "00:15")

    def test_sample_severity_and_priority(self):
        result = report(SAMPLE)
        self.assertIn(result.severity, {"high", "critical"})
        self.assertEqual(result.priority, "P0")

    def test_cosmetic_is_low(self):
        result = report(COSMETIC)
        self.assertEqual((result.severity, result.priority), ("low", "P3"))

    def test_crash_is_critical(self):
        result = report({"events": [
            {"t": 0, "kind": "click", "text": "Save", "target": "Save"},
            {"t": 1, "kind": "error", "text": "Crash with data loss for all users every time"},
        ]})
        self.assertEqual((result.severity, result.priority), ("critical", "P0"))

    def test_workaround_lowers_score(self):
        base = {"events": [{"t": 0, "kind": "error", "text": "Export failed with timeout"}]}
        with_workaround = dict(base, workaround="retry once")
        self.assertLess(report(with_workaround).severity_score, report(base).severity_score)

    def test_expected_actual_inference(self):
        result = report({"events": [
            {"t": 0, "kind": "speech", "text": "It should save the draft, instead it deletes the text."},
        ]})
        self.assertIn("save the draft", result.expected.lower())
        self.assertIn("deletes", result.actual.lower())

    def test_explicit_title_kept(self):
        result = report({"title": "Save button does nothing", "events": [
            {"t": 0, "kind": "click", "text": "Save", "target": "Save button"}]})
        self.assertEqual(result.title, "Save button does nothing")

    def test_duplicate_ranking(self):
        result = report(SAMPLE)
        self.assertEqual(result.duplicates[0].issue_id, "128")
        self.assertGreater(result.duplicates[0].score, 0.5)
        self.assertTrue(result.duplicates[0].shared)

    def test_no_existing_no_duplicates(self):
        self.assertEqual(report(COSMETIC).duplicates, [])

    def test_checklist_and_labels(self):
        result = report({"events": [{"t": 0, "kind": "error", "text": "Boom failed"}]})
        self.assertLess(result.completeness, 70)
        self.assertIn("needs-info", result.labels)
        self.assertIn("bug", result.labels)

    def test_complete_recording_scores_high(self):
        self.assertGreaterEqual(report(SAMPLE).completeness, 90)

    def test_speech_only_steps(self):
        result = report({"events": [
            {"t": 0, "kind": "speech", "text": "Open the settings page"},
            {"t": 3, "kind": "speech", "text": "Click the save button"},
        ]})
        self.assertEqual(len(result.steps), 2)


class ExportTests(unittest.TestCase):
    def test_issue_markdown_sections(self):
        body = issue_markdown(report(SAMPLE))
        for section in ["## Summary", "## Steps to reproduce", "## Expected result",
                        "## Actual result", "## Environment", "## Impact",
                        "## Recording timeline", "## Possible duplicates", "Labels:"]:
            self.assertIn(section, body)

    def test_json_round_trip(self):
        data = json.loads(json_text(report(SAMPLE)))
        self.assertEqual(data["area"], "checkout")
        self.assertEqual(data["steps"][0]["at"], "00:00")

    def test_html_escapes(self):
        result = report({"title": "<script>alert(1)</script>", "events": [
            {"t": 0, "kind": "error", "text": "<b>failed</b>"}]})
        self.assertNotIn("<script>alert", html_text(result))


class CliTests(unittest.TestCase):
    def test_demo_and_eval_exit_zero(self):
        self.assertEqual(main(["demo"]), 0)
        self.assertEqual(main(["eval"]), 0)

    def test_evaluation_gates(self):
        passed, total, _ = evaluate_run()
        self.assertEqual(passed, total)


if __name__ == "__main__":
    unittest.main()
