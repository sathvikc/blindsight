# Extended retail formats: readiness experiment, not a release

**Keep Blindsight 0.7.4.** The underlying ZXing reader can recover more
small retail symbols when explicitly requested, but this does not
establish real-world accuracy or justify widening its public mode.
No runtime code, package, schema, dependency or default changed.

## Real-photo acquisition boundary

The data manager's [Zenodo record 13586402](https://zenodo.org/records/13586402)
for Do and Kim's Quick Browser and Smart Inference datasets states CC BY
4.0 in its [record metadata](https://zenodo.org/api/records/13586402).
Its `e8_bb.zip` (86,630,701 bytes) downloaded locally with the listed
MD5 `8bec64c3d0cf3684755c4f3e96f7d6a9` and SHA-256
`ffb413e5ff0dd5a1008f6706150b9945ba647ad8b9769cc5b9a586e40642da04`.
We screened a deterministic sample of 22 of the 90 images (zero-based
sorted image indices 2, 6, ..., 86) without decoding. One visibly
contains a commercial stock watermark; the record's license alone
cannot establish the individual image rights. We therefore excluded the
entire archive from evaluation, did not record the watermark/name,
metadata or personal data, and neither the archive nor its image
derivatives are distributed.

The [BarBeR](https://ditto.ing.unimore.it/barber/) collection requires
registration and aggregates different sources; its public page does not
establish individual image rights. The [older Keetly holdout](../holdout/README.md)
has only one selected UPC-E photograph among 51 and is already exposed.
Example GS1/Wikimedia UPC-E drawings and ZXing's own decoder test
images are not independent real product photographs. No new independently
licensed *real* EAN-8/UPC-E photographs were established. This is an
explicit limitation, not a claim that no such dataset exists.

Searches on 2026-12-24 included "EAN-8 UPC-E barcode photo dataset open
license annotated actual photos", "real-world barcode dataset EAN8 UPCE
images license decoded text", "Thao Do Daeyoung Kim KAIST barcode EAN8
dataset Creative Commons license download", and "UPC-E barcode images
dataset real captured photos open license". No protected or private
source imagery enters the results.

## Frozen experiment

See [protocol](PROTOCOL.md), [manifest](manifest.json) and
[pre-confirmation decision](DECISION.md). 100 new synthetic PNGs, two
independently seeded sets of 50, are generated from direct retail
module/parity/checksum rules previously documented in
[retail_keys](../retail_keys/README.md), with new payloads checked against
known prior retail manifests and each other (including expanded UPC-E).
One duplicate physical pair per split is deliberate. QR/Code128 mixed
controls use the tested ZXing writer and are not independent writer
validation. Both sets were generated and frozen before first output.
The Git chronology is self-reported, not independently witnessed.
Images have no HRI, so typed truth describes synthetic encoding intent,
not a human-visible distinction between equivalent representations.

One experimental filter adds only EAN-8 and UPC-E to the existing
QR/EAN-13/Code128 request. In a local, single-process sequential probe,
we temporarily substitute the backend call's format argument and run
actual public `extract(..., modules=["codes"], codes_backend="zxing")`,
then restore the function; the library's existing input preparation,
validation and serialization operate unchanged. This deliberately is not a
public flag or concurrency-safe integration. No thresholds or other
formats were changed after development. Actual rows contain both
serialized raw outputs (including status) and strict/representation
scores; matching preserves multiplicity. UPC-A alias and typed UPC-E
expanded-13 text count separately from strict hits. See GS1/decoder
references in [retail_keys](../retail_keys/README.md). This comparison
does not establish product identity or assignment.

## Outcomes

All 200 measured image/profile rows (400 public API invocations, two
serial calls per profile), were stable within each pair of identical
calls. [Development](dev.json) and [confirmation](confirm.json) raw
observations retain every emitted value and status.

Reproducibly, both splits happened to have the same aggregate counts;
the inputs, conditions' payloads and seeds differ. Separately for
**each** split:

| Group | Images / targets | Default strict / representation | Experimental strict / representation |
|---|---:|---:|---:|
| EAN-8 | 12 / 12 | 0 / 0 | 11 / 11 |
| UPC-E | 12 / 12 | 0 / 0 | 0 / 12 |
| Mixed and repeated | 8 / 16 | 6 / 8 | 11 / 16 |
| Malformed/truncated | 6 / 0 | no returns | no returns |
| Synthetic texture/blank | 12 / 0 | no returns | no returns |

The missed EAN-8 in each split was a rotated instance. All 24
standalone UPC-E positive returns use the backend's typed expanded
13-digit form; none agrees strictly with the intentionally compressed
8-digit fixture string. The mixed sets include two physically repeated
copies of one EAN-8, and both are reported in each experimental case.
No raw codes emitted by default were removed by the widened filter in
these 100 generated cases. There were no unexpected values in either
arm on either split. This is zero on only 36 malformed/texture images
total, not evidence that field false positives are zero. Real
photographs, shadows, focus, curvature and clutter are not represented
adequately by the small synthetic set; no recognition accuracy or
latency claim extends beyond it.

Two serial timings include public extraction and serialization,
without separate warmups, on shared host. Overall median of calls in
development was 3.151 ms default / 2.684 ms experimental; confirmation
3.438 / 3.373 ms. Order is fixed, host sharing and cold effects
uncontrolled; no speed improvement is claimed.

The synthetic gains make a future explicit filter worth investigating,
but the real-photo gate in the frozen protocol was unmet before
confirmation. Keep current behavior and avoid exposing an unsupported
format-selection contract; source verified real examples of both formats
and broader background negatives are the next prerequisite. Any future
public opt-in would need new untouched confirmation and capability
validation across supported decoder versions; retain raw type and text.

## Reproduce

CPython 3.12.16, NumPy 2.3.5, Pillow 13.0.0, OpenCV 4.14.0.94 and
ZXing-C++ 3.2.2. Use the optional local installed reader, not a hosted
service or downloaded model. The scripts are benchmark-only.

```sh
work="$(mktemp -d)"
python benchmark/extended_retail/probe.py prepare "$work/images"
cmp "$work/images/manifest.json" benchmark/extended_retail/manifest.json
OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1 python benchmark/extended_retail/probe.py dev "$work/images" "$work/dev.json"
OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1 python benchmark/extended_retail/probe.py confirm "$work/images" "$work/confirm.json"
```

Compare raw results excluding shared-host `wall_ms`. No image files
are committed. Existing test suite verifies baseline API/CLI/MCP
behavior; the widened experiment is not a new supported mode.
