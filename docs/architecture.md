# Architecture and design notes

## Goals

1. Work against a local Salesforce DX project without credentials or org access.
2. Make dependency findings inspectable by attaching source paths, line numbers, and excerpts.
3. Prefer explainable conservative results over pretending to provide complete language semantics.
4. Keep the core graph and analyzer independent from the CLI and output format.

## Components

- scanner.py discovers supported metadata files, builds the symbol index, and dispatches source files to specialized extractors.
- apex.py tokenizes Apex identifiers while excluding comments and quoted strings; it is a lexer, not a full grammar or semantic compiler.
- flow.py parses Flow XML and extracts recognized Apex actions, subflows, record objects, and field references.
- lwc.py tokenizes a conservative JavaScript subset and extracts static ES module imports with source line numbers.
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

## Graph direction

An edge A -> B means artifact A references or consumes artifact B. For example, an Apex class that queries Invoice__c has an edge from the class to the custom object. When Invoice__c changes, impact traversal follows reverse edges to discover classes and other consumers.

## Risk heuristic

The initial risk label is a transparent heuristic based on the number of direct and transitive dependents and whether changed paths could be mapped. It is not a probability, a Salesforce deployment status, or a substitute for test execution. Thresholds are intentionally visible in analyzer.py and should be calibrated only with a documented evaluation dataset.

## Known limitations

- Lexical identifier matches are conservative evidence, not full Apex semantic resolution.
- Dynamic SOQL assembled inside strings is ignored; reflection-like patterns, namespace/package boundaries, and complex type resolution are not fully modeled.
- Flow extraction covers a documented subset of XML elements and may miss formula-driven or dynamically referenced metadata.
- LWC analysis currently covers static JavaScript imports, not HTML template references, re-exports, or dynamic imports.
- JavaScript and Apex method/overload semantics are not fully modeled; import edges identify the referenced Apex class, not the exact resolved method.
- Test recommendations use graph reachability plus class-name conventions; they do not claim code coverage or prove that a test exercises a changed path.
- Only common Salesforce DX file layouts are recognized.

## Validation approach

Parser changes should include focused lexical/XML unit tests and scanner integration fixtures. Tests should verify both positive references and negative cases such as names appearing only in comments, string literals, or unrelated Flow action types. Every emitted edge should retain source evidence for human review.
