from __future__ import annotations

import html
import json

from .models import Report


def _missing(report: Report) -> list[dict]:
    return [item for item in report.checklist if not item["present"]]


def issue_markdown(report: Report) -> str:
    lines = [f"# {report.title}", "", "## Summary", "", report.summary or "Not stated.", "",
             "## Steps to reproduce", ""]
    if report.steps:
        lines += [f"{step.number}. [{step.stamp}] {step.action}" for step in report.steps]
    else:
        lines.append("No recorded actions were found. Add the steps before filing.")
    lines += ["", "## Expected result", "", report.expected or "Not stated in the recording.",
              "", "## Actual result", "", report.actual or "Not stated in the recording.",
              "", "## Environment", ""]
    if report.environment:
        lines += [f"- {key}: {value}" for key, value in report.environment.items()]
    else:
        lines.append("- Not recorded.")
    lines += ["", "## Impact", "",
              f"- Severity: {report.severity} ({report.severity_score} of 100)",
              f"- Priority: {report.priority}",
              f"- Frequency: {report.frequency or 'not stated'}",
              f"- Workaround: {report.workaround or 'none noted'}"]
    lines += [f"- Evidence: {reason}" for reason in report.severity_reasons]
    lines += ["", "## Recording timeline", "",
              "| Time | Kind | Evidence |", "| --- | --- | --- |"]
    for event in report.timeline:
        text = event.text.replace("|", "\\|")
        if event.status:
            text += f" ({event.status})"
        lines.append(f"| {event.stamp} | {event.kind} | {text} |")
    if report.duplicates:
        lines += ["", "## Possible duplicates", ""]
        for dup in report.duplicates:
            lines.append(f"- #{dup.issue_id} {dup.title} ({dup.verdict}, similarity {dup.score:.2f})")
    missing = _missing(report)
    lines += ["", f"## Completeness: {report.completeness} percent", ""]
    if missing:
        lines += [f"- [ ] {item['item']}: {item['hint']}" for item in missing]
    else:
        lines.append("All checklist items are present.")
    lines += ["", f"Labels: {', '.join(report.labels)}",
              f"Redactions applied before export: {report.redactions}", ""]
    return "\n".join(lines)


def markdown(report: Report) -> str:
    return issue_markdown(report)


def as_dict(report: Report) -> dict:
    return {
        "title": report.title, "summary": report.summary, "area": report.area,
        "severity": report.severity, "severity_score": report.severity_score,
        "severity_reasons": report.severity_reasons, "priority": report.priority,
        "steps": [{"number": s.number, "at": s.stamp, "action": s.action} for s in report.steps],
        "expected": report.expected, "actual": report.actual,
        "environment": report.environment, "frequency": report.frequency,
        "workaround": report.workaround,
        "timeline": [{"at": e.stamp, "kind": e.kind, "text": e.text, "status": e.status}
                     for e in report.timeline],
        "duplicates": [{"id": d.issue_id, "title": d.title, "score": d.score,
                        "verdict": d.verdict, "shared": d.shared} for d in report.duplicates],
        "checklist": report.checklist, "completeness": report.completeness,
        "redactions": report.redactions, "labels": report.labels,
    }


def json_text(report: Report) -> str:
    return json.dumps(as_dict(report), indent=2) + "\n"


def html_text(report: Report) -> str:
    esc = html.escape
    steps = "".join(f"<li>[{s.stamp}] {esc(s.action)}</li>" for s in report.steps) or "<li>None found.</li>"
    timeline = "".join(
        f"<tr><td>{e.stamp}</td><td>{esc(e.kind)}</td><td>{esc(e.text)}</td></tr>"
        for e in report.timeline)
    missing = "".join(f"<li>{esc(i['item'])}: {esc(i['hint'])}</li>" for i in _missing(report))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{esc(report.title)}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem;line-height:1.55}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #ccc;padding:.4rem .6rem;text-align:left}}</style>
</head><body>
<h1>{esc(report.title)}</h1>
<p>{esc(report.summary)}</p>
<p>Severity {esc(report.severity)} ({report.severity_score} of 100). Priority {esc(report.priority)}.
Completeness {report.completeness} percent. Redactions {report.redactions}.</p>
<h2>Steps to reproduce</h2><ol>{steps}</ol>
<h2>Expected</h2><p>{esc(report.expected or 'Not stated.')}</p>
<h2>Actual</h2><p>{esc(report.actual or 'Not stated.')}</p>
<h2>Timeline</h2><table><tr><th>Time</th><th>Kind</th><th>Evidence</th></tr>{timeline}</table>
<h2>Missing information</h2><ul>{missing or '<li>None.</li>'}</ul>
</body></html>
"""
