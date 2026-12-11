import json

from metascope.audit_evidence import verify_evidence
from metascope.cli import main
from metascope.models import DependencyGraph


def test_cli_review_evidence(monkeypatch, tmp_path, capsys):
    path = tmp_path / "policy.json"
    path.write_text(json.dumps({
        "schema_version": 1, "profile_id": "review", "revision": 2,
        "policy": {"max_risk": "moderate", "max_dependents": 10, "require_tests": True},
    }), encoding="utf-8")
    monkeypatch.setattr("metascope.cli.scan_project", lambda _: DependencyGraph())
    args = ["impact", "project", "--changed", "missing.cls",
            "--policy-profile", str(path), "--review-evidence"]
    assert main(args) == 3
    first = json.loads(capsys.readouterr().out)
    assert main(args) == 3
    assert json.loads(capsys.readouterr().out) == first
    digest = first["evidence_sha256"]
    assert verify_evidence(first, digest)
    first["passed"] = True
    assert not verify_evidence(first, digest)
    assert main(["impact", "project", "--changed", "missing.cls", "--review-evidence"]) == 2


def test_malformed_evidence_fails_closed():
    assert not verify_evidence({"evidence_sha256": "x", "bad": float("nan")}, "x")
    cyclic = {"evidence_sha256": "x"}
    cyclic["cycle"] = cyclic
    assert not verify_evidence(cyclic, "x")
