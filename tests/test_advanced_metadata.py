"""Integration regressions for scoped metadata and module resolution."""

from pathlib import Path

from metascope.analyzer import analyze_impact
from metascope.lwc import extract_lwc_reexports
from metascope.scanner import scan_project


def write(root: Path, name: str, content: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_formula_impact_selects_only_the_owning_field(tmp_path):
    for obj in ("Invoice__c", "Customer__c"):
        write(tmp_path, f"objects/{obj}/{obj}.object-meta.xml", "<CustomObject/>")
        write(tmp_path, f"objects/{obj}/fields/Status__c.field-meta.xml", "<CustomField/>")
    flow = "flows/Review.flow-meta.xml"
    write(tmp_path, flow, """<Flow>
    <start><object>Invoice__c</object></start>
    <formulas><expression>{!$Record.Status__c}</expression></formulas>
    <recordLookups><object>Invoice__c</object><filters><field>Missing__c</field></filters>
    </recordLookups></Flow>""")
    write(tmp_path, "objects/Customer__c/fields/Missing__c.field-meta.xml", "<CustomField/>")
    graph = scan_project(tmp_path)
    targets = {edge.target for edge in graph.edges if edge.source == flow}
    invoice = "objects/Invoice__c/fields/Status__c.field-meta.xml"
    customer = "objects/Customer__c/fields/Status__c.field-meta.xml"
    assert invoice in targets
    assert customer not in targets
    assert not any("Missing__c" in key for key in targets)
    assert flow in analyze_impact(graph, [invoice]).direct_dependents
    assert flow not in analyze_impact(graph, [customer]).direct_dependents


def test_namespaced_imports_resolve_only_declared_local_namespace(tmp_path):
    write(tmp_path, "sfdx-project.json", '{"namespace":"acme"}')
    controller = "classes/InvoiceController.cls"
    write(tmp_path, controller, """public class InvoiceController {
    @AuraEnabled public static void run() {}
    }""")
    field = "objects/Invoice__c/fields/Status__c.field-meta.xml"
    write(tmp_path, field, "<CustomField/>")
    write(tmp_path, "objects/Invoice__c/Invoice__c.object-meta.xml", "<CustomObject/>")
    write(tmp_path, "lwc/local/local.js", """
    import run from '@salesforce/apex/acme.InvoiceController.run';
    import status from '@salesforce/schema/acme__Invoice__c.acme__Status__c';
    export default class Local { save() { run(); } }
    """)
    write(tmp_path, "lwc/foreign/foreign.js", """
    import run from '@salesforce/apex/other.InvoiceController.run';
    import status from '@salesforce/schema/other__Invoice__c.other__Status__c';
    export default class Foreign { save() { run(); } }
    """)
    graph = scan_project(tmp_path)
    local = {edge.target for edge in graph.edges if edge.source == "lwc/local"}
    foreign = {edge.target for edge in graph.edges if edge.source == "lwc/foreign"}
    assert controller in local
    assert field in local
    assert f"apex-method/{controller}#run" in local
    assert not foreign


def test_apex_case_insensitive_resolution_rejects_duplicate_classes(tmp_path):
    write(tmp_path, "classes/InvoiceService.cls", "public class InvoiceService {}")
    write(tmp_path, "classes/Caller.cls", "public class Caller { invoiceservice service; }")
    graph = scan_project(tmp_path)
    assert any(
        edge.source == "classes/Caller.cls" and edge.target == "classes/InvoiceService.cls"
        for edge in graph.edges
    )
    write(tmp_path, "other/classes/InvoiceService.cls", "public class InvoiceService {}")
    graph = scan_project(tmp_path)
    assert not any(edge.source == "classes/Caller.cls" for edge in graph.edges)


def test_flow_action_resolves_class_not_unrelated_same_name_metadata(tmp_path):
    write(tmp_path, "sfdx-project.json", '{"namespace":"acme"}')
    write(tmp_path, "classes/Run.cls", "public class Run {}")
    write(tmp_path, "flows/Run.flow-meta.xml", "<Flow/>")
    write(tmp_path, "flows/Caller.flow-meta.xml", """<Flow>
    <actionCalls><actionType>apex</actionType><actionName>acme.Run</actionName></actionCalls>
    <actionCalls><actionType>apex</actionType><actionName>foreign.Run</actionName></actionCalls>
    </Flow>""")
    graph = scan_project(tmp_path)
    targets = {edge.target for edge in graph.edges if edge.source == "flows/Caller.flow-meta.xml"}
    assert targets == {"classes/Run.cls"}


def test_static_reexports_and_transitive_impact(tmp_path):
    source = """// export * from 'c/fake';
    export * from 'c/core';
    export { value as renamed } from 'c/helpers';
    export * as util from 'c/utils';
    export { local };
    export default class Example {}
    """
    assert [ref.specifier for ref in extract_lwc_reexports(source)] == [
        "c/core", "c/helpers", "c/utils",
    ]
    write(tmp_path, "lwc/core/core.js", "export const value = 1;")
    write(tmp_path, "lwc/barrel/barrel.js", "export { value } from 'c/core';")
    write(tmp_path, "lwc/view/view.js", "import { value } from 'c/barrel';")
    graph = scan_project(tmp_path)
    assert any(
        edge.source == "lwc/barrel" and edge.target == "lwc/core"
        and edge.relation == "reexports_component"
        for edge in graph.edges
    )
    impact = analyze_impact(graph, ["lwc/core/core.js"])
    assert impact.direct_dependents == ("lwc/barrel",)
    assert impact.transitive_dependents == ("lwc/view",)
