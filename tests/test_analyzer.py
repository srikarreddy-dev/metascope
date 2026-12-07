from metascope.analyzer import analyze_impact
from metascope.models import DependencyEdge, DependencyGraph, MetadataNode


def graph_fixture():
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


def test_impact_walks_reverse_edges_and_finds_tests():
    graph = graph_fixture()
    report = analyze_impact(graph, ["classes/OrderService.cls"])
    assert report.risk == "low"
    assert "classes/OrderServiceTest.cls" in report.direct_dependents
    assert "flows/Order_Approval.flow-meta.xml" in report.direct_dependents
    assert "classes/OrderServiceTest.cls" in report.recommended_tests


def test_unknown_path_is_reported_and_risk_is_unknown_when_nothing_matches():
    report = analyze_impact(graph_fixture(), ["classes/DoesNotExist.cls"])
    assert report.risk == "unknown"
    assert report.unknown_paths == ("classes/DoesNotExist.cls",)


def test_name_lookup_requires_unique_match():
    report = analyze_impact(graph_fixture(), ["OrderService"])
    assert report.changed == ("classes/OrderService.cls",)
