"""Human-readable reports for MetaScope analysis."""

from __future__ import annotations

from .models import DependencyGraph, ImpactReport


def impact_markdown(report: ImpactReport, graph: DependencyGraph) -> str:
    def describe(keys: tuple[str, ...]) -> list[str]:
        return [
            f"- `{graph.nodes[key].name}` — `{graph.nodes[key].kind}` (`{key}`)"
            for key in keys
        ]

    lines = [
        "# MetaScope change-impact report",
        "",
        f"**Estimated risk: {report.risk.upper()}**",
        "",
        (
            "> This is a static, name-based estimate—not a deployment approval. "
            "Review each evidence line and validate with Salesforce tests."
        ),
        "",
        "## Changed metadata",
        "",
    ]
    lines.extend(describe(report.changed) or ["- No changed metadata matched the scan."])
    lines.extend(["", "## Direct dependents", ""])
    lines.extend(describe(report.direct_dependents) or ["- None detected."])
    lines.extend(["", "## Transitive dependents", ""])
    lines.extend(describe(report.transitive_dependents) or ["- None detected."])
    lines.extend(["", "## Suggested Apex tests", ""])
    lines.extend(describe(report.recommended_tests) or ["- No test classes were identified by naming convention."])
    lines.extend(["", "## Risk rationale", ""])
    lines.extend(f"- {reason}" for reason in report.risk_reasons)
    if report.unknown_paths:
        lines.extend(["", "## Unmapped paths", ""])
        lines.extend(f"- `{path}`" for path in report.unknown_paths)
    lines.append("")
    return "\n".join(lines)
