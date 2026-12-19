"""Read direct build declarations in the Python-compatible Starlark subset."""

from __future__ import annotations

import ast
import json
from pathlib import PurePosixPath

from .model import InputError, Item, Package

OPTIONS = {
    "axioms": ("Allowed axiom", "The target allows this assumption. Its use requires a verdict to confirm."),
    "unproved": ("Excluded module", "The module is listed as unproved."),
    "unproved_tests": ("Test exclusion", "The target skips this module in its tests."),
    "proved": ("Proofs disabled", "This build rule disables proofs."),
    "proves_on_build": ("Checks deferred", "The normal build may skip checking this library."),
    "cc_deps": ("C dependency", "The crate lists a C dependency."),
    "rust_deps": ("Rust dependency", "The crate lists a Rust dependency."),
    "logic": ("Logic dependency", "The target adds a proof logic dependency."),
    "processor": ("Processor assumption", "The target specifies a processor model."),
    "native-extensions": ("Native extension", "This AnTT project uses a native extension."),
}
BOOL_FIELDS = {"proved", "proves_on_build"}


def literal_string(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def entries(node):
    if isinstance(node, (ast.List, ast.Tuple)):
        for part in node.elts:
            yield literal_string(part), part
    else:
        yield literal_string(node), node


def display_name(folder: str) -> str:
    return PurePosixPath(folder).name or "crate"


def parse_build(path: str, text: str, warnings: list[str]) -> tuple[Package, list[Item]]:
    try:
        tree = ast.parse(text)
    except (SyntaxError, RecursionError) as exc:
        raise InputError(f"Unreadable build declaration ({exc})") from exc
    folder = str(PurePosixPath(path).parent)
    package = Package(folder, display_name(folder))
    flags = []
    lines = text.split("\n")
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
            continue
        rule = node.func.id
        if not rule.startswith("rattle_") and rule not in {"program_test", "antt_library"}:
            continue
        args = {kw.arg: kw.value for kw in node.keywords}
        name = literal_string(args.get("name"))
        if name is None:
            warnings.append(f"{path}:{node.lineno} uses a computed or missing {rule} name")
            name = display_name(folder)
        target = {"name": name, "rule": rule, "line": node.lineno, "path": path, "dependencies": []}
        if "deps" in args:
            for dep, part in entries(args["deps"]):
                if dep is None:
                    warnings.append(f"{path}:{part.lineno} dependency expression was not expanded")
                else:
                    target["dependencies"].append(dep)
        package.targets.append(target)
        if len(package.targets) == 1:
            package.name = name
        if None in args:
            warnings.append(f"{path}:{node.lineno} options supplied with **kwargs were not expanded")
        for key, value in args.items():
            if key not in OPTIONS:
                continue
            if key in BOOL_FIELDS and isinstance(value, ast.Constant) and value.value is True:
                continue
            for label, part in entries(value):
                title, detail = OPTIONS[key]
                if key in BOOL_FIELDS and isinstance(part, ast.Constant) and part.value is False:
                    label = "False"
                if label is None or key in BOOL_FIELDS and label != "False":
                    title = "Computed setting"
                    detail = "The source expression is unresolved. Inspect the evaluated build rule."
                    label = lines[part.lineno - 1].strip()[:120]
                mark = Item("build", label, name, path, part.lineno, part.end_lineno or part.lineno,
                            f"{name}::{key}", f"{key} = {label}")
                mark.mark(title, detail)
                flags.append(mark)
    if len(package.targets) > 1:
        warnings.append(f"{path} declares multiple targets. File ownership uses the first declaration.")
    return package, flags


def project_flags(path: str, text: str) -> list[Item]:
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise InputError(f"Repeated project option {key}")
            result[key] = value
        return result

    try:
        obj = json.loads(text, object_pairs_hook=unique)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise InputError("Invalid AnTT project file") from exc
    if not isinstance(obj, dict):
        raise InputError("Expected an AnTT project object")
    crate = obj.get("name")
    crate = crate if isinstance(crate, str) else "AnTT"
    found = []
    for key in ("axioms", "native-extensions"):
        names = obj.get(key, [])
        if not isinstance(names, list) or any(not isinstance(name, str) for name in names):
            raise InputError(f"Expected a list of names in {key}")
        for name in names:
            # The names can be JSON-escaped. Show the full file instead of guessing a line.
            item = Item("build", name, crate, path, 1, text.count("\n") + 1, f"{crate}::{key}", f"{key} = {name}")
            item.mark(*OPTIONS[key])
            found.append(item)
    return found
