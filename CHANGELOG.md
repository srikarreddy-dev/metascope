# Changelog

## 1.0.0 — First stable portfolio release

- Stabilize documented CLI commands and report formats; add user guide, reproducible demo and security policy.
- Store BFS predecessor links rather than copying every path, and index edge evidence for test recommendations.
- Preserve absolute and parent-relative path distinctions; normalize Windows separators.
- Reject duplicate LWC bundle directories and ignore symlinked namespace configuration.
- Harden the example CI workflow and build versioned distributions and benchmark evidence for the GitHub release after CI passes.
- Independent real-world evaluation and live Salesforce validation remain outside the release scope.

## 0.9.0 — Benchmarking and release hardening

- Add reproducible synthetic fixture generation with a hand-specified dependency oracle, precision/recall/F1 and test-selection evaluation.
- Report median scan time, impact time and separately measured peak traced Python allocations.
- Run the accuracy check and wheel installation smoke tests in CI and retain benchmark artifacts.
- Prune ignored directories during discovery and skip symbolic links.
- Add CLI version reporting and regression tests.

## 0.8.0 — Advanced metadata intelligence

- Qualify Flow record fields by their owning object and resolve simple typed formula/resource references.
- Use type-compatible symbol resolution, case-insensitive Apex matching and ambiguity rejection.
- Resolve explicit local namespace imports and Flow actions using the DX project configuration.
- Extract static JavaScript re-export dependencies and test downstream impact.
- Add regression fixtures for field collisions, namespace isolation and duplicate symbols.

## 0.7.0 — Intelligent test selection and deployment readiness

- Detect Apex test classes from source-level @IsTest annotations and legacy testMethod keywords while ignoring comments and strings.
- Retain common test-class naming as a medium-confidence fallback for older or manually constructed graphs.
- Rank graph-reachable Apex test candidates by shortest dependency path and expose confidence, dependency path, evidence, and rationale.
- Add focused Markdown test-plan output with the new test-plan CLI format.
- Add a static deployment-readiness checklist covering changed-path mapping, impact review, test selection, test execution, and target-org validation.
- Add readiness JSON output and include test-selection/readiness metadata in full JSON and SARIF reports.
- Explicitly keep deployment approval false because MetaScope does not execute Salesforce tests or validate against a target org.
- Expand Apex lexer, scanner, analyzer, report, and CLI regression coverage.

## 0.6.0 — Enterprise CI and deployment intelligence

- Add SARIF 2.1.0 output for direct and transitive dependency findings.
- Include source artifact locations, evidence line numbers, related changed-metadata locations, and stable finding fingerprints.
- Add findings for unmapped changed paths and changes with no detected downstream dependents.
- Add baseline-aware impact analysis that retains deleted metadata and pre-change dependency edges.
- Introduce a transparent 0–100 risk score with direct, transitive, test-gap, and unmapped-path factors.
- Add a copyable GitHub Actions workflow that compares base/head metadata snapshots and uploads SARIF to code scanning.
- Add CLI, analyzer, and SARIF regression tests.

## 0.5.0 — Reactive data and event intelligence

- Extract default and aliased named static JavaScript import bindings.
- Parse LWC `@wire` decorators and reactive `$property` configuration values.
- Add graph nodes for wire declarations and reactive component properties.
- Connect Lightning data adapter wires to platform modules.
- Extract public/global static Apex methods annotated with `@AuraEnabled`.
- Resolve unambiguous LWC Apex imports to method-level graph nodes.
- Distinguish imperative Apex calls from wired Apex methods.
- Correlate direct child CustomEvent dispatches with parent template handlers.
- Validate conventional event-handler methods and flag unresolved bindings.
- Add parser and end-to-end scanner regression tests.

## 0.4.0 — LWC template and component-contract intelligence

- Discover local child components from `c-*` template tags.
- Resolve kebab-case component tags to camelCase Salesforce DX bundle names.
- Discover Lightning base components as explicit external graph nodes.
- Extract child `@api` fields and getters/setters from JavaScript.
- Match parent template attributes to declared child public properties.
- Record custom child-event and Lightning base-component event bindings.
- Preserve opening-tag evidence and source line numbers.
- Add parser and scanner integration regression tests.

## 0.3.0 — LWC import dependency intelligence

- Extract static ES module imports from Lightning Web Component JavaScript.
- Resolve Apex controller imports to discovered Apex classes.
- Resolve `c/*` imports to discovered LWC bundles.
- Resolve Salesforce schema imports to object and qualified field metadata.
- Represent external Salesforce platform modules as explicit graph nodes.

## 0.2.0 — Apex and Flow dependency intelligence

- Add conservative Apex lexical extraction that ignores comments and quoted strings.
- Add structured Flow XML extraction for Apex actions, subflows, objects, and fields.
- Preserve source evidence on dependency edges.
