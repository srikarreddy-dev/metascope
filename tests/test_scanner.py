from pathlib import Path

from metascope.scanner import scan_project


def test_scanner_discovers_metadata_and_references(tmp_path: Path):
    classes = tmp_path / "force-app/main/default/classes"
    objects = tmp_path / "force-app/main/default/objects/Invoice__c"
    fields = objects / "fields"
    classes.mkdir(parents=True)
    fields.mkdir(parents=True)
    (classes / "InvoiceService.cls").write_text(
        "public with sharing class InvoiceService {\n"
        "  public void createInvoice() { Invoice__c invoice = new Invoice__c(); }\n"
        "}\n",
        encoding="utf-8",
    )
    (classes / "InvoiceServiceTest.cls").write_text(
        "@isTest private class InvoiceServiceTest {\n"
        "  static testMethod void creates() { new InvoiceService(); }\n"
        "}\n",
        encoding="utf-8",
    )
    (objects / "Invoice__c.object-meta.xml").write_text(
        "<CustomObject><label>Invoice</label></CustomObject>", encoding="utf-8"
    )
    (fields / "Status__c.field-meta.xml").write_text(
        "<CustomField><fullName>Status__c</fullName></CustomField>", encoding="utf-8"
    )

    graph = scan_project(tmp_path)
    assert any(node.name == "InvoiceService" for node in graph.nodes.values())
    assert any(node.name == "Invoice__c" for node in graph.nodes.values())
    assert any(edge.target.endswith("Invoice__c.object-meta.xml") for edge in graph.edges)
    assert any(edge.target.endswith("InvoiceService.cls") for edge in graph.edges)


def test_scanner_uses_apex_tokens_and_structured_flow_references(tmp_path: Path):
    root = tmp_path / "force-app/main/default"
    classes = root / "classes"
    objects = root / "objects/Invoice__c"
    fields = objects / "fields"
    flows = root / "flows"
    classes.mkdir(parents=True)
    fields.mkdir(parents=True)
    flows.mkdir(parents=True)

    (classes / "InvoiceService.cls").write_text(
        "public class InvoiceService { public static void run() {} }",
        encoding="utf-8",
    )
    (classes / "InvoiceConsumer.cls").write_text(
        "public class InvoiceConsumer {\n"
        "  // InvoiceService is only a comment\n"
        "  String note = 'InvoiceService';\n"
        "  public void run() {\n"
        "    InvoiceService.run();\n"
        "    List<Invoice__c> rows = [SELECT Status__c FROM Invoice__c];\n"
        "  }\n"
        "}\n",
        encoding="utf-8",
    )
    (objects / "Invoice__c.object-meta.xml").write_text(
        "<CustomObject><label>Invoice</label></CustomObject>", encoding="utf-8"
    )
    (fields / "Status__c.field-meta.xml").write_text(
        "<CustomField><fullName>Status__c</fullName></CustomField>", encoding="utf-8"
    )
    (flows / "Invoice_Child.flow-meta.xml").write_text(
        "<Flow><label>Child</label></Flow>", encoding="utf-8"
    )
    (flows / "Invoice_Parent.flow-meta.xml").write_text(
        "<Flow><actionCalls><actionName>InvoiceService</actionName>"
        "<actionType>apex</actionType></actionCalls>"
        "<recordLookups><object>Invoice__c</object>"
        "<filters><field>Status__c</field></filters></recordLookups>"
        "<subflows><flowName>Invoice_Child</flowName></subflows></Flow>",
        encoding="utf-8",
    )

    graph = scan_project(tmp_path)
    consumer = "force-app/main/default/classes/InvoiceConsumer.cls"
    parent_flow = "force-app/main/default/flows/Invoice_Parent.flow-meta.xml"

    consumer_targets = {edge.target for edge in graph.edges if edge.source == consumer}
    assert "force-app/main/default/classes/InvoiceService.cls" in consumer_targets
    assert "force-app/main/default/objects/Invoice__c/Invoice__c.object-meta.xml" in consumer_targets
    assert "force-app/main/default/objects/Invoice__c/fields/Status__c.field-meta.xml" in consumer_targets

    flow_edges = [edge for edge in graph.edges if edge.source == parent_flow]
    flow_relations = {(edge.target, edge.relation) for edge in flow_edges}
    assert (
        "force-app/main/default/classes/InvoiceService.cls",
        "invokes_apex",
    ) in flow_relations
    assert (
        "force-app/main/default/flows/Invoice_Child.flow-meta.xml",
        "references_flow",
    ) in flow_relations
    assert all(edge.line is not None and edge.evidence for edge in flow_edges)


def test_scanner_rejects_missing_directory(tmp_path: Path):
    missing = tmp_path / "missing"
    try:
        scan_project(missing)
    except NotADirectoryError:
        pass
    else:
        raise AssertionError("Expected NotADirectoryError")
