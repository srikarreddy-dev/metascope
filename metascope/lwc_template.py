"""Conservative extraction of child-component tags from LWC HTML templates."""
from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser


@dataclass(frozen=True, slots=True)
class LwcTemplateComponent:
    """A custom or Lightning base component used by an LWC template."""

    tag: str
    namespace: str
    bundle_name: str | None
    line: int
    evidence: str
    attributes: tuple[tuple[str, str | None], ...]


def _kebab_to_camel(value: str) -> str:
    parts = value.split("-")
    return parts[0] + "".join(part[:1].upper() + part[1:] for part in parts[1:])


class _TemplateParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.components: list[LwcTemplateComponent] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._record(tag, attrs)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._record(tag, attrs)

    def _record(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        normalized = tag.lower()
        if normalized.startswith("c-"):
            namespace = "c"
            bundle_name = _kebab_to_camel(normalized[2:])
        elif normalized.startswith("lightning-"):
            namespace = "lightning"
            bundle_name = None
        else:
            return
        start_tag = " ".join((self.get_starttag_text() or normalized).split())
        if len(start_tag) > 180:
            start_tag = start_tag[:177] + "..."
        self.components.append(
            LwcTemplateComponent(
                tag=normalized,
                namespace=namespace,
                bundle_name=bundle_name,
                line=self.getpos()[0],
                evidence=start_tag,
                attributes=tuple((name.lower(), value) for name, value in attrs),
            )
        )


def extract_lwc_template_components(source: str) -> list[LwcTemplateComponent]:
    """Extract c-* and lightning-* tags while ignoring native HTML elements."""

    parser = _TemplateParser()
    parser.feed(source)
    parser.close()
    return parser.components
