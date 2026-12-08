"""Change-impact and test-selection analysis over a Salesforce metadata graph."""

from __future__ import annotations

import re
from collections import defaultdict, deque
from pathlib import Path, PurePosixPath

from .models import (
    DependencyEdge,
    DependencyGraph,
    DeploymentReadiness,
    ImpactReport,
    ReadinessCheck,
    TestRecommendation,
    normalize_project_path,
)

_INTERNAL_NODE_KINDS = {
    "apex_method",
    "lwc_wire",
    "lwc_property",
    "platform_module",
    "platform_component",
}


def merge_dependency_graphs(
    current: DependencyGraph,
    baseline: DependencyGraph,
) -> DependencyGraph:
    """Merge current and baseline graphs, preferring current node metadata.

    Keeping baseline-only nodes and edges lets impact analysis resolve deleted
    metadata and dependencies that existed before a change. The union is
    intentionally conservative: it may include references removed by the PR.
    """

    merged = DependencyGraph()
    for node in baseline.nodes.values():
        merged.add_node(node)
    for node in current.nodes.values():
        merged.add_node(node)

    for edge in (*baseline.edges, *current.edges):
        merged.add_edge(edge)
    return merged


def _resolve_changed_path(graph: DependencyGraph, path: str) -> list[str]:
    """Resolve a changed file path to one or more graph node keys."""

    if path in graph.nodes:
        return [path]

    exact_path_matches = [
        key for key, node in graph.nodes.items() if node.path == path
    ]
    if len(exact_path_matches) == 1:
        return exact_path_matches

    parts = PurePosixPath(path).parts
    if "lwc" in parts:
        index = parts.index("lwc")
        if index + 1 < len(parts):
            bundle_name = parts[index + 1]
            bundle_matches = [
                key
                for key, node in graph.nodes.items()
                if node.kind == "lwc" and node.name == bundle_name
            ]
            if len(bundle_matches) == 1:
                return bundle_matches

    name_matches = [
        key for key, node in graph.nodes.items() if node.name == path
    ]
    return name_matches if len(name_matches) == 1 else []


def _name_suggests_test(name: str) -> bool:
    """Recognize common Apex test naming without matching words like Contest."""

    separated = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    tokens = re.findall(r"[a-z0-9]+", separated.lower())
    return "test" in tokens or "tests" in tokens


def _risk_assessment(
    direct_count: int,
    transitive_count: int,
    has_tests: bool,
    unknown_count: int,
    has_impact: bool,
) -> tuple[str, int, tuple[str, ...]]:
    """Calculate a transparent heuristic score; this is not a probability."""

    direct_points = min(direct_count * 5, 40)
    transitive_points = min(transitive_count * 2, 25)
    test_gap_points = 15 if has_impact and not has_tests else 0
    unknown_points = 20 if unknown_count else 0
    score = min(
        100,
        direct_points + transitive_points + test_gap_points + unknown_points,
    )

    reasons: list[str] = []
    if direct_count:
        reasons.append(
            f"{direct_count} direct dependent(s) contribute {direct_points}/40 risk points."
        )
    if transitive_count:
        reasons.append(
            f"{transitive_count} transitive dependent(s) contribute "
            f"{transitive_points}/25 risk points."
        )
    if test_gap_points:
        reasons.append(
            "No graph-reachable Apex test class was identified among affected "
            "artifacts (+15); this is not a coverage check."
        )
    if unknown_points:
        reasons.append(
            f"{unknown_count} unmapped changed path(s) contribute {unknown_points} risk points."
        )
    if not reasons:
        reasons.append(
            "No downstream dependents were detected in the scanned dependency graph."
        )

    if score >= 70:
        risk = "critical"
    elif score >= 45:
        risk = "high"
    elif score >= 20:
        risk = "moderate"
    else:
        risk = "low"
    return risk, score, tuple(reasons)


def _recommend_tests(
    graph: DependencyGraph,
    predecessor: dict[str, str | None],
    reportable: set[str],
) -> tuple[TestRecommendation, ...]:
    """Rank reachable Apex tests and retain the shortest dependency explanation."""

    best_edges: dict[tuple[str, str], DependencyEdge] = {}
    for edge in graph.edges:
        pair = (edge.source, edge.target)
        previous = best_edges.get(pair)
        if previous is None or (edge.relation, edge.line or 0, edge.evidence) < (
            previous.relation, previous.line or 0, previous.evidence
        ):
            best_edges[pair] = edge

    recommendations: list[TestRecommendation] = []
    for key in reportable:
        node = graph.nodes[key]
        if node.kind != "apex_class":
            continue

        annotation_detected = node.is_test
        if not annotation_detected and not _name_suggests_test(node.name):
            continue

        path = [key]
        parent = predecessor[key]
        while parent is not None:
            path.append(parent)
            parent = predecessor[parent]
        test_to_changed = tuple(path)
        dependency_path = tuple(graph.nodes[item].name for item in test_to_changed)
        evidence: list[str] = []
        for index in range(len(test_to_changed) - 1):
            consumer = test_to_changed[index]
            dependency = test_to_changed[index + 1]
            edge = best_edges.get((consumer, dependency))
            if edge is not None:
                location = f"line {edge.line}" if edge.line is not None else "line unavailable"
                evidence.append(
                    f"{edge.relation} ({location}): {edge.evidence}"
                )

        distance = len(test_to_changed) - 1
        relationship = "direct" if distance == 1 else "transitive"
        rationale = [
            (
                "Apex source contains an @IsTest annotation or legacy testMethod keyword."
                if annotation_detected
                else (
                    "Class name matches a conventional Apex test naming pattern; "
                    "a test annotation was not confirmed."
                )
            ),
            (
                "The test class directly references changed metadata."
                if relationship == "direct"
                else (
                    f"A {distance}-edge dependency path connects this test class "
                    "to changed metadata."
                )
            ),
        ]
        recommendations.append(
            TestRecommendation(
                test_key=key,
                name=node.name,
                path=node.path,
                confidence="high" if annotation_detected else "medium",
                relationship=relationship,
                distance=distance,
                dependency_path=dependency_path,
                evidence=tuple(evidence),
                rationale=tuple(rationale),
            )
        )

    return tuple(
        sorted(
            recommendations,
            key=lambda item: (
                item.distance,
                0 if item.confidence == "high" else 1,
                item.name.casefold(),
                item.test_key,
            ),
        )
    )


def _deployment_readiness(
    changed: tuple[str, ...],
    unknown_paths: tuple[str, ...],
    dependents: set[str],
    recommendations: tuple[TestRecommendation, ...],
) -> DeploymentReadiness:
    """Build a static review checklist; this analyzer cannot approve deployment."""

    mapping_complete = bool(changed) and not unknown_paths
    checks = (
        ReadinessCheck(
            check_id="changed_paths",
            status="pass" if mapping_complete else "incomplete",
            summary=(
                "All supplied changed paths mapped to scanned metadata."
                if mapping_complete
                else "Some changed paths are unmapped, or no changed metadata was resolved."
            ),
            evidence=unknown_paths,
        ),
        ReadinessCheck(
            check_id="dependency_review",
            status="review" if dependents else "no_dependents_detected",
            summary=(
                f"{len(dependents)} downstream metadata artifact(s) require review."
                if dependents
                else (
                    "No downstream dependents were detected; this is not proof of safety."
                )
            ),
            evidence=tuple(sorted(dependents)),
        ),
        ReadinessCheck(
            check_id="apex_test_selection",
            status="recommended" if recommendations else (
                "missing" if dependents else "not_applicable"
            ),
            summary=(
                f"{len(recommendations)} graph-reachable Apex test class(es) selected."
                if recommendations
                else (
                    "Impacted artifacts exist, but no graph-reachable Apex test class "
                    "was identified."
                    if dependents
                    else "No graph-reachable Apex test class was identified."
                )
            ),
            evidence=tuple(item.test_key for item in recommendations),
        ),
        ReadinessCheck(
            check_id="apex_test_execution",
            status="not_run",
            summary="MetaScope selects tests but does not execute Salesforce Apex tests.",
        ),
        ReadinessCheck(
            check_id="target_org_validation",
            status="not_run",
            summary=(
                "Validate the deployment against the intended Salesforce org and "
                "metadata API; MetaScope runs offline and does not connect to an org."
            ),
        ),
    )
    status = "validation_required" if mapping_complete else "incomplete"
    summary = (
        "Static impact analysis is complete. Review the selected tests, execute them "
        "in Salesforce, and validate the deployment in the target org before release."
        if mapping_complete
        else (
            "Impact analysis is incomplete. Resolve unmapped changed paths before relying "
            "on this report, then execute Salesforce tests and target-org validation."
        )
    )
    return DeploymentReadiness(
        status=status,
        approved=False,
        summary=summary,
        checks=checks,
    )


def analyze_impact(graph: DependencyGraph, changed_paths: list[str]) -> ImpactReport:
    """Find dependents and rank Apex tests using shortest dependency paths.

    Edges point from a consumer to the artifact it references. Traversal follows
    reverse edges from changed metadata to consumers. Internal graph symbols are
    traversed but are not reported as separate metadata artifacts.
    """

    reverse: dict[str, set[str]] = defaultdict(set)
    for edge in graph.edges:
        reverse[edge.target].add(edge.source)

    changed_keys: list[str] = []
    unknown: list[str] = []
    for raw_path in changed_paths:
        normalized = normalize_project_path(raw_path)
        matches = _resolve_changed_path(graph, normalized)
        if matches:
            changed_keys.extend(matches)
        else:
            unknown.append(raw_path)

    changed_keys = sorted(set(changed_keys))
    predecessor: dict[str, str | None] = dict.fromkeys(changed_keys)
    distances = dict.fromkeys(changed_keys, 0)
    queue: deque[str] = deque(changed_keys)
    while queue:
        current = queue.popleft()
        for dependent in sorted(reverse.get(current, set())):
            if dependent not in predecessor:
                predecessor[dependent] = current
                distances[dependent] = distances[current] + 1
                queue.append(dependent)

    changed_set = set(changed_keys)
    all_graph_dependents = set(predecessor) - changed_set
    reportable = {
        key
        for key in all_graph_dependents
        if graph.nodes[key].kind not in _INTERNAL_NODE_KINDS
    }
    direct = {
        key
        for key in reportable
        if distances[key] == 1
    }
    transitive = reportable - direct

    recommendations = _recommend_tests(graph, predecessor, reportable)
    tests = tuple(sorted(item.test_key for item in recommendations))

    if not changed_keys:
        risk = "unknown"
        risk_score = None
        reasons = (
            "No changed path matched a scanned metadata artifact; risk cannot be estimated.",
        )
    else:
        risk, risk_score, reasons = _risk_assessment(
            direct_count=len(direct),
            transitive_count=len(transitive),
            has_tests=bool(recommendations),
            unknown_count=len(unknown),
            has_impact=bool(reportable),
        )

    readiness = _deployment_readiness(
        changed=tuple(changed_keys),
        unknown_paths=tuple(sorted(set(unknown))),
        dependents=reportable,
        recommendations=recommendations,
    )
    return ImpactReport(
        changed=tuple(changed_keys),
        direct_dependents=tuple(sorted(direct)),
        transitive_dependents=tuple(sorted(transitive)),
        recommended_tests=tests,
        risk=risk,
        risk_score=risk_score,
        risk_reasons=reasons,
        unknown_paths=tuple(sorted(set(unknown))),
        test_recommendations=recommendations,
        deployment_readiness=readiness,
    )


def project_summary(graph: DependencyGraph, project_dir: str | Path) -> dict[str, object]:
    """Return stable counts suitable for CLI output and CI annotations."""

    by_kind: dict[str, int] = {}
    for node in graph.nodes.values():
        by_kind[node.kind] = by_kind.get(node.kind, 0) + 1
    return {
        "project": str(Path(project_dir).resolve()),
        "metadata_count": len(graph.nodes),
        "dependency_count": len(graph.edges),
        "metadata_by_kind": dict(sorted(by_kind.items())),
        "test_class_count": sum(1 for node in graph.nodes.values() if node.is_test),
    }
