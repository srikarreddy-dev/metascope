"""Salesforce DX source discovery and conservative reference extraction.

MetaScope deliberately works offline. The first release recognizes common DX
metadata layouts and extracts name-based references. It does not claim to be a
complete Apex parser; findings include source evidence so developers can review
possible false positives before acting on a report.
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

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
                # The field name is the file stem; its parent object remains useful context.
                name = f"{rel_parts[-3]}.{name}"
            return name, kind

    # A Lightning Web Component is a folder containing one or more component files.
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
    """Return the first line containing a token-boundary match for ``name``."""

    # Salesforce names may contain namespace and custom suffix separators.
    escaped = re.escape(name)
    pattern = re.compile(rf"(?<![A-Za-z0-9_$]){escaped}(?![A-Za-z0-9_$])")
    for line_number, line in enumerate(text.splitlines(), start=1):
        match = pattern.search(line)
        if match:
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


def scan_project(project_dir: str | Path) -> DependencyGraph:
    """Scan a Salesforce DX source tree and construct a name-based dependency graph.

    Supported examples include ``classes/*.cls``, ``triggers/*.trigger``,
    ``flows/*.flow-meta.xml``, ``objects/*/*.object-meta.xml``,
    ``objects/*/fields/*.field-meta.xml`` and ``lwc/<name>/<name>.js``.
    """

    root = Path(project_dir).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise NotADirectoryError(f"Salesforce project directory does not exist: {root}")

    graph = DependencyGraph()
    sources: dict[str, str] = {}
    names_to_keys: dict[str, set[str]] = defaultdict(set)

    for path in _candidate_files(root):
        relative = path.relative_to(root)
        identity = _metadata_identity(path, relative)
        if identity is None:
            continue
        name, kind = identity
        key = f"lwc/{name}" if kind == "lwc" else relative.as_posix()
        node = MetadataNode(key=key, name=name, kind=kind, path=key)
        graph.add_node(node)
        names_to_keys[name].add(key)
        try:
            file_text = path.read_text(encoding="utf-8", errors="replace")
            # Treat a Lightning Web Component as one logical node while retaining
            # references found across its JS, HTML, and CSS source files.
            sources[key] = sources.get(key, "") + "\n" + file_text
        except OSError:
            continue

    # Index simple names as aliases only when they are unambiguous.
    alias_to_keys: dict[str, set[str]] = defaultdict(set)
    for name, keys in names_to_keys.items():
        alias_to_keys[name.rsplit(".", 1)[-1]].update(keys)

    for source_key, text in sources.items():
        source_node = graph.nodes[source_key]
        for target_name, target_keys in names_to_keys.items():
            candidates = target_keys
            evidence = _evidence_for(text, target_name)
            if evidence is None and len(alias_to_keys[target_name.rsplit(".", 1)[-1]]) == 1:
                evidence = _evidence_for(text, target_name.rsplit(".", 1)[-1])
                candidates = alias_to_keys[target_name.rsplit(".", 1)[-1]]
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
