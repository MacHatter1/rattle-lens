"""Intermediate facts. Names are only linked after all files are scanned."""

from __future__ import annotations

from dataclasses import dataclass, field


class InputError(ValueError):
    """The requested scan could not be completed safely."""


@dataclass
class Reference:
    kind: str
    name: str
    line: int
    basis: str


@dataclass
class Item:
    kind: str
    name: str
    crate: str
    path: str
    line: int
    end: int
    qualified: str
    signature: str = ""
    attrs: list[str] = field(default_factory=list)
    clauses: list[dict] = field(default_factory=list)
    refs: list[Reference] = field(default_factory=list)
    flags: list[dict] = field(default_factory=list)
    id: int = -1

    def mark(self, label: str, detail: str, line: int | None = None) -> None:
        self.flags.append({"label": label, "detail": detail, "line": line or self.line})

    def record(self) -> dict:
        return {k: v for k, v in vars(self).items() if k != "refs"}


@dataclass
class Package:
    folder: str
    name: str
    targets: list[dict] = field(default_factory=list)
