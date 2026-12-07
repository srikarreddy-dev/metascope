"""Static JavaScript helpers for Lightning Web Components.

The lexer intentionally supports a conservative subset. It is not a complete
ECMAScript parser and should not be used as a compiler or security boundary.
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
        if char in " \\t\\f":
            i += 1
        elif char in "\\r\\n":
            if char == "\\r" and nxt == "\\n":
                i += 1
            i += 1
            line += 1
        elif char == "/" and nxt == "/":
            i += 2
            while i < len(source) and source[i] not in "\\r\\n":
                i += 1
        elif char == "/" and nxt == "*":
            i += 2
            while i < len(source):
                if source[i] == "*" and i + 1 < len(source) and source[i + 1] == "/":
                    i += 2
                    break
                if source[i] in "\\r\\n":
                    if source[i] == "\\r" and i + 1 < len(source) and source[i + 1] == "\\n":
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
                if current == "\\\\" and i + 1 < len(source):
                    value.append(source[i + 1])
                    if source[i + 1] in "\\r\\n":
                        if source[i + 1] == "\\r" and i + 2 < len(source) and source[i + 2] == "\\n":
                            i += 1
                        line += 1
                    i += 2
                elif current == quote:
                    i += 1
                    break
                else:
                    if current in "\\r\\n":
                        if current == "\\r" and i + 1 < len(source) and source[i + 1] == "\\n":
                            i += 1
                        line += 1
                    else:
                        value.append(current)
                    i += 1
            result.append(_Token("".join(value), "string", start_line))
        elif char == "`":
            i += 1
            while i < len(source):
                if source[i] == "\\\\" and i + 1 < len(source):
                    i += 2
                elif source[i] == "`":
                    i += 1
                    break
                else:
                    if source[i] in "\\r\\n":
                        if source[i] == "\\r" and i + 1 < len(source) and source[i + 1] == "\\n":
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
                if (
                    current.kind == "identifier"
                    and current.value == "import"
                    and current.line > token.line
                ):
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
    """Extract names immediately declared with the LWC @api decorator.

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
