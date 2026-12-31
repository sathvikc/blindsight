# Review BlindSight 0.48.1

Development branch: review/blindsight-qualified-install-guidance-20261230.
Tested source: b8fc86463a83180508747148a9ec7e641aed3e31. The final evidence
commit pins the current README documentation and carries archive proof.
No tag, publication, main merge or deployment. The public PyPI name is
occupied by an unrelated project; the owner must choose and verify a
distribution identity before publication. Use fresh isolated environments.

## Quick check

```sh
git clone https://github.com/sathvikc/blindsight.git
cd blindsight
git checkout review/blindsight-qualified-install-guidance-20261230
git rev-parse HEAD
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m pip check
python -m blindsight examples/scoped-diagram/whole.png -m scoped_diagram -f json
python -m blindsight benchmark/appearance-gray-key/d2-used.png --find-occurrences-in benchmark/appearance-gray-key/d2-opaque.png -f json
```

The first example returns measured diagram data. The second should
abstain with nonopaque_image instead of reporting a false opaque match.
From this checkout install the OCR/codes extras with the local
`python -m pip install ".[ocr,codes]"` command, never the unrelated
registry project. System Tesseract and Linux OpenCV shared libraries are
separate; see [installation](../../docs/guides/installation.md).

## Full review

```sh
python -m pip install -c tools/coverage-py312.txt '.[dev,ocr,codes]' coverage build
python -m coverage run -m pytest tests -q -ra --junitxml=junit.xml
python -m coverage json -o coverage.json
python tools/check_coverage.py coverage.json --junit junit.xml --base ef46364dfa6f6ed5bebda1f3c2d52072f56ebdc7
python -m build
```

Reference 2,588 passed, legacy 2,568 passed + 20 existing AVIF capability
skips, 94.72% statements, 90.00% branch exits, no exclusions. Changed
code and coverage regression gates passed. The exact occurrence
[0.48.0 examples](review-0.48.0.md) are unchanged. A clean base-only
wheel installation has actual Python/CLI/MCP parity and no missing-reader
ambiguity. See [proof, archive checks and limits](../maintenance/0.48.1/README.md).
