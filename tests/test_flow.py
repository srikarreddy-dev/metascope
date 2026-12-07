from metascope.flow import extract_flow_references


def test_flow_extractor_finds_apex_actions_subflows_objects_and_fields():
    source = """<?xml version="1.0" encoding="UTF-8"?>
<Flow xmlns="http://soap.sforce.com/2006/04/metadata">
    <actionCalls>
        <actionName>InvoiceService</actionName>
        <actionType>apex</actionType>
    </actionCalls>
    <recordLookups>
        <object>Invoice__c</object>
        <filters>
            <field>Status__c</field>
        </filters>
        <queriedFields>Customer_Name__c</queriedFields>
    </recordLookups>
    <subflows>
        <flowName>Invoice_Child</flowName>
    </subflows>
</Flow>
"""
    references = extract_flow_references(source)
    observed = {(item.name, item.relation) for item in references}

    assert ("InvoiceService", "invokes_apex") in observed
    assert ("Invoice__c", "references_data_model") in observed
    assert ("Status__c", "references_data_model") in observed
    assert ("Customer_Name__c", "references_data_model") in observed
    assert ("Invoice_Child", "references_flow") in observed
    assert all(item.line > 0 and item.evidence for item in references)


def test_flow_extractor_handles_namespaces_and_malformed_xml():
    source = """<m:Flow xmlns:m="urn:salesforce">
  <m:subflows><m:flowName>Invoice_Child</m:flowName></m:subflows>
</m:Flow>"""
    references = extract_flow_references(source)

    assert len(references) == 1
    assert references[0].name == "Invoice_Child"
    assert extract_flow_references("<Flow><broken></Flow>") == []


def test_flow_extractor_does_not_treat_non_apex_action_as_apex_class():
    source = """<Flow>
  <actionCalls>
    <actionName>SomeExternalAction</actionName>
    <actionType>emailAlert</actionType>
  </actionCalls>
</Flow>"""
    assert extract_flow_references(source) == []
