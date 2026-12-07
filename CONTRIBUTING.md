# Contributing

1. Open an issue describing the metadata type, reference form, or behavior you want to support.
2. Add a minimal fixture that reproduces the case.
3. Add tests for both positive and negative matches.
4. Preserve evidence (path, line, and excerpt) for every inferred edge.
5. Run `pytest` and `ruff check .` before opening a pull request.

Avoid broad regex changes without fixtures for comments, string literals, namespaces, and similarly named identifiers. MetaScope should prefer a clearly labeled unknown over an unjustified dependency claim.
