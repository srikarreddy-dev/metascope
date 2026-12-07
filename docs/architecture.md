# Architecture and design notes

## Goals

1. Work against a local Salesforce DX project without credentials or org access.
2. Make dependency findings inspectable by attaching source paths, line numbers, and excerpts.
3. Prefer explainable conservative results over pretending to provide complete language semantics.
4. Keep the core graph and analyzer independent from the CLI and output format.

## Components

- `scanner.py` discovers supported metadata files and extracts token-boundary references.
- `models.py` defines metadata nodes, dependency edges, the graph, and impact report.
- `analyzer.py` follows reverse dependency edges to find consumers of changed artifacts.
- `report.py` formats Markdown impact reports.
- `cli.py` provides scan and impact commands and JSON output.

## Graph direction

An edge `A -> B` means artifact A references or consumes artifact B. For example, an Apex class that queries `Invoice__c` has an edge from the class to the custom object. When `Invoice__c` changes, impact traversal follows reverse edges to discover classes and other consumers.

## Risk heuristic

The initial risk label is a transparent heuristic based on the number of direct and transitive dependents and whether changed paths could be mapped. It is not a probability, a Salesforce deployment status, or a substitute for test execution. Thresholds are intentionally visible in `analyzer.py` and should be calibrated only with a documented evaluation dataset.

## Known limitations

- Reference extraction is name-based and may report false positives or miss dynamically constructed references.
- Apex syntax, namespaces, aliases, generics, string-built SOQL, dynamic Flow references, and package boundaries are not fully resolved.
- Test recommendations use graph reachability plus class-name conventions; they do not claim code coverage or prove that a test exercises a changed path.
- Only common Salesforce DX file layouts are recognized in this release.

## Planned parser evolution

The next parser increment should tokenize Apex while tracking comments and string literals, then resolve identifiers against the metadata symbol table. Flow XML and LWC imports should receive dedicated semantic extractors. Each new extractor should preserve evidence and be evaluated against fixtures with known expected edges.
