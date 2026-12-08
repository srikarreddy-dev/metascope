"""Reproducible synthetic accuracy and performance evaluation for MetaScope."""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import tempfile
import time
import tracemalloc
from pathlib import Path

from . import __version__
from .analyzer import analyze_impact
from .scanner import scan_project

Pair = tuple[str, str]


def build_fixture(root: Path, size: int) -> tuple[set[Pair], list[str], set[str]]:
    """Generate independent invoice modules and an explicit dependency oracle.

    The oracle describes intended local artifact pairs, not internal symbols,
    external platform modules, individual relation types or line evidence.
    Each module includes a decoy reference in a comment and in a string.
    """
    if size < 1:
        raise ValueError("size must be positive")

    expected: set[Pair] = set()
    changed: list[str] = []
    tests: set[str] = set()
    prefix = "force-app/main/default"

    def write(relative: str, content: str) -> str:
        key = f"{prefix}/{relative}"
        path = root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return key

    for index in range(size):
        obj = f"Invoice{index}__c"
        service = f"InvoiceService{index}"
        test = f"InvoiceSpec{index}"
        component = f"invoiceView{index}"
        decoy = f"InvoiceService{(index + 1) % size}"
        object_key = write(f"objects/{obj}/{obj}.object-meta.xml", "<CustomObject/>")
        field_key = write(f"objects/{obj}/fields/Status__c.field-meta.xml", "<CustomField/>")
        service_key = write(
            f"classes/{service}.cls",
            f"public class {service} {{\n"
            f"  @AuraEnabled public static {obj} getInvoice() {{ return null; }}\n"
            f"  // {decoy}\n"
            f"  String note = '{decoy}';\n"
            "}\n",
        )
        test_key = write(
            f"classes/{test}.cls",
            f"@IsTest private class {test} {{\n"
            f"  @IsTest static void verifiesService() {{ {service}.getInvoice(); }}\n"
            "}\n",
        )
        flow_key = write(
            f"flows/InvoiceReview{index}.flow-meta.xml",
            f"<Flow><start><object>{obj}</object></start>"
            "<formulas><expression>{!$Record.Status__c}</expression></formulas>"
            f"<actionCalls><actionName>{service}</actionName>"
            "<actionType>apex</actionType></actionCalls></Flow>",
        )
        write(
            f"lwc/{component}/{component}.js",
            f"import getInvoice from '@salesforce/apex/{service}.getInvoice';\n"
            f"import STATUS from '@salesforce/schema/{obj}.Status__c';\n"
            "export default class InvoiceView { load() { getInvoice(); } }\n",
        )
        parent_key = f"lwc/{component}"
        expected.update({
            (service_key, object_key),
            (test_key, service_key),
            (flow_key, object_key),
            (flow_key, field_key),
            (flow_key, service_key),
            (parent_key, service_key),
            (parent_key, object_key),
            (parent_key, field_key),
        })
        changed.append(object_key)
        tests.add(test_key)

    return expected, changed, tests


def score_pairs(expected: set[Pair], actual: set[Pair]) -> dict[str, object]:
    """Compare sets, exposing errors as well as aggregate metrics."""
    tp = len(expected & actual)
    fp = len(actual - expected)
    fn = len(expected - actual)
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None
    return {
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "unexpected_pairs": sorted(actual - expected),
        "missing_pairs": sorted(expected - actual),
    }


def benchmark(size: int, repeats: int = 3) -> dict[str, object]:
    """Time scans without tracing, then separately measure traced peak allocations."""
    if repeats < 1:
        raise ValueError("repeats must be positive")
    with tempfile.TemporaryDirectory(prefix="metascope-bench-") as directory:
        root = Path(directory)
        expected, changed, tests = build_fixture(root, size)
        durations: list[float] = []
        for _ in range(repeats):
            start = time.perf_counter()
            graph = scan_project(root)
            durations.append(time.perf_counter() - start)

        if tracemalloc.is_tracing():
            raise RuntimeError("benchmark requires exclusive tracemalloc ownership")
        tracemalloc.start()
        try:
            measured_graph = scan_project(root)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        del measured_graph

        local_kinds = {"apex_class", "apex_trigger", "custom_object", "custom_field", "flow", "lwc"}
        actual = {
            (edge.source, edge.target)
            for edge in graph.edges
            if graph.nodes[edge.source].kind in local_kinds
            and graph.nodes[edge.target].kind in local_kinds
        }
        start = time.perf_counter()
        impact = analyze_impact(graph, changed)
        impact_seconds = time.perf_counter() - start
        return {
            "fixture": "synthetic-invoice-modules-v1",
            "modules": size,
            "repeats": repeats,
            "nodes": len(graph.nodes),
            "edges": len(graph.edges),
            "accuracy": score_pairs(expected, actual),
            "test_selection": {
                "expected": len(tests),
                "selected": len(impact.recommended_tests),
                "missing": sorted(tests - set(impact.recommended_tests)),
                "unexpected": sorted(set(impact.recommended_tests) - tests),
            },
            "scan_seconds": {
                "samples": durations,
                "median": statistics.median(durations),
            },
            "impact_seconds": impact_seconds,
            "peak_traced_bytes": peak,
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", nargs="+", type=int, default=[1, 10, 50])
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--check", action="store_true", help="Fail on oracle mismatches")
    args = parser.parse_args(argv)
    if any(size < 1 for size in args.sizes) or args.repeats < 1:
        parser.error("sizes and repeats must be positive")
    results = [benchmark(size, args.repeats) for size in args.sizes]
    payload = {
        "metascope_version": __version__,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "results": results,
    }
    output = json.dumps(payload, indent=2)
    if args.output:
        args.output.write_text(output + "\n", encoding="utf-8")
    print(output)
    if args.check:
        for result in results:
            accuracy = result["accuracy"]
            selection = result["test_selection"]
            if (
                accuracy["false_positives"] or accuracy["false_negatives"]
                or selection["missing"] or selection["unexpected"]
            ):
                return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
