# Maintainer guide and package description

**What changed?** The guide now starts with how to run the library, what a change needs before a push and where to find the relevant code. The old longest bullet put frame selection, color conversion, privacy and other decoding rules on one 3,242-character line. It is now split by the kind of pixels being measured; the longest source line is 447 characters. The guide went from 2,090 to 1,937 words. Those figures measure structure, not how well a person understood it.

The wheel previously promised to convert “any image” and replace paid vision. Neither claim follows from the evidence. Its new summary names three things people can actually do: measure image colors and regions, compare screenshots and read printed text with optional OCR. The README makes the optional reader explicit.

## Did any rules disappear?

This is the review checklist for the original [maintainer guide](https://github.com/sathvikc/blindsight/blob/ba313321829710933d35de36ba73c26342705028/AGENTS.md). Each line identifies a contract to check in the [current guide](../../../../AGENTS.md).

| Previous contract | Where it is now |
| --- | --- |
| Useful defaults, explicit opt-ins and honest evidence over coverage; local CPU; trained face/OCR components; opt-in dependencies; no hidden installs or downloads | Introduction and **Run it locally** |
| Full suite before committing; regressions, exact baseline/candidate outputs, dated rationale and honest skip counts; preserve the graded scorecard; never hand-edit generated fixtures | **Before a push** |
| Registry order; module keys, return types, and body lines without header or indentation; third-party opt-in and reserved names | **Where code belongs**, **The module contract**, **Results and optional modules** |
| Optional reader failures must not erase unrelated evidence; derived OCR layout and order; graph ambiguity; fixed experimental color grid; complete-section budgets | **Results and optional modules** |
| One decoded context, normalized geometry, white matte, PNG keys and exact PNG16/TIFF16 conversion | **Which pixels are we measuring?**: shared raster and transparency |
| Native vs display coordinates; nonidentity TIFF pairs; HEIF/HEIC boundaries; bounded embedded ICC applied once | Same section: orientation, HEIF/HEIC and ICC |
| Default frame vs later GIF/WebP/AVIF; bounded APNG blending; checked TIFF prefix and page-local crops | Same section: animation, APNG and TIFF pages |
| Operation caps and Pillow warning-range guard; full-translation duplicate witness; ambiguity and exclusion rules | **Comparing images and mapping regions** |
| Mapping validates supplied geometry, refuses instead of clipping; retention clips and estimates area, not preserved pixels | **Comparing images and mapping regions** |
| Single lexical path evaluation; inline vs supplied labels; narrow temporary-filename handling, GPS presence only, visible OCR remains | **Source labels and privacy** |
| Single authoritative root guide; no duplicate rules; changelog, 0.x version synchronization, branch ownership and explicit release approval; immutable README links and optional graph tools | **Writing, branches and versions**, **Graphify**; `CLAUDE.md` still contains only `@AGENTS.md` |

The existing plugin reference still links to the exact module-contract heading. All seven local guide links and all 27 repository links and images in the packaged README resolve to checked paths. Each linked file has the same Git blob at its pinned commit as in this checkout, including the new maintainer guide. This checks Git objects, not CDN availability.

## What was shipped?

Nothing was published. Both wheels contain 49 members. The wheel grew from 156,698 to 156,735 bytes (+37) **in these builds**. The 43 Python payload files match byte for byte. Only wheel metadata and its checksum record changed. The source archives measured 247,895 and 248,070 bytes (+175); the two metadata files, README and pyproject changed. No new source-archive members, entry points, dependency or version change.

Rebuild each checkout in a separate directory with Python 3.12.16, build 1.6.1, setuptools 84.2.1 and `SOURCE_DATE_EPOCH=1798000000`. From each checkout:

```sh
SOURCE_DATE_EPOCH=1798000000 python -m build --outdir /tmp/choose-a-dist-dir
```

Then compare the two dist directories:

```sh
python evidence/maintenance/0.32.9/maintainer-guide/compare.py /path/to/before /path/to/after
```

[Observed artifact comparison](artifacts.json). The existing setuptools warning about the license-table spelling remains a separate packaging decision; this change does not alter the license or minimum build backend.

The pinned suite passed all 1,801 tests with zero skips (13 warnings). The strict gate remained at 5,312/5,742 statements and 2,077/2,420 branch exits without exclusions. Fresh base-only wheel smoke tests agreed across Python, CLI and MCP.
