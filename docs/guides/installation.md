# Install Blindsight

Use Python 3.10 or later with compatible dependency wheels. CI checks Python 3.10 and 3.12; 3.12 is a good choice for the examples below.

Use the source checkout or a locally built wheel. The public PyPI project [blindsight](https://pypi.org/project/blindsight/) belongs to a different project; `pip install blindsight` does not install this library. A distribution name must be chosen before any PyPI release. The Python import and CLI names below refer to this checkout. If you already have the unrelated package installed, use a fresh environment rather than overwriting it.

## Linux system libraries

Blindsight does not open desktop windows. Its current dependency is nevertheless `opencv-python`, the GUI-capable OpenCV wheel, which may need system libraries on minimal Linux hosts. On Ubuntu/Debian, if importing OpenCV fails with `libGL.so.1: cannot open shared object file`, install [libgl1](https://packages.ubuntu.com/noble/libgl1) using your system package manager:

```sh
sudo apt-get install libgl1
```

If the loader reports a different missing shared library, install its distribution-provided runtime package. For example, on Ubuntu 24.04, `libglib-2.0.so.0` is provided by [libglib2.0-0t64](https://packages.ubuntu.com/noble/libglib2.0-0t64). These are Linux prerequisites, not Python extras. No desktop session is required.

After installing in your chosen environment, check `python -c "import cv2; print(cv2.__version__)"` and `python -m pip check`. Keep only one OpenCV distribution in that environment. The [OpenCV maintainers](https://pypi.org/project/opencv-python/) warn that the GUI, headless and contrib packages share the `cv2` namespace. Do not add headless OpenCV alongside the current dependency or replace it manually; the current package metadata requires `opencv-python`. Use a fresh virtualenv or pipx environment if another application needs a different OpenCV variant.

There are three install paths — pick based on what you need. For a wheel you built from this checkout, use the actual local wheel path instead of a registry name. Extras work the same way, for example `python -m pip install "/path/to/blindsight-0.48.1-py3-none-any.whl[ocr,codes]"`. Replace the filename with your built wheel.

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

For explicit known-text language selection, install the relevant Tesseract language data yourself and check the codes with `tesseract --list-langs`. For example, on Debian/Ubuntu, the Telugu and Hindi packs are `tesseract-ocr-tel` and `tesseract-ocr-hin`. [Official data-file instructions](https://tesseract-ocr.github.io/tessdoc/Data-Files.html) and [known-text language options](../reference/text-locations.md#text-in-another-language). The normal descriptor and English defaults remain unchanged.
