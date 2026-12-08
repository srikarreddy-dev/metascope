"""A conservative Apex lexer for evidence-backed metadata reference extraction.

This module is intentionally a lexer, not a complete Apex parser. It emits
identifiers from code while excluding comments and quoted string literals.
Static SOQL identifiers remain visible because they are written directly in
Apex source; dynamically constructed SOQL strings are intentionally ignored.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ApexToken:
    """An identifier token and its source location."""
    value: str
    line: int
    column: int


def tokenize_apex(source: str) -> list[ApexToken]:
    """Return Apex identifiers while skipping comments and quoted strings."""
    tokens: list[ApexToken] = []
    index = 0
    line = 1
    column = 1
    length = len(source)

    while index < length:
        char = source[index]
        following = source[index + 1] if index + 1 < length else ""

        if char in " \t\f":
            index += 1
            column += 1
            continue

        if char in "\r\n":
            if char == "\r" and following == "\n":
                index += 1
            index += 1
            line += 1
            column = 1
            continue

        if char == "/" and following == "/":
            index += 2
            column += 2
            while index < length and source[index] not in "\r\n":
                index += 1
                column += 1
            continue

        if char == "/" and following == "*":
            index += 2
            column += 2
            while index < length:
                if source[index] == "*" and index + 1 < length and source[index + 1] == "/":
                    index += 2
                    column += 2
                    break
                if source[index] in "\r\n":
                    if source[index] == "\r" and index + 1 < length and source[index + 1] == "\n":
                        index += 1
                    index += 1
                    line += 1
                    column = 1
                else:
                    index += 1
                    column += 1
            continue

        if char in {"'", '"'}:
            quote = char
            index += 1
            column += 1
            while index < length:
                current = source[index]
                if current == "\\" and index + 1 < length:
                    escaped = source[index + 1]
                    if escaped in "\r\n":
                        if escaped == "\r" and index + 2 < length and source[index + 2] == "\n":
                            index += 1
                        index += 1
                        line += 1
                        column = 1
                    else:
                        index += 2
                        column += 2
                    continue
                if current == quote:
                    index += 1
                    column += 1
                    break
                if current in "\r\n":
                    if current == "\r" and index + 1 < length and source[index + 1] == "\n":
                        index += 1
                    index += 1
                    line += 1
                    column = 1
                else:
                    index += 1
                    column += 1
            continue

        if char.isalpha() or char in "_$":
            start = index
            start_column = column
            while index < length and (source[index].isalnum() or source[index] in "_$"):
                index += 1
                column += 1
            tokens.append(ApexToken(source[start:index], line, start_column))
            continue

        index += 1
        column += 1

    return tokens



@dataclass(frozen=True, slots=True)
class AuraEnabledMethod:
    """An Apex method exposed to Lightning through the AuraEnabled annotation."""

    name: str
    line: int


@dataclass(frozen=True, slots=True)
class _ApexLexeme:
    value: str
    kind: str
    line: int


def _lex_apex(source: str) -> list[_ApexLexeme]:
    """Tokenize Apex identifiers and punctuation while excluding comments and strings."""

    tokens: list[_ApexLexeme] = []
    index = 0
    line = 1
    while index < len(source):
        char = source[index]
        following = source[index + 1] if index + 1 < len(source) else ""
        if char in " \t\f":
            index += 1
        elif char in "\r\n":
            if char == "\r" and following == "\n":
                index += 1
            index += 1
            line += 1
        elif char == "/" and following == "/":
            index += 2
            while index < len(source) and source[index] not in "\r\n":
                index += 1
        elif char == "/" and following == "*":
            index += 2
            while index < len(source):
                if source[index] == "*" and index + 1 < len(source) and source[index + 1] == "/":
                    index += 2
                    break
                if source[index] in "\r\n":
                    if source[index] == "\r" and index + 1 < len(source) and source[index + 1] == "\n":
                        index += 1
                    line += 1
                index += 1
        elif char in {"'", '"'}:
            quote = char
            index += 1
            while index < len(source):
                current = source[index]
                if current == "\\" and index + 1 < len(source):
                    escaped = source[index + 1]
                    if escaped in "\r\n":
                        if escaped == "\r" and index + 2 < len(source) and source[index + 2] == "\n":
                            index += 1
                        line += 1
                    index += 2
                elif current == quote:
                    index += 1
                    break
                else:
                    if current in "\r\n":
                        if current == "\r" and index + 1 < len(source) and source[index + 1] == "\n":
                            index += 1
                        line += 1
                    index += 1
        elif char.isalpha() or char in "_$":
            start = index
            while index < len(source) and (source[index].isalnum() or source[index] in "_$"):
                index += 1
            tokens.append(_ApexLexeme(source[start:index], "identifier", line))
        else:
            tokens.append(_ApexLexeme(char, "punctuation", line))
            index += 1
    return tokens


def _matching_apex_delimiter(tokens: list[_ApexLexeme], start: int) -> int | None:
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


def extract_aura_enabled_methods(source: str) -> list[AuraEnabledMethod]:
    """Extract conservatively declared public/global static @AuraEnabled methods.

    This is declaration matching, not a full Apex parser. A method is emitted
    only when the annotation, visibility, static modifier, parameter list, and
    method body are all present in the expected order.
    """

    tokens = _lex_apex(source)
    methods: list[AuraEnabledMethod] = []
    seen: set[str] = set()
    for index in range(len(tokens) - 2):
        if (
            tokens[index].value != "@"
            or tokens[index + 1].kind != "identifier"
            or tokens[index + 1].value != "AuraEnabled"
        ):
            continue

        cursor = index + 2
        if cursor < len(tokens) and tokens[cursor].value == "(":
            annotation_end = _matching_apex_delimiter(tokens, cursor)
            if annotation_end is None:
                continue
            cursor = annotation_end + 1

        for candidate in range(cursor, len(tokens) - 1):
            if tokens[candidate].value in {"{", ";"}:
                break
            if tokens[candidate].kind != "identifier" or tokens[candidate + 1].value != "(":
                continue
            parameter_end = _matching_apex_delimiter(tokens, candidate + 1)
            if parameter_end is None or parameter_end + 1 >= len(tokens):
                continue
            if tokens[parameter_end + 1].value != "{":
                continue
            declaration = tokens[cursor:candidate]
            modifiers = {token.value for token in declaration}
            if not ({"public", "global"} & modifiers) or "static" not in modifiers:
                continue
            name = tokens[candidate].value
            if name not in seen:
                seen.add(name)
                methods.append(AuraEnabledMethod(name=name, line=tokens[candidate].line))
            break
    return methods



def is_apex_test_class(source: str) -> bool:
    """Return whether Apex source contains a test annotation or legacy testMethod.

    The shared Apex lexer excludes comments and quoted strings, so examples in
    documentation or literals do not incorrectly mark a class as a test class.
    """

    tokens = _lex_apex(source)
    for index, token in enumerate(tokens):
        if (
            token.value == "@"
            and index + 1 < len(tokens)
            and tokens[index + 1].kind == "identifier"
            and tokens[index + 1].value.lower() == "istest"
        ):
            return True
        if token.kind == "identifier" and token.value.lower() == "testmethod":
            return True
    return False
