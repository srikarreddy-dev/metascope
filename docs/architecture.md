# Architecture and design notes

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

## Graph direction

An edge A -> B means artifact A references or consumes artifact B. For example, an Apex class that queries Invoice__c has an edge from the class to the custom object. When Invoice__c changes, impact traversal follows reverse edges to discover classes and other consumers.

## Risk heuristic

The initial risk label is a transparent heuristic based on the number of direct and transitive dependents and whether changed paths could be mapped. It is not a probability, a Salesforce deployment status, or a substitute for test execution. Thresholds are intentionally visible in analyzer.py and should be calibrated only with a documented evaluation dataset.

## Known limitations

- Lexical identifier matches are conservative evidence, not full Apex semantic resolution.
- Dynamic SOQL assembled inside strings is ignored; reflection-like patterns, namespace/package boundaries, and complex type resolution are not fully modeled.
- Flow extraction covers a documented subset of XML elements and may miss formula-driven or dynamically referenced metadata.
- LWC analysis covers static imports, local child-component tags, matching declared `@api` properties, imported `@wire` adapters, reactive `$property` references, direct Apex method calls/wires, and a subset of template event dispatches; it does not analyze re-exports, dynamic imports, slots, template control-flow semantics, or general JavaScript dataflow.
- JavaScript and Apex method/overload semantics are not fully modeled; import edges identify the referenced Apex class, not the exact resolved method.
- Template event edges record declared `on*` bindings; custom-event correlation is limited to direct statically named CustomEvent dispatches and conventional class methods. Lightning base-component event emission is not validated.
- Apex method-level edges resolve only the supported public/global static `@AuraEnabled` declaration subset; overloaded signatures and namespace/package ambiguity are not fully modeled.
- Test recommendations use graph reachability plus class-name conventions; they do not claim code coverage or prove that a test exercises a changed path.
- Only common Salesforce DX file layouts are recognized.

## Validation approach

Parser changes should include focused lexical/XML unit tests and scanner integration fixtures. Tests should verify both positive references and negative cases such as names appearing only in comments, string literals, or unrelated Flow action types. Every emitted edge should retain source evidence for human review.
