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


def test_scanner_rejects_missing_directory(tmp_path: Path):
    missing = tmp_path / "missing"
    try:
        scan_project(missing)
    except NotADirectoryError:
        pass
    else:
        raise AssertionError("Expected NotADirectoryError")
