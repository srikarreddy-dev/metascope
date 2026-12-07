# Changelog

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
