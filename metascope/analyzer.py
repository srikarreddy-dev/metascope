"""Change-impact analysis over a scanned Salesforce metadata graph."""

from __future__ import annotations

from collections import defaultdict, deque
from pathlib import Path

from .models import DependencyGraph, ImpactReport, normalize_project_path


def analyze_impact(graph: DependencyGraph, changed_paths: list[str]) -> ImpactReport:
    """Find direct and transitive dependents of changed metadata paths.

    Edges point from a consumer to the artifact it references. Therefore, impact
    traversal follows reverse edges from the changed artifact to its consumers.
    """

    reverse: dict[str, set[str]] = defaultdict(set)
    for edge in graph.edges:
        reverse[edge.target].add(edge.source)

    changed_keys: list[str] = []
    unknown: list[str] = []
    for raw_path in changed_paths:
        normalized = normalize_project_path(raw_path)
        if normalized in graph.nodes:
            changed_keys.append(normalized)
        else:
            # Accept metadata names as a convenience, but keep ambiguity visible.
            matches = [key for key, node in graph.nodes.items() if node.name == normalized]
            if len(matches) == 1:
                changed_keys.extend(matches)
            else:
                unknown.append(raw_path)

    changed_keys = sorted(set(changed_keys))
    direct: set[str] = set()
    all_dependents: set[str] = set()
    queue: deque[str] = deque()

    for key in changed_keys:
        for dependent in reverse.get(key, set()):
            direct.add(dependent)
            if dependent not in all_dependents:
                all_dependents.add(dependent)
                queue.append(dependent)

    while queue:
        current = queue.popleft()
        for dependent in reverse.get(current, set()):
            if dependent not in all_dependents and dependent not in changed_keys:
                all_dependents.add(dependent)
                queue.append(dependent)

    transitive = all_dependents - direct
    tests = {
        key for key in all_dependents
        if graph.nodes[key].kind == "apex_class"
        and (graph.nodes[key].name.lower().endswith("test")
             or graph.nodes[key].name.lower().endswith("tests"))
    }

    reasons: list[str] = []
    if unknown:
        reasons.append("One or more changed paths could not be mapped to scanned metadata.")
    if len(direct) >= 10:
        reasons.append(f"The change has {len(direct)} direct dependents.")
    if len(transitive) >= 20:
        reasons.append(f"The change reaches {len(transitive)} additional transitive dependents.")
    if not changed_keys:
        risk = "unknown"
        reasons.append("No changed path matched a scanned metadata artifact.")
    elif len(direct) >= 10 or len(transitive) >= 20:
        risk = "high"
    elif len(direct) >= 3 or len(transitive) >= 5 or unknown:
        risk = "moderate"
    else:
        risk = "low"
    if not reasons:
        reasons.append("The graph shows a limited dependency footprint; review source evidence before deployment.")

    return ImpactReport(
        changed=tuple(changed_keys),
        direct_dependents=tuple(sorted(direct)),
        transitive_dependents=tuple(sorted(transitive)),
        recommended_tests=tuple(sorted(tests)),
        risk=risk,
        risk_reasons=tuple(reasons),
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
