from __future__ import annotations

import json
import re
from pathlib import Path

from .models import Event, Recording, Refusal
from .redact import redact

KINDS = {"speech", "ocr", "click", "input", "navigation", "error", "network", "console", "note"}
ALIASES = {
    "transcript": "speech", "voice": "speech", "screen": "ocr", "text": "ocr",
    "tap": "click", "press": "click", "type": "input", "fill": "input",
    "navigate": "navigation", "nav": "navigation", "exception": "error",
    "crash": "error", "request": "network", "log": "console",
}
ENV_KEYS = ["app", "version", "os", "browser", "device", "url", "locale", "network", "build", "account"]


def parse_time(value) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        value = value.strip().lower().removesuffix("s")
        match = re.fullmatch(r"(?:(\d+):)?(\d{1,2})(?::(\d{2}))?(?:\.(\d+))?", value)
        if match:
            first, second, third, fraction = match.groups()
            if third is not None:
                seconds = int(first or 0) * 3600 + int(second) * 60 + int(third)
            elif first is not None:
                seconds = int(first) * 60 + int(second)
            else:
                seconds = int(second)
            return seconds + (float("0." + fraction) if fraction else 0)
        try:
            return float(value)
        except ValueError:
            return None
    return None


def _clean(value, counter: list[int]) -> str:
    text, found = redact(str(value or ""))
    counter[0] += found
    return text.strip()


def from_mapping(data, counter: list[int] | None = None) -> Recording:
    counter = counter if counter is not None else [0]
    problems: list[str] = []
    if not isinstance(data, dict):
        raise Refusal(["recording must be a JSON object"])
    raw_events = data.get("events", data.get("timeline", []))
    if not isinstance(raw_events, list) or not raw_events:
        problems.append("events must be a non-empty list")
        raw_events = []
    events: list[Event] = []
    for index, raw in enumerate(raw_events, 1):
        if not isinstance(raw, dict):
            problems.append(f"event {index} must be an object")
            continue
        at = parse_time(raw.get("t", raw.get("at", raw.get("timestamp", raw.get("time")))))
        if at is None or at < 0:
            problems.append(f"event {index} has an invalid timestamp")
            continue
        kind = str(raw.get("kind", raw.get("type", "note"))).strip().lower()
        kind = ALIASES.get(kind, kind)
        if kind not in KINDS:
            problems.append(f"event {index} has unknown kind {kind!r}")
            continue
        text = _clean(raw.get("text", raw.get("message", raw.get("label", ""))), counter)
        target = _clean(raw.get("target", raw.get("element", "")), counter)
        if not text and not target:
            problems.append(f"event {index} has no text or target")
            continue
        events.append(Event(
            at=at, kind=kind, text=text or target, target=target,
            value=_clean(raw.get("value", ""), counter),
            status=_clean(raw.get("status", ""), counter),
        ))
    environment_raw = data.get("environment", {})
    if not isinstance(environment_raw, dict):
        problems.append("environment must be an object")
        environment_raw = {}
    environment = {}
    for key in ENV_KEYS:
        value = environment_raw.get(key, data.get(key, ""))
        if value:
            environment[key] = _clean(value, counter)
    existing = data.get("existing_issues", data.get("existing", []))
    if not isinstance(existing, list):
        problems.append("existing_issues must be a list")
        existing = []
    clean_existing = []
    for index, issue in enumerate(existing, 1):
        if not isinstance(issue, dict) or not issue.get("title"):
            problems.append(f"existing issue {index} needs a title")
            continue
        clean_existing.append({
            "id": _clean(issue.get("id", issue.get("number", index)), counter),
            "title": _clean(issue.get("title"), counter),
            "body": _clean(issue.get("body", ""), counter),
        })
    duration = parse_time(data.get("duration", 0)) or 0.0
    if events and duration and max(event.at for event in events) > duration + 1:
        problems.append("an event timestamp is beyond the recording duration")
    if problems:
        raise Refusal(problems)
    events.sort(key=lambda event: event.at)
    recording = Recording(
        events=events,
        title=_clean(data.get("title", ""), counter),
        reporter=_clean(data.get("reporter", ""), counter),
        expected=_clean(data.get("expected", ""), counter),
        actual=_clean(data.get("actual", ""), counter),
        frequency=_clean(data.get("frequency", ""), counter),
        workaround=_clean(data.get("workaround", ""), counter),
        environment=environment,
        existing=clean_existing,
        duration=duration or (events[-1].at if events else 0),
    )
    recording._redactions = counter[0]  # type: ignore[attr-defined]
    return recording


LINE = re.compile(r"^\[?(\d+(?::\d{1,2}){1,2}(?:\.\d+)?|\d+(?:\.\d+)?s?)\]?\s+(?:(\w+)\s*[:|-]\s*)?(.*)$")


def from_transcript(text: str, counter: list[int] | None = None) -> Recording:
    counter = counter if counter is not None else [0]
    problems, events, meta = [], [], {}
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        meta_match = re.match(r"(?i)^(title|expected|actual|frequency|workaround|app|version|os|browser|device|url)\s*:\s*(.+)$", line)
        if meta_match and not re.match(r"^\[?\d", line):
            meta[meta_match.group(1).lower()] = _clean(meta_match.group(2), counter)
            continue
        match = LINE.match(line)
        if not match:
            problems.append(f"line {number} has no timestamp")
            continue
        at = parse_time(match.group(1))
        kind = (match.group(2) or "speech").lower()
        kind = ALIASES.get(kind, kind)
        if kind not in KINDS:
            kind, body = "speech", f"{match.group(2)}: {match.group(3)}"
        else:
            body = match.group(3)
        if at is None or not body.strip():
            problems.append(f"line {number} is invalid")
            continue
        events.append({"t": at, "kind": kind, "text": body.strip()})
    if problems:
        raise Refusal(problems)
    environment = {key: meta.pop(key) for key in list(meta) if key in ENV_KEYS}
    return from_mapping({**meta, "environment": environment, "events": events}, counter)


def load(path: str | Path) -> Recording:
    text = Path(path).read_text(encoding="utf-8")
    if Path(path).suffix.lower() in {".txt", ".md", ".log"}:
        return from_transcript(text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise Refusal([f"invalid JSON: {error.msg} at line {error.lineno}"]) from error
    if isinstance(data, list):
        data = {"events": data}
    return from_mapping(data)


def load_existing(path: str | Path) -> list[dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    issues = data.get("issues", data) if isinstance(data, dict) else data
    if not isinstance(issues, list):
        raise Refusal(["existing issues file must hold a list"])
    return from_mapping({
        "events": [{"t": 0, "kind": "note", "text": "placeholder"}],
        "existing_issues": issues,
    }).existing
