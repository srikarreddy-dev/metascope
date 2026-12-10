"""Local CI policy evaluation preview; not deployment authorization."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .models import ImpactReport

_RISKS = {"low": 0, "moderate": 1, "high": 2, "critical": 3}


@dataclass(frozen=True, slots=True)
class Policy:
    max_risk: str = "moderate"
    max_dependents: int = 50
    require_tests: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.max_risk, str) or self.max_risk not in _RISKS:
            raise ValueError("max_risk must be low, moderate, high or critical")
        if type(self.max_dependents) is not int or self.max_dependents < 0:
            raise ValueError("max_dependents must be a nonnegative integer")
        if type(self.require_tests) is not bool:
            raise ValueError("require_tests must be a boolean")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Policy:
        if not isinstance(data, dict):
            raise ValueError("policy must be an object")
        if set(data) - {"max_risk", "max_dependents", "require_tests"}:
            raise ValueError("unknown policy fields")
        return cls(**data)


def evaluate_policy(report: ImpactReport, policy: Policy) -> dict[str, Any]:
    """Fail closed on unresolved changes; return deterministic policy findings."""
    findings = []
    if not report.changed or report.unknown_paths or report.risk not in _RISKS:
        findings.append("unresolved_changes")
    elif _RISKS[report.risk] > _RISKS[policy.max_risk]:
        findings.append("risk_limit")
    count = len(set(report.direct_dependents) | set(report.transitive_dependents))
    if count > policy.max_dependents:
        findings.append("dependent_limit")
    if policy.require_tests and not report.recommended_tests:
        findings.append("no_recommended_tests")
    return {
        "schema_version": 1,
        "passed": not findings,
        "findings": findings,
        "dependent_count": count,
        "risk": report.risk,
        "deployment_approved": False,
    }
