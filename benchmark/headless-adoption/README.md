# OpenCV dependency: a smaller server install, a real migration risk

**Decision: keep the current dependency.** Headless OpenCV is a better fit for a fresh, isolated BlindSight server, but changing an existing Python package dependency silently would cause two distributions to share and overwrite the same `cv2` files. This is an evidence-only study against 0.41.2, not a supported alternative install, release or dependency change.

## What we actually measured

Both environments used the official OpenCV 4.14.0.94 wheels on Linux x86-64 and the exact installed BlindSight 0.41.2 runtime. The existing package asks for `opencv-python`. For the experimental environment only, the wheel was installed without its declared dependencies after independently installing NumPy, Pillow and headless OpenCV. This is not valid current package metadata: `pip check` reports the missing declared GUI distribution.

| Linux x86-64 | GUI distribution | Headless distribution |
|---|---:|---:|
| Downloaded wheel bytes | 77,393,698 | 61,960,165 |
| Uncompressed ZIP member bytes | 211,032,154 | 168,828,506 |
| OpenCV build info GUI | Qt | NONE |
| GL libraries intentionally absent in child namespace | Import error | Correct chart stats |
| Full reference suite (same NumPy 2.5.5) | 2,341 pass | 2,341 pass |

Headless saves 15,433,533 download bytes (~19.94%) and 42,203,648 bytes of uncompressed wheel content (~20.0%). ZIP member sizes are not installed filesystem occupation. This Linux experiment does not establish smaller Windows/macOS installations or a general speed gain. The official release lists Windows x64 downloads 41.2 vs 41.0 MB; macOS ARM64 lists 46.5 MB for both. Those platforms were not run.

An isolated Linux child process saw no `libGL.so.1`, `libGLX.so.0` or `libGLdispatch.so.0` in its system library directory. GUI OpenCV imported with an error; headless measured the same public 511×341 chart and returned real stats. The host was unchanged. This isolates the missing library, not a full minimal Linux container test. [Actual no-GL result](no-gl.json).

All 2,341 source tests passed with headless, zero skips/errors/failures and the same 17 existing decoder warnings. Eight prior installed measurement plans also match across five Python/CLI/MCP paths, with identical OCR/capability results after aligning reader extras and NumPy 2.6.0. Two serialized byte totals differ by six because the test input's absolute path is six characters longer; measurement fields are identical. [Stored headless receipt](installed-headless-ocr.json.gz), [prior GUI receipt](../mcp-source-framing/audit-0.41.2-ocr.json.gz), [exact wheel hashes and counts](study.json).

## The upgrade problem

Pip treats `opencv-python` and `opencv-python-headless` as different package names, but both fill the `cv2` namespace. Their downloaded wheels have 81 common RECORD paths; three shared files differ, including the native module. An uninstall can remove files that the other distribution also expects. OpenCV's maintainers explicitly advise using only one variant.

We created a disposable metadata-only hypothetical BlindSight 0.41.3.dev0 wheel that required headless instead of GUI. We never installed it, nor installed both OpenCV variants into a working environment. Actual pip resolver dry-runs:

| Environment | Planned result |
|---|---|
| Empty | BlindSight, headless, Pillow, NumPy only |
| Existing BlindSight + GUI OpenCV | Add new BlindSight and headless; existing GUI stays |
| New install plus real imgaug 0.4.0 (requires opencv-python) | Both GUI and headless OpenCV planned |

[Reduced actual resolver plans](resolver-plans.json) retain names, versions, requested flags and relevant requirements, not configured index URLs or credentials. The third-party case uses imgaug's real metadata only; imgaug itself was never installed/run. Both OpenCV versions are pinned in all comparisons; no claim that imgaug supports modern NumPy.

The current standard dependency grammar cannot name two alternative packages as one requirement. [Default Extras (PEP 771)](https://peps.python.org/pep-0771/) is draft, not a reliable current workaround. Making OpenCV wholly optional would break the normal `pip install` workflow; splitting distributions raises migration/maintenance cost. Do not recommend an unofficial compatibility shim or manual double installation.

## Revisit only if we choose a migration explicitly

For isolated CLI/MCP usage, headless is compelling. A future deliberate switch before a public release would require a fresh isolated venv/pipx migration path, a one-variant policy, a clean install reproducible without GL, supported Python/platform CI and straightforward user guidance for applications that already require GUI OpenCV. It must not silently leave users with both. If Python API integration with GUI-dependent applications is a priority, keeping GUI and documenting Linux prerequisites is safer. Current package dependency and runtime unchanged.

## Sources and replay

- Official [GUI wheel release](https://pypi.org/project/opencv-python/4.14.0.94/) and [headless wheel release](https://pypi.org/project/opencv-python-headless/4.14.0.94/) explain the shared namespace, single-variant rule and Linux GUI dependencies.
- [Python packaging dependency specification](https://packaging.python.org/en/latest/specifications/dependency-specifiers/) describes requirements and environment markers.
- To reproduce the no-GL control, use two separate Linux venvs on the same Python and NumPy/Pillow versions, install exactly one matching OpenCV variant per environment and the same existing BlindSight wheel, then run `python no_gl_probe.py <gui-venv> <headless-venv> ../../examples/native-measurements/chart.png`. Requires bubblewrap and an x86-64 Linux library directory. This is a scratch experiment, not supported installation instructions. Never modify host libraries.
- To reproduce the resolver decision, copy the source to a disposable directory, replace only the dependency name and give the experimental package a distinct dev version, build a wheel, and run `pip install --dry-run --report <file> <experimental-wheel>` (pin both OpenCV variants with a constraints file; for the third-party case add `imgaug==0.4.0`). Do not install the experimental wheel in an existing working environment.
