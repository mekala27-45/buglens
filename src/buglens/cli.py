from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .analyze import analyze
from .evaluate import run as evaluate_run
from .export import html_text, issue_markdown, json_text, markdown
from .ingest import from_mapping, load, load_existing
from .models import Refusal
from .sample import SAMPLE


def _print_report(report) -> None:
    print(report.title)
    print(f"severity {report.severity} ({report.severity_score} of 100), priority {report.priority}, "
          f"completeness {report.completeness} percent, redactions {report.redactions}")
    print("steps:")
    for step in report.steps:
        print(f"  {step.number}. [{step.stamp}] {step.action}")
    print(f"expected: {report.expected or 'not stated'}")
    print(f"actual: {report.actual or 'not stated'}")
    for dup in report.duplicates:
        print(f"duplicate: #{dup.issue_id} {dup.title} ({dup.verdict}, {dup.score:.2f})")
    missing = [item["item"] for item in report.checklist if not item["present"]]
    print(f"missing: {', '.join(missing) if missing else 'none'}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="buglens",
                                     description="Turn a screen recording transcript into a filed-ready bug report.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo")
    sub.add_parser("eval")
    analyze_parser = sub.add_parser("analyze")
    analyze_parser.add_argument("input")
    analyze_parser.add_argument("--existing")
    analyze_parser.add_argument("--out")
    analyze_parser.add_argument("--format", choices=["text", "issue", "markdown", "html", "json"],
                                default="text")
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            _print_report(analyze(from_mapping(SAMPLE)))
            return 0
        if args.command == "eval":
            passed, total, lines = evaluate_run()
            print("\n".join(lines))
            print(f"evaluation {passed} of {total} gates passed")
            return 0 if passed == total else 1
        recording = load(args.input)
        if args.existing:
            recording.existing = load_existing(args.existing)
        report = analyze(recording)
        if args.out:
            out = Path(args.out)
            out.mkdir(parents=True, exist_ok=True)
            (out / "issue.md").write_text(issue_markdown(report), encoding="utf-8")
            (out / "report.md").write_text(markdown(report), encoding="utf-8")
            (out / "report.html").write_text(html_text(report), encoding="utf-8")
            (out / "report.json").write_text(json_text(report), encoding="utf-8")
            print(f"wrote issue.md, report.md, report.html, report.json to {out}")
            return 0
        if args.format == "text":
            _print_report(report)
        elif args.format in {"issue", "markdown"}:
            print(issue_markdown(report))
        elif args.format == "html":
            print(html_text(report))
        else:
            print(json_text(report))
        return 0
    except Refusal as error:
        print("refused:", file=sys.stderr)
        for problem in error.problems:
            print(f"- {problem}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
