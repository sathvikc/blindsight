# Whole-section budgets: omission notices can cost more than evidence

**Decision:** fix the existing presentation budget, not add another format. Sometimes the text saying a module was omitted is longer than that module's actual result. The older greedy selection could wrongly refuse a budget or leave out earlier-priority evidence despite a valid complete result fitting.

## Actual examples

On the frozen NASA Mars image (transparent background), budget 548 characters was feasible: tables, codes and EXIF sections plus all required scope and omission notices. 0.31.4 refused it; 0.31.5 returns the complete 548-character result. The omission-only form is 557 characters. This is a formatting correction, not a new detection or a claim that these sections explain the image.

Two concrete later-selected illustrations from the observed ranges, not independent additional holdout cases:

| Input and requested budget | Old result | Corrected result |
|---|---|---|
| Official CDC chart, 1,877 chars | 1,781 chars; OCR omitted | 1,877 chars; complete OCR section retained, with other omissions explicitly named |
| Repository QR control, 440 chars | 423 chars; code section and actual URL omitted | 440 chars; complete codes section includes the actual Lume.js URL; OCR omitted |

See the [exact scope and source records](frozen.json), [selected illustrations](illustrative.json) and actual [base](base.json.gz)/[candidate](candidate.json.gz) receipts. The original module outputs, OCR reliability, code checks and coordinate semantics are unchanged. Prefer a specifically selected module when you already know which evidence you need.

## Frozen feasibility study

[Predeclared protocol](PROTOCOL.md): 11 distinct published licensed/non-sensitive original images, seven authored controls, five additional selected-module/crop requests on the real inputs. The public images reuse exact verified source records from unrelated earlier studies, not the earlier all-synthetic budget or metadata audit. They cover NASA transparency, USGS photograph, CC0 Commons photo/diagram/object, official CDC chart, BnF selected TIFF page, public-domain selected GIF frame, CC0 opaque PNG16 texture, CC BY-SA display-oriented and ICC photos. No source raster bytes are redistributed. The five [supplementary requests](requests.json) are correlated with their originals, not new independent sources.

The independent oracle enumerates all complete subsets of the built-in selected sections, preserving their exact text, order, header, scope notices, omission names and availability. It checks each integer budget up to the full length (capped at 3,200), plus eight fixed practical budgets and full length. Priority means lexicographically prefer codes, OCR, tables, then remaining sections in existing output order. This is a deterministic presentation choice, not a ranking of semantic relevance or measured answer accuracy. The finite oracle is benchmark-only; runtime does not enumerate subsets.

| Requests | Truly infeasible budgets | Old feasible refusals | Old priority misses | Old exact oracle |
|---|---:|---:|---:|---:|
| 11 real overviews | 5,578 | 51 | 423 | 10,471 |
| 7 authored controls | 2,894 | 36 | 467 | 4,887 |
| 5 selected/crop requests | 2,822 | 6 | 75 | 5,172 |
| Total | 11,294 | 93 | 965 | 20,530 |

All 32,882 integer-budget checks now match the oracle: 21,588 feasible exact results and 11,294 correctly refused. All 11 real overviews previously had at least one feasible refusal and priority miss. None of their eight round practical budgets (256, 400, 600, 800, 1,200, 1,600, 2,000, 2,400) changed. The authored blank and strip controls previously refused feasible 400-character results; an authored chart at 800 missed an earlier section. These are predominantly narrow boundary windows, not evidence of a large average compression gain. The full descriptor and compact/pretty JSON/projection hashes on all 23 requests remain identical. No individual section is truncated or invented.

## Why the small correction is sufficient

For any proper subset, including one section adds its complete body and removes its name/status and separator from the omission notice. These length differences are independent as long as at least one section remains omitted. Including every remaining section whose inclusion saves characters is therefore a shortest possible completion of a trial priority choice. The formatter checks this completion, then decides the next priority section. The exceptional full-set form (no omission notice) is checked first exactly as before. If no complete subset fits, the formatter still refuses instead of returning malformed or ambiguous evidence.

A budget changes only presentation. Selected modules still run before rendering, and the maximum counts Python characters rather than UTF-8 bytes or model tokens.

## Existing selective JSON is stronger for a known field

Standard module selection and caller-owned JSON projection are already sufficient when the application knows its question. No generic query language, compact-schema variant or transport option is warranted.

| Actual input | Complete compact JSON bytes | Actual stats-only compact JSON bytes | Projected brightness/contrast with availability and scope bytes |
|---|---:|---:|---:|
| NASA Mars alpha source | 3,785 | 460 | 254 |
| CDC chart | 14,268 | 341 | 126 |
| Museum image crop | 4,362 | 750 | 494 |

These are actual UTF-8 compact serializations; gzip sizes and source/module hashes are in the receipts. The projection intentionally discards other evidence and the source label while keeping the required crop/frame/orientation/alpha/profile envelope and availability/note. It is a caller-owned example, not a new output schema or a guaranteed privacy transformation. Do not infer token cost, accuracy or equivalent answer coverage. [Model handoff guide](../../docs/guides/model-handoff.md).

## Reproduce

Install the exact base `c0bde78335c2960b1df78874c000aeddab82f338` (0.31.4) and candidate wheels in separate environments, with existing OCR/dev/code extras and system Tesseract. Python 3.12, Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0, Tesseract 5.5.0. All external hashes were verified before extraction; a changed URL/source must fail rather than substitute.

```sh
p=/path/to/blindsight/benchmark/budget-feasibility
/base/bin/python "$p/freeze.py" /tmp/budget-inputs > /tmp/frozen.json
cmp "$p/frozen.json" /tmp/frozen.json
OMP_THREAD_LIMIT=1 /base/bin/python "$p/measure.py" /tmp/budget-inputs /tmp/base.json
OMP_THREAD_LIMIT=1 /candidate/bin/python "$p/measure.py" /tmp/budget-inputs /tmp/candidate.json
python "$p/compare.py" /tmp/base.json /tmp/candidate.json
```

Protocol SHA256 `5c0215daf6053a83b2af1e6220401bd2bde934f2520f78dbb31a0f4898916bc1`; source/control manifest SHA256 `bf13db341443b94c85a7a9bbe7ed820c02a7c3266fed19462c6de4a681b12df4`; selected/crop request SHA256 `35e02440cbfb4d0c87b8eb8b28e10788f593494d868a797f6aa6ec1417766086`. No model calls or new runtime dependencies.

## Installed verification and actual cost

The full installed candidate suite passed 1,622 tests (13 warnings). The three new budget regressions fail on the installed base and pass on the candidate; they include seeded Unicode and unavailable-section cases. Beyond the all-23 Python oracle, a bounded representative cross-path suite verified four real CLI boundaries (Mars, CDC, BnF page, GIF frame) including one below the actual minimum, eight unchanged default CLI JSON/text outputs, and five real MCP requests including a crop on each of 2024-11-05, 2025-03-26 and 2025-06-18. Normal text returns corrected full sections; strict JSON-only still refuses text, and JSON plus a text budget still refuses. The initial broader repetitive transport run was stopped; only the completed representative checks are claimed. Twelve representative actual JSON wire replies were unchanged, 236 historical geometry checks and eight archived descriptor replies matched exactly. Of 49 wheel entries, only the formatter, version, METADATA and RECORD changed before updating documentation pins.

Actual CDC wire sizes in bytes (including the JSON-RPC result frame and compatibility text, not initialization/tool listing):

| Selection | 2025-03-26 | 2025-06-18 | 2025-06-18 gzip |
|---|---:|---:|---:|
| Default modules | 30,926 | 46,504 | 5,703 |
| Stats only | 828 | 1,232 | 479 |

The modern structured reply also preserves the compatibility text; no new transport or duplicate-removal option is needed to project the already available data. See [installed verification receipt](verification.json) for exact hashes/lengths, including crop and earlier-protocol gzip measurements.

Formatter-only median microseconds per render on four extracted actual descriptors (five samples of 100 renders, no decoding/OCR timed):

| Input / budget | 0.31.4 | 0.31.5 |
|---|---:|---:|
| Mars / 800 | 69.75 | 90.06 |
| CDC / 1,200 | 94.29 | 123.63 |
| BnF / 800 | 72.11 | 119.61 |
| Museum / 1,200 | 107.54 | 132.46 |

The extra feasibility checks cost 20–48 microseconds in these local samples. They are a correctness trade-off, not a speed improvement. Exact samples: [base](cost-base.json), [candidate](cost-candidate.json).

```sh
OMP_THREAD_LIMIT=1 /candidate/bin/python "$p/verify_installed.py" /base /candidate /base.whl /candidate.whl /tmp/budget-inputs /tmp/base.json /tmp/verification.json
OMP_THREAD_LIMIT=1 /base/bin/python "$p/cost.py" /tmp/budget-inputs /tmp/cost-base.json
OMP_THREAD_LIMIT=1 /candidate/bin/python "$p/cost.py" /tmp/budget-inputs /tmp/cost-candidate.json
```
