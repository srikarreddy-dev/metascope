"""Structured reference extraction from Salesforce Flow metadata XML."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FlowReference:
    """A recognized Flow reference with its relationship and XML evidence."""
    name: str
    relation: str
    line: int
    evidence: str


_RECORD_CONTAINERS = {
    "recordChoiceSets", "recordCreates", "recordDeletes", "recordLookups",
    "recordRollbacks", "recordUpdates", "start",
}
_IDENTIFIER = r"[A-Za-z_$][A-Za-z0-9_$]*"
_PATH = re.compile(rf"{_IDENTIFIER}\.{_IDENTIFIER}(?![A-Za-z0-9_$.])")
_FORMULA_TOKEN = re.compile(
    r'''"(?:\\.|""|[^"\\])*"|'(?:\\.|''|[^'\\])*'|'''
    + rf"(?<![A-Za-z0-9_$.]){_IDENTIFIER}(?:\.{_IDENTIFIER})+"
)


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child_text(element: ET.Element, name: str) -> str | None:
    for child in element:
        if _local_name(child.tag) == name and child.text:
            value = child.text.strip()
            if value:
                return value
    return None


def _evidence(source: str, value: str) -> tuple[int, str]:
    pattern = re.compile(rf"(?<![A-Za-z0-9_$]){re.escape(value)}(?![A-Za-z0-9_$])")
    for number, line in enumerate(source.splitlines(), start=1):
        if pattern.search(line):
            excerpt = line.strip()
            if len(excerpt) > 180:
                excerpt = excerpt[:177] + "..."
            return number, excerpt
    return 1, value


def extract_flow_references(source: str) -> list[FlowReference]:
    """Extract typed record fields and statically resolvable resource references.

    Record variables and lookup outputs are resolved only when their object type
    is explicit. Relationship chains and dynamically typed resources are not
    guessed. Evidence line numbers are approximate first textual matches.
    """
    try:
        root = ET.fromstring(source)
    except ET.ParseError:
        return []
    if _local_name(root.tag) != "Flow":
        return []

    references: list[FlowReference] = []
    seen: set[tuple[str, str, int]] = set()
    parents = {child: parent for parent in root.iter() for child in parent}
    resource_types: dict[str, set[str]] = {}
    for element in root:
        tag = _local_name(element.tag)
        if tag == "start":
            object_name = _child_text(element, "object")
            if object_name:
                for name in ("$Record", "$Record__Prior"):
                    resource_types.setdefault(name, set()).add(object_name)
        elif tag in {"variables", "recordLookups"}:
            object_name = _child_text(element, "objectType" if tag == "variables" else "object")
            resource = _child_text(element, "name")
            if resource and object_name:
                resource_types.setdefault(resource, set()).add(object_name)

    def add(name: str | None, relation: str, raw: str | None = None) -> None:
        if not name:
            return
        line, excerpt = _evidence(source, raw or name)
        identity = (name, relation, line)
        if identity not in seen:
            seen.add(identity)
            references.append(FlowReference(name, relation, line, excerpt))

    def contextual_object(element: ET.Element) -> str | None:
        current = parents.get(element)
        while current is not None:
            if _local_name(current.tag) in _RECORD_CONTAINERS:
                return _child_text(current, "object")
            current = parents.get(current)
        return None

    def resource_reference(value: str) -> None:
        if not _PATH.fullmatch(value):
            return
        resource, field = value.split(".")
        types = resource_types.get(resource, set())
        if len(types) == 1:
            add(f"{next(iter(types))}.{field}", "references_data_model", value)

    for element in root.iter():
        tag = _local_name(element.tag)
        value = (element.text or "").strip()
        if tag == "actionCalls":
            action_type = (_child_text(element, "actionType") or "").lower()
            if action_type == "apex":
                add(_child_text(element, "actionName"), "invokes_apex")
        elif tag == "subflows":
            add(_child_text(element, "flowName"), "references_flow")
        elif tag == "apexClass":
            add(value, "invokes_apex")
        elif tag == "object":
            parent = parents.get(element)
            if parent is not None and _local_name(parent.tag) in _RECORD_CONTAINERS:
                add(value, "references_data_model")
        elif tag == "objectType":
            add(value, "references_data_model")
        elif tag in {"field", "queriedFields"} and value:
            object_name = contextual_object(element)
            if object_name and re.fullmatch(_IDENTIFIER, value):
                add(f"{object_name}.{value}", "references_data_model", value)
            elif not object_name:
                add(value, "references_data_model")
        elif tag in {"expression", "formulaExpression"} and value:
            for match in _FORMULA_TOKEN.finditer(value):
                candidate = match.group()
                if not candidate.startswith(("'", '"')):
                    resource_reference(candidate)
        elif tag == "elementReference" and value:
            resource_reference(value)

    return references
