# Changelog

## 0.3.0 — LWC dependency intelligence

- Extract static ES module imports from Lightning Web Component JavaScript.
- Resolve Apex controller imports to discovered Apex classes.
- Resolve `c/*` imports to discovered LWC bundles.
- Resolve Salesforce schema imports to object and qualified field metadata.
- Represent external Salesforce platform modules as explicit graph nodes.
- Preserve import declaration line numbers and evidence excerpts.
- Add focused lexer and scanner integration tests.

## 0.2.0 — Apex and Flow dependency intelligence

- Add conservative Apex lexical extraction that ignores comments and quoted strings.
- Add structured Flow XML extraction for Apex actions, subflows, objects, and fields.
- Preserve source evidence on dependency edges.
