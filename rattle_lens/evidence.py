"""Keep artifact observations separate from source facts and inferred edges."""

from __future__ import annotations

import hashlib
from pathlib import Path
import re

from .model import InputError
from .sources import read_file

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
FOREIGN = re.compile(r"^axiom ([^,\s]+), of the symbol `([^`\n]+)`\s*$")
LOGIC = re.compile(r"^(?:axiom\s+)?((?:\w+\.)+[\w-]+)\s*:")


def artifact(path: Path, kind: str) -> dict:
    raw = read_file(path)
    try:
        data = ANSI.sub("", raw.decode("utf-8"))
    except UnicodeError as exc:
        raise InputError(f"Expected a UTF-8 text artifact at {path}") from exc
    if "\0" in data:
        raise InputError(f"Binary data in {path}")
    observations = []
    for i, line in enumerate(data.splitlines(), 1):
        label = None
        if FOREIGN.match(line):
            label = "Foreign contract in artifact"
        elif LOGIC.match(line) and kind == "axioms":
            label = "Logic declaration in artifact"
        elif "this verdict is conditional" in line:
            label = "Conditional verdict message"
        elif kind == "build":
            if re.search(r"^(?:INFO: )?Build completed successfully\b", line):
                label = "Bazel success message"
            elif line.startswith(("ERROR:", "error:", "    goal ", "FAIL:")):
                label = "Diagnostic"
            elif line.startswith("Target "):
                label = "Target message"
        if label:
            observations.append({"kind": label, "line": i, "text": line[:500]})
    return {"kind": kind, "name": path.name, "sha256": hashlib.sha256(raw).hexdigest(),
            "text": data, "observations": observations}
