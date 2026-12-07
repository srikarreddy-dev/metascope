from metascope.lwc import (
    extract_lwc_api_members,
    extract_lwc_event_dispatches,
    extract_lwc_import_bindings,
    extract_lwc_imports,
    extract_lwc_methods,
    extract_lwc_wires,
)


def test_extracts_apex_component_and_platform_imports():
    source = """import { getRecord } from 'lightning/uiRecordApi';
import getInvoices from '@salesforce/apex/InvoiceController.getInvoices';
import child from 'c/invoiceLine';
import label from '@salesforce/label/c.Invoice_Title';
"""
    imports = extract_lwc_imports(source)
    assert [(item.specifier, item.line) for item in imports] == [
        ("lightning/uiRecordApi", 1),
        ("@salesforce/apex/InvoiceController.getInvoices", 2),
        ("c/invoiceLine", 3),
        ("@salesforce/label/c.Invoice_Title", 4),
    ]


def test_ignores_comments_strings_and_dynamic_imports():
    source = """// import fake from 'c/fake';
const note = "import fake from 'c/fake'";
import('c/dynamic');
/* import fake from 'c/fake'; */
import real from 'c/real';
"""
    imports = extract_lwc_imports(source)
    assert [item.specifier for item in imports] == ["c/real"]


def test_handles_multiline_and_side_effect_imports():
    source = """import {
  getRecord
} from
  'lightning/uiRecordApi'
import 'c/registerStyles';
"""
    imports = extract_lwc_imports(source)
    assert [item.specifier for item in imports] == [
        "lightning/uiRecordApi", "c/registerStyles"
    ]


def test_extracts_public_api_fields_and_accessors():
    source = """import { api, LightningElement } from 'lwc';
export default class InvoiceLine extends LightningElement {
    @api recordId;
    @api
    get selectedRecord() { return this._selectedRecord; }
    @api set selectedRecord(value) { this._selectedRecord = value; }
    @track internalState;
    // @api fakeFromComment;
    const note = "@api fakeFromString";
}
"""
    members = extract_lwc_api_members(source)
    assert [(item.name, item.line) for item in members] == [
        ("recordId", 3),
        ("selectedRecord", 5),
    ]



def test_extracts_default_and_aliased_named_import_bindings():
    source = """import getAccounts from '@salesforce/apex/AccountController.getAccounts';
import { getRecord as fetchRecord, wire } from 'lightning/uiRecordApi';
"""
    bindings = extract_lwc_import_bindings(source)
    assert [
        (item.local_name, item.imported_name, item.specifier)
        for item in bindings
    ] == [
        ("getAccounts", "default", "@salesforce/apex/AccountController.getAccounts"),
        ("fetchRecord", "getRecord", "lightning/uiRecordApi"),
        ("wire", "wire", "lightning/uiRecordApi"),
    ]


def test_extracts_wire_adapters_and_reactive_parameters():
    source = """import { wire } from 'lwc';
@wire(fetchRecord, { recordId: '$recordId', fields: '$fields' })
record;
@wire(getAccounts, { searchKey: '$searchKey' })
wiredAccounts({ data, error }) {}
"""
    wires = extract_lwc_wires(source)
    assert [
        (wire.adapter, wire.property_name, wire.reactive_parameters, wire.is_method)
        for wire in wires
    ] == [
        ("fetchRecord", "record", ("recordId", "fields"), False),
        ("getAccounts", "wiredAccounts", ("searchKey",), True),
    ]


def test_extracts_lwc_methods_and_custom_event_dispatches():
    source = """export default class ResultList extends LightningElement {
    @api recordId;
    handleSelected(event) {}
    selectRecord() {
        this.dispatchEvent(new CustomEvent('selected', {
            detail: this.recordId
        }));
    }
}
"""
    methods = extract_lwc_methods(source)
    events = extract_lwc_event_dispatches(source)
    assert {"handleSelected", "selectRecord"} <= methods
    assert [(event.name, event.line) for event in events] == [("selected", 5)]
