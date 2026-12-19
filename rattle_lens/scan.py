"""Assemble a deterministic map and explain each inferred relationship."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path, PurePosixPath
import re

from .antt import scan_antt
from .build import parse_build, project_flags, display_name
from .evidence import artifact
from .model import InputError, Item, Package
from .rattle import Rattle
from .sources import collect


def proof_key(item: Item) -> str:
    names = item.qualified.split("::")[1:]
    return "-".join(re.sub(r"^impl\s+", "impl-", name) for name in names)


def possible_calls(item, ref):
    parent = item.qualified.rsplit("::", 1)[0]
    path = ref.name.split("::")
    if path[0] == "crate":
        return [item.crate + "::" + "::".join(path[1:])]
    if path[0] == "self":
        return [parent + "::" + "::".join(path[1:])]
    if path[0] == "super":
        while path[0] == "super" and len(path) > 1:
            parent = parent.rsplit("::", 1)[0]
            path.pop(0)
        return [parent + "::" + "::".join(path)]
    relative = parent + "::" + ref.name
    if "::" not in ref.name:
        return [relative]
    name, tail = ref.name.rsplit("::", 1)
    return [relative, ref.name, f"{parent}::impl {name}::{tail}"]


def connect(items: list[Item]) -> tuple[list, dict]:
    index = defaultdict(list)
    functions = defaultdict(list)
    tactics = defaultdict(list)
    for item in items:
        if item.kind == "build":
            continue
        index[item.qualified].append(item)
        if item.kind == "function":
            functions[item.crate, proof_key(item)].append(item)
        elif item.kind == "proof" and item.name == "default_tactic":
            tactics[item.crate].append(item)
    edges = {}
    unresolved = defaultdict(int)

    def add(source, target, kind, line, basis):
        key = source.id, target.id, kind
        if key in edges:
            edges[key]["count"] += 1
            return
        edges[key] = {"from": source.id, "to": target.id, "kind": kind,
                      "line": line, "basis": basis, "count": 1}

    for item in items:
        for ref in item.refs:
            if ref.kind == "call":
                names = possible_calls(item, ref)
            elif ref.kind == "spec" and ref.name.startswith("specs."):
                names = [f"Rattle.{item.crate}.{ref.name}"]
            else:
                names = [ref.name]
            matches = [candidate for name in dict.fromkeys(names) for candidate in index.get(name, [])]
            if len(matches) == 1:
                add(item, matches[0], ref.kind, ref.line, ref.basis)
            elif not matches:
                unresolved[ref.kind] += 1
            else:
                unresolved["ambiguous"] += 1
        if item.kind == "proof" and item.name != "default_tactic":
            # Prefer the longest exact stem before a Rattle-generated goal suffix.
            name = item.name
            while name:
                candidates = functions.get((item.crate, name), [])
                if candidates:
                    if len(candidates) == 1:
                        add(candidates[0], item, "proof", item.line, "AnTT declaration matches a function or goal name")
                    else:
                        unresolved["ambiguous"] += 1
                    break
                name = name.rpartition("-")[0]
        if item.kind == "function" and "declaration" not in item.attrs and len(tactics[item.crate]) == 1:
            tactic = tactics[item.crate][0]
            add(item, tactic, "tactic", tactic.line, "Default tactic is available in this crate. Use is unknown.")
        if item.kind == "build" and item.flags:
            label = item.flags[0]["label"]
            if label == "Excluded module":
                for (crate, name), candidates in functions.items():
                    if crate == item.crate and name.startswith(item.name + "-"):
                        for candidate in candidates:
                            add(candidate, item, "exclusion", item.line, "Module prefix matches the build exclusion")
            if label == "Allowed axiom":
                for candidate in index.get(item.name, []):
                    if candidate.kind == "function" and any(f["label"] == "Foreign import" for f in candidate.flags):
                        add(candidate, item, "allow", item.line, "Exact match on the axiom allowlist")
    return list(edges.values()), dict(unresolved)


def package_for(path, packages):
    file = PurePosixPath(path)
    for parent in file.parents:
        if str(parent) in packages:
            return packages[str(parent)]
        if parent.name in {"src", "proofs", "specs", "lemmas"}:
            folder = str(parent.parent)
            if folder not in packages:
                packages[folder] = Package(folder, display_name(folder))
            return packages[folder]
    return packages.setdefault(".", Package(".", "crate"))


def choose_focus(items, edges, focus):
    if focus:
        matches = [i for i in items if i.qualified == focus or i.name == focus]
        if len(matches) != 1:
            raise InputError(f"Expected one match for --focus {focus!r}, found {len(matches)}")
        return matches[0].id
    if not items:
        return None
    degree = defaultdict(int)
    for edge in edges:
        if edge["kind"] != "tactic":
            degree[edge["from"]] += 1
            degree[edge["to"]] += 1
    return max(items, key=lambda i: (i.kind == "function", bool(i.clauses), degree[i.id])).id


def scan(root: Path, *, focus=None, title=None, build_logs=(), axioms=(), evidence_for=None):
    sources, digest, warnings = collect(root)
    if evidence_for and evidence_for != digest:
        raise InputError("Evidence digest differs from the scanned source. Rerun the build and review the snapshot.")
    artifacts = [artifact(Path(p), "build") for p in build_logs]
    artifacts += [artifact(Path(p), "axioms") for p in axioms]
    if evidence_for and not artifacts:
        raise InputError("--evidence-for needs an artifact")
    packages = {}
    items = []
    for path, src in sources.items():
        try:
            name = PurePosixPath(path).name
            if name in {"BUILD.bazel", "BUILD"}:
                package, flags = parse_build(path, src["text"], warnings)
                packages[package.folder] = package
                items.extend(flags)
            elif name == "antt-project.json":
                items.extend(project_flags(path, src["text"]))
        except InputError as exc:
            raise InputError(f"{path}: {exc}") from exc
    for path, src in sources.items():
        if not path.endswith((".rt", ".rs", ".antt")):
            continue
        package = package_for(path, packages)
        try:
            if path.endswith(".antt"):
                items.extend(scan_antt(path, src["text"], package))
            else:
                items.extend(Rattle(path, src["text"], package).read())
        except (InputError, RecursionError) as exc:
            raise InputError(f"{path}: {exc}") from exc
    items.sort(key=lambda i: (i.path, i.line, i.qualified))
    for i, item in enumerate(items):
        item.id = i
    edges, unresolved = connect(items)
    return {
        "schema": "rattle-lens/1", "name": title or root.resolve().name,
        "source_sha256": digest, "evidence_for": evidence_for, "compiler_invoked": False,
        "focus": choose_focus(items, edges, focus),
        "summary": {
            "functions": sum(i.kind == "function" for i in items),
            "contracts": sum(any(c["kind"] != "prove" for c in i.clauses) for i in items if i.kind == "function"),
            "clauses": sum(len([c for c in i.clauses if c["kind"] != "prove"]) for i in items),
            "flags": sum(len(i.flags) for i in items),
            "files": len(sources), "links": len(edges), "items": len(items),
        },
        "warnings": warnings, "unresolved": unresolved,
        "sources": sources, "targets": [t for package in packages.values() for t in package.targets],
        "items": [item.record() for item in items], "edges": edges, "artifacts": artifacts,
    }
