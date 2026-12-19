"""Extract Rattle declarations, written clauses and syntactic free-function calls."""

from __future__ import annotations

from pathlib import PurePosixPath

from . import lexer
from .model import InputError, Item, Package, Reference

MARKERS = {
    "total", "partial", "never_panics", "unconfined", "dialect",
    "system_call", "intrinsic", "test", "targets", "cfg",
}
MODIFIERS = {"pub", "unsafe", "safe", "async", "asm", "const", "final", "extern"}
CALL_SKIP = {"fn", "if", "for", "while", "let", "match", "return", "Some", "Ok", "Err",
             "as", "impl", "move", "unsafe", "loop", "break", "where", "in"}


def source_scope(path: str, package: Package) -> str:
    path = PurePosixPath(path).relative_to(package.folder).with_suffix("")
    names = list(path.parts)
    if names and names[0] == "src":
        names.pop(0)
    if names and names[-1] in {"main", "lib", "mod"}:
        names.pop()
    return "::".join([package.name, *names])


def parse_use(words):
    """Resolve grouped and renamed direct imports, leaving wildcards alone."""
    aliases = {}
    roots = []
    current = []
    for word in words + [";"]:
        if word == "{":
            roots.append(current)
            current = []
        elif word in {",", "}", ";"}:
            parts = [p for path in roots for p in path] + current
            if current and "*" not in parts:
                alias = None
                if len(parts) >= 3 and parts[-2] == "as":
                    alias, parts = parts[-1], parts[:-2]
                if parts and parts[-1] == "self":
                    parts = parts[:-1]
                if parts:
                    aliases[alias or parts[-1]] = "::".join(parts)
            if word == "}" and roots:
                roots.pop()
            current = []
        elif word != "::":
            current.append(word)
    return aliases


def logical_paths(tokens):
    """Qualified AnTT names in a contract, skipping strings, comments and locals."""
    for index, token in enumerate(tokens):
        if token not in {"specs", "Rattle"}:
            continue
        end = index + 1
        while end + 1 < len(tokens) and tokens[end] == ".":
            end += 2
        if end > index + 1:
            yield "".join(tokens[index:end])


class Rattle:
    def __init__(self, path: str, text: str, package: Package):
        self.path = path
        self.package = package
        self.text = text
        self.tokens, self.pairs = lexer.rattle(text)
        self.words = [t.text for t in self.tokens]
        self.reverse = {end: start for start, end in self.pairs.items()}
        self.items: list[Item] = []
        self.imports: dict[str, dict] = {}
        self.defaults = ["dialect(Rust)"] if path.endswith(".rs") else []

    def snippet(self, start, end):
        return self.text[self.tokens[start].start:self.tokens[end - 1].end]

    def boundary(self, start, end):
        i = start
        while i < end:
            if self.words[i] == ";" or (self.words[i] == "{" and self.words[i - 1] not in {"<", "="}):
                break
            i = self.pairs.get(i, i) + 1
        return i

    def calls(self, first, end):
        w = self.words
        i = first
        while i < end:
            if w[i] == "!" and i + 1 in self.pairs:
                i = self.pairs[i + 1] + 1
                continue
            if w[i] == "(" and i > first:
                j = i - 1
                if w[j] == ">":  # turbofish call, e.g. collect::<T>()
                    depth = 1
                    while depth and j > first:
                        j -= 1
                        depth += (w[j] == ">") - (w[j] == "<")
                    j -= 2
                if j >= first and lexer.WORD.fullmatch(w[j]) and w[j] not in CALL_SKIP:
                    start = j
                    while start >= first + 2 and w[start - 1] == "::" and lexer.WORD.fullmatch(w[start - 2]):
                        start -= 2
                    if w[start - 1] not in {".", "fn", "#", "struct", "enum"}:
                        yield Reference("call", "".join(w[start:j + 1]), self.tokens[start].line,
                                        "Direct call spelling")
            i += 1

    def function(self, i, end, parent, attrs, foreign):
        w, t = self.words, self.tokens
        stop = self.boundary(i + 2, end)
        if stop >= end:
            raise InputError(f"Missing body or semicolon for {w[i + 1]} on line {t[i].line}")
        first = i
        while first:
            previous = w[first - 1]
            if previous in MODIFIERS:
                first -= 1
            elif previous.startswith('"') and first > 1 and w[first - 2] == "extern":
                first -= 2
            elif previous == ")" and first - 1 in self.reverse:
                group = self.reverse[first - 1]
                if not group or w[group - 1] != "pub":
                    break
                first = group - 1
            else:
                break
        name = w[i + 1]
        close = self.pairs.get(stop, stop)
        item = Item("function", name, self.package.name, self.path, t[first].line,
                    t[close].line, f"{parent}::{name}")
        item.attrs = list(self.defaults) + attrs
        if "partial" in attrs and "total" in item.attrs:
            item.attrs.remove("total")
        for tag in ("unsafe", "asm", "async"):
            if tag in w[first:i]:
                item.attrs.append(tag)
        if foreign and foreign != '"Rattle"':
            item.mark("Foreign import", f"External ABI {foreign}. A verified caller relies on its declared contract.")
            item.attrs.append("extern " + foreign)
        elif "extern" in w[first:i]:
            item.mark("ABI boundary", "An explicit foreign calling convention requires review.")
        for attr in ("system_call", "intrinsic"):
            if any(a.split("(")[0] == attr for a in attrs):
                item.mark("Machine interface", "Inspect the machine model for " + attr + ".")
        if w[stop] == ";":
            item.attrs.append("declaration")
        header = stop
        for j in range(i + 2, stop):
            token = t[j]
            if token.inner is None:
                continue
            k = j - token.prefix
            if w[k] not in lexer.CLAUSES:
                continue
            header = min(header, k)
            item.clauses.append({"kind": w[k], "label": " ".join(w[k + 1:j]),
                                 "line": t[k].line, "text": self.snippet(k, j + 1)})
            for path in logical_paths(token.inner):
                item.refs.append(Reference("spec", path, t[k].line, "Named in a contract"))
        item.signature = self.snippet(first, header)
        if w[stop] == "{":
            item.refs.extend(self.calls(stop + 1, close))
            for j in range(stop + 1, close):
                if t[j].inner is not None and w[j - t[j].prefix] == "prove":
                    item.clauses.append({"kind": "prove", "label": "", "line": t[j].line,
                                         "text": self.snippet(j - t[j].prefix, j + 1)})
        self.items.append(item)
        return close + 1

    def walk(self, i, end, parent, foreign=""):
        attrs = []
        w, pairs = self.words, self.pairs
        while i < end:
            word = w[i]
            if word == "#" and i + 1 < end:
                inner = w[i + 1] == "!"
                opening = i + 2 if inner else i + 1
                if opening < end and w[opening] == "[":
                    stop = pairs[opening]
                    if opening + 1 < stop and w[opening + 1] in MARKERS:
                        label = self.snippet(opening + 1, stop)
                        dest = self.defaults if inner else attrs
                        if label not in dest:
                            dest.append(label)
                    i = stop + 1
                    continue
            if word in {"macro_rules", "macro"}:
                j = i + (2 if w[i + 1:i + 2] == ["!"] else 1)
                if j + 1 in pairs:
                    attrs.clear()
                    i = pairs[j + 1] + 1
                    continue
            if word == "!" and i + 1 in pairs:
                i = pairs[i + 1] + 1
                attrs.clear()
                continue
            if word == "use":
                stop = i + 1
                while stop < end and w[stop] != ";":
                    stop += 1
                self.imports.setdefault(parent, {}).update(parse_use(w[i + 1:stop]))
                attrs.clear()
                i = stop + 1
                continue
            if word == "extern" and i + 1 < end:
                j = i + 1
                abi = '"C"'
                if w[j].startswith('"'):
                    abi = w[j]
                    j += 1
                if j < end and w[j] == "{":
                    self.walk(j + 1, pairs[j], parent, abi)
                    i = pairs[j] + 1
                    attrs.clear()
                    continue
            if word == "fn" and i + 1 < end and lexer.WORD.fullmatch(w[i + 1]):
                i = self.function(i, end, parent, attrs, foreign)
                attrs = []
                continue
            if word in {"mod", "impl", "trait"} and i + 1 < end:
                stop = self.boundary(i + 1, end)
                if stop < end:
                    name = w[i + 1] if word != "impl" else " ".join(w[i:stop])
                    if w[stop] == "{":
                        old = self.defaults
                        self.defaults = old.copy()
                        self.walk(stop + 1, pairs[stop], f"{parent}::{name}")
                        self.defaults = old
                    attrs.clear()
                    i = pairs.get(stop, stop) + 1
                    continue
            if word in {";", "{"}:
                attrs.clear()
            i = pairs.get(i, i) + 1

    def read(self):
        root = source_scope(self.path, self.package)
        self.walk(0, len(self.words), root)
        for item in self.items:
            parent = item.qualified.rsplit("::", 1)[0]
            aliases = self.imports.get(parent, {})
            for ref in item.refs:
                if ref.kind == "call":
                    first, sep, rest = ref.name.partition("::")
                    if first in aliases:
                        ref.name = aliases[first] + sep + rest
                        ref.basis = "Call through an explicit import"
        return self.items
