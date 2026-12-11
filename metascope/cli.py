"""Command-line interface for MetaScope."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .analyzer import analyze_impact, merge_dependency_graphs, project_summary
from .audit_evidence import attach_evidence
from .graph_diff import compare_graphs
from .policy import Policy, evaluate_policy
from .policy_profile import load_profile
from .report import (
    impact_markdown,
    impact_sarif,
    readiness_json,
    render_test_plan_markdown,
)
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
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan = subparsers.add_parser("scan", help="Scan a Salesforce DX project")
    scan.add_argument("project", help="Path to the Salesforce DX project")
    scan.add_argument("--json", action="store_true", help="Emit graph and summary as JSON")
    scan.add_argument("--output", help="Write output to a file instead of stdout")

    diff = subparsers.add_parser("diff", help="Compare two metadata graphs")
    diff.add_argument("project", help="Candidate Salesforce DX project")
    diff.add_argument("--baseline-project", required=True, help="Baseline Salesforce DX project")
    diff.add_argument("--max-new-edges", type=int, help="Maximum allowed new edge triples")
    diff.add_argument("--max-removed-nodes", type=int, help="Maximum allowed removed nodes")
    diff.add_argument("--output", help="Write JSON to a file")

    impact = subparsers.add_parser("impact", help="Analyze dependents of changed metadata")
    impact.add_argument("project", help="Path to the current Salesforce DX project")
    impact.add_argument(
        "--baseline-project",
        help=(
            "Optional pre-change Salesforce DX project. Its graph is merged with the current "
            "graph so deleted metadata and removed dependencies remain visible."
        ),
    )
    impact.add_argument(
        "--changed",
        nargs="+",
        required=True,
        help="Changed metadata paths or unique names, relative to the project root",
    )
    impact.add_argument(
        "--format",
        choices=["markdown", "json", "sarif", "test-plan", "readiness-json"],
        default="markdown",
        help=(
            "Report format: Markdown, JSON, SARIF 2.1.0, an Apex test plan, "
            "or a deployment-readiness JSON checklist"
        ),
    )
    policy_options = impact.add_mutually_exclusive_group()
    policy_options.add_argument(
        "--policy", help="Evaluate a JSON policy; emit policy JSON and exit 3 on violation"
    )
    policy_options.add_argument("--policy-profile", help="Versioned JSON policy profile")
    impact.add_argument("--expected-profile-sha256", help="Pin the exact profile file bytes")
    impact.add_argument("--review-evidence", action="store_true", help="Add review fingerprints")
    impact.add_argument("--strict-scan", action="store_true", help="Reject skipped or oversized metadata")
    impact.add_argument("--output", help="Write report to a file instead of stdout")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        strict = getattr(args, "strict_scan", False)
        graph = scan_project(args.project, strict=True) if strict else scan_project(args.project)
        if args.command == "diff":
            baseline = scan_project(args.baseline_project)
            result = compare_graphs(baseline, graph)
            thresholds = {
                "added_edges": args.max_new_edges,
                "removed_nodes": args.max_removed_nodes,
            }
            limits = {key: value for key, value in thresholds.items() if value is not None}
            if any(value < 0 for value in limits.values()):
                raise ValueError("graph limits must be nonnegative")
            if limits:
                findings = [key for key, limit in limits.items() if len(result[key]) > limit]
                result["gate"] = {"limits": limits, "findings": findings, "passed": not findings}
            _write_output(json.dumps(result, indent=2), args.output)
            return 3 if limits and findings else 0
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

        if args.baseline_project:
            baseline_graph = (scan_project(args.baseline_project, strict=True) if strict
                              else scan_project(args.baseline_project))
            graph = merge_dependency_graphs(graph, baseline_graph)

        report = analyze_impact(graph, args.changed)
        if args.expected_profile_sha256 is not None and not args.policy_profile:
            raise ValueError("profile fingerprint requires --policy-profile")
        if args.review_evidence and not args.policy_profile:
            raise ValueError("review evidence requires --policy-profile")
        if args.policy_profile:
            policy, evidence = load_profile(args.policy_profile, args.expected_profile_sha256)
            result = evaluate_policy(report, policy)
            result["policy_profile"] = evidence
            if args.review_evidence:
                result = attach_evidence(result, graph, report)
            _write_output(json.dumps(result, indent=2), args.output)
            return 0 if result["passed"] else 3
        if args.policy:
            with Path(args.policy).open(encoding="utf-8") as stream:
                policy = Policy.from_dict(json.load(stream))
            result = evaluate_policy(report, policy)
            _write_output(json.dumps(result, indent=2), args.output)
            return 0 if result["passed"] else 3
        if args.format == "json":
            output = json.dumps(report.to_dict(), indent=2)
        elif args.format == "sarif":
            output = impact_sarif(report, graph)
        elif args.format == "test-plan":
            output = render_test_plan_markdown(report)
        elif args.format == "readiness-json":
            output = readiness_json(report)
        else:
            output = impact_markdown(report, graph)
        _write_output(output, args.output)
        return 0 if report.risk != "unknown" else 2
    except (OSError, RecursionError, TypeError, ValueError) as error:
        print(f"metascope: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
