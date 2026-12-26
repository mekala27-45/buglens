# Architecture

## Flow

Ingest validates and redacts, analyze builds one report object, export
renders that object as GitHub issue markdown, markdown, HTML, or JSON.
Nothing downstream of ingest ever sees a raw secret, because redaction
happens while fields are read, not while they are printed.

## Decisions

- Events over prose. A recording becomes typed timestamped events first.
  Steps, timeline, and evidence all read the same event list, so they can
  never disagree about what happened at 00:15.
- Refuse, do not guess. Empty events, unknown kinds, bad timestamps, and
  events past the duration refuse with every problem listed. A partial
  report that looks complete is worse than a refusal.
- Missing information is a checklist, not a refusal. A recording with no
  environment still produces steps and severity, plus an exact list of
  what to ask the reporter for.
- Severity is scored and explained. Signal classes carry fixed weights,
  server errors and reproduction frequency add, a workaround subtracts,
  and cosmetic only recordings are capped low. The reasons travel with
  the score so triage can overrule it fast.
- Duplicates show their work. TF-IDF cosine ranks existing issues and
  the shared terms print beside the score. Similarity at or above 0.55
  reads likely duplicate, 0.32 and up possible, below that related.
- Deterministic core. No network, no model calls, no randomness. The
  same recording always produces the same report, which keeps the
  evaluation gates exact.

## Tradeoffs

- Lexical duplicate matching misses paraphrases. Embedding similarity
  would catch more and explain less, and would need a dependency or a
  service. Shared terms keep the current match auditable.
- Step extraction trusts event targets. Messy click labels produce messy
  steps. Speech fallback covers narration only recordings at lower
  precision.
- Redaction patterns favor recall over precision. A long order number
  may redact like a token. Losing an id beats leaking a secret.
