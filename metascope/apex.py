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
