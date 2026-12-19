"""Read a local tree and write a static map. Compilers are never executed."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
import tempfile

from . import __version__
from .model import InputError
from .render import as_html, as_json, plain, summary
from .scan import scan
from .sources import relevant


def write(path, content):
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="rattle-lens", description="Map Rattle sources and AnTT links offline. Reports contain source text."
    )
    parser.add_argument("directory", type=Path, help="project directory")
    parser.add_argument("--html", type=Path, help="write a standalone HTML explorer")
    parser.add_argument("--json", help="save an importable JSON snapshot or use - for stdout")
    parser.add_argument("--title", help="project display name")
    parser.add_argument("--focus", help="open on an unambiguous name or qualified identifier")
    parser.add_argument("--build-log", action="append", type=Path, default=[], help="attach a text build log")
    parser.add_argument("--axioms", action="append", type=Path, default=[], help="attach a *.verdict.axioms file")
    parser.add_argument("--evidence-for", metavar="SHA256", help="reject artifacts for a different source digest")
    parser.add_argument("--fail-on-flags", action="store_true", help="exit 1 if any review markers are present")
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    args = parser.parse_args(argv)
    try:
        destinations = [args.html] if args.html else []
        if args.json and args.json != "-":
            destinations.append(Path(args.json))
        seen = {p.resolve() for p in [*args.build_log, *args.axioms]}
        for path in destinations:
            if relevant(path) or path.is_symlink() or path.resolve() in seen:
                raise InputError(f"Choose distinct output paths outside source and evidence files: {path}")
            if not path.parent.is_dir() or (path.exists() and not path.is_file()):
                raise InputError(f"Choose a file in an existing directory: {path}")
            seen.add(path.resolve())
        data = scan(args.directory, focus=args.focus, title=args.title,
                    build_logs=args.build_log, axioms=args.axioms, evidence_for=args.evidence_for)
        if args.html:
            write(args.html, as_html(data))
        if args.json == "-":
            sys.stdout.write(as_json(data))
        else:
            if args.json:
                write(Path(args.json), as_json(data))
            print(summary(data))
        return int(args.fail_on_flags and data["summary"]["flags"] > 0)
    except (InputError, OSError, UnicodeError) as exc:
        print("rattle-lens:", plain(str(exc)), file=sys.stderr)
        return 2
