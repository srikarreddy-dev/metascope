"""Domain models used by the scanner and impact analyzer."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class MetadataNode:
    """A Salesforce metadata artifact discovered in a DX project."""

    key: str
    name: str
    kind: str
    path: str
    is_test: bool = False


@dataclass(frozen=True, slots=True)
class DependencyEdge:
    """A directed dependency: source requires or references target."""

    source: str
    target: str
    relation: str
    evidence: str
    line: int | None = None


@dataclass(slots=True)
class DependencyGraph:
    """In-memory graph with stable, serializable nodes and edges."""

    nodes: dict[str, MetadataNode] = field(default_factory=dict)
    edges: list[DependencyEdge] = field(default_factory=list)

    def add_node(self, node: MetadataNode) -> None:
        self.nodes[node.key] = node

    def add_edge(self, edge: DependencyEdge) -> None:
        if (
            edge.source != edge.target
            and edge.source in self.nodes
            and edge.target in self.nodes
            and edge not in self.edges
        ):
            self.edges.append(edge)

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": [
                asdict(node)
                for node in sorted(self.nodes.values(), key=lambda item: item.key)
            ],
            "edges": [
                asdict(edge)
                for edge in sorted(
                    self.edges,
                    key=lambda item: (item.source, item.target, item.relation),
                )
            ],
        }


@dataclass(frozen=True, slots=True)
class TestRecommendation:
    """An Apex test candidate supported by a path through the dependency graph."""

    test_key: str
    name: str
    path: str
    confidence: str
    relationship: str
    distance: int
    dependency_path: tuple[str, ...]
    evidence: tuple[str, ...]
    rationale: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ReadinessCheck:
    """One static deployment-readiness check; statuses are not org validation."""

    check_id: str
    status: str
    summary: str
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class DeploymentReadiness:
    """A conservative static readiness assessment, never a deployment approval."""

    status: str
    approved: bool
    summary: str
    checks: tuple[ReadinessCheck, ...]


@dataclass(frozen=True, slots=True)
class ImpactReport:
    """A conservative estimate of artifacts affected by a proposed change."""

    changed: tuple[str, ...]
    direct_dependents: tuple[str, ...]
    transitive_dependents: tuple[str, ...]
    recommended_tests: tuple[str, ...]
    risk: str
    risk_score: int | None
    risk_reasons: tuple[str, ...]
    unknown_paths: tuple[str, ...] = ()
    test_recommendations: tuple[TestRecommendation, ...] = ()
    deployment_readiness: DeploymentReadiness | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalize_project_path(path: str | Path) -> str:
    """Normalize user paths for comparison with repository-relative paths."""

    return Path(str(path).replace("\\", "/")).as_posix()
