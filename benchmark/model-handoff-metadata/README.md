# Model handoff: intended metadata and a temporary-path error fix

**Decision:** keep existing module defaults, labels and coordinate notices. Document how to share selected evidence. Correct a specific disclosure: a malformed inline image could cause a decoder error to include the server-generated temporary filename and its directory. This is not a new privacy or redaction feature.

## What the synthetic tests show

The [frozen protocol](PROTOCOL.md) precedes the baseline. [Frozen fixtures](frozen.json) contain only authored graphics, invented EXIF/GPS/date/serial/comment/path markers and a copy of the repository's public QR example. The tagged/untagged JPEG and PNG controls have identical decoded RGB. The loopback URL contains a made-up query token; no external host or real/private image was used. The deliberately bad inline bytes are not a real image.

| Request | Actual evidence |
|---|---|
| Default JPEG/PNG descriptor | Full source label; EXIF date `2041-02-03`, invented make/model, `gps: "available"`, display orientation; OCR can read the visible `VISIBLE 4827`. |
| Explicit stats/colors | No EXIF module or its invented values; source label and measured orientation envelope remain. |
| Change only the Python descriptor's source label | Label becomes `image`; date/device and visible OCR still remain. |
| Budget 800 or 1,200 characters | EXIF omitted as a complete section, but source label and visible OCR still present. Budget 400 fails. |
| MCP local, URL and inline | Caller paths and full requested URLs (including query) are echoed; successful URI/base64 uses `<data URI>` or `<base64 image>`. These are output labels, not anonymized tool arguments. |
| MCP crop | Source label and original orientation/crop metadata survive; selected EXIF is `present: false` for the derived crop. |
| Pairwise/color on these inputs | Locator/comparison/occurrence abstain on the simple scene, viewport reports identical raster, color is measured; none of these returned synthetic source-label/metadata markers. |
| Explicit metadata-free JPEG display PNG proxy | 480×720 decoded raster, no file EXIF or textual/profile info; selected stats/colors exactly match the original's explicit display view. Visible OCR still returns `VISIBLE 4827`. |
| Deliberate code selection | The public QR fixture returns its actual Lume.js URL; metadata exclusion is not removal of pixel content. |

Serial, artist, copyright, description, user comment, JPEG comment, GPS processing-method and PNG text-chunk canaries did not appear in the 283 successful recorded representations. The direct EXIF object had exactly present/date/device/GPS-presence/orientation as above. A separate [48-check supplement](gps.json) checks the two distinctive **decoded** GPS decimal components (15.555 and 24.444), not just the original rational-string canaries, across both installed versions, CLI and native strict MCP. Their literal strings are absent. These canary observations do not prove absence under every possible encoding or anonymization of arbitrary image content.

The compact default JPEG descriptor was **3,251 UTF-8 bytes**, stats/colors 1,168, neutral proxy stats/colors 906, and the selected stats data object 215. These are actual serialized byte counts for this one synthetic image, not tokenizer costs or a privacy score. Share just the needed fields rather than both native and text copies. [User recipe](../../docs/guides/model-handoff.md).

## Correct the isolated error

Before 0.31.4, a deliberately malformed data URI or bare-base64 source caused errors such as:

```text
error: could not process image: cannot identify image file '<test-root>/TEMP_DIR_CANARY_93817/blindsight-<generated-file>'
```

The canary was in the server's synthetic TMPDIR, not in the input. After the correction:

```text
error: could not process image: cannot identify image file '<temporary image>'
```

The exact known generated source or crop path strings are replaced (including quoted/escaped representations). Error details, status and caller-supplied paths/URLs otherwise stay as before. Temporary files are still cleaned up. This does not claim every OS error, plugin message, warning, log or client transport is sanitized.

The [base](base.json.gz) and [candidate](candidate.json.gz) installed audit receipts contain 315 records (repeated text/JSON/native representations rather than 315 independent images). Twenty malformed neutral-inline errors exposed the temp canary before and zero after; all other 295 records are exactly unchanged on the same machine, including all 283 successful representations, the local-file and budget errors. Native strict structured results passed their schemas and matched text JSON. The measurement records normalize workspace prefix, ephemeral loopback port and generated filenames in error text/hash; reported byte sizes are actual for each local run.

## Reproduce and verify

Use Python 3.12, Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0, pytesseract 0.3.13/Tesseract 5.5.0 and DejaVu Sans. Install the two wheels separately with existing OCR/dev/code extras. Generate before measuring, run from outside the package source directory:

```sh
p=/path/to/blindsight/benchmark/model-handoff-metadata
/base/bin/python "$p/freeze.py" /tmp/invented > /tmp/frozen.json
cmp "$p/frozen.json" /tmp/frozen.json
OMP_THREAD_LIMIT=1 /base/bin/python "$p/measure.py" /tmp/invented /tmp/base.json
OMP_THREAD_LIMIT=1 /candidate/bin/python "$p/measure.py" /tmp/invented /tmp/candidate.json
python "$p/compare.py" /tmp/base.json /tmp/candidate.json
```

The base commit is `7a31a446f3e7145bf08129ec970be7a1b8300ad0` (0.31.3). Frozen manifest SHA256 `7fc73df3902522ee0de9f7bc1e85b0f9e463f8ffd85b4b786ec7a71f0a5d6075`; protocol SHA256 `0e189382c31cbded5165206877e1a58c4e8505ca5be8f3af76aad6c0ccdefc79`. The receipts include only synthetic canaries, normalized output digests and selected actual fields.

Supplementary [installed parity](parity.json) verifies 18 default CLI text/JSON results (nine inputs), 236 archived geometric replies and eight archived descriptor results exactly. Use `verify_parity.py` with base venv, candidate venv, base wheel path, candidate wheel path, frozen fixture directory and receipt path. `gps_probe.py` takes base venv, candidate venv, fixture directory and receipt path. All expected historical inputs remain local repository fixtures; no new model or network dependency.

The local cold-process session median including ten valid stats calls was 0.431→0.423 seconds; ten malformed-inline calls 0.333→0.336 seconds (three runs per phase). These observations are small, machine-dependent and not a speed claim. Package membership stays at 49 entries with only version, MCP server, METADATA and RECORD changed; no new module or dependency. Pre-README-link candidate wheel 157,871→158,229 bytes. The final documentation-link refresh changes only the packaged long description and RECORD.

Full candidate regression: 1,613 tests passed, 13 warnings. The 33 new focused tests also passed on Pillow 13.0.0 and 10.4.0, including five supported protocol/format combinations, quoted scratch names, unchanged caller-path errors, and a supplementary controlled failure after crop creation that exercises both generated names and cleanup. The focused MCP suite passed 86 tests.

## Independent-review correction (same unreleased 0.31.4)

The reviewer found a standard Python formatting edge: when a single-string built-in KeyError already contains a quoted generated filename, converting the exception to text can escape the filename a second time. Quotes, backslashes and newlines in a path can then evade the original exact-string replacement. This was reproduced in six synthetic regressions (four direct cases and two injected MCP describe/crop failures); it was not observed in the original built-in image decoder cases.

The helper now masks exact raw/ordinary quoted filename strings inside that single built-in KeyError string argument, then lets Python format the sanitized KeyError normally. It retains the ordinary missing-argument prefix, caller-provided detail and cleanup. Custom or arbitrarily nested exception representations, other error details, and arbitrary plugin output remain outside this narrow correction.

The frozen inputs regenerated byte-for-byte, and the entire 315-record corrected candidate replay was **byte-identical** to the prior candidate receipt (decompressed SHA256 `325046a05124278783182241beb2187d3e3c51f23d6f0cb104da07afbc3548cb`). All 295 original unaffected records remain exact and all 20 original decoder errors remain corrected; no frozen fixture, protocol or earlier receipt was changed. [Fresh installed parity](keyerror-parity.json) rechecks all 18 default CLI results, 236 historical geometry replies and eight archived descriptors. Comparing the previous 0.31.4 wheel and this pre-link-refresh wheel, only `blindsight/mcp_server.py` and RECORD changed; 49 entries retained, 158,268→158,459 compressed bytes. Version and required dependencies are unchanged. No new feature or broader redaction claim.

Peer-corrected candidate: 1,619 full tests passed, 13 warnings; 92 focused MCP tests passed, and all 39 temp-path regressions passed on Pillow 13.0.0 and 10.4.0. All six additional regressions failed on the prior candidate and passed after this correction.
