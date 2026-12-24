# Install Blindsight

Use Python 3.10 or later with compatible dependency wheels. CI checks Python 3.10 and 3.12; 3.12 is a good choice for the examples below.

There are three install paths — pick based on what you need:

## Run it from anywhere (recommended for just using the CLI)

Use [`pipx`](https://pipx.pypa.io) to install the package in an isolated environment and put its commands on your `PATH` without activating a virtual environment:

```bash
pipx install .                # from inside this repo, one-time
pipx install ".[ocr]"         # + OCR/tables support (pytesseract)
```

```bash
cd ~/anywhere/at/all
blindsight photo.jpg          # just works — no cwd, no venv activation
blindsight-mcp                # ditto for the MCP server
```

This also works well for [MCP setup](mcp.md): the client can start the installed command from its own working directory.

## Quick run, no install

To run `python blindsight.py photo.jpg` from the source checkout:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt        # includes pytesseract (OCR's Python side)
```

This does **not** register the `blindsight` / `blindsight-mcp` commands, and `import blindsight` only resolves from the repo root (it's not on `sys.path` anywhere else). For those, use `pipx` (above) or the editable install (below) instead.

## Editable install (working on Blindsight itself)

To work on source without reinstalling after every edit:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e .              # base: default modules; OCR requires the optional extra
pip install -e ".[ocr]"       # + adds pytesseract, for the ocr/tables modules
pip install -e ".[codes]"     # + optional ZXing-C++ reader
pip install -e ".[dev]"       # + pytest, to run the test suite
```

Extras compose, e.g. `pip install -e ".[ocr,dev]"`. This also gives you the `blindsight` / `blindsight-mcp` commands and `import blindsight` from any directory, but only while `.venv` is activated — for a command that works in a fresh shell with no activation step, use `pipx` above instead.

## OCR's system dependency

Any install path above gives you the `pytesseract` *Python* package (if you used the `[ocr]` extra, or `requirements.txt`), but OCR also needs the system **Tesseract** binary — a separate install:

```bash
# macOS
brew install tesseract
# Ubuntu / Debian
sudo apt-get install tesseract-ocr
```

If the Python package or system binary is missing, OCR reports `unavailable` rather than failing extraction. Tables can still report geometry with text unavailable; other modules continue.
