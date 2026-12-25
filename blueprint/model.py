"""The vocabulary the engine shares: symbols, edges and the evidence behind them."""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from enum import StrEnum


class Confidence(StrEnum):
    """How strongly the source supports a relationship.

    confirmed  the syntax and name binding identify the target without assumptions
    inferred   the target follows from a type or path assumption that runtime could change
    possible   only the name matches; the receiver's type is unknown
    """

    CONFIRMED = "confirmed"
    INFERRED = "inferred"
    POSSIBLE = "possible"

    @property
    def rank(self) -> int:
        return _RANK[self]


_RANK = {Confidence.POSSIBLE: 0, Confidence.INFERRED: 1, Confidence.CONFIRMED: 2}


def weakest(*levels: Confidence) -> Confidence:
    return min(levels, key=lambda level: level.rank)


class SymbolKind(StrEnum):
    MODULE = "module"
    CLASS = "class"
    FUNCTION = "function"
    METHOD = "method"
    VARIABLE = "variable"
    TYPE = "type"  # the shape of some data, in languages that name shapes
    TEST = "test"  # one named check inside a test file
    ROUTE = "route"  # a web address the code answers
    TABLE = "table"  # a table of a database, from the SQL that creates it
    SERVICE = "service"  # something the project runs or talks to
    EXTERNAL = "external"


class EdgeKind(StrEnum):
    """Edges always read "source depends on target"."""

    IMPORTS = "imports"
    CALLS = "calls"
    INSTANTIATES = "instantiates"
    INHERITS = "inherits"
    OVERRIDES = "overrides"
    DECORATED_BY = "decorated_by"
    REFERENCES = "references"


@dataclass(slots=True)
class Evidence:
    """One place in the source that supports an edge, and the rule that read it."""

    file: str
    line: int
    end_line: int
    text: str
    confidence: Confidence
    rule: str
    context: str = "load"  # for imports: load | deferred | type_checking


@dataclass(slots=True)
class Edge:
    src: str
    dst: str
    kind: EdgeKind
    evidence: list[Evidence] = field(default_factory=list)

    @property
    def confidence(self) -> Confidence:
        """An edge is as certain as its strongest piece of evidence."""
        return max((e.confidence for e in self.evidence), key=lambda c: c.rank)


@dataclass(slots=True)
class Symbol:
    """`id` is the file path for a module and `path::Qualified.name` for everything inside it."""

    id: str
    kind: SymbolKind
    name: str
    qualname: str
    file: str
    line: int
    start_line: int  # first decorator line, so a changed decorator maps to its symbol
    end_line: int
    parent: str | None = None
    doc: str = ""
    tags: list[str] = field(default_factory=list)


def split_lines(text: str) -> list[str]:
    """Split the way Python counts lines (str.splitlines also breaks on form feeds and U+2028)."""
    lines = io.StringIO(text, newline=None).read().split("\n")
    return lines[:-1] if lines[-1] == "" else lines
