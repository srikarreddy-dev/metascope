# Reproducible demo

The bundled invoice example is synthetic, intended for offline analysis and not verified deployable to Salesforce.

## 1. Inspect the dependency graph

    metascope scan examples/salesforce-dx --json --output graph.json

## 2. Analyze an object change

    metascope impact examples/salesforce-dx --changed Invoice__c --output impact.md

Expected behavior: the InvoiceService class and Invoice_Approval Flow depend on the object, and InvoiceServiceTest is a reachable candidate. Inspect the actual report for direct/transitive relationships and evidence.

## 3. Export a focused test plan and readiness checklist

    metascope impact examples/salesforce-dx --changed Invoice__c --format test-plan --output tests.md
    metascope impact examples/salesforce-dx --changed Invoice__c --format readiness-json --output readiness.json

The readiness report must leave Apex execution and target-org validation as not_run and approval false.

## 4. Reproduce the benchmark

    python -m metascope.benchmark --sizes 1 10 50 --repeats 3 --check --output benchmark.json

The synthetic oracle evaluates local artifact dependency pairs and test candidates, not complete Salesforce semantics. Timing varies by runner. For interview discussion, explain reverse graph traversal, why source evidence matters, and why static test selection is not code coverage.
