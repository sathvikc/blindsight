# Select a strict APNG animation frame

BlindSight previously refused all later APNG frames because the existing Pillow animation compositor could produce wrong alpha and state-dependent pixels. Now the explicit later-frame path reconstructs validated still subframes and composes only operations whose output does not depend on a partial-alpha rounding model.

    blindsight examples/animation-frames/poster-apng.png --frame-index 1 -m colors -f json

Index zero is a separate blue fallback in this example; index one measures the first actual animation frame, a red rectangle on the otherwise clear canvas. The existing white matte makes it visible on white. The same index works in Python, CLI and MCP region crops. No animation playback or unmeasured frame is inferred.

## Evidence

Six independently authored public-domain or CC BY-SA APNG source images, 24 frozen later-index requests, eight independently authored technical controls (19 frame requests), and 13 malformed/unsupported containers. Exact URLs, authors, licenses and source hashes are in [sources.json](sources.json). The real image identities and hashes are new to the repository's benchmarks; one author (Holger Will) was also represented by another asset in an old study, and two conversion files share a contributor. No third-party pixels are redistributed. This is a small convenience sample of distinct original assets, not random population accuracy.

| Published source | Frames measured exactly, FFmpeg and Chrome | Pillow sequential exact | Pillow direct seek exact |
|---|---:|---:|---:|
| Search icon | 4/4 | 0/4 | 0/4 |
| Sorting animation (separate fallback) | 4/4 | 4/4 | 4/4 |
| Wheel | 4/4 | 4/4 | 4/4 |
| Scientific virion illustration | 4/4 | 4/4 | 4/4 |
| Population chart | 4/4 | 3/4 | 4/4 |
| Clock | 4/4 | 4/4 | 4/4 |
| **Total** | **24/24** | **19/24** | **20/24** |

All 24 supported later-frame decoded RGBA hashes (zero-alpha hidden colors ignored) and white RGB hashes matched sequential FFmpeg 7.1.6; all white hashes also matched native sandboxed Chrome for Testing 159.0.8154.112 WebCodecs rendered onto white. Frame indexing, fallback inclusion, raw frame-control delay, count and loop fields matched separate container records. Pillow 13.0.0 and 10.4.0 candidate pixels, scopes and refusals were exact to each other.

All 17 known supported control frames matched their independently authored literal canvases and Chrome white hashes. FFmpeg agreed where it decoded them; it actually refused the valid separate-poster control whose first animation frame is a partial rectangle. The literal reference and Chrome both confirmed those two frames. Both known partial-alpha-overlap prefix requests and all 13 malformed/unsupported controls refused. This satisfies the [predeclared gate](PROTOCOL.md), not a claim of universal APNG compatibility.

The [freeze](freeze.json), [native browser reference](browser-reference.json) and protocol existed before the decoder candidate. [Receipt](receipt.json) stores their exact SHA-256 hashes, initial/final candidate hashes, and browser archive hash. Final integration added source eXIf preservation and public paths without changing the frozen pixel composition rule. [Pillow 13 results](results-pillow13.json.gz), [Pillow 10.4 results](results-pillow104.json.gz), [installed parity](installed.json) and [actual malformed-input transport refusals](refusal-parity.json) retain all outcomes.

## Supported contract

- Explicit later-frame selection only; existing default index-zero decoding and pixels remain unchanged. A separate APNG fallback is excluded from animation composition; decoder index 1 is then animation index 0.
- Non-interlaced, 8-bit grayscale, RGB, indexed, grayscale-alpha and RGBA PNG. Validate bounded PNG/APNG chunks, CRC, ordering, sequence numbers, palette/transparency, canvas/frame bounds and exact selected compressed scanline size/filter bytes. Reconstruct selected subframes as ordinary still PNGs using the existing Pillow dependency.
- Start with a transparent black canvas. SOURCE replaces the rectangle (including transparency); OVER can replace with opaque pixels, retain on transparent source pixels, or place partial-alpha pixels on a clear destination. **Refuse partial-alpha OVER against any nontransparent destination anywhere in the selected prefix**, even if a later frame would erase it. All disposal modes are supported: none, background clear, previous rectangle restore (first PREVIOUS clears).
- Limits: 16 MiB compressed source, decoder indices 0–31, cumulative canvas 32 million pixels through the requested decoder index, 4 million pixels per selected APNG canvas, 16,384 chunks, 4,096 declared animation frames. Verify structure/count throughout the bounded file but do not decode unselected frame payloads. These are resource limits, not a general untrusted-image security promise.
- Preserve available original source metadata, including eXIf, without applying display orientation; selected native pixels and their crop coordinates stay in the encoded canvas. No hidden RGB under zero alpha, physical color-management, timing, animation identity, arbitrary alpha blend or whole-animation guarantee.
- Still-only operations remain still-only; legacy pairwise frame-zero behavior is not broadened. Default APNG JSON and visual modules stay exact; the previous obsolete refusal phrase in the default APNG text notice, CLI help and MCP frame-index description is intentionally corrected. No new mandatory dependency.

Based on [PNG Third Edition animation semantics](https://www.w3.org/TR/png-3/). The prior [APNG limitation](../animation-frames/README.md#why-apng-later-frames-are-unsupported) remains an accurate record of how Pillow behaved. The new path does not loosen its default decoder behavior. Direct candidate processing of the 24 real frames took tens of milliseconds median on this host, with up to about one second in the final run; that includes reconstruction and selected-frame decoding, not complete extraction and is not a speed claim.

## Installed checks

34 successful later-frame cases (24 real, ten controlled) matched native extracted white and canonical RGBA pixel hashes, exact scope, Python/CLI JSON and actual crop modules against independent static references. 136 real MCP calls (describe and crop across native and strict JSON modes) returned the exact Python results. Fifteen installed negative cases refused through Python, CLI and crop, plus 30 strict MCP refusal calls with no structured result. All six new real default APNG JSON outputs matched the baseline and only the outdated text notice changed; 236 prior geometry objects, eight archived image descriptors and 77 existing tool replies in seven modes matched after normalizing only the version in capabilities. Existing output schema and data keys stayed the same; only descriptive frame-index help changed. Fresh wheels contain one new runtime member and five changed runtime files, version included; 34 other runtime members byte-identical.

See [installed verifier](verify_installed.py), [negative verifier](verify_refusals.py) and the test suite. Reproduction: obtain the exact six original images as /tmp/raw/<id>.png, run the following from repository root using Python 3.12, Pillow 13 or 10.4, FFmpeg 7.1.6, pinned Chrome and Playwright in the receipt. The freeze runner generates its own controlled PNGs and verifies the fixed source hashes.

    study=benchmark/apng-selected-frames
    python "$study/freeze.py" /tmp/raw /tmp/controls
    python "$study/browser_reference.py" /tmp/raw /tmp/controls /path/chrome-headless-shell
    PYTHONPATH=. python "$study/run.py" /tmp/raw /tmp/controls /tmp/results
    python -m pytest tests/ -q

The package itself requires neither FFmpeg nor Chrome; they are independent benchmark references.
