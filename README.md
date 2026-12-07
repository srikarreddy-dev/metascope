# MetaScope

> This is an AI-assisted portfolio project. Implemented capabilities and planned work are identified separately below.

**Offline dependency analysis and change-impact reports for Salesforce DX projects.**

MetaScope scans a local Salesforce DX source tree, builds a metadata dependency graph, and estimates which artifacts may be affected by a proposed change. It is designed for developer workstations and CI pipelines; it does not require Salesforce credentials or connect to an org.

> **Status:** Early alpha. The first release uses conservative, name-based reference extraction. It is not a complete Apex parser and must not be treated as a deployment approval system. Every finding includes source evidence for human review.

## Why this exists

Salesforce changes often cross boundaries between Apex, Flows, Lightning Web Components, objects, and fields. A developer changing one artifact needs a quick way to discover likely downstream consumers before deploying. MetaScope makes those relationships visible and produces a reviewable impact report.

## Current capabilities

- Discover Apex classes and triggers, Flows, custom objects and fields, permission sets, profiles, custom tabs, labels, and Lightning Web Components in common Salesforce DX layouts.
- Extract conservative, token-boundary references between discovered metadata artifacts.
- Build a directed dependency graph with source path, relation type, line number, and evidence excerpt.
- Trace direct and transitive dependents of changed metadata.
- Suggest Apex test classes using dependency reachability and conventional `*Test` naming.
- Emit JSON for automation or Markdown for pull-request and deployment reviews.
- Run entirely offline with Python's standard library.

## Quick start

Requires Python 3.11 or newer.

```bash
git clone https://github.com/srikarreddy-dev/metascope.git
cd metascope
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
python -m pip install -e .
```

Scan a project:

```bash
metascope scan /path/to/salesforce-dx-project

# Run against the included sample project
metascope scan examples/salesforce-dx
```

Export the dependency graph:

```bash
metascope scan /path/to/salesforce-dx-project --json --output dependency-graph.json
```

Analyze a proposed change:

```bash
metascope impact examples/salesforce-dx \
  --changed force-app/main/default/objects/Invoice__c/Invoice__c.object-meta.xml
```

Produce machine-readable impact output:

```bash
metascope impact /path/to/salesforce-dx-project \
  --changed force-app/main/default/objects/Order__c/Order__c.object-meta.xml \
  --format json --output impact.json
```

## Example output

```text
Scanned 42 metadata artifacts; found 67 dependencies.
- apex_class: 12
- apex_trigger: 3
- custom_field: 15
- custom_object: 5
- flow: 4
- lwc: 3
```

The numbers above are illustrative, not measured benchmark results.

## Architecture

```text
Salesforce DX source tree
          |
          v
   Metadata discovery
          |
          v
 Reference extraction -----> Evidence (line + excerpt)
          |
          v
   Dependency graph
          |
          +----> JSON graph export
          |
          +----> Reverse dependency traversal
                         |
                         v
                 Impact report
                 - changed items
                 - direct dependents
                 - transitive dependents
                 - suggested tests
                 - risk rationale
```

See [docs/architecture.md](docs/architecture.md) for design choices and known limitations.

## Development

```bash
python -m pip install -e ".[dev]"
pytest
ruff check .
```

The project currently has no runtime dependencies. CI installs `pytest` and `ruff` as development tools.

## Roadmap

- [x] Salesforce DX metadata discovery for common metadata types
- [x] Evidence-backed name-reference graph
- [x] Direct and transitive change-impact analysis
- [x] JSON and Markdown reports
- [x] Unit tests and GitHub Actions CI
- [ ] Dedicated Apex lexer/parser to reduce false positives
- [ ] Flow XML semantic extraction for invocable actions, subflows, and record fields
- [ ] LWC import and Apex wire-adapter resolution
- [ ] Namespace-aware and package-aware symbol resolution
- [ ] SARIF output and GitHub pull-request annotations
- [ ] Deployment-diff mode and test-selection evaluation
- [ ] Benchmarks on documented synthetic and real-world fixture projects

## Security and privacy

MetaScope reads local source files and writes reports only where requested. It does not upload source code, use credentials, or make network requests. Review the source and run it in an environment appropriate for your organization's code policies.

## Contributing

Issues and pull requests are welcome. Please include a minimal Salesforce DX fixture and tests for parser or graph changes. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT. See [LICENSE](LICENSE).
