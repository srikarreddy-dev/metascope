import json

from metascope.benchmark import benchmark, main, score_pairs


def test_pair_metrics_include_false_positives_and_negatives():
    result = score_pairs({("a", "b"), ("c", "d")}, {("a", "b"), ("a", "c")})
    assert result["true_positives"] == 1
    assert result["false_positives"] == 1
    assert result["false_negatives"] == 1
    assert result["precision"] == result["recall"] == result["f1"] == 0.5
    assert score_pairs(set(), set())["precision"] is None


def test_synthetic_benchmark_checks_accuracy_and_test_selection():
    result = benchmark(3, 1)
    assert result["accuracy"]["true_positives"] == 24
    assert result["accuracy"]["false_positives"] == 0
    assert result["accuracy"]["false_negatives"] == 0
    assert result["test_selection"]["selected"] == 3
    assert not result["test_selection"]["missing"]
    assert not result["test_selection"]["unexpected"]
    assert result["scan_seconds"]["median"] >= 0
    assert result["peak_traced_bytes"] > 0


def test_benchmark_cli_writes_json(tmp_path):
    output = tmp_path / "benchmark.json"
    assert main(["--sizes", "1", "--repeats", "1", "--check", "--output", str(output)]) == 0
    assert json.loads(output.read_text())["results"][0]["modules"] == 1
