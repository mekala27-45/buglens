from __future__ import annotations

import re

PATTERNS = [
    (re.compile(r"(?i)\b(bearer|token|api[_-]?key|password|passwd|secret|authorization)\b\s*[:=]?\s*[^\s,;]+"), "[redacted-secret]"),
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "[redacted-email]"),
    (re.compile(r"https?://[^\s]+[?&](?:token|key|secret|password|session)=[^\s&]+[^\s]*", re.I), "[redacted-link]"),
    (re.compile(r"\b(?:\d[ -]?){13,19}\b"), "[redacted-card]"),
    (re.compile(r"(?<!\d)(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]\d{3}[ .-]\d{4}(?!\d)"), "[redacted-phone]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[redacted-id]"),
    (re.compile(r"\b[A-Za-z0-9_-]{32,}\b"), "[redacted-token]"),
]


def redact(text: str) -> tuple[str, int]:
    count = 0
    out = text or ""
    for pattern, replacement in PATTERNS:
        out, found = pattern.subn(replacement, out)
        count += found
    return out, count
