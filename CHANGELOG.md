# Changelog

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
