# Blindsight 0.46.1: review and test

**Candidate, not a publication.** This release removes an unnecessary full decoded RGB copy before selected working-image preparation. There is no new API, detector, input limit or recognition claim. The public PyPI name `blindsight` belongs to an unrelated project; install this checkout or its wheel instead.

![Actual installed package measurements across four independent public sources](../../benchmark/owned-rgb-copy/installed-proof.png)

[Frozen investigation and actual installed results](../../benchmark/owned-rgb-copy/README.md) · [Exact package checks](../../benchmark/owned-rgb-copy/release-checks.json) · [Version decisions](README.md). The full default descriptor's measured peak did not materially decrease; the selected preparation and stats/structure/shapes peaks did. The NIST visual module subset increased by 3.3MiB and timing varied. Output and ownership behavior are unchanged in the tested cases.

## Install and try

```sh
git clone https://github.com/sathvikc/blindsight.git blindsight-review
cd blindsight-review
git checkout review/blindsight-owned-rgb-copy-20261229
git rev-parse HEAD
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m pip check
blindsight --version
```

Verify the final exact commit in the handoff. Expected `0.46.1`. [Linux/OpenCV troubleshooting](../../docs/guides/installation.md#linux-system-libraries).

No new command is necessary. Choose an ordinary high-resolution RGB JPEG or PNG; for example, a 12MP phone photo.

```sh
blindsight photo.jpg -m stats,structure,shapes -f json
```

The selected output remains the same. Use the [table reader option](review-0.46.0.md), [4K crop](review-0.45.0.md) or [exact color and OCR guides](review-0.43.0.md) as before. The performance benefit is local to preparation, not a new ability to infer objects or semantics.

## Full validation (optional)

```sh
python -m pip install -c tools/coverage-py312.txt '.[dev,ocr,codes]' coverage
python -m pip install build
python -m coverage run -m pytest tests -q -ra --junitxml=junit.xml
python -m coverage json -o coverage.json
python tools/check_coverage.py coverage.json --junit junit.xml --base 9c2de8d44f2a813f99b8fb3da92ed225542ded3e
python -m unittest discover -s tools/tests
SOURCE_DATE_EPOCH=1798531200 python -m build
repo=$(pwd)
python -m venv /tmp/blindsight-0461-wheel-review
/tmp/blindsight-0461-wheel-review/bin/python -m pip install "$repo"/dist/*.whl
(cd /tmp && /tmp/blindsight-0461-wheel-review/bin/python -I "$repo/tools/check_distribution.py" "$repo/dist")
```

Pinned Linux Python3.12: 2,499 tests passed, zero skipped/failed/errors, 17 existing warnings; 6,589/6,971 statements and 2,679/2,992 branch exits, no exclusions. Strict changed-line gate and 11 helper tests passed. Fourteen installed plans in five transports per version, actual plugin/lifetime and old Pillow compatibility verified. Wheel 190,878 bytes, 230 bytes larger than 0.46.0 (+0.12%); runtime file count and dependencies unchanged. Actual installed common-dependency measurements are in the evidence. Wheel SHA-256 `6a3d0a6c519cf32eba7969558718589337d7d65ac0298a434ad2f5ecbbbf2af3`, byte-identical evidence rebuild. Both sdist member sets, contents and modes match; generated timestamps vary. See the exact hashes in the linked release checks. No new dependencies, tag, release or publication.
