"""Bounded, versioned local policy profiles with exact-byte fingerprinting."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from .policy import Policy

MAX_PROFILE_BYTES = 65536


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate profile key")
        result[key] = value
    return result


def load_profile(
    path: str | Path, expected_sha256: str | None = None
) -> tuple[Policy, dict[str, Any]]:
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_PROFILE_BYTES + 1)
    if len(raw) > MAX_PROFILE_BYTES:
        raise ValueError("profile exceeds size limit")
    digest = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and expected_sha256 != digest:
        raise ValueError("profile fingerprint mismatch")
    data = json.loads(raw, object_pairs_hook=_unique)
    if not isinstance(data, dict) or set(data) != {
        "schema_version", "profile_id", "revision", "policy"
    }:
        raise ValueError("invalid profile fields")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("unsupported profile schema")
    name = data["profile_id"]
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name):
        raise ValueError("invalid profile ID")
    revision = data["revision"]
    if type(revision) is not int or not 1 <= revision <= 2147483647:
        raise ValueError("invalid profile revision")
    settings = data["policy"]
    if not isinstance(settings, dict) or set(settings) != {
        "max_risk", "max_dependents", "require_tests"
    }:
        raise ValueError("profile must explicitly set every policy field")
    policy = Policy.from_dict(settings)
    return policy, {"profile_id": name, "revision": revision, "sha256": digest}
