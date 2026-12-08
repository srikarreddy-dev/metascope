from metascope.analyzer import (
    analyze_impact,
    merge_dependency_graphs,
)
from metascope.models import DependencyEdge, DependencyGraph, MetadataNode


def graph_fixture():
    graph = DependencyGraph()
    nodes = [
        MetadataNode(
            "classes/OrderService.cls",
            "OrderService",
            "apex_class",
            "classes/OrderService.cls",
        ),
        MetadataNode(
            "objects/Order__c/Order__c.object-meta.xml",
            "Order__c",
            "custom_object",
            "objects/Order__c/Order__c.object-meta.xml",
        ),
        MetadataNode(
            "classes/OrderServiceTest.cls",
            "OrderServiceTest",
            "apex_class",
            "classes/OrderServiceTest.cls",
        ),
        MetadataNode(
            "flows/Order_Approval.flow-meta.xml",
            "Order_Approval",
            "flow",
            "flows/Order_Approval.flow-meta.xml",
        ),
    ]
    for node in nodes:
        graph.add_node(node)
    graph.add_edge(
        DependencyEdge(
            nodes[0].key,
            nodes[1].key,
            "references_data_model",
            "Order__c",
            4,
        )
    )
    graph.add_edge(
        DependencyEdge(
            nodes[2].key,
            nodes[0].key,
            "invokes_apex",
            "new OrderService()",
            5,
        )
    )
    graph.add_edge(
        DependencyEdge(
            nodes[3].key,
            nodes[0].key,
            "invokes_apex",
            "OrderService",
            12,
        )
    )
    return graph


def test_impact_walks_reverse_edges_and_finds_tests():
    graph = graph_fixture()
    report = analyze_impact(graph, ["classes/OrderService.cls"])
    assert report.risk == "low"
    assert report.risk_score == 10
    assert "classes/OrderServiceTest.cls" in report.direct_dependents
    assert "flows/Order_Approval.flow-meta.xml" in report.direct_dependents
    assert "classes/OrderServiceTest.cls" in report.recommended_tests


def test_unknown_path_is_reported_and_risk_is_unknown_when_nothing_matches():
    report = analyze_impact(graph_fixture(), ["classes/DoesNotExist.cls"])
    assert report.risk == "unknown"
    assert report.risk_score is None
    assert report.unknown_paths == ("classes/DoesNotExist.cls",)


def test_name_lookup_requires_unique_match():
    report = analyze_impact(graph_fixture(), ["OrderService"])
    assert report.changed == ("classes/OrderService.cls",)


def test_risk_score_includes_transitive_impact_and_test_gap():
    report = analyze_impact(
        graph_fixture(),
        ["objects/Order__c/Order__c.object-meta.xml"],
    )
    assert report.direct_dependents == ("classes/OrderService.cls",)
    assert set(report.transitive_dependents) == {
        "classes/OrderServiceTest.cls",
        "flows/Order_Approval.flow-meta.xml",
    }
    assert report.risk_score == 9
    assert report.risk == "low"


def test_missing_test_recommendation_increases_risk_score():
    graph = DependencyGraph()
    changed = MetadataNode("objects/Account__c.object-meta.xml", "Account__c", "custom_object", "objects/Account__c.object-meta.xml")
    consumer = MetadataNode("classes/AccountService.cls", "AccountService", "apex_class", "classes/AccountService.cls")
    graph.add_node(changed)
    graph.add_node(consumer)
    graph.add_edge(
        DependencyEdge(
            consumer.key,
            changed.key,
            "references_data_model",
            "Account__c",
            8,
        )
    )

    report = analyze_impact(graph, [changed.key])
    assert report.risk == "moderate"
    assert report.risk_score == 20
    assert any("test class" in reason.lower() for reason in report.risk_reasons)


def test_merge_graphs_preserves_baseline_only_nodes_and_prefers_current_nodes():
    current = DependencyGraph()
    baseline = DependencyGraph()
    current_node = MetadataNode("classes/Current.cls", "Current", "apex_class", "current")
    baseline_node = MetadataNode("classes/Old.cls", "Old", "apex_class", "old")
    changed_node = MetadataNode("objects/Old__c.object-meta.xml", "Old__c", "custom_object", "old-object")
    baseline.add_node(baseline_node)
    baseline.add_node(changed_node)
    baseline.add_edge(
        DependencyEdge(baseline_node.key, changed_node.key, "references_data_model", "Old__c", 3)
    )
    current.add_node(current_node)
    current.add_node(
        MetadataNode("classes/Old.cls", "RenamedCurrent", "apex_class", "new")
    )

    merged = merge_dependency_graphs(current, baseline)
    assert merged.nodes["classes/Old.cls"].name == "RenamedCurrent"
    assert changed_node.key in merged.nodes
    assert current_node.key in merged.nodes
    assert baseline.edges[0] in merged.edges



def test_lwc_entry_and_template_paths_resolve_to_the_component_bundle():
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
    assert report.changed == (child.key,)
    assert report.direct_dependents == (parent.key,)


def test_internal_apex_and_wire_nodes_are_traversed_but_not_reported():
    graph = DependencyGraph()
    controller = MetadataNode(
        "classes/AccountController.cls",
        "AccountController",
        "apex_class",
        "classes/AccountController.cls",
    )
    method = MetadataNode(
        "apex-method/classes/AccountController.cls#getAccounts",
        "AccountController.getAccounts",
        "apex_method",
        "classes/AccountController.cls",
    )
    wire = MetadataNode(
        "lwc-wire/accountBrowser.wiredAccounts",
        "wiredAccounts",
        "lwc_wire",
        "lwc/accountBrowser.js",
    )
    component = MetadataNode(
        "lwc/accountBrowser",
        "accountBrowser",
        "lwc",
        "force-app/main/default/lwc/accountBrowser/accountBrowser.js",
    )
    parent = MetadataNode(
        "lwc/appShell",
        "appShell",
        "lwc",
        "force-app/main/default/lwc/appShell/appShell.js",
    )
    for node in (controller, method, wire, component, parent):
        graph.add_node(node)
    graph.add_edge(
        DependencyEdge(method.key, controller.key, "declared_in_class", "@AuraEnabled", 2)
    )
    graph.add_edge(
        DependencyEdge(wire.key, method.key, "wires_apex_method", "getAccounts", 8)
    )
    graph.add_edge(
        DependencyEdge(component.key, wire.key, "declares_wire", "@wire(getAccounts)", 8)
    )
    graph.add_edge(
        DependencyEdge(parent.key, component.key, "references_component", "<c-account-browser>", 4)
    )

    report = analyze_impact(graph, [controller.key])
    assert report.direct_dependents == ()
    assert set(report.transitive_dependents) == {component.key, parent.key}
    assert all(
        graph.nodes[key].kind not in {"apex_method", "lwc_wire"}
        for key in report.direct_dependents + report.transitive_dependents
    )
    assert report.risk_score == 19



def test_large_dependency_footprint_is_capped_and_labeled_critical():
    graph = DependencyGraph()
    changed = MetadataNode(
        "objects/Invoice__c.object-meta.xml",
        "Invoice__c",
        "custom_object",
        "objects/Invoice__c.object-meta.xml",
    )
    graph.add_node(changed)

    direct_nodes = []
    for index in range(8):
        node = MetadataNode(
            f"classes/Consumer{index}.cls",
            f"Consumer{index}",
            "apex_class",
            f"classes/Consumer{index}.cls",
        )
        direct_nodes.append(node)
        graph.add_node(node)
        graph.add_edge(
            DependencyEdge(
                node.key,
                changed.key,
                "references_data_model",
                "Invoice__c",
                index + 1,
            )
        )

    for index in range(13):
        node = MetadataNode(
            f"flows/Downstream{index}.flow-meta.xml",
            f"Downstream{index}",
            "flow",
            f"flows/Downstream{index}.flow-meta.xml",
        )
        graph.add_node(node)
        graph.add_edge(
            DependencyEdge(
                node.key,
                direct_nodes[0].key,
                "invokes_apex",
                "Consumer0",
                index + 1,
            )
        )

    report = analyze_impact(graph, [changed.key])
    assert len(report.direct_dependents) == 8
    assert len(report.transitive_dependents) == 13
    assert report.risk_score == 80
    assert report.risk == "critical"



def test_test_recommendation_explains_shortest_transitive_dependency_path():
    report = analyze_impact(
        graph_fixture(),
        ["objects/Order__c/Order__c.object-meta.xml"],
    )

    assert len(report.test_recommendations) == 1
    recommendation = report.test_recommendations[0]
    assert recommendation.test_key == "classes/OrderServiceTest.cls"
    assert recommendation.name == "OrderServiceTest"
    assert recommendation.confidence == "medium"
    assert recommendation.relationship == "transitive"
    assert recommendation.distance == 2
    assert recommendation.dependency_path == (
        "OrderServiceTest",
        "OrderService",
        "Order__c",
    )
    assert any("new OrderService()" in item for item in recommendation.evidence)
    assert report.deployment_readiness.status == "validation_required"
    assert report.deployment_readiness.approved is False
    assert {
        check.check_id: check.status
        for check in report.deployment_readiness.checks
    }["apex_test_execution"] == "not_run"


def test_annotation_verified_test_is_high_confidence_even_without_test_name():
    graph = DependencyGraph()
    changed = MetadataNode(
        "classes/InvoiceService.cls",
        "InvoiceService",
        "apex_class",
        "classes/InvoiceService.cls",
    )
    test = MetadataNode(
        "classes/InvoiceServiceSpec.cls",
        "InvoiceServiceSpec",
        "apex_class",
        "classes/InvoiceServiceSpec.cls",
        is_test=True,
    )
    graph.add_node(changed)
    graph.add_node(test)
    graph.add_edge(
        DependencyEdge(
            test.key,
            changed.key,
            "invokes_apex",
            "new InvoiceService()",
            6,
        )
    )

    report = analyze_impact(graph, [changed.key])
    recommendation = report.test_recommendations[0]
    assert recommendation.name == "InvoiceServiceSpec"
    assert recommendation.confidence == "high"
    assert recommendation.relationship == "direct"
    assert recommendation.dependency_path == ("InvoiceServiceSpec", "InvoiceService")
    assert report.recommended_tests == (test.key,)


def test_unmapped_changed_path_marks_readiness_incomplete_without_approval():
    report = analyze_impact(graph_fixture(), ["missing/Unknown.cls"])
    assert report.deployment_readiness.status == "incomplete"
    assert report.deployment_readiness.approved is False
    changed_check = next(
        check
        for check in report.deployment_readiness.checks
        if check.check_id == "changed_paths"
    )
    assert changed_check.status == "incomplete"
    assert changed_check.evidence == ("missing/Unknown.cls",)
