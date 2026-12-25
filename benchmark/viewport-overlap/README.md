# Vertical viewport overlap: real browser confirmation

The frozen gate passed for a narrow signed integer vertical raster
translation. This is not screenshot stitching, page recognition, or proof
that a browser actually scrolled.

## Real browser pairs

65 actual Chrome for Testing 156 screenshots at 1024×720 desktop and
390×720 mobile, DPR1. Static authored public pages were replayed offline
from verified downloaded assets with Chromium sandbox explicitly enabled.
Scripts and service workers were disabled. Missing/blocked resources
were not fetched by the browser; the capture manifest records them.
These are actual static-page renderings, not live interactive site
certification. Browser scrollY ground truth was recorded independently
of matching. All pairs from a source are correlated.

| Method | Exact moving offsets / 36 | Wrong moving offsets | False displacement on 13 real negatives/no-motion |
|---|---:|---:|---:|
| Existing strict locator | 0 | 0 | 0 |
| Whole-image grayscale phase correlation | 30 | 5 | 0 |
| One central grayscale template | 23 | 0 | 0 |
| Moving RGB tile witness | 34 | 0 | 0 |

All 34 accepted real offsets and both overlap bounds were exact, with
zero pixel edge error. Phase correlation wrapped the true reverse
-420px displacement to +300px in five cases. The new method gained four
exact pairs over that strongest simple baseline and returned no wrong
moving offsets. The strict locator solves a different, fully contained
query problem; these results do not diminish that capability.

| Independent source family | Exact candidate / 6 | Phase / 6 | Central / 6 |
|---|---:|---:|---:|
| Python documentation | 4 | 5 | 5 |
| Rust Reference | 6 | 5 | 4 |
| SQLite SELECT diagrams | 6 | 5 | 4 |
| Django documentation | 6 | 5 | 3 |
| Bootstrap checkout example | 6 | 5 | 3 |
| U.S. Web Design System table example | 6 | 5 | 4 |

Docs 22/24 and UI/component examples 12/12. Removing any best family
leaves 28/30 (93.3%) exact moving pairs. Thirty moving pairs had visible
fixed/sticky elements in browser DOM evidence; these records were not
used by the pixel matching algorithm. The Bootstrap dashboard document
did not have a vertical document-scroll range in this viewport (its
content has a different internal scroll arrangement); it remained
a no-motion control, and the already-selected checkout source supplied
positive pairs before the freeze.

Two Python desktop transitions were missed despite the correct proposal:
+180px had 168/224 matching informative eligible tiles (75.0%) and
-420px had 79/107 (73.8%), below the frozen 80% witness threshold.
The sidebar/header changes at the initial scroll transition are not all
screen-fixed. Silence is preferred to a guessed offset. Accepted
informative matching tile area ranged 24.7%–88.6% of geometric overlap
(median 49.3%), so even an exact offset does not mean entire overlap
pixels agree.

No displacement returned on six same-page no-overlap pairs, four
different-page pairs, or three actual zero-scroll repeats. Two repeated
capture rasters matched exactly; the Python zero-scroll repeat differed
visually and abstained.

## Controlled cases, not real browser pairs

All six separately prepared crop controls had exact offset and overlap
bounds: forward/reverse, mobile, 160-row short overlap, independent JPEG
quality 96 re-encodes, and a fixed top overlay. Phase correlation got
4/6 with one wrong; central template 2/6. The four controlled horizontal,
no-overlap, blank and periodic ambiguous cases all abstained without
a moving displacement. These controlled pairs do not expand the real
source-family evidence.

Real in-memory candidate median / max was 0.158 / 0.319s (all 49 real
pairs including negatives), phase 0.014 / 0.037s, central template
0.003 / 0.012s. Strict locator median 0.251s includes decode.
Single-host measurements, not latency guarantees. The candidate
costs more than simple alignment guesses, in exchange for explicit
local moving pixel evidence and less false confidence.

## Reproduce

[Protocol](PROTOCOL.md) was frozen before matching. [Assets](assets.json)
records exact public URLs, licenses and byte hashes; [capture truth](freeze.json)
records actual browser offset, sticky bounds, screenshot hashes, sources,
and served/blocked resources. Source pages are not redistributed here.
The included [real screenshot pair](../../examples/viewport-overlap/README.md)
from USWDS is independently runnable from the checkout.

Run [download.py](download.py) from a temporary fixture directory,
verify asset hashes against the recorded manifest, then use a compatible
installed Playwright and official Chrome for Testing headless-shell 156.0.8078.4
with sandbox enabled. The same scripts require no added runtime dependency.

```sh
cd /tmp/viewport-fixtures
python /path/to/checkout/benchmark/viewport-overlap/download.py
PLAYWRIGHT=/absolute/playwright/index.mjs CHROME=/absolute/chrome-headless-shell \
  node /path/to/checkout/benchmark/viewport-overlap/capture.mjs
cd /path/to/checkout
python benchmark/viewport-overlap/freeze.py /tmp/viewport-fixtures
git diff --exit-code -- benchmark/viewport-overlap/freeze.json
PYTHONPATH=. python benchmark/viewport-overlap/measure.py /tmp/viewport-fixtures/shots /tmp/results.jsonl
```

Require matching frozen assets and screenshots; mutable source pages,
fonts, browser versions or environment can change bytes. The new runtime
was replayed against the frozen prototype evidence. Full raw results
are in `results-01.jsonl` through `results-10.jsonl` here, including
competing candidate proposals, accepted pixel witness samples and timings.

Source licenses: [Python PSF](https://docs.python.org/3/license.html),
[Rust Reference](https://github.com/rust-lang/reference),
[SQLite dedication](https://www.sqlite.org/copyright-release.html),
[Django BSD](https://github.com/django/django/blob/main/LICENSE),
[Bootstrap MIT](https://getbootstrap.com/docs/5.3/about/license/), and
[USWDS CC0](https://designsystem.digital.gov/about/contribute/).
