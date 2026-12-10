# MetaScope

[Product guide and edition roadmap](docs/product-guide.md) — current features, usage, limits and planned commercial tiers.

> This is an AI-assisted portfolio project. Implemented capabilities and planned work are identified separately below.

**Offline dependency analysis and change-impact reports for Salesforce DX projects.**

MetaScope scans a local Salesforce DX source tree, builds a metadata dependency graph, and estimates which artifacts may be affected by a proposed change. It is designed for developer workstations and CI pipelines; it does not require Salesforce credentials or connect to an org.

> **Status:** v1.0.0 — first stable portfolio release. MetaScope combines conservative Apex lexical analysis, structured Flow XML extraction, static LWC import and reactive-wire analysis, method-level Apex dependency resolution, LWC template/event-contract analysis, graph-explained Apex test selection, and a static deployment-readiness checklist. It is not a complete Apex/JavaScript/HTML compiler or deployment approval system. It never executes Apex tests or approves a deployment.

## Start here

- [Engineering portfolio and study materials](docs/portfolio/README.md) — five flagship releases and interview preparation.

- [User guide](docs/user-guide.md) — installation, reports, troubleshooting and supported scope.
- [Walkthrough](docs/demo.md) — run the bundled sample and reproduce its impact report.
- [Benchmark methodology](docs/benchmarking.md) — measured synthetic accuracy and performance.
- [Architecture](docs/architecture.md) and [security policy](SECURITY.md).

This release stabilizes the documented offline CLI, not Salesforce deployment safety. It has not been evaluated against an independent real-world corpus or a live org.

## Why this exists

Salesforce changes often cross boundaries between Apex, Flows, Lightning Web Components, objects, and fields. A developer changing one artifact needs a quick way to discover likely downstream consumers before deploying. MetaScope makes those relationships visible and produces a reviewable impact report.

## Current capabilities

- Discover Apex classes and triggers, Flows, custom objects and fields, permission sets, profiles, custom tabs, labels, and Lightning Web Components in common Salesforce DX layouts.
- Tokenize Apex identifiers while ignoring line comments, block comments, and quoted strings.
- Recognize metadata identifiers in Apex code, including identifiers used in static SOQL queries.
- Extract Flow Apex actions, subflow references, record objects, and field references from structured Flow XML.
- Extract static ES module imports from LWC JavaScript, including multiline and side-effect imports.
- Resolve `@salesforce/apex/Controller.method` imports to discovered Apex classes and `c/componentName` imports to LWC bundles.
- Resolve supported `@salesforce/schema/Object.Field` imports to both object and field metadata.
- Represent unresolved platform imports (such as `lightning/uiRecordApi`) as explicit external dependency nodes.
- Discover local child components from `c-*` template tags and resolve kebab-case tags to camelCase Salesforce DX bundle names.
- Discover Lightning base components such as `lightning-button` as explicit external component nodes.
- Extract child `@api` fields and getters/setters, then match parent template attributes to declared public properties.
- Detect custom child-event bindings and event bindings on Lightning base components, retaining the opening-tag evidence and line number.
- Extract LWC `@wire` declarations, resolve imported adapter aliases, and record reactive `$property` dependencies.
- Represent each wire and reactive component property as an explicit graph node connected to its Lightning data adapter or Apex method.
- Extract public/global static Apex methods annotated with `@AuraEnabled` and resolve unambiguous LWC Apex imports to method-level nodes.
- Distinguish imperative Apex method calls from wired Apex data sources.
- Correlate direct child `dispatchEvent(new CustomEvent('name'))` calls with matching parent `onname={handler}` bindings.
- Validate conventional parent handler methods and flag unresolved custom or Lightning base-component event handlers.
- Build a directed dependency graph with source path, relation type, line number, and evidence excerpt.
- Trace direct and transitive dependents of changed metadata.
- Detect Apex test classes from @IsTest or legacy testMethod source annotations, with a clearly marked naming-convention fallback.
- Rank graph-reachable test candidates by shortest dependency path and provide confidence, source evidence, and an explanation for each recommendation.
- Generate a focused Apex test plan with the test-plan output format.
- Generate a deployment-readiness JSON checklist that explicitly records that Salesforce test execution and target-org validation have not been performed.
- Emit JSON, Markdown, and SARIF 2.1.0 reports for local reviews and GitHub code scanning.
- Calculate an explainable 0–100 impact-risk score with explicit dependency, test-gap, and unmapped-path factors.
- Compare current and pre-change Salesforce DX snapshots so deleted metadata and removed dependencies remain in the impact graph.
- Run entirely offline with Python's standard library.

### Advanced metadata resolution (v0.8)

- Flow fields in supported record operations are qualified by their owning object; typed record variables, lookup outputs and record-triggered resources can resolve simple field references in formulas and element references.
- Apex lexical matching is case-insensitive and rejects ambiguous symbols. Flow action and schema resolution use type-compatible targets.
- Static JavaScript export-from declarations produce module dependencies, including local LWC re-export chains.
- The declared local namespace in sfdx-project.json enables local namespaced Apex imports, Flow actions, schema imports and LWC module specifiers. Unrecognized external namespaces are not silently stripped.

These are conservative static rules. Relationship paths, dynamic formula evaluation, multiple package namespaces and full compiler semantics remain outside the supported subset.

## Quick start

Requires Python 3.11 or newer.

~~~bash
git clone https://github.com/srikarreddy-dev/metascope.git
cd metascope
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -e .
~~~

Scan a project:

~~~bash
metascope scan /path/to/salesforce-dx-project
metascope scan examples/salesforce-dx
~~~

Export the dependency graph:

~~~bash
metascope scan /path/to/salesforce-dx-project --json --output dependency-graph.json
~~~

Analyze a proposed change:

~~~bash
metascope impact examples/salesforce-dx \
  --changed force-app/main/default/objects/Invoice__c/Invoice__c.object-meta.xml
~~~

Produce machine-readable impact output:

~~~bash
metascope impact /path/to/salesforce-dx-project \
  --changed force-app/main/default/objects/Order__c/Order__c.object-meta.xml \
  --format json --output impact.json
~~~

Generate SARIF for GitHub code scanning and compare against a pre-change snapshot:

~~~bash
metascope impact /path/to/current-project \
  --baseline-project /path/to/base-project \
  --changed force-app/main/default/objects/Order__c/Order__c.object-meta.xml \
  --format sarif --output metascope.sarif
~~~

The baseline graph is merged with the current graph. This preserves deleted metadata and dependencies removed by the change, intentionally favoring a conservative impact estimate over silently losing pre-change relationships.

### GitHub Actions integration

A copyable pull-request workflow is provided at [examples/github-actions/metascope-impact.yml](examples/github-actions/metascope-impact.yml). Copy it into your Salesforce repository at `.github/workflows/metascope-impact.yml`. It checks out the pull-request head and base snapshots, detects changed supported Salesforce metadata files, runs MetaScope against both snapshots, and uploads SARIF findings to GitHub code scanning.

The example checks out MetaScope at tag `v1.0.0`. For stronger supply-chain reproducibility, pin to the reviewed release commit SHA. The workflow needs the `contents: read`, `pull-requests: read`, and `security-events: write` permissions. It saves SARIF as a workflow artifact for all pull requests; GitHub code-scanning upload is enabled for same-repository pull requests because fork workflows generally receive a read-only token. Code scanning availability also depends on the repository's GitHub plan and settings.

## Example output

~~~text
Scanned 42 metadata artifacts; found 67 dependencies.
- apex_class: 12
- apex_trigger: 3
- custom_field: 15
- custom_object: 5
- flow: 4
- lwc: 3
- platform_module: 8
- platform_component: 4
~~~

The numbers above are illustrative, not measured benchmark results.

## Architecture

~~~text
Salesforce DX source tree
          |
          v
   Metadata discovery
          |
          +----> Apex lexer (comments/strings excluded)
          |
          +----> Flow XML extractor (actions/data/subflows)
          |
          +----> LWC JavaScript analyzer
          |          |
          |          +----> Apex / LWC / schema imports
          |          +----> @api public members
          |          +----> @wire reactive parameters
          |          +----> @AuraEnabled Apex methods
          |          +----> External platform modules
          |
          +----> LWC template analyzer
                     |
                     +----> Child component relationships
                     +----> Public property bindings
                     +----> Custom and base-component events
                     +----> Event dispatch / handler correlation
          |
          +----> Conservative metadata matching
          |
          v
   Dependency graph + source evidence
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
                 - ranked Apex test candidates + evidence
                 - deployment-readiness checklist
                 - explainable risk score
                 - SARIF findings for code scanning
~~~

See [docs/architecture.md](docs/architecture.md) for design choices and known limitations.

## Reproducible benchmarks

Run the synthetic invoice-module evaluation from a checked-out repository or installed package:

~~~bash
python -m metascope.benchmark --sizes 1 10 50 --repeats 3 --check --output benchmark.json
~~~

The generator creates an independent expected set of local artifact dependency pairs and expected test candidates. It reports precision, recall, F1, errors, median scan time, impact analysis time, and peak Python allocations. CI publishes the actual JSON output for each run. See [benchmark methodology](docs/benchmarking.md) for scope and interpretation. These measurements are not real-org accuracy or performance claims.

## Development

~~~bash
python -m pip install -e ".[dev]"
pytest
ruff check .
~~~

The project currently has no runtime dependencies. CI installs pytest and ruff as development tools.

The test plan is a recommendation, not a claim of coverage. The readiness checklist always leaves Salesforce test execution and target-org validation as not run; MetaScope does not connect to an org or grant deployment approval.

## Roadmap

- [x] Salesforce DX metadata discovery for common metadata types
- [x] Evidence-backed dependency graph and change-impact analysis
- [x] Dedicated Apex lexer that ignores comments and quoted strings
- [x] Structured Flow extraction for Apex actions, subflows, objects, and fields
- [x] Static LWC import extraction and Apex/component/schema dependency resolution
- [x] Explicit graph nodes for imported platform modules
- [x] JSON and Markdown reports
- [x] Unit tests and GitHub Actions CI
- [x] LWC template child-component references and Lightning base-component usage
- [x] LWC `@api` public-property matching and component event-binding extraction
- [x] LWC reactive `@wire` adapter and `$property` dependency extraction
- [x] Method-level resolution for unambiguous `@AuraEnabled` Apex imports
- [x] Static child CustomEvent dispatch and parent handler correlation
- [x] Static JavaScript re-export analysis
- [ ] Dynamic event-dispatch resolution
- [ ] Full Apex parser and semantic symbol resolution
- [x] Typed Flow resource references and scoped record fields
- [ ] Dynamic Flow references and full invocable-action signature resolution
- [x] Explicit local DX namespace handling for supported imports and actions
- [ ] Full package-aware symbol resolution
- [x] SARIF 2.1.0 output with source locations and stable finding fingerprints
- [x] Baseline-aware impact analysis for added, modified, and deleted metadata
- [x] Copyable GitHub Actions workflow that uploads findings to code scanning
- [x] Explainable risk scoring with dependency-size and test-gap factors
- [x] Apex test detection using source annotations with naming fallback
- [x] Ranked test selection with shortest dependency paths, confidence, and evidence
- [x] Static deployment-readiness checklist with explicit unexecuted validation gates
- [x] Reproducible synthetic dependency accuracy and performance benchmarks
- [ ] Independent real-world Salesforce project evaluation

## Security and privacy

The local CLI reads source files and writes reports only where requested; it does not upload source code, use credentials, or make network requests. Reports can contain source excerpts. The optional GitHub workflow uploads SARIF to GitHub, so review repository access and retention before using it with confidential code. Review the source and run it in an environment appropriate for your organization's code policies.

## Contributing

Issues and pull requests are welcome. Please include a minimal Salesforce DX fixture and tests for parser or graph changes. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT. See [LICENSE](LICENSE).
