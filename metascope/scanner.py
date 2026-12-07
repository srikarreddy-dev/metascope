"""Salesforce DX source discovery and dependency reference extraction.

Apex references are extracted from lexical code identifiers (excluding
comments and quoted strings), Flow references from recognized XML structures,
and other metadata references conservatively by name. Findings include source
evidence for human review.
"""
from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

from .apex import tokenize_apex
from .flow import extract_flow_references
from .lwc import extract_lwc_api_members, extract_lwc_imports
from .lwc_template import extract_lwc_template_components
from .models import DependencyEdge, DependencyGraph, MetadataNode

_METADATA_SUFFIXES = {
    ".cls": "apex_class",
    ".trigger": "apex_trigger",
    ".flow-meta.xml": "flow",
    ".object-meta.xml": "custom_object",
    ".field-meta.xml": "custom_field",
    ".permissionset-meta.xml": "permission_set",
    ".profile-meta.xml": "profile",
    ".tab-meta.xml": "custom_tab",
    ".labels-meta.xml": "labels",
}


def _metadata_identity(path: Path, relative: Path) -> tuple[str, str] | None:
    rel_parts = relative.parts
    filename = path.name
    for suffix, kind in _METADATA_SUFFIXES.items():
        if filename.endswith(suffix):
            name = filename[: -len(suffix)]
            if kind == "custom_field" and len(rel_parts) >= 4:
                name = f"{rel_parts[-3]}.{name}"
            return name, kind
    if "lwc" in rel_parts:
        index = rel_parts.index("lwc")
        if len(rel_parts) > index + 1 and path.suffix.lower() in {".js", ".html", ".css"}:
            component = rel_parts[index + 1]
            if path.name in {f"{component}.js", f"{component}.html", f"{component}.css"}:
                return component, "lwc"
    return None


def _candidate_files(root: Path) -> list[Path]:
    ignored = {".git", ".sf", ".sfdx", "node_modules", ".venv", "venv", "__pycache__"}
    files: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file() or any(part in ignored for part in path.parts):
            continue
        if path.stat().st_size > 2_000_000:
            continue
        if _metadata_identity(path, path.relative_to(root)):
            files.append(path)
    return sorted(files)


def _evidence_for(text: str, name: str) -> tuple[int, str] | None:
    pattern = re.compile(rf"(?<![A-Za-z0-9_$]){re.escape(name)}(?![A-Za-z0-9_$])")
    for line_number, line in enumerate(text.splitlines(), start=1):
        if pattern.search(line):
            excerpt = line.strip()
            if len(excerpt) > 180:
                excerpt = excerpt[:177] + "..."
            return line_number, excerpt
    return None


def _relation(source_kind: str, target_kind: str) -> str:
    if target_kind == "apex_class" and source_kind in {"flow", "apex_trigger", "apex_class"}:
        return "invokes_apex"
    if target_kind in {"custom_object", "custom_field"}:
        return "references_data_model"
    if target_kind == "flow":
        return "references_flow"
    if target_kind == "lwc":
        return "references_component"
    return "references_metadata"


def _resolve_targets(
    name: str,
    names_to_keys: dict[str, set[str]],
    alias_to_keys: dict[str, set[str]],
) -> set[str]:
    exact = names_to_keys.get(name)
    if exact:
        return exact
    aliases = alias_to_keys.get(name.rsplit(".", 1)[-1], set())
    return aliases if len(aliases) == 1 else set()


def _line_excerpt(text: str, line_number: int) -> str:
    lines = text.splitlines()
    if 1 <= line_number <= len(lines):
        excerpt = lines[line_number - 1].strip()
        return excerpt if len(excerpt) <= 180 else excerpt[:177] + "..."
    return ""


def scan_project(project_dir: str | Path) -> DependencyGraph:
    """Scan a Salesforce DX source tree and construct a dependency graph."""
    root = Path(project_dir).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise NotADirectoryError(f"Salesforce project directory does not exist: {root}")

    graph = DependencyGraph()
    sources: dict[str, str] = {}
    lwc_javascript: dict[str, str] = {}
    lwc_templates: dict[str, str] = {}
    names_to_keys: dict[str, set[str]] = defaultdict(set)

    for path in _candidate_files(root):
        relative = path.relative_to(root)
        identity = _metadata_identity(path, relative)
        if identity is None:
            continue
        name, kind = identity
        key = f"lwc/{name}" if kind == "lwc" else relative.as_posix()
        graph.add_node(MetadataNode(key=key, name=name, kind=kind, path=key))
        names_to_keys[name].add(key)
        try:
            file_text = path.read_text(encoding="utf-8", errors="replace")
            if kind == "lwc":
                if path.name == f"{name}.js":
                    lwc_javascript[key] = file_text
                elif path.name == f"{name}.html":
                    lwc_templates[key] = file_text
            sources[key] = (
                sources[key] + "\n" + file_text if key in sources else file_text
            )
        except OSError:
            continue

    alias_to_keys: dict[str, set[str]] = defaultdict(set)
    for name, keys in names_to_keys.items():
        alias_to_keys[name.rsplit(".", 1)[-1]].update(keys)

    for source_key, text in sources.items():
        source_node = graph.nodes[source_key]

        if source_node.kind in {"apex_class", "apex_trigger"}:
            seen: set[str] = set()
            for token in tokenize_apex(text):
                for target_key in _resolve_targets(token.value, names_to_keys, alias_to_keys):
                    if target_key == source_key or target_key in seen:
                        continue
                    target_node = graph.nodes[target_key]
                    graph.add_edge(DependencyEdge(
                        source=source_key,
                        target=target_key,
                        relation=_relation(source_node.kind, target_node.kind),
                        evidence=_line_excerpt(text, token.line),
                        line=token.line,
                    ))
                    seen.add(target_key)
            continue

        if source_node.kind == "flow":
            seen_flow: set[tuple[str, str]] = set()
            for reference in extract_flow_references(text):
                for target_key in _resolve_targets(
                    reference.name, names_to_keys, alias_to_keys
                ):
                    identity = (target_key, reference.relation)
                    if target_key == source_key or identity in seen_flow:
                        continue
                    graph.add_edge(DependencyEdge(
                        source=source_key,
                        target=target_key,
                        relation=reference.relation,
                        evidence=reference.evidence,
                        line=reference.line,
                    ))
                    seen_flow.add(identity)
            continue

        if source_node.kind == "lwc":
            javascript = lwc_javascript.get(source_key, "")
            template = lwc_templates.get(source_key, "")
            public_members = {
                member.name for member in extract_lwc_api_members(javascript)
            }
            for reference in extract_lwc_imports(javascript):
                specifier = reference.specifier
                targets: set[str] = set()
                relation = "imports_platform_module"
                if specifier.startswith("@salesforce/apex/"):
                    apex_target = specifier.removeprefix("@salesforce/apex/").split(".", 1)[0]
                    targets = names_to_keys.get(apex_target, set())
                    relation = "invokes_apex"
                elif specifier.startswith("c/"):
                    component_target = specifier.removeprefix("c/")
                    targets = names_to_keys.get(component_target, set())
                    relation = "references_component"
                elif specifier.startswith("@salesforce/schema/"):
                    schema_target = specifier.removeprefix("@salesforce/schema/")
                    schema_parts = schema_target.split(".")
                    if schema_parts:
                        targets.update(names_to_keys.get(schema_parts[0], set()))
                    if len(schema_parts) > 1:
                        targets.update(_resolve_targets(
                            ".".join(schema_parts[:2]), names_to_keys, alias_to_keys
                        ))
                    relation = "references_data_model"
                if targets:
                    for target_key in targets:
                        if target_key == source_key:
                            continue
                        graph.add_edge(DependencyEdge(
                            source=source_key,
                            target=target_key,
                            relation=relation,
                            evidence=_line_excerpt(javascript, reference.line),
                            line=reference.line,
                        ))
                elif relation == "imports_platform_module":
                    external_key = f"platform/{specifier}"
                    graph.add_node(MetadataNode(
                        key=external_key,
                        name=specifier,
                        kind="platform_module",
                        path=specifier,
                    ))
                    graph.add_edge(DependencyEdge(
                        source=source_key,
                        target=external_key,
                        relation=relation,
                        evidence=_line_excerpt(javascript, reference.line),
                        line=reference.line,
                    ))

            for component in extract_lwc_template_components(template):
                if component.namespace == "c":
                    target_key = f"lwc/{component.bundle_name}"
                    if target_key not in graph.nodes:
                        continue
                    graph.add_edge(DependencyEdge(
                        source=source_key,
                        target=target_key,
                        relation="references_component",
                        evidence=_line_excerpt(template, component.line),
                        line=component.line,
                    ))
                    child_public_members = {
                        member.name
                        for member in extract_lwc_api_members(
                            lwc_javascript.get(target_key, "")
                        )
                    }
                    for attribute_name, _ in component.attributes:
                        if (
                            attribute_name.startswith("on")
                            and len(attribute_name) > 2
                        ):
                            continue
                        if (
                            attribute_name in {"key", "slot", "class", "style"}
                            or attribute_name.startswith(
                                ("data-", "aria-", "if:", "for:", "iterator:", "lwc:")
                            )
                        ):
                            continue
                        attribute_parts = attribute_name.split("-")
                        property_name = attribute_parts[0] + "".join(
                            part[:1].upper() + part[1:]
                            for part in attribute_parts[1:]
                        )
                        if property_name in child_public_members:
                            graph.add_edge(DependencyEdge(
                                source=source_key,
                                target=target_key,
                                relation="passes_public_property",
                                evidence=_line_excerpt(template, component.line),
                                line=component.line,
                            ))
                    event_relation = "handles_child_event"
                else:
                    target_key = f"platform-component/{component.tag}"
                    graph.add_node(MetadataNode(
                        key=target_key,
                        name=component.tag,
                        kind="platform_component",
                        path=component.tag,
                    ))
                    graph.add_edge(DependencyEdge(
                        source=source_key,
                        target=target_key,
                        relation="uses_platform_component",
                        evidence=_line_excerpt(template, component.line),
                        line=component.line,
                    ))
                    event_relation = "handles_platform_event"

                for attribute_name, attribute_value in component.attributes:
                    if (
                        attribute_name.startswith("on")
                        and len(attribute_name) > 2
                        and attribute_value is not None
                    ):
                        graph.add_edge(DependencyEdge(
                            source=source_key,
                            target=target_key,
                            relation=event_relation,
                            evidence=_line_excerpt(template, component.line),
                            line=component.line,
                        ))
            continue

        for target_name, target_keys in names_to_keys.items():
            evidence = _evidence_for(text, target_name)
            candidates = target_keys
            if evidence is None:
                alias = target_name.rsplit(".", 1)[-1]
                if len(alias_to_keys[alias]) == 1:
                    evidence = _evidence_for(text, alias)
                    candidates = alias_to_keys[alias]
            if evidence is None:
                continue
            line_number, excerpt = evidence
            for target_key in candidates:
                if source_key == target_key:
                    continue
                target_node = graph.nodes[target_key]
                graph.add_edge(DependencyEdge(
                    source=source_key,
                    target=target_key,
                    relation=_relation(source_node.kind, target_node.kind),
                    evidence=excerpt,
                    line=line_number,
                ))
    return graph
