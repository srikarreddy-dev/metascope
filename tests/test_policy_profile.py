import hashlib
import json

import pytest

from metascope.cli import main
from metascope.policy_profile import load_profile


def profile():
    return {
        "schema_version": 1,
        "profile_id": "review",
        "revision": 2,
        "policy": {"max_risk": "moderate", "max_dependents": 10, "require_tests": True},
    }


def test_profile_pin(tmp_path):
    path = tmp_path / "profile.json"
    raw = json.dumps(profile()).encode()
    path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    policy, evidence = load_profile(path, digest)
    assert policy.max_dependents == 10
    assert evidence == {"profile_id": "review", "revision": 2, "sha256": digest}
    path.write_bytes(raw + b" ")
    with pytest.raises(ValueError, match="fingerprint"):
        load_profile(path, digest)


@pytest.mark.parametrize("key,value", [("revision", True), ("schema_version", 2),
                                      ("profile_id", "../bad"), ("policy", {})])
def test_invalid_profile(tmp_path, key, value):
    path = tmp_path / "profile.json"
    path.write_text(json.dumps({**profile(), key: value}), encoding="utf-8")
    with pytest.raises(ValueError):
        load_profile(path)


def test_duplicate_profile_key(tmp_path):
    path = tmp_path / "profile.json"
    path.write_text('{"revision":1,"revision":2}', encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        load_profile(path)


def test_cli_profile_gate(monkeypatch, tmp_path, capsys):
    from metascope.models import DependencyGraph

    path = tmp_path / "profile.json"
    path.write_text(json.dumps(profile()), encoding="utf-8")
    monkeypatch.setattr("metascope.cli.scan_project", lambda _: DependencyGraph())
    args = ["impact", "project", "--changed", "missing.cls", "--policy-profile", str(path)]
    assert main(args) == 3
    report = json.loads(capsys.readouterr().out)
    assert report["policy_profile"]["revision"] == 2
    assert not report["deployment_approved"]
    assert main(args + ["--expected-profile-sha256", "0" * 64]) == 2
