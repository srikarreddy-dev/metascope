"""Command-line interface for MetaScope."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .analyzer import analyze_impact, project_summary
from .report import impact_markdown
from .scanner import scan_project


def _write_output(content: str, destination: str | None) -> None:
    if destination:
        Path(destination).write_text(content, encoding="utf-8")
    else:
        print(content)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="metascope",
        description="Analyze Salesforce DX metadata dependencies without connecting to an org.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan = subparsers.add_parser("scan", help="Scan a Salesforce DX project")
    scan.add_argument("project", help="Path to the Salesforce DX project")
    scan.add_argument("--json", action="store_true", help="Emit graph and summary as JSON")
    scan.add_argument("--output", help="Write output to a file instead of stdout")

    impact = subparsers.add_parser("impact", help="Analyze dependents of changed metadata")
    impact.add_argument("project", help="Path to the Salesforce DX project")
    impact.add_argument("--changed", nargs="+", required=True, help="Changed metadata paths or unique names")
    impact.add_argument("--format", choices={"markdown", "json"}, default="markdown")
    impact.add_argument("--output", help="Write report to a file instead of stdout")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        graph = scan_project(args.project)
        if args.command == "scan":
            payload = {"summary": project_summary(graph, args.project), "graph": graph.to_dict()}
            if args.json:
                output = json.dumps(payload, indent=2)
            else:
                summary = payload["summary"]
                output = (
                    f"Scanned {summary['metadata_count']} metadata artifacts; "
                    f"found {summary['dependency_count']} dependencies.\n"
                    + "\n".join(
                        f"- {kind}: {count}"
                        for kind, count in summary["metadata_by_kind"].items()
                    )
                )
            _write_output(output, args.output)
            return 0

        report = analyze_impact(graph, args.changed)
        if args.format == "json":
            output = json.dumps(report.to_dict(), indent=2)
        else:
            output = impact_markdown(report, graph)
        _write_output(output, args.output)
        return 0 if report.risk != "unknown" else 2
    except (OSError, UnicodeError, NotADirectoryError) as error:
        print(f"metascope: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
