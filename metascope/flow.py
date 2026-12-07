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
    """Extract supported Apex-action, subflow, object, and field references.

    Unsupported or malformed Flow XML produces no references instead of
    guessing. Field references are returned by API name for symbol resolution
    by the scanner.
    """
    try:
        root = ET.fromstring(source)
    except ET.ParseError:
        return []

    references: list[FlowReference] = []
    seen: set[tuple[str, str, int]] = set()

    def add(name: str | None, relation: str) -> None:
        if not name:
            return
        line, excerpt = _evidence(source, name)
        identity = (name, relation, line)
        if identity not in seen:
            seen.add(identity)
            references.append(FlowReference(name, relation, line, excerpt))

    parents = {child: parent for parent in root.iter() for child in parent}

    for element in root.iter():
        tag = _local_name(element.tag)
        if tag == "actionCalls":
            action_type = (_child_text(element, "actionType") or "").lower()
            if action_type == "apex":
                add(_child_text(element, "actionName"), "invokes_apex")
        elif tag == "subflows":
            add(_child_text(element, "flowName"), "references_flow")
        elif tag == "apexClass" and element.text:
            add(element.text.strip(), "invokes_apex")
        elif tag == "object" and element.text:
            parent = parents.get(element)
            if parent is not None and _local_name(parent.tag) in _RECORD_CONTAINERS:
                add(element.text.strip(), "references_data_model")
        elif tag == "objectType" and element.text:
            add(element.text.strip(), "references_data_model")
        elif tag in {"field", "queriedFields"} and element.text:
            add(element.text.strip(), "references_data_model")

    return references
