# <img src="docs/icon.svg" width="42" alt=""> Boomslang · Rattle Lens

**See where a proof depends on a promise.**

Follow a [Rattle](https://github.com/anthropics/rattle) function to its specification. Trace which callers an edit might affect and see where a repository depends on foreign code, a custom axiom or an excluded module.

**[Explore the dependency map ↗](https://machatter1.github.io/rattle-lens/demo.html)** &nbsp;·&nbsp; [Map your project](#map-your-own-repository) &nbsp;·&nbsp; [How the scanner works](docs/scanning.md)

[![Tracing an image filter and inspecting a foreign assumption in a second project](docs/demo.gif)](https://machatter1.github.io/rattle-lens/demo.html)

## Two things to try

You can [download the self-contained map](demo.html?raw=1) and open it offline.

1. In **Image pipeline**, open `duotone` and follow the green link to its AnTT specification. Select `adjust`, then **Impact** to follow the paths back to the rendering code. **Evidence** opens the [recorded Bazel log](examples/image/image-bazel.log) for the sample source snapshot.
2. Switch to **Meter fixture** and open **Trust**. Select the foreign import to see what callers assume about the sensor. The intentionally incomplete fixture also has a named proof hole, an allowed axiom, a C dependency and an excluded module.

## Map your own repository

From this checkout, run Python 3.10 or newer. The scanner uses the standard library and requires no Rattle installation.

```sh
python3 -m rattle_lens examples/image --html lens.html --json map.json
```

Open `lens.html` in a browser. The map runs offline. Press `/` to search symbols, select a node to follow it, and open **View source** for the surrounding file. **Open scan** adds another JSON snapshot to the current browser session.

To install the command in a virtual environment, use the following from the checkout.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/rattle-lens examples/image --focus image_kernels::duotone --html lens.html
```

| Option | Purpose |
| --- | --- |
| `--html FILE` | Generate a standalone explorer. |
| `--json FILE` | Save the full snapshot. Use `-` for standard output. |
| `--focus NAME` | Start on a unique symbol or qualified name. |
| `--title NAME` | Change the project label in the explorer. |
| `--build-log FILE` | Include a local text log. Repeat for several logs. |
| `--axioms FILE` | Include a text `.verdict.axioms` artifact. Repeat as needed. |
| `--evidence-for SHA256` | Require the scanned sources to match a digest recorded at build time. |
| `--fail-on-flags` | Exit 1 when review markers are found, after writing the report. |

A normal scan exits 0. Input and usage errors exit 2. Output files at the chosen paths are replaced. **Reports include source code and the supplied logs.** Inspect both for private information before sharing.

## What a line means

A line is a source-level inference. A named proof, a default tactic or a clean Trust panel cannot tell you whether verification ran. Check **Evidence** separately. The scanner never invokes a compiler, evaluates build scripts or treats an uploaded artifact as authenticated. Read the [Image build record](examples/image/README.md) and [Rattle threat model](https://github.com/anthropics/rattle/blob/main/rattle/docs/THREAT_MODEL.md) for the scope of the example.

## Development

```sh
python3 -m unittest discover -s tests
python3 scripts/build_demo.py --check
npm ci --ignore-scripts
npx playwright install chromium
npm test
```

Node 22.12+ is only needed for browser tests. Use `LENS_BROWSER=firefox` or `LENS_BROWSER=webkit` after installing the respective Playwright browser. Regenerate the demo with `python3 scripts/build_demo.py`.

## Credits

[MIT](LICENSE). The tokenizer derives from Rattle Diff under its [MIT license](docs/LICENSE-lexer.txt). The [image fixture](examples/image) uses the [Rattle Image source license](examples/image/LICENSE). Boomslang is an independent project for Anthropic’s research preview.

---

[Three-step tour](https://machatter1.github.io/rattle-arcade/guide/#lens/1) · [Rattle Field Guide](https://machatter1.github.io/rattle-arcade/guide/) · [Related project · Kingsnake (Rattle Mutate)](https://github.com/MacHatter1/rattle-mutate)
