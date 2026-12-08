"""Static JavaScript import extraction for Lightning Web Components.

This is a deliberately small lexer for static ES module imports, not a full
JavaScript parser. It ignores comments, template literals, and dynamic imports.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LwcImport:
    """A static import specifier and its source location."""
    specifier: str
    line: int



@dataclass(frozen=True, slots=True)
class LwcApiMember:
    """A public @api class member and its declaration location."""

    name: str
    line: int


@dataclass(frozen=True, slots=True)
class _Token:
    value: str
    kind: str
    line: int


def _tokens(source: str) -> list[_Token]:
    result: list[_Token] = []
    i = 0
    line = 1
    while i < len(source):
        char = source[i]
        nxt = source[i + 1] if i + 1 < len(source) else ""
        if char in " \t\f":
            i += 1
        elif char in "\r\n":
            if char == "\r" and nxt == "\n":
                i += 1
            i += 1
            line += 1
        elif char == "/" and nxt == "/":
            i += 2
            while i < len(source) and source[i] not in "\r\n":
                i += 1
        elif char == "/" and nxt == "*":
            i += 2
            while i < len(source):
                if source[i] == "*" and i + 1 < len(source) and source[i + 1] == "/":
                    i += 2
                    break
                if source[i] in "\r\n":
                    if source[i] == "\r" and i + 1 < len(source) and source[i + 1] == "\n":
                        i += 1
                    line += 1
                i += 1
        elif char in {"'", '"'}:
            quote = char
            start_line = line
            i += 1
            value: list[str] = []
            while i < len(source):
                current = source[i]
                if current == "\\" and i + 1 < len(source):
                    value.append(source[i + 1])
                    if source[i + 1] in "\r\n":
                        if source[i + 1] == "\r" and i + 2 < len(source) and source[i + 2] == "\n":
                            i += 1
                        line += 1
                    i += 2
                elif current == quote:
                    i += 1
                    break
                else:
                    if current in "\r\n":
                        if current == "\r" and i + 1 < len(source) and source[i + 1] == "\n":
                            i += 1
                        line += 1
                    else:
                        value.append(current)
                    i += 1
            result.append(_Token("".join(value), "string", start_line))
        elif char == "`":
            i += 1
            while i < len(source):
                if source[i] == "\\" and i + 1 < len(source):
                    i += 2
                elif source[i] == "`":
                    i += 1
                    break
                else:
                    if source[i] in "\r\n":
                        if source[i] == "\r" and i + 1 < len(source) and source[i + 1] == "\n":
                            i += 1
                        line += 1
                    i += 1
        elif char.isalpha() or char in "_$":
            start = i
            while i < len(source) and (source[i].isalnum() or source[i] in "_$"):
                i += 1
            result.append(_Token(source[start:i], "identifier", line))
        else:
            result.append(_Token(char, "punctuation", line))
            i += 1
    return result


def extract_lwc_imports(source: str) -> list[LwcImport]:
    """Extract static ES imports, including multiline and side-effect imports."""
    tokens = _tokens(source)
    imports: list[LwcImport] = []
    seen: set[tuple[str, int]] = set()
    for index, token in enumerate(tokens):
        if token.kind != "identifier" or token.value != "import":
            continue
        if index + 1 >= len(tokens) or tokens[index + 1].value == "(":
            continue
        if tokens[index + 1].kind == "string":
            specifier = tokens[index + 1].value
        else:
            specifier = ""
            for candidate in range(index + 1, len(tokens) - 1):
                current = tokens[candidate]
                if current.value == ";":
                    break
                if (current.kind == "identifier" and current.value == "import"
                        and current.line > token.line):
                    break
                if current.kind == "identifier" and current.value == "from":
                    following = tokens[candidate + 1]
                    if following.kind == "string":
                        specifier = following.value
                    break
            if not specifier:
                continue
        identity = (specifier, token.line)
        if identity not in seen:
            seen.add(identity)
            imports.append(LwcImport(specifier, token.line))
    return imports



def extract_lwc_api_members(source: str) -> list[LwcApiMember]:
    """Extract names declared with the LWC @api decorator.

    Supports public fields and decorated getters/setters. It deliberately
    does not infer members from comments, strings, or undecorated declarations.
    """

    tokens = _tokens(source)
    members: list[LwcApiMember] = []
    seen: set[str] = set()
    for index in range(len(tokens) - 2):
        if (
            tokens[index].value != "@"
            or tokens[index + 1].kind != "identifier"
            or tokens[index + 1].value != "api"
        ):
            continue
        member_index = index + 2
        if member_index < len(tokens) and tokens[member_index].value in {"get", "set"}:
            member_index += 1
        if member_index >= len(tokens):
            continue
        member = tokens[member_index]
        if member.kind != "identifier" or member.value in seen:
            continue
        seen.add(member.value)
        members.append(LwcApiMember(member.value, member.line))
    return members



@dataclass(frozen=True, slots=True)
class LwcImportBinding:
    """A local JavaScript binding imported from a module."""

    local_name: str
    imported_name: str
    specifier: str
    line: int


@dataclass(frozen=True, slots=True)
class LwcWire:
    """A statically declared @wire adapter and its reactive parameters."""

    adapter: str
    property_name: str
    line: int
    reactive_parameters: tuple[str, ...]
    is_method: bool


@dataclass(frozen=True, slots=True)
class LwcEventDispatch:
    """A statically named CustomEvent dispatched by an LWC."""

    name: str
    line: int
    evidence: str


def _matching_delimiter(tokens: list[_Token], start: int) -> int | None:
    opening = tokens[start].value
    closing = {"(": ")", "[": "]", "{": "}"}[opening]
    depth = 0
    for index in range(start, len(tokens)):
        if tokens[index].value == opening:
            depth += 1
        elif tokens[index].value == closing:
            depth -= 1
            if depth == 0:
                return index
    return None


def extract_lwc_import_bindings(source: str) -> list[LwcImportBinding]:
    """Extract default and named static import bindings, including aliases."""

    tokens = _tokens(source)
    bindings: list[LwcImportBinding] = []
    for index, token in enumerate(tokens):
        if token.kind != "identifier" or token.value != "import":
            continue
        if index + 1 >= len(tokens) or tokens[index + 1].value == "(":
            continue

        from_index: int | None = None
        specifier = ""
        for candidate in range(index + 1, len(tokens) - 1):
            current = tokens[candidate]
            if current.value == ";":
                break
            if current.kind == "identifier" and current.value == "from":
                if tokens[candidate + 1].kind == "string":
                    from_index = candidate
                    specifier = tokens[candidate + 1].value
                break
            if current.kind == "string" and candidate == index + 1:
                break
        if from_index is None:
            continue

        clause = tokens[index + 1:from_index]
        if not clause:
            continue

        if (
            clause[0].kind == "identifier"
            and clause[0].value != "type"
            and (len(clause) == 1 or clause[1].value == ",")
        ):
            bindings.append(LwcImportBinding(
                    local_name=clause[0].value,
                    imported_name="default",
                    specifier=specifier,
                    line=token.line,
                ))

        star_index = next(
            (offset for offset, item in enumerate(clause) if item.value == "*"),
            None,
        )
        if (
            star_index is not None
            and star_index + 2 < len(clause)
            and clause[star_index + 1].value == "as"
        ):
            bindings.append(LwcImportBinding(
                    local_name=clause[star_index + 2].value,
                    imported_name="*",
                    specifier=specifier,
                    line=token.line,
                ))

        open_brace = next(
            (offset for offset, item in enumerate(clause) if item.value == "{"),
            None,
        )
        if open_brace is not None:
            close_brace = next(
                (offset for offset in range(open_brace + 1, len(clause))
                 if clause[offset].value == "}"),
                None,
            )
            if close_brace is not None:
                cursor = open_brace + 1
                while cursor < close_brace:
                    if clause[cursor].kind != "identifier":
                        cursor += 1
                        continue
                    imported = clause[cursor].value
                    local = imported
                    if (
                        cursor + 2 < close_brace
                        and clause[cursor + 1].value == "as"
                        and clause[cursor + 2].kind == "identifier"
                    ):
                        local = clause[cursor + 2].value
                        cursor += 3
                    else:
                        cursor += 1
                    bindings.append(LwcImportBinding(
                        local_name=local,
                        imported_name=imported,
                        specifier=specifier,
                        line=token.line,
                    ))
        continue
    return bindings


def extract_lwc_wires(source: str) -> list[LwcWire]:
    """Extract @wire decorators, adapter identifiers, and '$property' references."""

    tokens = _tokens(source)
    wires: list[LwcWire] = []
    for index in range(len(tokens) - 3):
        if (
            tokens[index].value != "@"
            or tokens[index + 1].kind != "identifier"
            or tokens[index + 1].value != "wire"
            or tokens[index + 2].value != "("
        ):
            continue
        end = _matching_delimiter(tokens, index + 2)
        if end is None or index + 3 >= end:
            continue
        adapter = tokens[index + 3]
        if adapter.kind != "identifier":
            continue
        property_index = end + 1
        if property_index >= len(tokens) or tokens[property_index].kind != "identifier":
            continue
        property_token = tokens[property_index]
        is_method = False
        if property_index + 1 < len(tokens) and tokens[property_index + 1].value == "(":
            params_end = _matching_delimiter(tokens, property_index + 1)
            is_method = (
                params_end is not None
                and params_end + 1 < len(tokens)
                and tokens[params_end + 1].value == "{"
            )
        reactive = tuple(dict.fromkeys(
            item.value[1:]
            for item in tokens[index + 3:end]
            if item.kind == "string" and item.value.startswith("$") and len(item.value) > 1
        ))
        wires.append(LwcWire(
            adapter=adapter.value,
            property_name=property_token.value,
            line=tokens[index].line,
            reactive_parameters=reactive,
            is_method=is_method,
        ))
    return wires


def extract_lwc_methods(source: str) -> set[str]:
    """Extract conventional class method names for handler validation."""

    tokens = _tokens(source)
    methods: set[str] = set()
    brace_depth = 0
    allowed_predecessors = {"{", "}", ";", "async", "static", "get", "set", "api", ")", "*"}
    for index, token in enumerate(tokens):
        if token.value == "}":
            brace_depth = max(0, brace_depth - 1)
        if (
            brace_depth == 1
            and token.kind == "identifier"
            and index + 1 < len(tokens)
            and tokens[index + 1].value == "("
            and (index == 0 or tokens[index - 1].value in allowed_predecessors)
        ):
            params_end = _matching_delimiter(tokens, index + 1)
            if (
                params_end is not None
                and params_end + 1 < len(tokens)
                and tokens[params_end + 1].value == "{"
            ):
                methods.add(token.value)
        if token.value == "{":
            brace_depth += 1
    return methods


def extract_lwc_calls(source: str) -> set[str]:
    """Return identifiers used as direct function calls in JavaScript."""

    tokens = _tokens(source)
    return {
        token.value
        for index, token in enumerate(tokens[:-1])
        if token.kind == "identifier" and tokens[index + 1].value == "("
    }


def extract_lwc_event_dispatches(source: str) -> list[LwcEventDispatch]:
    """Extract direct dispatchEvent(new CustomEvent('name')) expressions."""

    tokens = _tokens(source)
    events: list[LwcEventDispatch] = []
    seen: set[tuple[str, int]] = set()
    for index in range(len(tokens) - 5):
        if (
            tokens[index].kind != "identifier"
            or tokens[index].value != "dispatchEvent"
            or tokens[index + 1].value != "("
            or tokens[index + 2].value != "new"
            or tokens[index + 3].value != "CustomEvent"
            or tokens[index + 4].value != "("
            or tokens[index + 5].kind != "string"
        ):
            continue
        event_name = tokens[index + 5].value
        identity = (event_name, tokens[index].line)
        if event_name and identity not in seen:
            seen.add(identity)
            events.append(LwcEventDispatch(
                name=event_name,
                line=tokens[index].line,
                evidence=f"dispatchEvent(new CustomEvent('{event_name}'))",
            ))
    return events



def extract_lwc_reexports(source: str) -> list[LwcImport]:
    """Extract static export-from declarations, not local or dynamic exports."""

    tokens = _tokens(source)
    references: list[LwcImport] = []
    for index, token in enumerate(tokens):
        if token.kind != "identifier" or token.value != "export":
            continue
        cursor = index + 1
        if cursor >= len(tokens):
            continue
        if tokens[cursor].value == "*":
            cursor += 1
            if cursor < len(tokens) and tokens[cursor].value == "as":
                cursor += 2
        elif tokens[cursor].value == "{":
            cursor += 1
            while cursor < len(tokens) and tokens[cursor].value != "}":
                cursor += 1
            cursor += 1
        else:
            continue
        if (
            cursor + 1 < len(tokens)
            and tokens[cursor].kind == "identifier"
            and tokens[cursor].value == "from"
            and tokens[cursor + 1].kind == "string"
        ):
            references.append(LwcImport(tokens[cursor + 1].value, token.line))
    return references
