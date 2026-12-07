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
