"""Collect source snapshots without following repository links or running code."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import stat

from .model import InputError

IGNORED = {".git", ".hg", ".svn", ".venv", ".cache", "__pycache__", "node_modules", "target"}
NAMED = {"BUILD", "BUILD.bazel", "MODULE.bazel", "antt-project.json"}
MAX_FILE = 4 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
MAX_FILES = 20_000
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def relevant(path: Path) -> bool:
    return path.suffix in {".rt", ".antt", ".rs"} or path.name in NAMED


def read_file(path: Path, limit: int = MAX_FILE) -> bytes:
    if not stat.S_ISREG(path.lstat().st_mode):
        raise InputError(f"{path} is not a regular file")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise InputError(f"{path} changed during the scan")
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise InputError(f"{path} exceeds the {limit // 1024} KiB input limit")
    return raw


def collect(root: Path) -> tuple[dict, str, list]:
    if not root.is_dir() or root.is_symlink():
        raise InputError("Choose a project directory, excluding symbolic links")
    warnings = []
    sources = {}
    total = 0
    digest = hashlib.sha256()

    def failed(exc):
        raise InputError(f"Cannot read a project directory: {exc}")

    for directory, folders, files in os.walk(root, onerror=failed, followlinks=False):
        parent = Path(directory)
        kept = []
        for name in sorted(folders):
            if name in IGNORED or name.startswith("bazel-"):
                continue
            path = parent / name
            if path.is_symlink():
                warnings.append(f"Skipped linked directory {path.relative_to(root)}")
            else:
                kept.append(name)
        folders[:] = kept
        for name in sorted(files):
            path = parent / name
            if not relevant(path):
                continue
            key = path.relative_to(root).as_posix()
            if CONTROL.search(key) or not key.isprintable():
                raise InputError(f"Unexpected characters in source path {key!r}")
            if path.is_symlink():
                warnings.append(f"Skipped linked source {key}")
                continue
            data = read_file(path)
            total += len(data)
            if total > MAX_TOTAL or len(sources) >= MAX_FILES:
                raise InputError("Large project. Choose a subdirectory up to 64 MiB or 20,000 files")
            try:
                text = data.decode("utf-8-sig")
            except UnicodeDecodeError as err:
                raise InputError(f"{key} needs UTF-8 text") from err
            if "\0" in text:
                raise InputError(f"{key} contains binary data")
            sources[key] = {"text": text.replace("\r\n", "\n"), "sha256": hashlib.sha256(data).hexdigest()}
    if not sources:
        raise InputError("No Rattle, AnTT or build sources found")
    for key, entry in sorted(sources.items()):
        digest.update(key.encode() + b"\0" + entry["sha256"].encode() + b"\n")
    return sources, digest.hexdigest(), warnings
