from pathlib import Path

from metascope.scanner import scan_project


def test_scanner_models_lwc_template_component_properties_and_events(tmp_path: Path):
    root = tmp_path / "force-app/main/default"
    parent = root / "lwc/invoiceDashboard"
    child = root / "lwc/invoiceLine"
    parent.mkdir(parents=True)
    child.mkdir(parents=True)

    (parent / "invoiceDashboard.js").write_text(
        "import { LightningElement } from 'lwc';\n"
        "export default class InvoiceDashboard extends LightningElement {}\n",
        encoding="utf-8",
    )
    (parent / "invoiceDashboard.html").write_text(
        """<template>
    <c-invoice-line record-id={recordId} record={invoice}
        onselected={handleSelected}></c-invoice-line>
    <lightning-button label="Save" onclick={handleSave}></lightning-button>
    <div onclick={handleContainerClick}></div>
</template>
""",
        encoding="utf-8",
    )
    (child / "invoiceLine.js").write_text(
        """import { api, LightningElement } from 'lwc';
export default class InvoiceLine extends LightningElement {
    @api recordId;
    @api record;
    internalState;
}
""",
        encoding="utf-8",
    )
    (child / "invoiceLine.html").write_text(
        "<template><span>{recordId}</span></template>", encoding="utf-8"
    )

    graph = scan_project(tmp_path)
    edges = [edge for edge in graph.edges if edge.source == "lwc/invoiceDashboard"]
    relations = {(edge.target, edge.relation) for edge in edges}

    assert ("lwc/invoiceLine", "references_component") in relations
    assert ("lwc/invoiceLine", "passes_public_property") in relations
    assert ("lwc/invoiceLine", "handles_child_event") in relations
    assert graph.nodes["lwc/invoiceDashboard"].path == "force-app/main/default/lwc/invoiceDashboard/invoiceDashboard.js"
    property_edges = [
        edge for edge in edges if edge.relation == "passes_public_property"
    ]
    assert any("@api recordId" in edge.evidence for edge in property_edges)
    event_edges = [edge for edge in edges if edge.relation == "handles_child_event"]
    assert any("onselected" in edge.evidence for edge in event_edges)
    assert (
        "platform-component/lightning-button",
        "uses_platform_component",
    ) in relations
    assert (
        "platform-component/lightning-button",
        "handles_platform_event",
    ) in relations
    assert all(edge.line and edge.evidence for edge in edges)
    assert not any("container" in edge.target for edge in edges)


def test_scanner_does_not_guess_unresolved_child_component(tmp_path: Path):
    bundle = tmp_path / "force-app/main/default/lwc/parent"
    bundle.mkdir(parents=True)
    (bundle / "parent.js").write_text(
        "export default class Parent {}", encoding="utf-8"
    )
    (bundle / "parent.html").write_text(
        "<template><c-notInstalled record-id={recordId}></c-notInstalled></template>",
        encoding="utf-8",
    )

    graph = scan_project(tmp_path)
    assert not any(edge.source == "lwc/parent" for edge in graph.edges)



def test_scanner_traces_wire_data_apex_methods_and_dispatched_events(tmp_path: Path):
    root = tmp_path / "force-app/main/default"
    classes = root / "classes"
    parent = root / "lwc/accountBrowser"
    child = root / "lwc/resultList"
    classes.mkdir(parents=True)
    parent.mkdir(parents=True)
    child.mkdir(parents=True)

    (classes / "AccountController.cls").write_text(
        """public with sharing class AccountController {
    @AuraEnabled(cacheable=true)
    public static List<Account> getAccounts(String searchKey) {
        return new List<Account>();
    }
}
""",
        encoding="utf-8",
    )
    (parent / "accountBrowser.js").write_text(
        """import { LightningElement, wire } from 'lwc';
import { getRecord } from 'lightning/uiRecordApi';
import getAccounts from '@salesforce/apex/AccountController.getAccounts';

export default class AccountBrowser extends LightningElement {
    recordId;
    searchKey = 'Acme';

    @wire(getRecord, { recordId: '$recordId', fields: [] })
    record;

    @wire(getAccounts, { searchKey: '$searchKey' })
    wiredAccounts({ data, error }) {}

    handleSelected(event) {}

    search() {
        getAccounts({ searchKey: this.searchKey });
    }
}
""",
        encoding="utf-8",
    )
    (parent / "accountBrowser.html").write_text(
        "<template><c-result-list onselected={handleSelected}></c-result-list></template>",
        encoding="utf-8",
    )
    (child / "resultList.js").write_text(
        """import { LightningElement } from 'lwc';
export default class ResultList extends LightningElement {
    selectRecord() {
        this.dispatchEvent(new CustomEvent('selected', {
            detail: this.recordId
        }));
    }
}
""",
        encoding="utf-8",
    )
    (child / "resultList.html").write_text(
        "<template><span>Results</span></template>",
        encoding="utf-8",
    )

    graph = scan_project(tmp_path)
    method_nodes = [
        node for node in graph.nodes.values()
        if node.kind == "apex_method" and node.name == "AccountController.getAccounts"
    ]
    assert len(method_nodes) == 1
    method_key = method_nodes[0].key

    relations = {
        (edge.source, edge.target, edge.relation)
        for edge in graph.edges
    }
    assert (
        "lwc-wire/accountBrowser.record",
        "platform/lightning/uiRecordApi",
        "wires_data_from",
    ) in relations
    assert (
        "lwc-wire/accountBrowser.record",
        "lwc-property/accountBrowser.recordId",
        "depends_on_reactive_property",
    ) in relations
    assert (
        "lwc-wire/accountBrowser.wiredAccounts",
        method_key,
        "wires_apex_method",
    ) in relations
    assert ("lwc/accountBrowser", method_key, "invokes_apex_method") in relations
    assert (
        "lwc/accountBrowser",
        "lwc/resultList",
        "handles_dispatched_event",
    ) in relations

    event_edges = [
        edge for edge in graph.edges
        if edge.source == "lwc/accountBrowser"
        and edge.relation == "handles_dispatched_event"
    ]
    assert event_edges
    assert "CustomEvent('selected')" in event_edges[0].evidence
    assert all(edge.line and edge.evidence for edge in graph.edges)



def test_scanner_marks_apex_test_classes_from_source_annotations(tmp_path: Path):
    root = tmp_path / "force-app/main/default/classes"
    root.mkdir(parents=True)
    (root / "InvoiceService.cls").write_text(
        "public class InvoiceService { Invoice__c invoice; }",
        encoding="utf-8",
    )
    (root / "InvoiceServiceSpec.cls").write_text(
        """@IsTest
private class InvoiceServiceSpec {
    @IsTest
    static void verifiesInvoiceService() {
        InvoiceService service = new InvoiceService();
    }
}
""",
        encoding="utf-8",
    )
    (root / "ContestManager.cls").write_text(
        "public class ContestManager {}",
        encoding="utf-8",
    )

    graph = scan_project(tmp_path)
    assert graph.nodes["force-app/main/default/classes/InvoiceServiceSpec.cls"].is_test
    assert not graph.nodes["force-app/main/default/classes/InvoiceService.cls"].is_test
    assert not graph.nodes["force-app/main/default/classes/ContestManager.cls"].is_test
