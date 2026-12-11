"""Versioned fingerprints for static review evidence, not signed attestations."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from . import __version__
from .models import DependencyGraph, ImpactReport


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def fingerprint(value: Any) -> str:
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def attach_evidence(
    result: dict[str, Any], graph: DependencyGraph, report: ImpactReport
) -> dict[str, Any]:
    """Bind a policy decision to the analyzed graph and impact report."""
    graph_data = graph.to_dict()
    graph_data["edges"] = sorted(graph_data["edges"], key=_canonical)
    body = {
        **result,
        "review_evidence": {
            "schema_version": 1,
            "tool_version": __version__,
            "graph_sha256": fingerprint(graph_data),
            "impact_sha256": fingerprint(report.to_dict()),
        },
    }
    return {**body, "evidence_sha256": fingerprint(body)}


def verify_evidence(result: dict[str, Any], expected_sha256: str) -> bool:
    """Verify against a separately trusted digest, not just the embedded checksum."""
    if not isinstance(result, dict) or "evidence_sha256" not in result:
        return False
    body = {key: value for key, value in result.items() if key != "evidence_sha256"}
    try:
        return result["evidence_sha256"] == expected_sha256 == fingerprint(body)
    except (TypeError, ValueError, RecursionError, UnicodeError):
        return False
