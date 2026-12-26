from __future__ import annotations

import re

from .models import Duplicate, Recording, Report, Step
from .text import clean_sentence, cosine, tokens

AREAS = {
    "checkout": "checkout payment pay card order purchase billing invoice",
    "login": "login sign password account session authentication logout",
    "search": "search filter results query find",
    "upload": "upload file import attachment image document",
    "export": "export download report csv pdf",
    "settings": "settings profile preference notification",
    "dashboard": "dashboard chart graph widget metric",
    "editor": "editor save draft publish content",
}
CRITICAL = ["crash", "data loss", "lost data", "deleted", "security", "breach", "charged twice",
            "double charge", "payment taken", "cannot login", "locked out", "all users", "every user",
            "blank screen", "white screen", "corrupt"]
HIGH = ["error", "failed", "failure", "500", "timeout", "stuck", "freeze", "frozen", "cannot",
        "unable", "broken", "not working", "does not load", "never loads", "exception"]
MEDIUM = ["slow", "delay", "wrong", "missing", "duplicate", "incorrect", "retry", "workaround"]
LOW = ["color", "colour", "spacing", "alignment", "overlap", "font", "icon", "cosmetic", "typo", "label"]


def _all_text(recording: Recording) -> str:
    parts = [recording.title, recording.expected, recording.actual, recording.frequency]
    parts += [f"{event.kind} {event.text} {event.target} {event.status}" for event in recording.events]
    return " ".join(parts).lower()


def _area(text: str) -> str:
    best, score = "general", 0
    words = set(tokens(text))
    for area, terms in AREAS.items():
        hits = len(words & set(tokens(terms)))
        if hits > score:
            best, score = area, hits
    return best


def _steps(recording: Recording) -> list[Step]:
    steps: list[Step] = []
    seen: set[str] = set()
    verbs = {"click": "Click", "input": "Enter", "navigation": "Open"}
    for event in recording.events:
        if event.kind not in verbs:
            continue
        subject = event.target or event.text
        detail = event.value if event.kind == "input" and event.value else ""
        if event.kind == "input" and not detail:
            detail = "a value"
        action = f"{verbs[event.kind]} {subject}" + (f": {detail}" if event.kind == "input" else "")
        key = action.lower()
        if key in seen and steps and event.at - steps[-1].at < 3:
            continue
        seen.add(key)
        steps.append(Step(len(steps) + 1, event.at, clean_sentence(action), event.text, event.kind))
    if not steps:
        for event in recording.events:
            if event.kind == "speech" and re.search(r"\b(click|open|go to|enter|type|select|press|tap)\b", event.text, re.I):
                steps.append(Step(len(steps) + 1, event.at, clean_sentence(event.text), event.text, "speech"))
    return steps


def _infer(recording: Recording, kind: str) -> str:
    explicit = recording.expected if kind == "expected" else recording.actual
    if explicit:
        return clean_sentence(explicit)
    patterns = (
        [r"(?:should|expected to|supposed to)\s+(.+)", r"expected[:\s]+(.+)"]
        if kind == "expected" else
        [r"(?:instead|but it|actually)\s+(.+)", r"actual[:\s]+(.+)"]
    )
    for event in recording.events:
        if event.kind not in {"speech", "note"}:
            continue
        for pattern in patterns:
            match = re.search(pattern, event.text, re.I)
            if match:
                found = re.split(r",?\s+(?:instead|but it)\b", match.group(1), flags=re.I)[0]
                return clean_sentence(found)
    if kind == "actual":
        errors = [event for event in recording.events if event.kind in {"error", "console", "network"}
                  and re.search(r"error|fail|500|timeout|exception|crash", event.text + event.status, re.I)]
        if errors:
            return clean_sentence(errors[-1].text)
    return ""


def _title(recording: Recording, area: str, actual: str) -> str:
    if recording.title:
        return clean_sentence(recording.title)
    errors = [event.text for event in recording.events if event.kind == "error"]
    base = errors[-1] if errors else actual
    if not base:
        actions = [event.target or event.text for event in recording.events if event.kind in {"click", "input", "navigation"}]
        base = f"Problem after {actions[-1]}" if actions else "Problem seen in recording"
    base = clean_sentence(re.sub(r"\s+", " ", base))[:90].rstrip(" ,;:")
    return f"[{area}] {base}" if area != "general" else base


def _severity(text: str, recording: Recording) -> tuple[str, int, list[str]]:
    reasons, score = [], 10
    for label, terms, points in [("critical signal", CRITICAL, 55), ("blocking failure", HIGH, 32),
                                 ("degraded behaviour", MEDIUM, 16), ("cosmetic signal", LOW, 4)]:
        hits = [term for term in terms if term in text]
        if hits:
            score += points
            reasons.append(f"{label}: {', '.join(hits[:3])}")
    if any(event.kind == "network" and re.search(r"\b5\d\d\b", event.status + event.text) for event in recording.events):
        score += 18
        reasons.append("server error response in network events")
    if re.search(r"\bevery time|always|100%|all users|every user\b", text):
        score += 12
        reasons.append("reproduces every time or for all users")
    if recording.workaround:
        score -= 10
        reasons.append("a workaround is available")
    if any(term in text for term in LOW) and not any(term in text for term in CRITICAL + HIGH):
        score = min(score, 24)
    score = max(0, min(100, score))
    severity = "critical" if score >= 75 else "high" if score >= 50 else "medium" if score >= 30 else "low"
    return severity, score, reasons or ["no strong impact signal in the recording"]


def _checklist(recording: Recording, steps, expected, actual) -> tuple[list[dict], int]:
    env = recording.environment
    items = [
        ("Reproduction steps", len(steps) >= 2, "at least two recorded actions"),
        ("Expected result", bool(expected), "what should have happened"),
        ("Actual result", bool(actual), "what happened instead"),
        ("App and version", bool(env.get("app") and env.get("version")), "app name and version or build"),
        ("Operating system or device", bool(env.get("os") or env.get("device")), "operating system or device model"),
        ("Browser", bool(env.get("browser") or env.get("device")), "browser name and version, or native app device"),
        ("Page or screen", bool(env.get("url")) or any(e.kind == "navigation" for e in recording.events), "URL or screen name"),
        ("Frequency", bool(recording.frequency) or bool(re.search(r"every time|sometimes|once|always", _all_text(recording))), "every time, sometimes, or once"),
        ("Error evidence", any(e.kind in {"error", "console", "network"} for e in recording.events), "error text, console line, or failed request"),
        ("Workaround noted", bool(recording.workaround), "workaround, or none known"),
    ]
    checklist = [{"item": name, "present": present, "hint": hint} for name, present, hint in items]
    return checklist, round(100 * sum(item["present"] for item in checklist) / len(checklist))


def _duplicates(recording: Recording, title: str, actual: str, steps) -> list[Duplicate]:
    if not recording.existing:
        return []
    mine = " ".join([title, actual] + [step.action for step in steps])
    corpus = [mine] + [f"{issue['title']} {issue['body']}" for issue in recording.existing]
    found = []
    for issue in recording.existing:
        score, shared = cosine(mine, f"{issue['title']} {issue['body']}", corpus)
        verdict = "likely duplicate" if score >= 0.55 else "possible duplicate" if score >= 0.32 else "related"
        if score >= 0.18:
            found.append(Duplicate(str(issue["id"]), issue["title"], round(score, 3), verdict, shared))
    return sorted(found, key=lambda item: -item.score)[:5]


def analyze(recording: Recording) -> Report:
    text = _all_text(recording)
    area = _area(text)
    steps = _steps(recording)
    expected, actual = _infer(recording, "expected"), _infer(recording, "actual")
    title = _title(recording, area, actual)
    severity, score, reasons = _severity(text, recording)
    priority = {"critical": "P0", "high": "P1", "medium": "P2", "low": "P3"}[severity]
    if severity == "high" and re.search(r"all users|every user|every time", text):
        priority = "P0"
    checklist, completeness = _checklist(recording, steps, expected, actual)
    duplicates = _duplicates(recording, title, actual, steps)
    labels = ["bug", f"severity:{severity}", f"priority:{priority.lower()}"]
    if area != "general":
        labels.append(f"area:{area}")
    if duplicates and duplicates[0].verdict == "likely duplicate":
        labels.append("possible-duplicate")
    if completeness < 70:
        labels.append("needs-info")
    summary = actual or (steps[-1].action if steps else title)
    return Report(
        title=title, summary=clean_sentence(summary), area=area, severity=severity,
        severity_score=score, severity_reasons=reasons, priority=priority,
        priority_reason=f"{severity} severity with score {score} of 100",
        steps=steps, expected=expected, actual=actual, environment=dict(recording.environment),
        timeline=list(recording.events), duplicates=duplicates, checklist=checklist,
        completeness=completeness, redactions=getattr(recording, "_redactions", 0),
        labels=labels, frequency=recording.frequency, workaround=recording.workaround,
    )
