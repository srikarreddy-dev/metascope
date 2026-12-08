# Benchmark methodology

MetaScope v0.9 includes a deterministic synthetic generator with independently specified expected artifact pairs. Each module contains an object, field, Apex service, Apex test, Flow, and LWC. Comments and string literals contain a decoy service name. Field names repeat across objects to exercise scoped resolution. The fixture is parser-oriented and is not guaranteed deployable to a Salesforce org.

## Accuracy

The scoring unit is a unique directed (consumer artifact, dependency artifact) pair. Only local Apex, Flow, LWC, object, and field artifacts count. Internal Apex method/wire/property nodes, external platform modules, relation labels and evidence accuracy are excluded. Expected pairs are specified by fixture construction, not derived from scanner output.

Precision = TP/(TP+FP); recall = TP/(TP+FN); F1 = 2TP/(2TP+FP+FN). Empty denominators are represented as null. Missing and unexpected pairs are included in JSON. Test selection compares the set of recommended tests against the fixture oracle for all generated changed objects. This does not measure Apex coverage.

## Performance

The benchmark records wall-clock scan samples and their median using perf_counter, then measures impact analysis separately. Peak Python allocations are measured in another scan using tracemalloc; this is not process RSS. Fixture generation, packaging and serialization are excluded from scan timing. Results depend on hardware, Python version, filesystem cache and runner load. No performance threshold is asserted.

## Reproduction

    python -m metascope.benchmark --sizes 1 10 50 --repeats 3 --check --output benchmark.json

The check flag fails if any expected dependency pair or test candidate is missing, or if any unexpected one is found. CI retains JSON artifacts for Python 3.11, 3.12 and 3.13. These synthetic cases exercise supported constructs and must not be generalized to real-world Salesforce projects. An independent real-world corpus and deployment validation remain future work.
