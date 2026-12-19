"""Offline regression tests on paired Rattle and AnTT trees."""

from __future__ import annotations

from contextlib import redirect_stdout, redirect_stderr
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from rattle_lens.cli import main
from rattle_lens.model import InputError
from rattle_lens.render import as_html
from rattle_lens.scan import scan

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def links(data):
    names = [item["qualified"] for item in data["items"]]
    return {(names[e["from"]], e["kind"], names[e["to"]]): e["count"] for e in data["edges"]}


class ScanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        self.put("BUILD.bazel", 'rattle_library(name = "demo")')

    def put(self, name, text):
        path = self.repo / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(text, encoding="utf-8")
        return path

    def cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(list(map(str, args)))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_image(self):
        d = scan(EXAMPLES / "image", focus="image_kernels::duotone")
        self.assertEqual(d["items"][d["focus"]]["name"], "duotone")
        self.assertEqual(d["summary"]["functions"], 19)
        self.assertEqual(d["summary"]["contracts"], 11)
        self.assertEqual(d["summary"]["flags"], 0)
        pairs = links(d)
        self.assertEqual(pairs["image_pipe::pixel", "call", "image_kernels::duotone"], 1)
        self.assertEqual(pairs["image_kernels::duotone", "call", "image_kernels::mix"], 6)
        self.assertEqual(pairs["image_kernels::duotone", "spec", "Rattle.image_kernels.specs.duotone"], 1)
        self.assertEqual(pairs["Rattle.image_kernels.specs.duotone", "logic", "Rattle.image_kernels.specs.blend"], 6)
        self.assertEqual(pairs["image_pipe::main", "call", "image_pipe::valid"], 2)
        self.assertEqual(d["unresolved"]["call"], 4)

    def test_meter(self):
        d = scan(EXAMPLES / "meter")
        labels = {f["label"] for item in d["items"] for f in item["flags"]}
        self.assertEqual(labels, {"Foreign import", "C dependency", "Possible proof hole",
                                 "Allowed axiom", "Excluded module"})
        self.assertIn(("meter::classify", "proof", "Rattle.meter.crate.proofs.classify"), links(d))
        self.assertIn(("meter::calibration::baseline", "exclusion", "meter::unproved"), links(d))

    def test_import_and_nested_scope(self):
        self.put("src/lib.rt", """use self::m::{inc as add};
mod m { pub fn inc(x: u8) -> u8 { x } }
fn f() { add(0); m::inc(1); }""")
        self.assertEqual(links(scan(self.repo)), {("demo::f", "call", "demo::m::inc"): 2})

    def test_foreign_abi_and_method(self):
        self.put("src/lib.rt", """unsafe extern "C" { safe fn read() -> u8; }
impl Value { pub fn new() -> u8 { read() } }
fn inspect() -> u8 { Value::new() }""")
        d = scan(self.repo)
        self.assertEqual(d["summary"]["flags"], 1)
        self.assertIn(("demo::inspect", "call", "demo::impl Value::new"), links(d))

    def test_comments_strings_and_macros(self):
        self.put("src/lib.rt", '''/* fn wrong() {} /* unsafe extern */ */
macro_rules! ignore { () => { fn fabricated() {} } }
fn real() { let s = r#" fn fake() { unsafe extern \"C\" } "#; ignore!(); }''')
        d = scan(self.repo)
        self.assertEqual([i["name"] for i in d["items"]], ["real"])
        self.assertEqual(d["summary"]["flags"], 0)

    def test_clauses_and_inline_proofs(self):
        self.put("src/lib.rt", """#![total]
pub fn f(x: u8) -> u8
    requires limit { x ≤ 9 }
    ensures result_is { result ≡ x }
{ prove! { x ≤ 9 }; x }""")
        d = scan(self.repo)
        item = d["items"][0]
        self.assertEqual(item["attrs"], ["total"])
        self.assertEqual(item["clauses"][0]["label"], "limit")
        self.assertEqual(item["clauses"][-1]["kind"], "prove")
        self.assertEqual(d["summary"]["clauses"], 2)

    def test_antt_aliases_and_holes(self):
        self.put("specs/Lib.antt", "abbrev pub original : ℕ\noriginal = 0\n")
        self.put("proofs/Lib.antt", """from Rattle.demo.specs use original as value
-- axiom pub fake : Type 0
pub equal : value ≡ value
equal = ?fill
""")
        d = scan(self.repo)
        self.assertEqual(d["summary"]["flags"], 1)
        self.assertIn(("Rattle.demo.crate.proofs.equal", "logic", "Rattle.demo.specs.original"), links(d))

    def test_ambiguous_names(self):
        with self.assertRaisesRegex(InputError, "Expected one match"):
            scan(EXAMPLES / "image", focus="duotone")
        self.put("src/lib.rt", "fn a() {} fn a() {} fn b() { a() }")
        d = scan(self.repo)
        self.assertFalse(d["edges"])
        self.assertEqual(d["unresolved"]["ambiguous"], 1)

    def test_build_never_executed(self):
        path = self.repo / "would-run"
        self.put("BUILD.bazel", f'''open({str(path)!r}, "w")
rattle_library(name="demo", proved=False, unproved_tests=["test"], axioms=compute())
''')
        d = scan(self.repo)
        self.assertFalse(path.exists())
        self.assertEqual(d["summary"]["flags"], 3)
        self.assertIn("Computed setting", {f["label"] for i in d["items"] for f in i["flags"]})

    def test_project_options(self):
        self.put("antt-project.json", '{"axioms":["Prim.Axiom.ac"],"native-extensions":["nat"]}')
        self.assertEqual(scan(self.repo)["summary"]["flags"], 2)
        self.put("antt-project.json", '{"axioms":[],"axioms":[]}')
        with self.assertRaisesRegex(InputError, "Repeated"):
            scan(self.repo)

    def test_broken_source(self):
        self.put("src/lib.rt", "fn f( /*")
        with self.assertRaisesRegex(InputError, "src/lib.rt"):
            scan(self.repo)

    def test_broken_utf8(self):
        self.put("src/lib.rt", "").write_bytes(b"\xff")
        with self.assertRaisesRegex(InputError, "UTF-8"):
            scan(self.repo)

    def test_symlinks_and_ignored_paths(self):
        file = self.put("src/lib.rt", "fn a() {}")
        (self.repo / "alias.rt").symlink_to(file)
        (self.repo / "extra").symlink_to(file.parent)
        self.put("node_modules/deep/fake.rt", "fn fake() {}")
        d = scan(self.repo)
        self.assertEqual(d["summary"]["files"], 2)
        self.assertEqual(len(d["warnings"]), 2)

    def test_artifact_scope(self):
        self.put("src/lib.rt", "fn check() {}")
        source = scan(self.repo)
        log = self.put("build.log", "INFO: Build completed successfully, 2 total actions\n")
        axioms = self.put("run.verdict.axioms", "axiom number::read, of the symbol `input`\n")
        d = scan(self.repo, build_logs=[log], axioms=[axioms], evidence_for=source["source_sha256"])
        self.assertFalse(d["compiler_invoked"])
        self.assertEqual(len(d["artifacts"]), 2)
        self.assertEqual(d["items"], source["items"])
        self.assertEqual(d["artifacts"][0]["sha256"], hashlib.sha256(log.read_bytes()).hexdigest())
        self.assertEqual(d["artifacts"][1]["observations"][0]["kind"], "Foreign contract in artifact")
        self.put("src/lib.rt", "fn changed() {}")
        with self.assertRaisesRegex(InputError, "Evidence digest"):
            scan(self.repo, build_logs=[log], evidence_for=source["source_sha256"])

    def test_deterministic_and_inert(self):
        marker = "</script><script>alert(13)</script>"
        self.put("src/lib.rt", "fn f() {} // " + marker)
        d = scan(self.repo, title=marker)
        page = as_html(d)
        self.assertNotIn(marker, page)
        self.assertIn("Content-Security-Policy", page)
        self.assertEqual(page, as_html(scan(self.repo,title=marker)))

    def test_cli_policy_and_paths(self):
        output = self.repo / "map.html"
        code, out, err = self.cli(EXAMPLES / "meter", "--json", "-", "--html", output, "--fail-on-flags")
        self.assertEqual((code,err), (1,""))
        self.assertEqual(json.loads(out)["summary"]["flags"],5)
        self.assertTrue(output.read_text().startswith("<!doctype html>"))
        code, _, err = self.cli(self.repo,"--html",output,"--json",output)
        self.assertEqual(code,2)
        self.assertIn("distinct output paths",err)
        self.assertEqual(self.cli(self.repo,"--html",self.repo/"BUILD.bazel")[0],2)

    def test_no_input(self):
        blank = self.repo / "empty"
        blank.mkdir()
        self.assertEqual(self.cli(blank)[0], 2)
        self.assertEqual(self.cli(self.repo, "--fail-on-flags")[0],0)


if __name__ == "__main__":
    unittest.main()
