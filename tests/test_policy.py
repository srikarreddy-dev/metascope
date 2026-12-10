from dataclasses import replace

import pytest

from metascope.models import ImpactReport
from metascope.policy import Policy, evaluate_policy


def sample():
    return ImpactReport(
        changed=("A",), direct_dependents=("B",), transitive_dependents=("B", "C"),
        recommended_tests=("TestA",), risk="moderate", risk_score=30, risk_reasons=(),
    )


def test_pass_and_unique_count():
    result = evaluate_policy(sample(), Policy(max_dependents=2))
    assert result["passed"]
    assert result["dependent_count"] == 2
    assert result["deployment_approved"] is False


def test_multiple_violations():
    report = replace(sample(), risk="critical", recommended_tests=())
    result = evaluate_policy(report, Policy(max_dependents=1))
    assert result["findings"] == ["risk_limit", "dependent_limit", "no_recommended_tests"]


@pytest.mark.parametrize("changes", [
    {"unknown_paths": ("missing",)}, {"risk": "unknown"}, {"changed": ()},
])
def test_fail_closed(changes):
    assert not evaluate_policy(replace(sample(), **changes), Policy())["passed"]


@pytest.mark.parametrize("data", [
    {"unexpected": True}, {"max_risk": "medium"}, {"max_dependents": True},
    {"max_dependents": -1}, {"require_tests": "false"}, {"max_risk": []},
])
def test_invalid_policy(data):
    with pytest.raises(ValueError):
        Policy.from_dict(data)


def test_non_object_policy():
    with pytest.raises(TypeError):
        Policy.from_dict([])


def test_optional_tests():
    report = replace(sample(), recommended_tests=())
    assert evaluate_policy(report, Policy(require_tests=False))["passed"]
