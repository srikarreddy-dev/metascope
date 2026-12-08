from pathlib import Path

import pytest

from metascope.analyzer import analyze_impact
from metascope.cli import main
from metascope.models import DependencyEdge, DependencyGraph, MetadataNode, normalize_project_path
from metascope.scanner import scan_project


def test_path_normalization_does_not_alias_parent_or_absolute_paths():
    assert normalize_project_path("./classes/A.cls") == "classes/A.cls"
    assert normalize_project_path(r"classes\A.cls") == "classes/A.cls"
    assert normalize_project_path("../classes/A.cls") == "../classes/A.cls"
    assert normalize_project_path("/classes/A.cls") == "/classes/A.cls"
    assert normalize_project_path(".hidden/A.cls") == ".hidden/A.cls"


def test_long_cyclic_dependency_path_preserves_test_evidence():
    graph = DependencyGraph()
    size = 180
    for index in range(size):
        key = f"classes/C{index}.cls"
        graph.add_node(MetadataNode(
            key, f"C{index}", "apex_class", key, is_test=index == size - 1
        ))
        if index:
            graph.add_edge(DependencyEdge(
                key, f"classes/C{index - 1}.cls", "references_metadata", "dependency", index
            ))
    graph.add_edge(DependencyEdge(
        "classes/C0.cls", f"classes/C{size - 1}.cls", "references_metadata", "cycle", 1
    ))
    report = analyze_impact(graph, ["classes/C0.cls"])
    assert len(report.direct_dependents) == 1
    assert len(report.transitive_dependents) == size - 2
    item = report.test_recommendations[0]
    assert item.distance == size - 1
    assert item.dependency_path[0] == f"C{size - 1}"
    assert item.dependency_path[-1] == "C0"
    assert len(item.evidence) == size - 1


def test_duplicate_lwc_bundle_is_a_clear_error(tmp_path):
    for package in ("one", "two"):
        bundle = tmp_path / package / "lwc" / "sample"
        bundle.mkdir(parents=True)
        (bundle / "sample.js").write_text("export default class Sample {}")
    with pytest.raises(ValueError, match="Duplicate LWC bundle"):
        scan_project(tmp_path)
    assert main(["scan", str(tmp_path)]) == 2


def test_symlinked_namespace_configuration_is_ignored(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    outside = tmp_path / "sfdx-project.json"
    outside.write_text('{"namespace":"acme"}')
    try:
        (root / "sfdx-project.json").symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks unavailable")
    (root / "classes").mkdir()
    (root / "classes" / "Controller.cls").write_text("public class Controller {}")
    bundle = root / "lwc" / "sample"
    bundle.mkdir(parents=True)
    (bundle / "sample.js").write_text(
        "import run from '@salesforce/apex/acme.Controller.run';"
    )
    graph = scan_project(root)
    assert not any(edge.source == "lwc/sample" for edge in graph.edges)


def test_documented_demo_selects_test_without_approving_deployment():
    root = Path(__file__).resolve().parents[1] / "examples" / "salesforce-dx"
    report = analyze_impact(scan_project(root), ["Invoice__c"])
    assert any(item.name == "InvoiceServiceTest" for item in report.test_recommendations)
    assert report.deployment_readiness.approved is False
