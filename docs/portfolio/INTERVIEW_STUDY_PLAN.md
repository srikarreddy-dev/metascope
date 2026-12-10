# Portfolio interview preparation — 10-day plan

This is a learning plan, not a record of skills already mastered. Work with a local clone, use synthetic data only, and record actual commands and results. AI assistance is disclosed; do not describe the repositories as independently built or production experience.

## Daily structure

- 30 min: read the implementation and trace a request/data path.
- 60 min: reproduce a demo and tests.
- 45 min: make a small change or diagnose a failure without AI.
- 15 min: record a 90-second explanation and write down what remains unclear.

## Day 1 — MetaScope: graph fundamentals
Read [architecture](../architecture.md) and [walkthrough](../demo.md). Run the documented scan and impact commands. Identify the direction of an edge and explain reverse traversal. Draw a five-node dependency graph by hand. Predict affected Apex/LWC/Flow artifacts, then compare with output.

## Day 2 — MetaScope: precision and evidence
Run the synthetic benchmark documented in [benchmarking](../benchmarking.md). Add a small fixture containing an Apex comment with a metadata identifier and a genuine static reference. Predict and verify the edges. Explain precision, recall, ambiguity, and why this tool cannot authorize deployment or execute tests.

## Day 3 — EventMesh: persistence and idempotency
Read the [architecture](https://github.com/srikarreddy-dev/eventmesh/blob/main/docs/architecture.md) and [demo](https://github.com/srikarreddy-dev/eventmesh/blob/main/docs/demo.md). Run the local test/demo using the documented commands. Explain idempotency key vs event ID and how differing payloads with the same key are rejected. Draw the write path through PostgreSQL and the outbox.

## Day 4 — EventMesh: recovery
Reproduce the documented local reliability scenario: worker interruption, API restart, recovery and Kafka receipt. Explain lease expiry, fencing tokens, retries, replay and at-least-once delivery. Identify exactly which crash windows the tests do and do not cover. No remote production webhooks.

## Day 5 — TraceWeaver: traces and evaluation
Run [the public synthetic demo](https://traceweaver-demo.vercel.app/). Clone TraceWeaver and use the [case study](https://github.com/srikarreddy-dev/traceweaver/blob/main/docs/case-study.md). Inspect the failing tool span. Create a new synthetic span and deterministic test case; predict changes in report and regression results. Explain why trace p95 and deterministic pass rate cannot prove quality.

## Day 6 — TraceWeaver: storage and cost
Import the same capture twice into a temporary SQLite database using the documented store CLI. Verify duplicate counts, change one duplicate and confirm rollback. Explain WAL, composite identity, indexed filters, explicit price tables and missing usage. Run the benchmark locally; record Python/SQLite versions and results separately from CI.

## Day 7 — MiniDB: index versus persistence
Read [the case study](https://github.com/srikarreddy-dev/minidb/blob/main/docs/case-study.md). Run make test, then trace a B+ tree split with a small degree. Explain the difference between the original B+ tree/WAL and the separate relational page-image store. Draw a 4 KiB frame layout and describe why checksums are not authentication.

## Day 8 — MiniDB: SQL and transactions
Run the supplied inventory SQL example using a fresh file. Compare EXPLAIN before/after the secondary index, observe read-your-writes and rollback, and reproduce the child-process halt test. Explain read-committed visibility, single-writer blocking, full-image write amplification and the absence of MVCC.

## Day 9 — CS Foundations Lab
Run make all, make sanitize CC=clang and make bench in a POSIX environment. Use the [case study](https://github.com/srikarreddy-dev/cs-foundations-lab/blob/main/docs/case-study.md). Explain ring-buffer wraparound, hash tombstones, Dijkstra assumptions and arena alignment/coalescing. Trace pipe file descriptors and terminal process-group handoff. Modify one test and reproduce its result.

## Day 10 — Mock interview and job targeting
Record a 90-second walkthrough for MetaScope, EventMesh and TraceWeaver. For every project answer:
1. What problem does it solve?
2. What did the code actually implement?
3. Which design trade-off matters most?
4. Which test or benchmark verifies a particular claim?
5. What is still missing and what would you implement next?

Choose one project based on the job description. Practice explaining verified professional Salesforce integration work separately from AI-assisted project work. Do not claim independent proficiency in Java, C, Kafka or other new tools merely because a repository exists. Track gaps and repeat any day until you can modify and defend the code without assistance.

## Interview readiness rubric

For each flagship, mark each item only after demonstrating it: explain architecture without notes; reproduce the demo; trace a failure; make a small independent change; interpret a benchmark; describe limitations. Target six demonstrated items per project, not a self-assigned score.

## Suggested application focus

Salesforce Developer / Engineer is the primary fit; Agentforce and Salesforce integration roles are adjacent. Junior backend or AI-agent roles may be stretch opportunities based on job-specific requirements. Check actual role qualifications and avoid inflating professional experience.
