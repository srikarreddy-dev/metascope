"""Salesforce DX source discovery and dependency reference extraction.

Apex references are extracted from lexical code identifiers (excluding
comments and quoted strings), Flow references from recognized XML structures,
and other metadata references conservatively by name. Findings include source
evidence for human review.
"""
from __future__ import annotations

import json
import os
import re
from collections import defaultdict
from pathlib import Path

from .apex import extract_aura_enabled_methods, is_apex_test_class, tokenize_apex
from .flow import extract_flow_references
from .lwc import (
    extract_lwc_api_members,
    extract_lwc_calls,
    extract_lwc_event_dispatches,
    extract_lwc_import_bindings,
    extract_lwc_imports,
    extract_lwc_methods,
    extract_lwc_reexports,
    extract_lwc_wires,
)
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


def _candidate_files(root: Path, *, strict: bool = False) -> list[Path]:
    ignored = {".git", ".sf", ".sfdx", "node_modules", ".venv", "venv", "__pycache__"}
    files: list[Path] = []
    def walk_error(error: OSError) -> None:
        if strict:
            raise error

    for directory, dirs, filenames in os.walk(root, followlinks=False, onerror=walk_error):
        parent = Path(directory)
        if strict and any(name not in ignored and (parent / name).is_symlink() for name in dirs):
            raise ValueError("symbolic directory in strict scan")
        dirs[:] = sorted(
            name for name in dirs
            if name not in ignored and not (parent / name).is_symlink()
        )
        for filename in sorted(filenames):
            path = parent / filename
            if not _metadata_identity(path, path.relative_to(root)):
                continue
            try:
                if not path.is_symlink() and path.is_file() and path.stat().st_size <= 2_000_000:
                    files.append(path)
                    if strict and len(files) > 10000:
                        raise ValueError("strict scan file count limit")
                elif strict:
                    raise ValueError(f"unsupported metadata file: {path.relative_to(root)}")
            except OSError:
                if strict:
                    raise
                continue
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


def _project_namespace(root: Path) -> str:
    """Read the explicitly declared local DX namespace, if present."""
    config_path = root / "sfdx-project.json"
    try:
        if config_path.is_symlink() or not config_path.is_file():
            return ""
        if config_path.stat().st_size > 2_000_000:
            return ""
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    value = config.get("namespace") if isinstance(config, dict) else None
    return value if isinstance(value, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", value) else ""


def _local_apex_import(specifier: str, namespace: str) -> tuple[str, str] | None:
    parts = specifier.removeprefix("@salesforce/apex/").split(".")
    if len(parts) == 3 and namespace and parts[0] == namespace:
        parts = parts[1:]
    if len(parts) == 2 and all(parts):
        return parts[0], parts[1]
    return None


def _line_excerpt(text: str, line_number: int) -> str:
    lines = text.splitlines()
    if 1 <= line_number <= len(lines):
        excerpt = lines[line_number - 1].strip()
        return excerpt if len(excerpt) <= 180 else excerpt[:177] + "..."
    return ""


def scan_project(project_dir: str | Path, *, strict: bool = False) -> DependencyGraph:
    """Scan a Salesforce DX source tree and construct a dependency graph."""
    root = Path(project_dir).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise NotADirectoryError(f"Salesforce project directory does not exist: {root}")

    namespace = _project_namespace(root)
    graph = DependencyGraph()
    sources: dict[str, str] = {}
    lwc_javascript: dict[str, str] = {}
    lwc_templates: dict[str, str] = {}
    lwc_bundle_dirs: dict[str, Path] = {}
    names_to_keys: dict[str, set[str]] = defaultdict(set)

    total_bytes = 0
    for path in _candidate_files(root, strict=strict):
        relative = path.relative_to(root)
        identity = _metadata_identity(path, relative)
        if identity is None:
            continue
        name, kind = identity
        key = f"lwc/{name}" if kind == "lwc" else relative.as_posix()
        if kind == "lwc":
            previous = lwc_bundle_dirs.setdefault(key, relative.parent)
            if previous != relative.parent:
                raise ValueError(f"Duplicate LWC bundle {name}: {previous} and {relative.parent}")
        node_path = (
            (relative.parent / f"{name}.js").as_posix()
            if kind == "lwc"
            else key
        )
        try:
            if strict:
                with path.open("rb") as stream:
                    raw = stream.read(2_000_001)
                total_bytes += len(raw)
                if len(raw) > 2_000_000 or total_bytes > 64 * 1024 * 1024:
                    raise ValueError("strict scan byte limit")
                file_text = raw.decode("utf-8")
            else:
                file_text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            if strict:
                raise
            file_text = None

        graph.add_node(
            MetadataNode(
                key=key,
                name=name,
                kind=kind,
                path=node_path,
                is_test=(
                    kind == "apex_class"
                    and file_text is not None
                    and is_apex_test_class(file_text)
                ),
            )
        )
        names_to_keys[name].add(key)
        if file_text is None:
            continue
        if kind == "lwc":
            if path.name == f"{name}.js":
                lwc_javascript[key] = file_text
            elif path.name == f"{name}.html":
                lwc_templates[key] = file_text
        sources[key] = (
            sources[key] + "\n" + file_text if key in sources else file_text
        )

    alias_to_keys: dict[str, set[str]] = defaultdict(set)
    for name, keys in names_to_keys.items():
        alias_to_keys[name.rsplit(".", 1)[-1]].update(keys)

    folded_names: dict[str, set[str]] = defaultdict(set)
    folded_aliases: dict[str, set[str]] = defaultdict(set)
    for name, keys in names_to_keys.items():
        folded_names[name.casefold()].update(keys)
    for name, keys in alias_to_keys.items():
        folded_aliases[name.casefold()].update(keys)

    def resolve(
        name: str,
        kinds: set[str],
        *,
        case_insensitive: bool = False,
        aliases: bool = False,
        schema: bool = False,
    ) -> set[str]:
        """Resolve a unique, type-compatible symbol without foreign namespace guesses."""
        names = folded_names if case_insensitive else names_to_keys
        alias_index = folded_aliases if case_insensitive else alias_to_keys

        def compatible(index: dict[str, set[str]], candidate: str) -> set[str]:
            key = candidate.casefold() if case_insensitive else candidate
            return {item for item in index.get(key, set()) if graph.nodes[item].kind in kinds}

        candidates = compatible(names, name)
        if not candidates and schema and namespace:
            prefix = namespace + "__"
            # Strip only the declared local prefix on custom API-name segments.
            local = ".".join(
                part.removeprefix(prefix) if part.count("__") >= 2 else part
                for part in name.split(".")
            )
            candidates = compatible(names, local)
        if not candidates and aliases and "." not in name:
            candidates = compatible(alias_index, name)
            if not candidates and schema and namespace and name.count("__") >= 2:
                candidates = compatible(alias_index, name.removeprefix(namespace + "__"))
        return candidates if len(candidates) == 1 else set()

    apex_kinds = {"apex_class", "apex_trigger", "custom_object", "custom_field"}

    def flow_targets(name: str, relation: str) -> set[str]:
        if relation == "invokes_apex":
            if namespace and name.startswith(namespace + "."):
                name = name[len(namespace) + 1:]
            return resolve(name, {"apex_class"})
        if relation == "references_flow":
            return resolve(name, {"flow"})
        return resolve(name, {"custom_object", "custom_field"}, aliases=True, schema=True)

    def apex_import_targets(specifier: str) -> tuple[set[str], str]:
        target = _local_apex_import(specifier, namespace)
        if target is None:
            return set(), ""
        name, method = target
        return resolve(name, {"apex_class"}), method

    lwc_public_members = {
        key: {member.name for member in extract_lwc_api_members(javascript)}
        for key, javascript in lwc_javascript.items()
    }
    lwc_methods = {
        key: extract_lwc_methods(javascript)
        for key, javascript in lwc_javascript.items()
    }

    apex_method_keys: dict[tuple[str, str], list[str]] = defaultdict(list)
    for class_key, class_text in sources.items():
        class_node = graph.nodes[class_key]
        if class_node.kind != "apex_class":
            continue
        for method in extract_aura_enabled_methods(class_text):
            method_key = f"apex-method/{class_key}#{method.name}"
            method_name = f"{class_node.name}.{method.name}"
            graph.add_node(MetadataNode(
                key=method_key,
                name=method_name,
                kind="apex_method",
                path=f"{class_node.path}#{method.name}",
            ))
            graph.add_edge(DependencyEdge(
                source=method_key,
                target=class_key,
                relation="declared_in_class",
                evidence=f"@AuraEnabled {method.name}",
                line=method.line,
            ))
            apex_method_keys[(class_key, method.name)].append(method_key)

    for source_key, text in sources.items():
        source_node = graph.nodes[source_key]

        if source_node.kind in {"apex_class", "apex_trigger"}:
            seen: set[str] = set()
            for token in tokenize_apex(text):
                for target_key in resolve(
                    token.value, apex_kinds, case_insensitive=True, aliases=True, schema=True
                ):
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
                for target_key in flow_targets(reference.name, reference.relation):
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
            import_bindings = extract_lwc_import_bindings(javascript)
            bindings_by_local = {binding.local_name: binding for binding in import_bindings}
            called_identifiers = extract_lwc_calls(javascript)
            wires = extract_lwc_wires(javascript)

            module_references = [
                (reference, False) for reference in extract_lwc_imports(javascript)
            ] + [
                (reference, True) for reference in extract_lwc_reexports(javascript)
            ]
            for reference, is_reexport in module_references:
                specifier = reference.specifier
                targets: set[str] = set()
                relation = "imports_platform_module"
                if specifier.startswith("@salesforce/apex/"):
                    targets, _ = apex_import_targets(specifier)
                    relation = "invokes_apex"
                elif specifier.startswith("c/") or (
                    namespace and specifier.startswith(namespace + "/")
                ):
                    component_target = specifier.split("/", 1)[1]
                    targets = resolve(component_target, {"lwc"})
                    relation = "reexports_component" if is_reexport else "references_component"
                elif specifier.startswith("@salesforce/schema/"):
                    schema_target = specifier.removeprefix("@salesforce/schema/")
                    schema_parts = schema_target.split(".")
                    if schema_parts:
                        targets.update(resolve(schema_parts[0], {"custom_object"}, schema=True))
                    if len(schema_parts) == 2:
                        targets.update(resolve(schema_target, {"custom_field"}, schema=True))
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

            for binding in import_bindings:
                if not binding.specifier.startswith("@salesforce/apex/"):
                    continue
                if binding.local_name not in called_identifiers:
                    continue
                class_targets, method_name = apex_import_targets(binding.specifier)
                method_keys = [
                    key for target in class_targets
                    for key in apex_method_keys.get((target, method_name), [])
                ]
                if len(method_keys) == 1:
                    graph.add_edge(DependencyEdge(
                        source=source_key,
                        target=method_keys[0],
                        relation="invokes_apex_method",
                        evidence=_line_excerpt(javascript, binding.line),
                        line=binding.line,
                    ))

            for wire in wires:
                binding = bindings_by_local.get(wire.adapter)
                if binding is None:
                    continue
                component_name = source_key.removeprefix("lwc/")
                wire_key = f"lwc-wire/{component_name}.{wire.property_name}"
                graph.add_node(MetadataNode(
                    key=wire_key,
                    name=wire.property_name,
                    kind="lwc_wire",
                    path=f"{source_key}.js:{wire.line}",
                ))
                wire_evidence = _line_excerpt(javascript, wire.line)
                graph.add_edge(DependencyEdge(
                    source=source_key,
                    target=wire_key,
                    relation="declares_wire",
                    evidence=wire_evidence,
                    line=wire.line,
                ))

                if binding.specifier.startswith("@salesforce/apex/"):
                    class_targets, method_name = apex_import_targets(binding.specifier)
                    if class_targets:
                        method_keys = [
                            key for target in class_targets
                            for key in apex_method_keys.get((target, method_name), [])
                        ]
                        if len(method_keys) == 1:
                            graph.add_edge(DependencyEdge(
                                source=wire_key,
                                target=method_keys[0],
                                relation="wires_apex_method",
                                evidence=wire_evidence,
                                line=wire.line,
                            ))
                        else:
                            if len(class_targets) == 1:
                                graph.add_edge(DependencyEdge(
                                    source=wire_key,
                                    target=next(iter(class_targets)),
                                    relation="wires_apex",
                                    evidence=wire_evidence,
                                    line=wire.line,
                                ))
                elif binding.specifier.startswith("lightning/"):
                    module_key = f"platform/{binding.specifier}"
                    graph.add_node(MetadataNode(
                        key=module_key,
                        name=binding.specifier,
                        kind="platform_module",
                        path=binding.specifier,
                    ))
                    graph.add_edge(DependencyEdge(
                        source=wire_key,
                        target=module_key,
                        relation="wires_data_from",
                        evidence=wire_evidence,
                        line=wire.line,
                    ))

                for property_name in wire.reactive_parameters:
                    property_key = f"lwc-property/{component_name}.{property_name}"
                    graph.add_node(MetadataNode(
                        key=property_key,
                        name=property_name,
                        kind="lwc_property",
                        path=f"{source_key}.js#{property_name}",
                    ))
                    graph.add_edge(DependencyEdge(
                        source=wire_key,
                        target=property_key,
                        relation="depends_on_reactive_property",
                        evidence=f"{wire_evidence} [reactive parameter {property_name}]",
                        line=wire.line,
                    ))

            parent_methods = lwc_methods.get(source_key, set())
            for component in extract_lwc_template_components(template):
                child_events = []
                if component.namespace == "c":
                    target_key = f"lwc/{component.bundle_name}"
                    if target_key not in graph.nodes:
                        continue
                    child_events = extract_lwc_event_dispatches(
                        lwc_javascript.get(target_key, "")
                    )
                    graph.add_edge(DependencyEdge(
                        source=source_key,
                        target=target_key,
                        relation="references_component",
                        evidence=component.evidence,
                        line=component.line,
                    ))
                    child_public_members = lwc_public_members.get(target_key, set())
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
                                evidence=f"{component.evidence} [@api {property_name}]",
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
                        evidence=component.evidence,
                        line=component.line,
                    ))
                    event_relation = "handles_platform_event"

                for attribute_name, attribute_value in component.attributes:
                    if (
                        not attribute_name.startswith("on")
                        or len(attribute_name) <= 2
                        or attribute_value is None
                    ):
                        continue
                    graph.add_edge(DependencyEdge(
                        source=source_key,
                        target=target_key,
                        relation=event_relation,
                        evidence=f"{component.evidence} [{attribute_name}]",
                        line=component.line,
                    ))
                    handler_match = re.fullmatch(
                        r"\{\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*\}",
                        attribute_value.strip(),
                    )
                    if handler_match is None:
                        continue
                    handler_name = handler_match.group(1)
                    if handler_name not in parent_methods:
                        unresolved_relation = (
                            "unresolved_event_handler"
                            if component.namespace == "c"
                            else "unresolved_platform_event_handler"
                        )
                        graph.add_edge(DependencyEdge(
                            source=source_key,
                            target=target_key,
                            relation=unresolved_relation,
                            evidence=f"{component.evidence} [{attribute_name}={attribute_value}]",
                            line=component.line,
                        ))
                        continue

                    if component.namespace == "lightning":
                        graph.add_edge(DependencyEdge(
                            source=source_key,
                            target=target_key,
                            relation="resolves_platform_event_handler",
                            evidence=f"{component.evidence} [{attribute_name} -> {handler_name}]",
                            line=component.line,
                        ))
                        continue

                    event_name = attribute_name[2:]
                    for dispatched in child_events:
                        if dispatched.name != event_name:
                            continue
                        graph.add_edge(DependencyEdge(
                            source=source_key,
                            target=target_key,
                            relation="handles_dispatched_event",
                            evidence=(
                                f"{component.evidence} [{attribute_name} -> {handler_name}] "
                                f"matches child {dispatched.evidence} at line {dispatched.line}"
                            ),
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
