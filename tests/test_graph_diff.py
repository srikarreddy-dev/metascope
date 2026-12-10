import json
from dataclasses import replace

from metascope.cli import main
from metascope.graph_diff import compare_graphs
from metascope.models import DependencyEdge, DependencyGraph, MetadataNode


def graph(*keys):
    result = DependencyGraph()
    for key in keys:
        result.add_node(MetadataNode(key, key, "apex_class", f"{key}.cls"))
    return result


def test_structural_changes():
    before = graph("A", "B", "Old")
    after = graph("A", "B", "New")
    before.add_edge(DependencyEdge("A", "Old", "uses", "old"))
    after.add_edge(DependencyEdge("A", "B", "uses", "new"))
    after.add_edge(DependencyEdge("New", "B", "uses", "new"))
    report = compare_graphs(before, after)
    assert [n["key"] for n in report["added_nodes"]] == ["New"]
    assert [n["key"] for n in report["removed_nodes"]] == ["Old"]
    assert len(report["added_edges"]) == 2
    assert len(report["removed_edges"]) == 1
    assert report["coupling_changes"][0] == {"key": "B", "before": 0, "after": 2, "delta": 2}
    assert report["deployment_approved"] is False


def test_evidence_and_relation_counts():
    before = graph("A", "B")
    after = graph("B", "A")
    before.add_edge(DependencyEdge("A", "B", "uses", "old", 1))
    after.add_edge(DependencyEdge("A", "B", "uses", "new", 10))
    after.add_edge(DependencyEdge("A", "B", "calls", "new"))
    after.nodes["A"] = replace(after.nodes["A"], path="moved/A.cls")
    report = compare_graphs(before, after)
    assert report["removed_edges"] == []
    assert report["added_edges"] == [{"source": "A", "target": "B", "relation": "calls"}]
    assert report["coupling_changes"] == []
    assert len(report["modified_nodes"]) == 1


def test_empty_graphs():
    report = compare_graphs(graph(), graph())
    assert report["added_nodes"] == report["removed_edges"] == report["coupling_changes"] == []


def test_cli_diff(monkeypatch, capsys):
    graphs = {"old": graph("A"), "new": graph("A", "B")}
    monkeypatch.setattr("metascope.cli.scan_project", graphs.__getitem__)
    assert main(["diff", "new", "--baseline-project", "old"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["added_nodes"][0]["key"] == "B"


def test_cli_diff_gate(monkeypatch, capsys):
    before = graph("A", "Old")
    after = graph("A", "B")
    after.add_edge(DependencyEdge("A", "B", "uses", "new"))
    graphs = {"old": before, "new": after}
    monkeypatch.setattr("metascope.cli.scan_project", graphs.__getitem__)
    args = ["diff", "new", "--baseline-project", "old"]
    assert main(args + ["--max-new-edges", "0", "--max-removed-nodes", "0"]) == 3
    result = json.loads(capsys.readouterr().out)
    assert result["gate"]["findings"] == ["added_edges", "removed_nodes"]
    assert not result["deployment_approved"]
    assert main(args + ["--max-new-edges", "1", "--max-removed-nodes", "1"]) == 0
    assert json.loads(capsys.readouterr().out)["gate"]["passed"]
    assert main(args + ["--max-new-edges", "-1"]) == 2
