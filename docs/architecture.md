# Architecture and design notes

## Goals

1. Work against a local Salesforce DX project without credentials or org access.
2. Make dependency findings inspectable by attaching source paths, line numbers, and excerpts.
3. Prefer explainable conservative results over pretending to provide complete language semantics.
4. Keep the core graph and analyzer independent from the CLI and output format.

## Components

- scanner.py discovers supported metadata files, builds the symbol index, and dispatches source files to specialized extractors.
- apex.py tokenizes Apex identifiers while excluding comments and quoted strings; it also recognizes conventional public/global static @AuraEnabled method declarations and detects @IsTest/legacy testMethod annotations. It is a lexer, not a full grammar or semantic compiler.
- flow.py parses Flow XML and extracts recognized Apex actions, subflows, record objects, and field references.
- lwc.py tokenizes a conservative JavaScript subset and extracts static ES module imports/bindings, `@api` public members, `@wire` declarations, conventional class methods, direct function calls, and statically named CustomEvent dispatches with source line numbers.
- lwc_template.py uses Python's HTMLParser to extract local `c-*` child components and `lightning-*` base components from LWC templates, retaining opening-tag evidence.
- models.py defines metadata nodes, dependency edges, the graph, and impact report.
- analyzer.py follows reverse dependency edges to find consumers, records shortest paths, and ranks graph-reachable Apex test classes.
- models.py also defines test recommendations and a conservative deployment-readiness checklist.
- report.py formats Markdown reports and SARIF 2.1.0 findings.
- cli.py provides scan and impact commands, baseline graph merging, and Markdown/JSON/SARIF/test-plan/readiness output.

## Extraction strategy

### Apex

The Apex lexer preserves identifier spelling and source line/column locations. It skips line comments, block comments, and single- or double-quoted strings, including escaped characters. The scanner resolves remaining identifiers against discovered metadata names and unambiguous field-name aliases.

This allows static SOQL identifiers to be considered because they appear directly in Apex source. It intentionally does not inspect dynamically assembled SOQL strings. It also does not resolve overloads, scopes, generic types, namespaces, method dispatch, or every Apex language construct. A matching identifier is evidence of a possible dependency, not proof that the compiler binds it to a particular symbol.

### Flow XML

The Flow extractor uses XML structure rather than scanning arbitrary text. It recognizes Apex action calls whose action type is apex, subflow names, record-object references in supported record elements, object types, and field/queried-field values. References are resolved against discovered metadata; ambiguous field aliases are ignored.

Malformed XML returns no Flow references rather than falling back to unstructured guesses. Simple typed resource.field references are resolved in expressions and elementReference values using record-triggered start objects, typed variables and named record lookups. Record operation fields are qualified by their explicit object. Quoted formula strings and multi-hop relationships are not interpreted. Evidence lines are approximate first textual matches.

### Lightning Web Components

The LWC extractor reads the bundle's JavaScript entry file and recognizes static ES module imports. It skips line/block comments, quoted strings, and dynamic `import(...)` calls. Import declarations can be multiline or side-effect-only. Each emitted import retains the line of its declaration.

The scanner resolves supported specifiers as follows:

- `@salesforce/apex/Controller.method` creates an `invokes_apex` edge to the discovered Apex controller class. The method suffix is retained in the source evidence; method overloads and method-level symbols are not modeled.
- `c/componentName` creates a `references_component` edge to a discovered LWC bundle.
- `@salesforce/schema/Object.Field` creates data-model edges to the discovered object and, when present, the qualified field.
- Other static imports are represented as `platform_module` nodes with `imports_platform_module` edges. This makes platform dependencies visible without pretending they are local source files.

The JavaScript tokenizer is intentionally not a full ECMAScript parser. Dynamic imports, re-exports, template-markup references, imports hidden in unsupported syntax, and namespace/package-aware resolution are not claimed. An unresolved Apex or component import is not guessed into a dependency. The implementation analyzes the conventional bundle entry file named after the LWC bundle.

### LWC templates and component contracts

The template extractor recognizes `c-*` tags and maps their kebab-case names to the conventional camelCase bundle names used in Salesforce DX directories. It resolves a child only when the corresponding local LWC bundle is present. Unknown custom tags are ignored rather than converted into speculative graph nodes.

Tags beginning with `lightning-` are represented as external `platform_component` nodes. Native HTML elements are not treated as Salesforce components.

For a resolved child component, the scanner extracts fields and getters/setters declared with the `@api` decorator in the child's JavaScript entry file. It converts a template attribute such as `record-id` to `recordId` and emits a `passes_public_property` edge only when that name matches a discovered public member. The parent-to-child relationship is also represented by a `references_component` edge.

Attributes beginning with `on` on a recognized child or Lightning base component produce `handles_child_event` or `handles_platform_event` edges. These are static observations of template bindings: the analyzer does not inspect `dispatchEvent` calls, prove that a child emits the named event, or resolve the parent handler's JavaScript implementation. Opening-tag evidence is retained so a reviewer can inspect the exact component and attributes.

The extractor is intentionally limited to conventional `c-*` and `lightning-*` tags and the bundle entry file named after the component. It does not model slots, template control flow, dynamic component names, managed-package namespaces, or the full LWC compiler semantics.

### LWC reactive data and Apex method resolution

The JavaScript extractor recognizes conventional `@wire(adapter, config)` decorators. It resolves the adapter identifier through default or named static imports, including aliased named imports. Each recognized declaration becomes an `lwc_wire` graph node. Lightning adapter wires connect to the imported platform module; Apex wires connect to a method node when the imported controller method is found unambiguously.

String configuration values beginning with `# Architecture and design notes

## Goals

1. Work against a local Salesforce DX project without credentials or org access.
2. Make dependency findings inspectable by attaching source paths, line numbers, and excerpts.
3. Prefer explainable conservative results over pretending to provide complete language semantics.
4. Keep the core graph and analyzer independent from the CLI and output format.

## Components

- scanner.py discovers supported metadata files, builds the symbol index, and dispatches source files to specialized extractors.
- apex.py tokenizes Apex identifiers while excluding comments and quoted strings; it also recognizes conventional public/global static `@AuraEnabled` method declarations. It is a lexer, not a full grammar or semantic compiler.
- flow.py parses Flow XML and extracts recognized Apex actions, subflows, record objects, and field references.
- lwc.py tokenizes a conservative JavaScript subset and extracts static ES module imports/bindings, `@api` public members, `@wire` declarations, conventional class methods, direct function calls, and statically named CustomEvent dispatches with source line numbers.
- lwc_template.py uses Python's HTMLParser to extract local `c-*` child components and `lightning-*` base components from LWC templates, retaining opening-tag evidence.
- models.py defines metadata nodes, dependency edges, the graph, and impact report.
- analyzer.py follows reverse dependency edges to find consumers of changed artifacts.
- report.py formats Markdown impact reports.
- cli.py provides scan and impact commands and JSON output.

## Extraction strategy

### Apex

The Apex lexer preserves identifier spelling and source line/column locations. It skips line comments, block comments, and single- or double-quoted strings, including escaped characters. The scanner resolves remaining identifiers against discovered metadata names and unambiguous field-name aliases.

This allows static SOQL identifiers to be considered because they appear directly in Apex source. It intentionally does not inspect dynamically assembled SOQL strings. It also does not resolve overloads, scopes, generic types, namespaces, method dispatch, or every Apex language construct. A matching identifier is evidence of a possible dependency, not proof that the compiler binds it to a particular symbol.

### Flow XML

The Flow extractor uses XML structure rather than scanning arbitrary text. It recognizes Apex action calls whose action type is apex, subflow names, record-object references in supported record elements, object types, and field/queried-field values. References are resolved against discovered metadata; ambiguous field aliases are ignored.

Malformed XML returns no Flow references rather than falling back to unstructured guesses. Dynamic formulas, resource expressions, external actions, and unsupported Flow metadata elements may not be resolved.

### Lightning Web Components

The LWC extractor reads the bundle's JavaScript entry file and recognizes static ES module imports. It skips line/block comments, quoted strings, and dynamic `import(...)` calls. Import declarations can be multiline or side-effect-only. Each emitted import retains the line of its declaration.

The scanner resolves supported specifiers as follows:

- `@salesforce/apex/Controller.method` creates an `invokes_apex` edge to the discovered Apex controller class. The method suffix is retained in the source evidence; method overloads and method-level symbols are not modeled.
- `c/componentName` creates a `references_component` edge to a discovered LWC bundle.
- `@salesforce/schema/Object.Field` creates data-model edges to the discovered object and, when present, the qualified field.
- Other static imports are represented as `platform_module` nodes with `imports_platform_module` edges. This makes platform dependencies visible without pretending they are local source files.

The JavaScript tokenizer is intentionally not a full ECMAScript parser. Dynamic imports, re-exports, template-markup references, imports hidden in unsupported syntax, and namespace/package-aware resolution are not claimed. An unresolved Apex or component import is not guessed into a dependency. The implementation analyzes the conventional bundle entry file named after the LWC bundle.

### LWC templates and component contracts

The template extractor recognizes `c-*` tags and maps their kebab-case names to the conventional camelCase bundle names used in Salesforce DX directories. It resolves a child only when the corresponding local LWC bundle is present. Unknown custom tags are ignored rather than converted into speculative graph nodes.

Tags beginning with `lightning-` are represented as external `platform_component` nodes. Native HTML elements are not treated as Salesforce components.

For a resolved child component, the scanner extracts fields and getters/setters declared with the `@api` decorator in the child's JavaScript entry file. It converts a template attribute such as `record-id` to `recordId` and emits a `passes_public_property` edge only when that name matches a discovered public member. The parent-to-child relationship is also represented by a `references_component` edge.

Attributes beginning with `on` on a recognized child or Lightning base component produce `handles_child_event` or `handles_platform_event` edges. These are static observations of template bindings: the analyzer does not inspect `dispatchEvent` calls, prove that a child emits the named event, or resolve the parent handler's JavaScript implementation. Opening-tag evidence is retained so a reviewer can inspect the exact component and attributes.

The extractor is intentionally limited to conventional `c-*` and `lightning-*` tags and the bundle entry file named after the component. It does not model slots, template control flow, dynamic component names, managed-package namespaces, or the full LWC compiler semantics.
 are recorded as reactive component-property dependencies. Each distinct referenced property becomes an `lwc_property` node connected to the wire node. This records the declared reactive inputs; it does not evaluate JavaScript expressions, infer property values, or model the complete runtime data lifecycle.

The Apex extractor recognizes a conservative declaration subset: an `@AuraEnabled` annotation followed by a public or global static method declaration with a parameter list and body. Each recognized method becomes an `apex_method` node linked to its containing class. LWC imports can then resolve to that method node. Direct calls to imported Apex bindings produce `invokes_apex_method` edges; `@wire` declarations produce `wires_apex_method` edges. If the method cannot be resolved uniquely, MetaScope keeps the class-level dependency and does not invent a method symbol. Overloads and full Apex signatures are not resolved.

### LWC event dispatch and handler correlation

The JavaScript extractor recognizes direct expressions of the form `dispatchEvent(new CustomEvent('eventName', ...))` with a statically quoted event name. For a resolved local child component, MetaScope compares that name with the parent's template event attribute (for example, `onselected={handleSelected}`). It emits a `handles_dispatched_event` edge only when the event name matches and the referenced handler is found as a conventional parent class method. If a simple handler reference is not found, it emits an `unresolved_event_handler` edge.

For Lightning base components, MetaScope checks whether a simple `on*={handler}` reference resolves to a conventional method in the parent component. It does not attempt to infer which events a base component emits. Dynamic handler expressions, arrow-function fields, event names constructed at runtime, and CustomEvent instances created in one place and dispatched elsewhere are outside this extractor's scope.

### Apex test detection and selection

The scanner marks an Apex class as a test class when its source contains an @IsTest annotation or the legacy testMethod keyword. Detection uses the Apex lexer, so occurrences inside comments and quoted strings do not count. For manually assembled graphs or older graph data that lacks the source flag, the analyzer falls back to common class-name tokens such as AccountServiceTest, TestAccountService, and AccountService_Tests. A naming-only match is reported with medium confidence; a source-annotation match is high confidence.

Test selection reuses the reverse dependency traversal. A test is recommended only when it is reachable from a changed artifact through recorded graph edges. Recommendations are sorted by shortest path, then confidence and class name. Each recommendation includes the test class path, direct/transitive relationship, a test-to-change dependency path, edge evidence, and rationale. The graph path explains why a class was selected; it does not prove that the test asserts the changed behavior or provides code coverage.

### Static deployment-readiness checklist

The readiness assessment is deliberately not a green deployment gate. It reports whether changed paths were mapped, which downstream artifacts need review, whether graph-reachable tests were selected, and whether Apex test execution and target-org validation have occurred. The latter two checks are always not_run because MetaScope is an offline static analyzer. The assessment is therefore never marked approved: it returns incomplete when changed paths are unresolved and validation_required when static mapping is complete.

The CLI exposes the recommendation and checklist independently with the test-plan and readiness-json output formats. Both can be used alongside the full Markdown, JSON, and SARIF impact reports.

### Baseline-aware deployment impact

The `impact` command accepts an optional `--baseline-project` snapshot. MetaScope scans the current and baseline Salesforce DX trees, then merges their graphs while preferring current node metadata and retaining baseline-only nodes and edges. This allows a deleted artifact to remain resolvable and preserves dependencies that existed before a change. The union is intentionally conservative and can over-report references that the pull request removed; it must not be treated as a deployment plan or an exact diff of runtime behavior.

The supplied GitHub Actions example compares file inventories and SHA-256 content hashes between the pull-request base and head snapshots. It recognizes the same metadata suffixes and conventional LWC bundle entry files that the scanner supports, passes the changed paths to `metascope impact`, and uploads the resulting SARIF report. This is snapshot comparison, not an org deployment-diff or Metadata API validation.

### Explainable risk score

The risk score is a heuristic from 0 to 100, not a probability. Direct dependents contribute 5 points each (capped at 40), transitive dependents contribute 2 points each (capped at 25), an affected graph with no graph-reachable Apex test class adds 15 points, and each analysis containing unmapped changed paths adds 20 points. The score is capped at 100. Labels are low (0–19), moderate (20–44), high (45–69), and critical (70–100). If no changed path maps to scanned metadata, the risk is unknown and no numeric score is reported. The test factor now uses graph-reachable test candidates detected by source annotations when available, with a naming fallback for older or manually assembled graph data. It does not measure test coverage, assertion quality, or behavioral relevance.

### SARIF output

`impact --format sarif` emits SARIF 2.1.0 with three rule IDs: `METASCOPE001` for direct/transitive dependency impact, `METASCOPE002` for unmapped changed paths, and `METASCOPE003` when no downstream dependents are detected. Findings include source artifact URIs, available line numbers, related changed-metadata locations, risk properties, and stable partial fingerprints. GitHub code scanning can display these findings after the SARIF file is uploaded with the required repository permission.

## Advanced metadata resolution (v0.8)

Resolution uses type-compatible symbol candidates and rejects ambiguous matches. Apex lexical identifiers use a case-folded index; Flow and LWC schema paths preserve their explicit object qualification rather than falling back to a different object's field. The namespace declared in sfdx-project.json is used for local namespace-qualified LWC Apex imports, Flow action names, schema API names and LWC module paths. Foreign namespace prefixes are not removed. This is not a package graph or a complete Apex namespace resolver.

Static export-from declarations in conventional LWC entry files add module edges, including reexports_component for local bundles. Local exports, dynamic imports, arbitrary JavaScript dataflow and dynamically constructed events remain outside the supported subset.

## Graph direction

An edge A -> B means artifact A references or consumes artifact B. For example, an Apex class that queries Invoice__c has an edge from the class to the custom object. When Invoice__c changes, impact traversal follows reverse edges to discover classes and other consumers.

## Risk heuristic

The risk label and 0–100 score use the documented direct-dependency, transitive-dependency, test-name, and unmapped-path weights above. They are not probabilities, Salesforce deployment statuses, or substitutes for test execution. Thresholds are intentionally visible in analyzer.py and should be calibrated only with a documented evaluation dataset.

## Known limitations

- Lexical identifier matches are conservative evidence, not full Apex semantic resolution.
- Dynamic SOQL assembled inside strings is ignored; reflection-like patterns, namespace/package boundaries, and complex type resolution are not fully modeled.
- Flow extraction covers a documented subset of XML elements and may miss formula-driven or dynamically referenced metadata.
- LWC analysis covers static imports, local child-component tags, matching declared `@api` properties, imported `@wire` adapters, reactive `$property` references, direct Apex method calls/wires, and a subset of template event dispatches; it supports static re-exports but does not analyze dynamic imports, slots, template control-flow semantics, or general JavaScript dataflow.
- JavaScript and Apex method/overload semantics are not fully modeled; import edges identify the referenced Apex class, not the exact resolved method.
- Template event edges record declared `on*` bindings; custom-event correlation is limited to direct statically named CustomEvent dispatches and conventional class methods. Lightning base-component event emission is not validated.
- Apex method-level edges resolve only the supported public/global static `@AuraEnabled` declaration subset; overloaded signatures and namespace/package ambiguity are not fully modeled.
- Test recommendations use graph reachability and Apex source annotation detection, with a naming fallback for older graph data. They explain dependency paths but do not claim code coverage or prove that a test exercises a changed behavior.
- Deployment readiness is a static checklist only. Apex test execution and target-org validation are never inferred or marked complete by MetaScope.
- Baseline/current graph union can over-report dependencies removed by a change; it favors recall over precision and is not a deployment API diff.
- SARIF findings are static review signals. A low score or no-dependents result is not proof that a deployment is safe.
- Only common Salesforce DX file layouts are recognized. Duplicate LWC bundle names across directories are rejected instead of silently merging sources; analyze separate package roots individually. Unreadable and oversized files and symlinks may be skipped.

## Validation approach

Parser changes should include focused lexical/XML unit tests and scanner integration fixtures. Tests should verify both positive references and negative cases such as names appearing only in comments, string literals, or unrelated Flow action types. Every emitted edge should retain source evidence for human review.
