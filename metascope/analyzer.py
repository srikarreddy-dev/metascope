"""Change-impact analysis over a scanned Salesforce metadata graph."""

from __future__ import annotations

from collections import defaultdict, deque
from pathlib import Path, PurePosixPath

from .models import DependencyGraph, ImpactReport, normalize_project_path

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

    # Accept metadata names as a convenience, but keep ambiguity visible.
    name_matches = [
        key for key, node in graph.nodes.items() if node.name == path
    ]
    return name_matches if len(name_matches) == 1 else []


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
            "No conventionally named Apex test class was identified among affected "
            "artifacts (+15); this is a naming heuristic, not a coverage check."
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


def analyze_impact(graph: DependencyGraph, changed_paths: list[str]) -> ImpactReport:
    """Find direct and transitive metadata dependents of changed paths.

    Edges point from a consumer to the artifact it references. Reverse traversal
    passes through internal graph symbols (for example Apex methods and LWC
    wire nodes), but those implementation nodes are not reported as metadata
    artifacts or counted as separate dependents.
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
    direct_graph_nodes: set[str] = set()
    all_graph_dependents: set[str] = set()
    queue: deque[str] = deque()

    for key in changed_keys:
        for dependent in reverse.get(key, set()):
            direct_graph_nodes.add(dependent)
            if dependent not in all_graph_dependents:
                all_graph_dependents.add(dependent)
                queue.append(dependent)

    while queue:
        current = queue.popleft()
        for dependent in reverse.get(current, set()):
            if dependent not in all_graph_dependents and dependent not in changed_keys:
                all_graph_dependents.add(dependent)
                queue.append(dependent)

    reportable = {
        key
        for key in all_graph_dependents
        if graph.nodes[key].kind not in _INTERNAL_NODE_KINDS
    }
    direct = {
        key
        for key in direct_graph_nodes
        if key in reportable
    }
    transitive = reportable - direct
    tests = {
        key
        for key in reportable
        if graph.nodes[key].kind == "apex_class"
        and (
            graph.nodes[key].name.lower().endswith("test")
            or graph.nodes[key].name.lower().endswith("tests")
        )
    }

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
            has_tests=bool(tests),
            unknown_count=len(unknown),
            has_impact=bool(reportable),
        )

    return ImpactReport(
        changed=tuple(changed_keys),
        direct_dependents=tuple(sorted(direct)),
        transitive_dependents=tuple(sorted(transitive)),
        recommended_tests=tuple(sorted(tests)),
        risk=risk,
        risk_score=risk_score,
        risk_reasons=reasons,
        unknown_paths=tuple(sorted(unknown)),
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
    }
