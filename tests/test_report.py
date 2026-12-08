import json

from metascope.analyzer import analyze_impact
from metascope.models import DependencyEdge, DependencyGraph, MetadataNode
from metascope.report import (
    impact_markdown,
    impact_sarif,
    readiness_json,
    render_test_plan_markdown,
)


def _graph():
    graph = DependencyGraph()
    nodes = [
        MetadataNode("classes/OrderService.cls", "OrderService", "apex_class", "classes/OrderService.cls"),
        MetadataNode("objects/Order__c/Order__c.object-meta.xml", "Order__c", "custom_object", "objects/Order__c/Order__c.object-meta.xml"),
        MetadataNode("classes/OrderServiceTest.cls", "OrderServiceTest", "apex_class", "classes/OrderServiceTest.cls"),
        MetadataNode("flows/Order_Approval.flow-meta.xml", "Order_Approval", "flow", "flows/Order_Approval.flow-meta.xml"),
    ]
    for node in nodes:
        graph.add_node(node)
    graph.add_edge(DependencyEdge(nodes[0].key, nodes[1].key, "references_data_model", "Order__c", 4))
    graph.add_edge(DependencyEdge(nodes[2].key, nodes[0].key, "invokes_apex", "new OrderService()", 5))
    graph.add_edge(DependencyEdge(nodes[3].key, nodes[0].key, "invokes_apex", "OrderService", 12))
    return graph


def test_sarif_reports_direct_and_transitive_dependents_with_source_locations():
    graph = _graph()
    report = analyze_impact(
        graph,
        ["objects/Order__c/Order__c.object-meta.xml"],
    )
    payload = json.loads(impact_sarif(report, graph))

    assert payload["version"] == "2.1.0"
    run = payload["runs"][0]
    assert run["tool"]["driver"]["name"] == "MetaScope"
    results = run["results"]
    assert len(results) == 3
    direct = next(
        result
        for result in results
        if result["properties"]["impactType"] == "direct"
    )
    assert direct["ruleId"] == "METASCOPE001"
    assert direct["locations"][0]["physicalLocation"]["artifactLocation"]["uri"] == (
        "classes/OrderService.cls"
    )
    assert direct["locations"][0]["physicalLocation"]["region"]["startLine"] == 4
    assert direct["relatedLocations"][0]["physicalLocation"]["artifactLocation"]["uri"] == (
        "objects/Order__c/Order__c.object-meta.xml"
    )
    assert direct["properties"]["riskScore"] == report.risk_score


def test_sarif_emits_unmapped_path_rule():
    graph = _graph()
    report = analyze_impact(graph, ["unknown/CustomThing.xml"])
    payload = json.loads(impact_sarif(report, graph))
    result = payload["runs"][0]["results"][0]

    assert result["ruleId"] == "METASCOPE002"
    assert result["level"] == "warning"
    assert result["locations"][0]["physicalLocation"]["artifactLocation"]["uri"] == (
        "unknown/CustomThing.xml"
    )


def test_sarif_emits_informational_result_when_no_dependents_exist():
    graph = _graph()
    report = analyze_impact(graph, ["classes/OrderServiceTest.cls"])
    payload = json.loads(impact_sarif(report, graph))
    result = payload["runs"][0]["results"][0]

    assert result["ruleId"] == "METASCOPE003"
    assert result["level"] == "note"



def test_sarif_uses_template_file_for_lwc_component_evidence():
    graph = DependencyGraph()
    child = MetadataNode(
        "lwc/resultList",
        "resultList",
        "lwc",
        "force-app/main/default/lwc/resultList/resultList.js",
    )
    parent = MetadataNode(
        "lwc/accountBrowser",
        "accountBrowser",
        "lwc",
        "force-app/main/default/lwc/accountBrowser/accountBrowser.js",
    )
    graph.add_node(child)
    graph.add_node(parent)
    graph.add_edge(
        DependencyEdge(
            parent.key,
            child.key,
            "references_component",
            "<c-result-list>",
            7,
        )
    )

    report = analyze_impact(
        graph,
        ["force-app/main/default/lwc/resultList/resultList.html"],
    )
    payload = json.loads(impact_sarif(report, graph))
    result = payload["runs"][0]["results"][0]

    assert result["locations"][0]["physicalLocation"]["artifactLocation"]["uri"] == (
        "force-app/main/default/lwc/accountBrowser/accountBrowser.html"
    )
    assert result["locations"][0]["physicalLocation"]["region"]["startLine"] == 7



def test_markdown_test_plan_and_readiness_include_evidence_and_nonapproval():
    graph = _graph()
    report = analyze_impact(
        graph,
        ["objects/Order__c/Order__c.object-meta.xml"],
    )
    markdown = impact_markdown(report, graph)
    plan = render_test_plan_markdown(report)
    readiness = json.loads(readiness_json(report))

    assert "OrderServiceTest" in markdown
    assert "transitive dependency" in markdown
    assert "OrderServiceTest` -> `OrderService` -> `Order__c" in markdown
    assert "Deployment approved by MetaScope: NO" in markdown
    assert "not_run" in markdown
    assert "OrderServiceTest" in plan
    assert "have not been executed" in plan
    assert readiness["status"] == "validation_required"
    assert readiness["approved"] is False


def test_sarif_includes_test_selection_and_readiness_metadata():
    graph = _graph()
    report = analyze_impact(
        graph,
        ["objects/Order__c/Order__c.object-meta.xml"],
    )
    payload = json.loads(impact_sarif(report, graph))
    properties = payload["runs"][0]["properties"]

    assert properties["testRecommendations"][0]["name"] == "OrderServiceTest"
    assert properties["deploymentReadiness"]["approved"] is False
    assert properties["deploymentReadiness"]["status"] == "validation_required"
