# Separate fresh qualification of the existing resource optimization

The [original primary full-grid and resource gate](../README.md) failed because only Bootstrap independently qualified. DataTables and CMS still had reader work and lower parent peaks, but did not meet the frozen full-grid criterion. The team held release promotion and decided that the primary results alone were insufficient. Before any evaluation on new source rasters, a separate cohort of ten new authored table examples from four source families was frozen. The original criterion of two independent qualifying source families, actual exact table results and at least 20 MiB measured parent peak reduction was retained. The original protocol/results were not changed or pooled.

![Actual W3C and MediaWiki authored table grids and all 10 observed resource outcomes](proof.png)

Freeze: uncompressed SHA256 `4ec7662c85d06d8d8e9569fb1f4231437dbc032a3f6953a107c31f55c5fd6155`, source asset hashes, exact DOM cells and all exclusions in `frozen-cases.json.gz`. Chronology documented locally before evaluation, not externally timestamped. A 1440×900 CSS viewport at DPR3 (4320×2700 source) used actual source tables scrolled to center, with exact official top-level stylesheets served offline and unrelated network/JS disabled. The authored cell rectangle union excludes captions; this definition was declared before evaluation. Known full rectangular grids must be visible, unmerged, unnested, unragged, all cell borders present, target ≤40% native image area, exact predicted count and target IoU ≥ .9. Highest-IoU detection determines target; actual reader/cells required on all old/new calls. Qualification also requires ≥20 MiB median total parent-process HWM savings, not stage-local allocation; at least two independent source families. All ten plans retained, eight prequalified by authored geometry, two negative controls no complete borders. No automatic table semantics claim.

| Source ID | Authored / observed grid | Target IoU | Parent peak MiB old → new | Qualifies |
| --- | --- | ---: | ---: | --- |
| W3C column header | 4×3 / 4×3 | .980 | 173.36 → 131.93 | yes |
| W3C row header | 3×4 / 3×4 | .966 | 173.19 → 131.35 | yes |
| W3C shifted header | 4×3 / 4×3 | .978 | 172.79 → 130.17 | yes |
| USWDS bordered | 5×3 / 5×3 | .982 | 179.31 → 150.27 | yes |
| USWDS striped | 5×3 / 5×3 | .984 | 179.35 → 150.16 | yes |
| USWDS borderless | 5×3 / none | — | 125.29 → 125.45 | no |
| NY State native example | 4×4 / none | — | 125.50 → 125.50 | no |
| MediaWiki markup | 6×2 / 6×2 | .982 | 177.76 → 145.95 | yes |
| MediaWiki example | 4×3 / 4×3 | .963 | 170.11 → 127.30 | yes |
| MediaWiki food | 3×2 / 3×2 | .941 | 170.24 → 126.12 | yes |

60 fresh actual installed wheel visits, 30 randomized paired old/new comparisons, exact complete payload/text, reader input ndarray/dictionary/config/timeout and candidate crop-call proof. Matched median process HWM before extraction 55.95–56.5 MiB. The two negative controls make no table reader calls and have no meaningful peak savings. Selected latency medians are mixed (e.g. W3C row-header 573→614ms, USWDS striped 856→869ms, no reader controls 326→390 and 313→386ms); no speed claim. `score.json` contains exact medians, counts, target IoU, crop area and all qualifies/does-not-qualify outcomes. `score.py` recomputes them from raw receipts and frozen rectangles. Both W3C and MediaWiki independently qualify: each source family counts once, despite three examples. USWDS shares design-system lineage with prior NLM work and is not needed to satisfy the gate. The supplemental gate passes while the original primary gate remains failed. The current runtime change removes a copy only; this study does not improve table recognition or claim that table counts are accurate on arbitrary sources.

## Sources and reproduction

- W3C WAI [Tables with One Header](https://www.w3.org/WAI/tutorials/tables/one-header/), Web Accessibility Initiative. [Permission and attribution](https://www.w3.org/WAI/about/using-wai-material/); the source page provides a [permissive license for code](https://www.w3.org/copyright/software-license/). Image proof shows the measured authored table example, not altered guidance or a reproduced document. W3C credited; no endorsement.
- [MediaWiki Help:Tables](https://www.mediawiki.org/wiki/Help:Tables), documentation contributors. The page identifies itself as a [Public Domain Help Page](https://www.mediawiki.org/wiki/Project:PD_help) under [CC0](https://creativecommons.org/publicdomain/zero/1.0/); MediaWiki credited. The actual measured markup and data example tables are not invented replacements.
- [U.S. Web Design System table](https://designsystem.digital.gov/components/table/), [public domain/CC0 project and attribution](https://designsystem.digital.gov/documentation/code-guidelines/). Correlated with design-system CSS used by NLM; don't rely on it as an independent source beyond W3C/MediaWiki.
- [New York State Design System native table](https://designsystem.ny.gov/components/table/accessibility-build/), official public example. Only numerical observations kept, no raw source distributed. Independent no-complete-ruling control.

All HTML/CSS exact source hashes and URLs in `assets.json` and freeze. `python source_receipts.py` downloads exact public source assets, refuses drift. `CHROME_HEADLESS_PATH=/path/to/chrome-headless-shell python capture.py` recreates visual captures with Chromium156.0.8078.4; compare rebuilt freeze and raster hashes with original archive before evaluating. `fetch-css.py` is the originally executed source-discovery script, not trusted to replace the archived freeze. `python installed.py /path/to/shared/python /path/to/old-wheel-package-target /path/to/new-wheel-package-target` recreates the measurement against exact 0.46.1/0.46.2 with common dependencies. See [parent study](../README.md) for exact wheel SHA and environment. `python score.py` computes the qualification. The two actual table image snippets are attributed above; raw HTML, CSS and full rasters are not bundled.
