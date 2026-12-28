# Same MIT terms, modern package metadata

**Decision:** Keep the project's existing MIT license and its exact 1,071-byte text. Declare it with `license = "MIT"` and `license-files = ["LICENSE"]`. Current setuptools warns that the old TOML table needs replacing by February 18, 2027. The [setuptools migration guide](https://setuptools.pypa.io/en/stable/userguide/license_migration.html) explains the change. The [Python Packaging User Guide](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/) lists 77.0.3 as the minimum setuptools version for these fields. [PEP 639](https://peps.python.org/pep-0639/) defines the expression and file fields.

| How you install | What changes |
| --- | --- |
| Existing installation or wheel | No new runtime dependency. Python 3.10+ and all 43 packaged Python files stay the same. |
| Normal isolated source build | The installer obtains a compatible build backend if needed; it need not replace setuptools in your application. |
| Offline or no-isolation source build | Supply setuptools **77.0.3 or newer**, or use a prebuilt wheel. The previous minimum was 68. |

Setuptools 68.0.0 really could build the old metadata and rejects the new license string. Keeping `setuptools>=68` would promise a build that does not work. Keeping the old table instead would retain the warning and postpone the migration.

## Checked builds

- The pinned full suite passed all 1,810 tests, with no skips. The strict coverage gate held at 5,312/5,742 statements and 2,077/2,420 branch exits with no exclusions. Eleven distribution/coverage tooling tests passed separately.
- Python 3.10.22 and 3.12.16, each with setuptools 77.0.3 **and** 84.2.1: all four source archives and their wheels built without the license-table warning. [Recorded fields and sizes](builds.json).
- In each combination, a fresh wheel install (without setuptools) and a fresh direct source-archive install (with the selected backend) passed installed Python, CLI and MCP checks. Eight installs total. The MIT file bytes matched source, wheel and installed copy; the source archive and installed metadata both identified MIT.
- One additional, normally isolated Python 3.10 install started with setuptools 68.0.0. Pip selected 84.2.1 in its build environment, installed the source package successfully and left 68.0.0 in the caller's environment. A deliberate no-isolation attempt with 68.0.0 failed on both Python versions.
- With Python 3.12.16 and setuptools 84.2.1, the wheel changed from 156,771 to 156,877 bytes. Only METADATA and RECORD changed: the SPDX expression replaces the old license field and the long description explains the source-build requirement. Runtime requirements, CLI entry points and all package code stayed identical. No speed or size improvement is claimed. An old 68-built wheel placed the license at `.dist-info/LICENSE`; both tested new backends use `.dist-info/licenses/LICENSE`.

The license SHA-256 is `a65486f4ced4ef22bdb70dcf821465f07aedc168931df09844802aef5e536835`. This is a packaging change to an unpublished development version, not relicensing or a release.

## Repeat one matrix row

In separate fresh environments, substitute either tested Python and backend:

```sh
# Builder
python -m pip install 'setuptools==77.0.3' wheel build
SOURCE_DATE_EPOCH=1798000000 python -m build --no-isolation --outdir /tmp/blindsight-dist

# Fresh base-only environment, no OCR or codes extra
python -m pip install /tmp/blindsight-dist/*.whl
python -I tools/check_distribution.py /tmp/blindsight-dist

# Another fresh environment, source install through that exact backend
python -m pip install 'setuptools==77.0.3' wheel
python -m pip install --no-cache-dir --no-build-isolation /tmp/blindsight-dist/*.tar.gz
python -I tools/check_distribution.py /tmp/blindsight-dist
```

The distribution checker compares the installed package with the local checkout; run it from the repository root. For a normal isolated source install, omit `--no-build-isolation`. A package cache or local wheelhouse may supply dependencies; this was not a network-disconnected install test.
