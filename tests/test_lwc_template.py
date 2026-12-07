from metascope.lwc_template import extract_lwc_template_components


def test_extracts_custom_and_lightning_components_with_attributes():
    source = """<template>
    <c-invoice-line
        record-id={recordId}
        onselected={handleSelected}>
    </c-invoice-line>
    <lightning-button label="Save" onclick={handleSave}></lightning-button>
    <div class="container"><span>Ignored</span></div>
</template>
"""
    components = extract_lwc_template_components(source)
    assert [(item.tag, item.namespace, item.bundle_name, item.line) for item in components] == [
        ("c-invoice-line", "c", "invoiceLine", 2),
        ("lightning-button", "lightning", None, 6),
    ]
    assert components[0].attributes == (
        ("record-id", "{recordId}"),
        ("onselected", "{handleSelected}"),
    )
    assert "record-id" in components[0].evidence
    assert "onselected" in components[0].evidence
    assert ("onclick", "{handleSave}") in components[1].attributes


def test_handles_self_closing_component_tags():
    components = extract_lwc_template_components(
        "<template><c-status-pill value={status}/></template>"
    )
    assert len(components) == 1
    assert components[0].bundle_name == "statusPill"
