from __future__ import annotations

from .analyze import analyze
from .export import issue_markdown, json_text
from .ingest import from_mapping, from_transcript
from .models import Refusal
from .sample import COSMETIC, SAMPLE


def _report(data):
    return analyze(from_mapping(data))


def run() -> tuple[int, int, list[str]]:
    checks: list[tuple[str, bool]] = []
    report = _report(SAMPLE)
    checks.append(("checkout area", report.area == "checkout"))
    checks.append(("steps exact", [s.action for s in report.steps] == [
        "Open checkout page", "Enter card number: [redacted-card]", "Click Pay now button"]))
    checks.append(("severity high or critical", report.severity in {"high", "critical"}))
    checks.append(("priority P0 or P1", report.priority in {"P0", "P1"}))
    checks.append(("expected kept", "confirmation" in report.expected.lower()))
    checks.append(("actual inferred", "spinner is stuck" in report.actual.lower()))
    checks.append(("duplicate 128 first", bool(report.duplicates)
                   and report.duplicates[0].issue_id == "128"
                   and report.duplicates[0].verdict == "likely duplicate"))
    checks.append(("redactions applied", report.redactions >= 2))
    body = issue_markdown(report) + json_text(report)
    checks.append(("no raw email or card", "ajay@example.com" not in body and "4111" not in body))
    checks.append(("issue sections", all(section in body for section in
                   ["Steps to reproduce", "Expected result", "Actual result", "Environment",
                    "Recording timeline", "Possible duplicates"])))
    cosmetic = _report(COSMETIC)
    checks.append(("cosmetic low P3", cosmetic.severity == "low" and cosmetic.priority == "P3"))
    crash = _report({"events": [
        {"t": 0, "kind": "navigation", "text": "Home", "target": "home page"},
        {"t": 2, "kind": "click", "text": "Save", "target": "Save button"},
        {"t": 3, "kind": "error", "text": "App crash with data loss for all users every time"},
    ]})
    checks.append(("crash critical P0", crash.severity == "critical" and crash.priority == "P0"))
    checks.append(("missing info checklist", crash.completeness < 70
                   and "needs-info" in crash.labels
                   and any(not item["present"] for item in crash.checklist)))
    transcript = from_transcript(
        "app: Shopfront\nversion: 4.2.1\nbrowser: Chrome 131\n"
        "[00:00] navigation: login page\n[00:05] click: Sign in button\n"
        "[00:07] error: Login failed with timeout\n"
        "[00:09] speech: It should open the dashboard, instead it stays on login.\n")
    login = analyze(transcript)
    checks.append(("transcript login steps", login.area == "login" and len(login.steps) == 2))
    checks.append(("transcript expected actual", "dashboard" in login.expected.lower()
                   and "stays on login" in login.actual.lower()))
    invalid = [
        {},
        {"events": []},
        {"events": [{"t": "soon", "kind": "click", "text": "Pay"}]},
        {"events": [{"t": 0, "kind": "teleport", "text": "Pay"}]},
        {"events": [{"t": 0, "kind": "click", "text": ""}]},
        {"duration": 5, "events": [{"t": 99, "kind": "click", "text": "Pay"}]},
    ]
    refused = 0
    for data in invalid:
        try:
            from_mapping(data)
        except Refusal:
            refused += 1
    checks.append(("invalid refused 6 of 6", refused == 6))
    passed = sum(ok for _, ok in checks)
    lines = [f"{'pass' if ok else 'FAIL'} {name}" for name, ok in checks]
    return passed, len(checks), lines
