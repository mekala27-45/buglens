# buglens

Bug report generator from screen recording transcripts, in Python with no
dependencies beyond the standard library.

Live demo: https://mekala27-45.github.io/buglens/

A screen recording already holds the bug report. The clicks are the steps,
the narration holds expected against actual, the error toast and the failed
request hold the evidence, and the metadata holds the environment. buglens
reads that recording as timestamped events and writes a filed-ready report:
title, reproduction steps, expected and actual, environment, severity and
priority with reasons, a redacted timeline, likely duplicates from your
existing issues, and a checklist of what is still missing.

## Quick start

```bash
PYTHONPATH=src python -m buglens demo
PYTHONPATH=src python -m buglens eval
PYTHONPATH=src python -m buglens analyze examples/recording.json --existing examples/existing.json --format issue
PYTHONPATH=src python -m buglens analyze examples/transcript.txt --out out
```

`--format` accepts `text`, `issue`, `markdown`, `html`, and `json`.
`--out` writes `issue.md`, `report.md`, `report.html`, and `report.json`.
Exit codes: 0 success, 1 evaluation failure, 2 refused input with every
problem listed.

## Input

JSON recording with timestamped events. Kinds: `speech`, `ocr`, `click`,
`input`, `navigation`, `error`, `network`, `console`, `note`. Common aliases
such as `tap`, `type`, and `nav` are accepted. Timestamps accept seconds,
`mm:ss`, and `hh:mm:ss`.

```json
{
  "expected": "the order confirmation page appears",
  "frequency": "every time",
  "environment": {"app": "Shopfront", "version": "4.2.1", "browser": "Chrome 131"},
  "events": [
    {"t": 0, "kind": "navigation", "text": "Checkout page", "target": "checkout page"},
    {"t": 15, "kind": "click", "text": "Pay now", "target": "Pay now button"},
    {"t": 17, "kind": "network", "text": "POST /api/checkout/confirm failed", "status": "500"}
  ]
}
```

Plain transcript files work too, one timestamped line per event, with
optional metadata lines first. See `examples/transcript.txt`.

Existing issues for duplicate checks come from `existing_issues` in the
recording or a separate `--existing` JSON list of `id`, `title`, `body`.

## How it works

- Redaction runs at ingest, before anything is stored or exported. Emails,
  card numbers, phone numbers, government ids, bearer tokens, secret
  assignments, and signed links never reach a report. The report carries
  the redaction count, not the values.
- Steps come from navigation, input, and click events in time order, with
  near duplicate actions collapsed. Speech only recordings fall back to
  imperative narration lines.
- Expected and actual come from explicit fields first, then narration
  patterns such as should and instead, then the last error event.
- Severity scores impact signals: crash and data loss weigh most, blocking
  failures next, degraded behaviour after that, cosmetic signals least.
  Server error responses and every time reproduction raise the score, a
  known workaround lowers it. Priority maps from severity, with wide
  impact high severity promoted to P0. Every score ships its reasons.
- Duplicate similarity is TF-IDF cosine over title, actual result, and
  steps against each existing issue, with shared terms shown so a human
  can judge the match.
- The completeness checklist scores steps, expected, actual, app and
  version, system, browser, page, frequency, error evidence, and
  workaround. Below 70 percent the report earns a `needs-info` label.
- Invalid recordings refuse with every problem listed at once: empty
  events, bad timestamps, unknown kinds, empty text, events past the
  recording duration.

## Architecture

See `docs/architecture.md`. Modules: ingest, redact, analyze, export,
evaluate, sample, text, models, cli.

## Limits

- Input is a transcript and event list, not raw video. Speech recognition
  and screen text extraction happen before buglens.
- Severity is a scored heuristic with stated reasons, not a triage
  decision. A human confirms before filing.
- Duplicate matching is lexical. Same bug in very different words can
  score low, which is why shared terms are shown.
- Redaction covers common secret shapes. Review the timeline once before
  posting to a public tracker.

## Roadmap

- WebVTT and SRT subtitle ingest.
- Frame timestamps linked from timeline rows.
- Tracker specific label maps for GitHub and Jira.
- Regression range hints from version mentions in narration.

## License

MIT. See `LICENSE`.
