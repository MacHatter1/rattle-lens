# Reading a Boomslang scan

Boomslang records what a local checkout says and how named symbols may be related. Use it to decide where to read next. Review the actual compiler output separately.

## Sources

The scanner reads UTF-8 `.rt`, `.rs`, `.antt`, `BUILD`, `BUILD.bazel`, `MODULE.bazel` and `antt-project.json` files. The snapshot includes ordinary Rust files, which can add unrelated functions in a mixed tree. It skips links and common generated directories, including `bazel-*`, `node_modules`, `.git`, `.hg`, `.svn`, `target`, `.cache`, `__pycache__` and `.venv`. Linked paths produce warnings. Choose a subdirectory for projects over 20,000 files or 64 MiB, or files over 4 MiB. A missing project, malformed token stream, invalid encoding or oversized file stops the scan.

A project is identified by its nearest source folder and literal build target. Several targets may share a directory. The scanner uses the first declaration and reports the ambiguity. It reads a Python-compatible subset of Starlark without executing it. Computed arguments, wrapper rules, conditional inclusion, generated code and workspace-level flags can change the effective build.

## Map and Impact

- **Call** follows a directly spelled function name, a simple associated function or a resolved explicit import. The number beside the destination counts call sites. Methods on an object, trait dispatch, nested function definitions, generated macros and wildcard imports can be missing. Shadowed names or disabled code can cause false links.
- **Spec** follows a named `specs` path inside a clause. AnTT references use a declaration in the file or an explicit named import. Logical binding and full module resolution require the compiler.
- **Proof** connects a declaration with a matching function or generated goal name. Matching uses prefixes, so unrelated names can collide. A crate's default tactic is labeled as available. Its presence gives no information about whether it ran.
- **Trust** records source declarations such as foreign imports, machine interfaces, native extensions, proof exclusions and axiom allowlists. An allowance can be unused. An AnTT token beginning with `?` is a possible hole. The Rust dialect and `unsafe` alone do not flag a proof exclusion.

The map draws up to 30 direct neighbors per side. The detail panel lists all links. Impact uses a breadth-first walk and displays a shortest path to each reachable symbol. Cycles terminate at the first visit. Tactic availability is omitted from Impact. A transitive path identifies a possible dependency, without establishing that every listed symbol must change.

## Evidence and identity

Record the source digest before a trusted build. Check it again when attaching evidence. For the included image project, run the following from the repository root.

```sh
python3 -m rattle_lens examples/image \
  --build-log examples/image/image-bazel.log \
  --evidence-for a72c0454689c10946ad5a020a0b8aa14dc76c3f421f60268f8db0f1b1cc3406a \
  --html lens.html
```

The digest is SHA-256 over the concatenation of sorted, project-relative filenames. Each record contains a UTF-8 POSIX path, a NUL byte, the lowercase hexadecimal SHA-256 of the original file bytes and an LF byte. Artifact hashes cover original bytes. Display text omits ANSI color sequences. The digest excludes external dependencies, the compiler, build flags, environment and caches. A matching digest alone cannot establish the origin of a log, or rule out changes during a build.

The JSON format is `rattle-lens/1`. Array indices identify items within one snapshot. Each edge has `from`, `to`, `kind`, `line`, `count` and a human-readable `basis`. The line is the call or reference site for source links and the supporting declaration for proof, tactic and build links. Repeated references use the first line and a count. Source paths and line numbers are one-based where applicable. The `artifacts` array contains imported text and extracted messages. These never alter source markers or graph links. The command accepts UTF-8 text artifacts only. No binary theorem or cryptographic proof checking takes place.

See the upstream [Rattle guide](https://github.com/anthropics/rattle/blob/main/rattle/docs/GUIDE.md) for the semantics of contract clauses and [trust assumptions](https://github.com/anthropics/rattle/blob/main/rattle/docs/THREAT_MODEL.md) for how to review verification results.
