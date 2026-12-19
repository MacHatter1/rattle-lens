"""Emit standalone, immutable HTML. Repository strings stay out of executable code."""

from __future__ import annotations

import base64
import hashlib
from importlib.resources import files
import json
import re

CONTROL = re.compile(r"[\x00-\x09\x0b-\x1f\x7f-\x9f\u200e\u200f\u2028-\u202e\u2066-\u2069]")


def plain(text):
    return CONTROL.sub(lambda m: f"\\u{ord(m[0]):04x}", text)


def as_json(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def summary(data):
    count = data["summary"]
    lines = [
        f"Boomslang · {data['name']}",
        f"{count['files']} files · {count['functions']} functions · {count['contracts']} with written clauses",
        f"{count['links']} inferred links · {count['flags']} review markers · {len(data['artifacts'])} supplied artifacts",
        f"Source SHA-256  {data['source_sha256']}",
        "Static source scan. No compiler or proof checker was run.",
    ]
    for item in data["items"]:
        for flag in item["flags"]:
            lines.append(f"{item['path']}:{flag['line']}  {flag['label']}  {item['name']}")
    lines.extend(f"Warning  {warning}" for warning in data["warnings"])
    return plain("\n".join(lines))


def checksum(text):
    return base64.b64encode(hashlib.sha256(text.encode()).digest()).decode("ascii")


def as_html(*snapshots):
    folder = files("rattle_lens").joinpath("assets")
    template = folder.joinpath("index.html").read_text(encoding="utf-8")
    css = folder.joinpath("lens.css").read_text(encoding="utf-8")
    js = folder.joinpath("lens.js").read_text(encoding="utf-8")
    data = json.dumps(snapshots, ensure_ascii=False, separators=(",", ":"))
    data = data.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    return (template.replace("{{sha_css}}", checksum(css)).replace("{{sha_js}}", checksum(js))
            .replace("{{css}}", css).replace("{{js}}", js).replace("{{data}}", data))
