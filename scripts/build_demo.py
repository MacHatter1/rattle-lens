"""Refresh the two local examples in demo.html without a package install."""

import argparse
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from rattle_lens.scan import scan
from rattle_lens.render import as_html

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--check", action="store_true")
args = parser.parse_args()
image = scan(root / "examples/image", title="Image pipeline", focus="image_kernels::duotone",
             build_logs=[root / "examples/image/image-bazel.log"],
             evidence_for="a72c0454689c10946ad5a020a0b8aa14dc76c3f421f60268f8db0f1b1cc3406a")
meter = scan(root / "examples/meter", title="Meter fixture", focus="meter::alarm")
html = as_html(image, meter).encode()
destination = root / "demo.html"
if args.check:
    if destination.read_bytes() != html:
        raise SystemExit("Run python3 scripts/build_demo.py to regenerate demo.html")
    print("Demo matches both example projects")
else:
    destination.write_bytes(html)
    print("Wrote", destination)
