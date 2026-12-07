from metascope.lwc import extract_lwc_imports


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
