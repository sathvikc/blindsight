# Blindsight 0.47.1: review and test

Candidate, no publication. Fix actual native large-PNG comparison failures on Pillow10.4 and exact selected-pixel connectivity geometry on older/current supported dependencies. No API, source cap, dependency or recognition change.

[Actual diagnosis and proof](../../benchmark/legacy-compatibility-0471/README.md) · [Version decisions](README.md).

```sh
git clone https://github.com/sathvikc/blindsight.git blindsight-review
cd blindsight-review
git checkout review/blindsight-legacy-compatibility-20261230
git rev-parse HEAD
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m pip check
blindsight --version
```

Expected version 0.47.1; use the exact reviewed SHA from handoff. The PyPI distribution named `blindsight` belongs to an unrelated project; install from this checkout or its verified wheel. No publish, tag, release or main merge authorized. The current reference and older compatibility commands are in [release checklist](../../docs/guides/release-checklist.md).
