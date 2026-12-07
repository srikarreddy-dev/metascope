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
