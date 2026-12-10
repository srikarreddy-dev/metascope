"""Compare static metadata graph topology without treating evidence edits as new edges."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict
from typing import Any

from .models import DependencyGraph


def compare_graphs(baseline: DependencyGraph, candidate: DependencyGraph) -> dict[str, Any]:
    """Report structural differences using stable node keys and edge triples."""
    before = {(e.source, e.target, e.relation) for e in baseline.edges}
    after = {(e.source, e.target, e.relation) for e in candidate.edges}
    old_keys = set(baseline.nodes)
    new_keys = set(candidate.nodes)
    added = after - before
    removed = before - after
    old_consumers = Counter(target for _, target in {(s, t) for s, t, _ in before})
    new_consumers = Counter(target for _, target in {(s, t) for s, t, _ in after})
    coupling = [
        {
            "key": key,
            "before": old_consumers[key],
            "after": new_consumers[key],
            "delta": new_consumers[key] - old_consumers[key],
        }
        for key in old_keys | new_keys
        if old_consumers[key] != new_consumers[key]
    ]
    coupling.sort(key=lambda row: (-abs(row["delta"]), row["key"]))

    def edge_rows(edges: set[tuple[str, str, str]]) -> list[dict[str, str]]:
        return [
            {"source": source, "target": target, "relation": relation}
            for source, target, relation in sorted(edges)
        ]

    return {
        "schema_version": 1,
        "added_nodes": [asdict(candidate.nodes[key]) for key in sorted(new_keys - old_keys)],
        "removed_nodes": [asdict(baseline.nodes[key]) for key in sorted(old_keys - new_keys)],
        "modified_nodes": [
            {"before": asdict(baseline.nodes[key]), "after": asdict(candidate.nodes[key])}
            for key in sorted(old_keys & new_keys)
            if baseline.nodes[key] != candidate.nodes[key]
        ],
        "added_edges": edge_rows(added),
        "removed_edges": edge_rows(removed),
        "coupling_changes": coupling,
        "deployment_approved": False,
    }
