"""Human-readable and machine-readable reports for MetaScope analysis."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict, deque
from dataclasses import asdict

from . import __version__
from .models import DependencyGraph, ImpactReport


def _test_lines(report: ImpactReport) -> list[str]:
    if not report.test_recommendations:
        return ["- No graph-reachable Apex test classes were identified."]

    lines: list[str] = []
    for item in report.test_recommendations:
        lines.append(
            f"- **{item.name}** — {item.confidence} confidence, "
            f"{item.relationship} dependency, {item.distance} edge(s)"
        )
        lines.append(f"  - Source: {item.path}")
        lines.append(
            "  - Dependency path: "
            + " -> ".join(f"{chr(96)}{name}{chr(96)}" for name in item.dependency_path)
        )
        for reason in item.rationale:
            lines.append(f"  - {reason}")
        for evidence in item.evidence:
            lines.append(f"  - Evidence: {evidence}")
    return lines


def _readiness_lines(report: ImpactReport) -> list[str]:
    readiness = report.deployment_readiness
    if readiness is None:
        return ["- Deployment readiness assessment is unavailable."]
    lines = [
        f"**Assessment: {readiness.status.replace('_', ' ').upper()}**",
        "",
        f"**Deployment approved by MetaScope: {'YES' if readiness.approved else 'NO'}**",
        "",
        readiness.summary,
        "",
    ]
    for check in readiness.checks:
        lines.append(f"- **{check.check_id}** — {check.status}: {check.summary}")
        lines.extend(f"  - {chr(96)}{item}{chr(96)}" for item in check.evidence)
    return lines


def impact_markdown(report: ImpactReport, graph: DependencyGraph) -> str:
    def describe(keys: tuple[str, ...]) -> list[str]:
        return [
            f"- {chr(96)}{graph.nodes[key].name}{chr(96)} — "
            f"{chr(96)}{graph.nodes[key].kind}{chr(96)} ({chr(96)}{key}{chr(96)})"
            for key in keys
        ]

    risk_label = (
        f"{report.risk.upper()} ({report.risk_score}/100)"
        if report.risk_score is not None
        else "UNKNOWN (score unavailable)"
    )
    lines = [
        "# MetaScope change-impact report",
        "",
        f"**Estimated risk: {risk_label}**",
        "",
        (
            "> This is a static estimate—not a deployment approval. "
            "Review source evidence and validate with Salesforce tests."
        ),
        "",
        "## Changed metadata",
        "",
    ]
    lines.extend(describe(report.changed) or ["- No changed metadata matched the scan."])
    lines.extend(["", "## Direct dependents", ""])
    lines.extend(describe(report.direct_dependents) or ["- None detected."])
    lines.extend(["", "## Transitive dependents", ""])
    lines.extend(describe(report.transitive_dependents) or ["- None detected."])
    lines.extend(["", "## Suggested Apex tests", ""])
    lines.extend(_test_lines(report))
    lines.extend(["", "## Deployment readiness", ""])
    lines.extend(_readiness_lines(report))
    lines.extend(["", "## Risk rationale", ""])
    lines.extend(f"- {reason}" for reason in report.risk_reasons)
    if report.unknown_paths:
        lines.extend(["", "## Unmapped paths", ""])
        lines.extend(f"- {chr(96)}{path}{chr(96)}" for path in report.unknown_paths)
    lines.append("")
    return "\n".join(lines)


def render_test_plan_markdown(report: ImpactReport) -> str:
    """Render the selected tests and the graph evidence behind each selection."""

    lines = [
        "# MetaScope Apex test plan",
        "",
        (
            "> Suggested tests are static candidates selected by dependency reachability. "
            "They are not a coverage guarantee and have not been executed."
        ),
        "",
    ]
    lines.extend(_test_lines(report))
    lines.extend(["", "## Required validation", ""])
    lines.append(
        "Run the selected Apex tests in a Salesforce org, then perform deployment "
        "validation against the intended target org."
    )
    lines.append("")
    return "\n".join(lines)


def readiness_json(report: ImpactReport) -> str:
    """Serialize the static deployment-readiness checklist."""

    return json.dumps(
        asdict(report.deployment_readiness) if report.deployment_readiness else {},
        indent=2,
    )


def _dependency_distances(
    graph: DependencyGraph,
    changed: tuple[str, ...],
) -> dict[str, int]:
    """Return reverse-graph distance from each dependent to changed metadata."""

    reverse: dict[str, set[str]] = defaultdict(set)
    for edge in graph.edges:
        reverse[edge.target].add(edge.source)

    distances = {key: 0 for key in changed}
    queue: deque[str] = deque(changed)
    while queue:
        current = queue.popleft()
        for dependent in reverse.get(current, set()):
            if dependent not in distances:
                distances[dependent] = distances[current] + 1
                queue.append(dependent)
    return distances


def impact_sarif(report: ImpactReport, graph: DependencyGraph) -> str:
    """Serialize dependency-impact findings using SARIF 2.1.0."""

    rules = [
        {
            "id": "METASCOPE001",
            "name": "DownstreamDependencyImpact",
            "shortDescription": {"text": "Changed metadata has downstream dependents"},
            "fullDescription": {
                "text": (
                    "A statically discovered Salesforce metadata artifact depends on "
                    "changed metadata. Review the dependency evidence and recommended tests."
                )
            },
            "defaultConfiguration": {"level": "warning"},
        },
        {
            "id": "METASCOPE002",
            "name": "UnmappedChangedPath",
            "shortDescription": {"text": "Changed path is not mapped to scanned metadata"},
            "fullDescription": {
                "text": (
                    "The changed path could not be resolved to a metadata node. "
                    "The impact estimate may therefore be incomplete."
                )
            },
            "defaultConfiguration": {"level": "warning"},
        },
        {
            "id": "METASCOPE003",
            "name": "NoDownstreamDependents",
            "shortDescription": {"text": "No downstream dependents were detected"},
            "fullDescription": {
                "text": (
                    "No downstream dependencies were found in the scanned graph. "
                    "This does not prove that the change is safe to deploy."
                )
            },
            "defaultConfiguration": {"level": "note"},
        },
    ]

    severity = {
        "low": "note",
        "moderate": "warning",
        "high": "error",
        "critical": "error",
        "unknown": "warning",
    }.get(report.risk, "warning")
    distances = _dependency_distances(graph, report.changed)
    impacted_set = set(report.direct_dependents) | set(report.transitive_dependents)
    results: list[dict[str, object]] = []

    related_locations = [
        {
            "id": index,
            "message": {"text": f"Changed metadata: {graph.nodes[key].name}"},
            "physicalLocation": {
                "artifactLocation": {"uri": graph.nodes[key].path.replace("\\", "/")}
            },
        }
        for index, key in enumerate(report.changed, start=1)
    ]

    for key in sorted(impacted_set):
        node = graph.nodes[key]
        distance = distances.get(key)
        evidence_edges = sorted(
            (
                edge
                for edge in graph.edges
                if edge.source == key
                and distance is not None
                and distances.get(edge.target) == distance - 1
            ),
            key=lambda edge: (edge.target, edge.relation, edge.line or 0),
        )
        if not evidence_edges:
            evidence_edges = [None]

        for edge in evidence_edges:
            target = graph.nodes[edge.target] if edge is not None else None
            impact_type = "direct" if key in report.direct_dependents else "transitive"
            if target is not None:
                message = (
                    f"{node.name} is a {impact_type} dependent through "
                    f"{edge.relation} to {target.name}. Evidence: {edge.evidence}"
                )
            else:
                message = (
                    f"{node.name} is a {impact_type} dependent of the changed metadata."
                )

            source_path = node.path
            if (
                node.kind == "lwc"
                and edge is not None
                and edge.evidence.lstrip().startswith("<")
                and source_path.endswith(".js")
            ):
                source_path = f"{source_path[:-3]}.html"

            physical_location: dict[str, object] = {
                "artifactLocation": {"uri": source_path.replace("\\", "/")}
            }
            if edge is not None and edge.line is not None and edge.line > 0:
                physical_location["region"] = {"startLine": edge.line}

            result: dict[str, object] = {
                "ruleId": "METASCOPE001",
                "ruleIndex": 0,
                "level": severity,
                "kind": "review",
                "message": {"text": message},
                "locations": [{"physicalLocation": physical_location}],
                "properties": {
                    "impactType": impact_type,
                    "risk": report.risk,
                    "riskScore": report.risk_score,
                    "dependencyRelation": edge.relation if edge is not None else None,
                    "evidence": edge.evidence if edge is not None else None,
                    "changedMetadata": list(report.changed),
                },
            }
            if related_locations:
                result["relatedLocations"] = related_locations
            fingerprint_source = (
                f"METASCOPE001|{source_path}|{edge.line if edge is not None else 0}|{message}"
            )
            result["partialFingerprints"] = {
                "primaryLocationLineHash": hashlib.sha256(
                    fingerprint_source.encode("utf-8")
                ).hexdigest()
            }
            results.append(result)

    for path in report.unknown_paths:
        results.append(
            {
                "ruleId": "METASCOPE002",
                "ruleIndex": 1,
                "level": "warning",
                "kind": "review",
                "message": {
                    "text": (
                        f"Changed path '{path}' could not be mapped to scanned metadata; "
                        "the impact estimate may be incomplete."
                    )
                },
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": path.replace("\\", "/")}
                        }
                    }
                ],
                "properties": {"risk": report.risk, "riskScore": report.risk_score},
            }
        )

    if report.changed and not impacted_set:
        for key in report.changed:
            node = graph.nodes[key]
            results.append(
                {
                    "ruleId": "METASCOPE003",
                    "ruleIndex": 2,
                    "level": "note",
                    "kind": "informational",
                    "message": {
                        "text": (
                            f"No downstream dependents were detected for changed metadata "
                            f"{node.name}. This is not a deployment safety guarantee."
                        )
                    },
                    "locations": [
                        {
                            "physicalLocation": {
                                "artifactLocation": {"uri": node.path.replace("\\", "/")}
                            }
                        }
                    ],
                    "properties": {"risk": report.risk, "riskScore": report.risk_score},
                }
            )

    sarif = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "MetaScope",
                        "version": __version__,
                        "informationUri": "https://github.com/srikarreddy-dev/metascope",
                        "rules": rules,
                    }
                },
                "automationDetails": {"id": "metascope/impact"},
                "invocations": [{"executionSuccessful": True}],
                "results": results,
                "properties": {
                    "risk": report.risk,
                    "riskScore": report.risk_score,
                    "changedMetadata": list(report.changed),
                    "directDependents": len(report.direct_dependents),
                    "transitiveDependents": len(report.transitive_dependents),
                    "recommendedTests": list(report.recommended_tests),
                    "testRecommendations": [
                        asdict(item) for item in report.test_recommendations
                    ],
                    "deploymentReadiness": (
                        asdict(report.deployment_readiness)
                        if report.deployment_readiness
                        else None
                    ),
                    "unknownPaths": list(report.unknown_paths),
                    "riskReasons": list(report.risk_reasons),
                },
            }
        ],
    }
    return json.dumps(sarif, indent=2)
