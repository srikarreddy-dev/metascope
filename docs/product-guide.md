# metascope — product guide and edition specification

**Status: public engineering preview.** Salesforce DX change-review tooling. Intended audience: Salesforce engineers reviewing pull requests offline. No paid edition is currently available. Community and merged preview features are implemented; the remaining edition rows are requirements, not shipped functionality.

## Get started

Python 3.11+; install from a trusted checkout with `python -m pip install -e .`.

### First workflow

Run `metascope diff candidate --baseline-project baseline --output changes.json`. Review added/removed nodes and edges, and coupling changes. For a CI policy, create `policy.json` with `{"max_risk":"moderate","max_dependents":50,"require_tests":true}` and run `metascope impact candidate --changed PATH --policy policy.json`. Exit 0 passes a static gate, 3 indicates a violation, 2 indicates an input error. Never interpret this as Salesforce deployment approval.

### Verification and troubleshooting

- Reproduce the repository's README test commands on your checked-out revision.
- Historical CI for the merged foundation: [workflow 48637901682](https://github.com/srikarreddy-dev/metascope/actions/runs/48637901682). This is evidence for that revision, not a warranty of future builds.
- Start with synthetic inputs, keep credentials out of source and issue reports, and retain the revision, configuration and sanitized error output when filing a bug.
- If analysis fails or output is incomplete, do not treat an absent finding as proof of safety.

Reference material: [Graph comparison](graph-diff.md), [policy guide](policy-preview.md), [user guide](user-guide.md).

## Edition boundaries and acceptance criteria

| Edition | Scope | Status and required evidence |
|---|---|---|
| Community | Existing documented core | Available from repository; follow current version and limitations |
| Pro | Diff, configurable risk gates and structural budgets; versioned policy profiles and CI report exports | First capability available as public preview; remaining work requires documented interface, positive/negative regression tests, clean-install verification and versioned export |
| Team | Shared policy distribution with version pinning, per-project settings and review evidence | Planned; demonstrate two authorized users, denied cross-scope access, configuration versioning and conflict behavior |
| Enterprise | SSO/RBAC, immutable audit retention, validated Salesforce-org integration and independent security review | Planned; threat model, least privilege, retention/recovery tests, independent review and support terms required |
| Commercial/OEM | Separately negotiated support, integration or future proprietary add-ons | Not offered; ownership, dependency review and written agreement required |

## Operational and security limits

Unresolved metadata, false negatives and static-only analysis; no deployment or Apex execution. Use trusted local inputs and follow the repository's security boundaries. No service-level agreement, hosted operation, compliance certification or production readiness is promised.

## Licensing and distribution

The existing MIT license continues to apply to the public code and its existing grants. Do not move already-published features behind an exclusive proprietary grant or imply that a paid key is needed to exercise MIT rights. A future paid offer may sell support, managed services, or separately developed proprietary add-ons after ownership and dependency review. No new license, price, entitlement service, checkout or billing system is authorized by this guide. Keep license verification and legal terms separate from runtime configuration.

## Release checklist

- [ ] Complete remaining Pro scope and end-to-end acceptance tests.
- [ ] Complete Team and Enterprise controls; verify isolation and audit claims.
- [ ] Record ownership and third-party notices; obtain maintainer approval of any commercial terms.
- [ ] Publish versioned package, reproducible setup, migration/rollback notes and support/security contact process.
- [ ] Independently review release; do not market unfinished features as available.

## Structural CI budgets preview

Add `--max-new-edges 10 --max-removed-nodes 0` to the diff command to gate added edge triples and removed node keys. Thresholds are optional nonnegative integers. Exit 3 means a threshold was exceeded, 2 means invalid input, and 0 means a report was generated and any configured gates passed. The JSON gate field appears only when a threshold is configured. Passing is not a deployment approval.

## Versioned policy profiles (local collaboration preview)

Keep a reviewed JSON profile in version control: `{"schema_version":1,"profile_id":"review","revision":2,"policy":{"max_risk":"moderate","max_dependents":10,"require_tests":true}}`. Run `metascope impact PROJECT --changed PATH --policy-profile profile.json`. Optionally supply `--expected-profile-sha256 DIGEST` to reject any byte change (including whitespace). The report identifies the profile ID, revision and exact-byte SHA-256. All policy fields are mandatory; duplicate/unknown keys and unsupported versions are rejected. A profile is not an authenticated policy distribution service or deployment authorization. Keep expected digests in a separately trusted CI configuration. The original --policy input remains supported.

## Static review evidence preview

Add `--review-evidence` to an impact command using `--policy-profile`. The report includes SHA-256 fingerprints of the analyzed graph and impact report, the tool version and an evidence digest over the entire policy decision. The graph digest describes the scanner output, not every byte of the source tree. Use `metascope.audit_evidence.verify_evidence(report, expected_sha256)` with a digest stored independently in a trusted CI artifact record. An embedded checksum alone is not authentication; anyone able to rewrite the report can recompute it. No signature, durable audit store or deployment approval is supplied. Retain the source revision separately.

## Release source inventory

Run `python3 tools/release_inventory.py > /tmp/source-inventory.json` from a clean repository root and `python3 tools/release_inventory.py --verify /tmp/source-inventory.json` against the same revision. CI tests the inventory tool and archives a bounded, deterministic manifest of tracked regular files, Git blob IDs and SHA-256 hashes of checkout bytes. Dirty tracked files and unsupported file types fail closed; untracked files are intentionally excluded. This requires a trusted checkout with no concurrent writer, and line-ending conversion can change hashes. It is a source inventory, not a dependency SBOM, signed provenance, reproducible binary build or security certification. Retain the manifest independently.

## Strict metadata scan gate

Add `--strict-scan` to `metascope impact` to reject recognized metadata files that are symlinks, nonregular, unreadable, oversized or invalid UTF-8, and nonignored symlink directories. The scan limits recognized files to 10,000, individual files to 2,000,000 bytes and total source bytes to 64 MiB. Both candidate and optional baseline use strict scanning. Normal scans retain their previous behavior. Strict scanning is a local safety gate, not proof of complete Salesforce dependency coverage; ignored directories, unsupported metadata and runtime references remain outside scope. Use a trusted checkout without concurrent writers.
