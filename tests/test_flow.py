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
    assert ("Invoice__c.Status__c", "references_data_model") in observed
    assert ("Invoice__c.Customer_Name__c", "references_data_model") in observed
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



def test_typed_formula_and_resource_fields_ignore_strings_and_relationship_chains():
    source = """<Flow>
    <start><object>Invoice__c</object></start>
    <variables><name>customer</name><objectType>Customer__c</objectType></variables>
    <recordLookups><name>lookup</name><object>Invoice__c</object></recordLookups>
    <formulas><expression>IF({!$Record.Status__c} = "customer.Fake__c",
       {!customer.Name}, {!$Record__Prior.Amount__c})</expression></formulas>
    <formulas><expression>{!customer.Relation__r.Hidden__c}</expression></formulas>
    <assignments><elementReference>lookup.Amount__c</elementReference></assignments>
    <assignments><elementReference>unknown.Secret__c</elementReference></assignments>
    </Flow>"""
    names = {ref.name for ref in extract_flow_references(source)}
    assert names == {
        "Invoice__c", "Customer__c", "Invoice__c.Status__c",
        "Customer__c.Name", "Invoice__c.Amount__c",
    }


def test_duplicate_resource_types_are_not_guessed():
    source = """<Flow>
    <variables><name>r</name><objectType>A__c</objectType></variables>
    <variables><name>r</name><objectType>B__c</objectType></variables>
    <formulas><expression>{!r.Value__c}</expression></formulas>
    </Flow>"""
    assert {ref.name for ref in extract_flow_references(source)} == {"A__c", "B__c"}
