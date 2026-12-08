# MetaScope v1 user guide

## Install

Requires Python 3.11 or newer. CI validates Linux with 3.11–3.13. From a reviewed release checkout:

    python -m pip install .
    metascope --version

Alternatively download the wheel from the GitHub release and install it with python -m pip install followed by the wheel filename. No PyPI publication is implied.

## Scan and analyze

    metascope scan examples/salesforce-dx --json --output graph.json
    metascope impact examples/salesforce-dx --changed Invoice__c --format markdown
    metascope impact examples/salesforce-dx --changed Invoice__c --format test-plan
    metascope impact examples/salesforce-dx --changed Invoice__c --format readiness-json

Use a unique metadata name or a repository-relative path. For deleted metadata, add --baseline-project pointing to a separate pre-change source checkout. The graph union can over-report removed dependencies. Output formats: markdown, json, sarif, test-plan, readiness-json. Output goes to stdout unless --output is provided.

## Exit codes and troubleshooting

0 means the CLI completed and at least one changed artifact mapped (or scan succeeded). 2 means a command/IO error or an entirely unmapped impact request. Partial mapping may return 0; inspect unknown_paths and deployment_readiness before using the result. Risk labels are heuristics, not gates. Duplicate LWC bundle directories produce an error; scan separate package roots individually. Files larger than 2 MB, unreadable files and symlinks can be skipped. Malformed Flow XML may produce no references.

## Supported scope

Apex lexical identifiers, conventional AuraEnabled declarations, structured Flow actions and typed references, static LWC imports/re-exports, conventional wire declarations, public attributes and direct custom event dispatches. Other supported XML metadata uses conservative name matching. Dynamic SOQL, full compiler and package semantics, complex Flow relationships and runtime event routing are not modeled. No live org or Apex test execution is performed.

## CI and privacy

Use the example GitHub Actions workflow only in repositories where source-derived evidence may be uploaded. The local CLI has no runtime network dependency. Review report content before sharing it. Never treat selected tests as sufficient coverage or readiness as deployment approval.

See [demo](demo.md), [architecture](architecture.md), [benchmarking](benchmarking.md) and [security policy](../SECURITY.md).
