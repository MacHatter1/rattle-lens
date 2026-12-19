"""Recover explicit AnTT signatures, imported names and local references."""

from __future__ import annotations

from collections import defaultdict
from pathlib import PurePosixPath
import re

from .lexer import antt
from .model import Item, Package, Reference

PREFIX = {"abbrev", "pub", "unfoldable", "instance", "axiom", "ruleset", "private", "opaque"}
NOT_NAME = {"mod", "data", "record", "from", "use", "where", "unfolding", "open", "import"}
NAME = re.compile(r"[^.\s{}(),;:=]+$")


def module_name(path: str, package: Package):
    parts = list(PurePosixPath(path).relative_to(package.folder).with_suffix("").parts)
    if parts and parts[-1] == "Lib":
        parts.pop()
    if parts and parts[0] == "proofs":
        parts[0] = "crate.proofs"
    return ".".join(["Rattle", package.name, *parts])


def imported(words):
    """Map names in a from ... use ... list, including explicit aliases."""
    if "from" not in words or "use" not in words:
        return {}
    first, last = words.index("from") + 1, words.index("use")
    scope = words[first:last]
    if "{" in scope:
        scope = scope[:scope.index("{")]
    prefix = "".join(scope)
    names = {}
    for part in " ".join(words[last + 1:]).split(","):
        pair = part.strip().split(" as ")
        if pair[0] and len(pair) <= 2:
            names[pair[-1]] = prefix + "." + pair[0]
    return names


def declaration(row):
    i = 0
    while i < len(row) and row[i] in PREFIX:
        i += 1
    if i >= len(row) or row[i] in NOT_NAME or not NAME.fullmatch(row[i]):
        return None
    j = i + 1
    if j < len(row) and row[j] == "{":
        if "}" not in row[j:]:
            return None
        j = row.index("}", j) + 1
    if row[j:j + 1] == [":"] or "ruleset" in row[:i]:
        return row[i]
    return None


def scan_antt(path: str, text: str, package: Package) -> list[Item]:
    tokens, _ = antt(text)
    lines = text.split("\n")
    rows = defaultdict(list)
    for tok in tokens:
        rows[tok.line].append(tok.text)
    module = module_name(path, package)
    parent = PurePosixPath(path).parent.parts
    kind = "spec" if "specs" in parent else "lemma" if "lemmas" in parent else "proof"
    aliases = {}
    starts = []
    numbers = sorted(rows)
    for index, line in enumerate(numbers):
        row = rows[line]
        if lines[line - 1][0].isspace():
            continue
        if row[:1] == ["from"] or row[:2] == ["pub", "from"]:
            contents = list(row)
            for next_line in numbers[index + 1:]:
                if not lines[next_line - 1][0].isspace():
                    break
                contents.extend(rows[next_line])
            additions = imported(contents)
            aliases.update(additions)
            if "default_tactic" in additions:
                starts.append((line, "default_tactic"))
        elif name := declaration(row):
            starts.append((line, name))
    items = []
    local = {name for _, name in starts}
    for i, (line, name) in enumerate(starts):
        end = starts[i + 1][0] - 1 if i + 1 < len(starts) else len(lines)
        while end > line and (end not in rows or lines[end - 1].lstrip().startswith("--")):
            end -= 1
        item = Item(kind, name, package.name, path, line, end, f"{module}.{name}", lines[line - 1].strip())
        if name == "default_tactic":
            item.attrs.append("default tactic")
        if "axiom" in rows[line][:3]:
            item.mark("AnTT axiom", "This is an assumption declared in the source.")
        for current in range(line, end + 1):
            for word in rows.get(current, []):
                if word == name:
                    continue
                if word in aliases or word in local:
                    label = aliases.get(word, f"{module}.{word}")
                    item.refs.append(Reference("logic", label, current, "Named AnTT reference"))
        items.append(item)
    # Keep every hole reviewable, including one outside a recognized signature.
    owner = 0
    for i, token in enumerate(tokens):
        text = token.text
        if not (text.startswith("?") or
                (text == "{" and i + 1 < len(tokens) and tokens[i + 1].text == "!")):
            continue
        while owner < len(starts) and token.line > items[owner].end:
            owner += 1
        if owner < len(starts) and items[owner].line <= token.line:
            item = items[owner]
        else:
            item = Item(kind, text, package.name, path, token.line, token.line, f"{module}.{text}",
                        lines[token.line - 1].strip())
            items.append(item)
        item.mark("Possible proof hole", "Inspect the unfinished AnTT expression.", token.line)
    return items
