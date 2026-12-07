from pathlib import Path

from metascope.scanner import scan_project


def test_scanner_resolves_lwc_apex_component_schema_and_platform_imports(tmp_path: Path):
    root = tmp_path / "force-app/main/default"
    lwc = root / "lwc"
    classes = root / "classes"
    objects = root / "objects/Invoice__c"
    fields = objects / "fields"
    (lwc / "invoiceDashboard").mkdir(parents=True)
    (lwc / "invoiceLine").mkdir(parents=True)
    classes.mkdir(parents=True)
    fields.mkdir(parents=True)

    (classes / "InvoiceController.cls").write_text(
        "public class InvoiceController { }", encoding="utf-8"
    )
    (lwc / "invoiceDashboard" / "invoiceDashboard.js").write_text(
        """import getInvoices from '@salesforce/apex/InvoiceController.getInvoices';
import child from 'c/invoiceLine';
import { getRecord } from 'lightning/uiRecordApi';
import INVOICE_NAME from '@salesforce/schema/Invoice__c.Name';
""",
        encoding="utf-8",
    )
    (lwc / "invoiceDashboard" / "invoiceDashboard.html").write_text(
        "<template><c-invoice-line></c-invoice-line></template>", encoding="utf-8"
    )
    (lwc / "invoiceLine" / "invoiceLine.js").write_text(
        "export default class InvoiceLine {}", encoding="utf-8"
    )
    (objects / "Invoice__c.object-meta.xml").write_text(
        "<CustomObject/>", encoding="utf-8"
    )
    (fields / "Name.field-meta.xml").write_text(
        "<CustomField><fullName>Name</fullName></CustomField>", encoding="utf-8"
    )

    graph = scan_project(tmp_path)
    source = "lwc/invoiceDashboard"
    edges = [edge for edge in graph.edges if edge.source == source]
    relations = {(edge.target, edge.relation) for edge in edges}

    assert (
        "force-app/main/default/classes/InvoiceController.cls", "invokes_apex"
    ) in relations
    assert ("lwc/invoiceLine", "references_component") in relations
    assert (
        "force-app/main/default/objects/Invoice__c/Invoice__c.object-meta.xml",
        "references_data_model",
    ) in relations
    assert ("platform/lightning/uiRecordApi", "imports_platform_module") in relations
    assert all(edge.line and edge.evidence for edge in edges)
