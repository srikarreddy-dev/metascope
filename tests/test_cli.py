import json

from metascope.cli import main


def _write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_impact_cli_uses_baseline_for_deleted_metadata_and_writes_sarif(tmp_path):
    baseline = tmp_path / "baseline"
    current = tmp_path / "current"
    object_path = (
        "force-app/main/default/objects/Order__c/Order__c.object-meta.xml"
    )
    class_path = "force-app/main/default/classes/OrderService.cls"
    test_path = "force-app/main/default/classes/OrderServiceTest.cls"

    _write(
        baseline / object_path,
        "<?xml version='1.0' encoding='UTF-8'?><CustomObject/>",
    )
    _write(
        baseline / class_path,
        "public class OrderService { Order__c record; }",
    )
    _write(
        baseline / test_path,
        "public class OrderServiceTest { OrderService service; }",
    )
    _write(
        current / class_path,
        "public class OrderService { Order__c record; }",
    )
    _write(
        current / test_path,
        "public class OrderServiceTest { OrderService service; }",
    )

    output = tmp_path / "impact.sarif"
    exit_code = main(
        [
            "impact",
            str(current),
            "--baseline-project",
            str(baseline),
            "--changed",
            object_path,
            "--format",
            "sarif",
            "--output",
            str(output),
        ]
    )

    assert exit_code == 0
    payload = json.loads(output.read_text(encoding="utf-8"))
    results = payload["runs"][0]["results"]
    assert any(
        result["properties"].get("impactType") == "direct"
        and result["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
        == class_path
        for result in results
    )
    assert payload["runs"][0]["properties"]["recommendedTests"] == [
        test_path
    ]



def test_cli_emits_test_plan_and_readiness_json(tmp_path):
    project = tmp_path / "project"
    object_path = (
        "force-app/main/default/objects/Account__c/Account__c.object-meta.xml"
    )
    classes = project / "force-app/main/default/classes"
    _write(
        project / object_path,
        "<?xml version='1.0' encoding='UTF-8'?><CustomObject/>",
    )
    _write(
        classes / "AccountService.cls",
        "public class AccountService { Account__c record; }",
    )
    _write(
        classes / "AccountServiceSpec.cls",
        """@IsTest
private class AccountServiceSpec {
    @IsTest static void verifiesService() {
        AccountService service = new AccountService();
    }
}
""",
    )

    test_plan = tmp_path / "test-plan.md"
    assert main(
        [
            "impact",
            str(project),
            "--changed",
            object_path,
            "--format",
            "test-plan",
            "--output",
            str(test_plan),
        ]
    ) == 0
    plan_content = test_plan.read_text(encoding="utf-8")
    assert "AccountServiceSpec" in plan_content
    assert "AccountServiceSpec` -> `AccountService` -> `Account__c" in plan_content

    readiness_file = tmp_path / "readiness.json"
    assert main(
        [
            "impact",
            str(project),
            "--changed",
            object_path,
            "--format",
            "readiness-json",
            "--output",
            str(readiness_file),
        ]
    ) == 0
    readiness = json.loads(readiness_file.read_text(encoding="utf-8"))
    assert readiness["approved"] is False
    assert readiness["status"] == "validation_required"
