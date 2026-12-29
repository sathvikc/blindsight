# Compare transparent assets on a chosen background

An icon can change without changing the rendered appearance on a given background. The reverse also matters: a tiny alpha edit can be visible only on some backgrounds. Decide whether you want decoded RGBA equality or visible RGB equality on a specific opaque canvas. Neither is encoded-file equality.

The current 0.36.0 exact pixel comparison correctly abstains on nonopaque source images. For a known ordinary 8-bit transparent asset, explicitly composite both images onto the same caller-chosen canvas, save new opaque PNGs, then use the existing exact operator. This preserves its native coordinate and pixel equality contract. Keep original source hashes, alpha information and the selected canvas separately; the opaque export does not retain original transparency metadata.

## Actual examples

Two independent published source families: [Bootstrap outline heart](https://icons.getbootstrap.com/icons/heart/) and [filled heart](https://icons.getbootstrap.com/icons/heart-fill/) (v1.13.1, [MIT](https://github.com/twbs/icons/blob/v1.13.1/LICENSE)), plus [OpenMoji](https://openmoji.org/) colored and black rocket icons (15.0.0, CC BY-SA 4.0; artwork by OpenMoji, [license and attribution](https://github.com/hfg-gmuend/openmoji)). The hearts are 128×128 Inkscape renders; the rockets are indexed 72×72 source PNGs. All source URLs, hashes, controlled edits and three canvases were fixed before measuring in [freeze.json](freeze.json), SHA-256 `1a312232ee3e6dbeba26429673d2db659cc65c04336f65faa28b2cf15cb6dd1c`. No original or derived artwork is redistributed.

| Pair | Changed decoded RGBA pixels | Visible white | Visible black | Visible #102030 |
| --- | ---: | ---: | ---: | ---: |
| Heart outline → filled | 8,631 | 8,631 | 0 | 8,493 |
| Heart hidden RGB only | 12,976 | 0 | 0 | 0 |
| Heart one alpha-only pixel | 1 | 1 | 0 | 1 |
| Rocket color → black | 1,138 | 1,114 | 966 | 1,012 |
| Rocket hidden RGB only | 3,750 | 0 | 0 | 0 |
| Rocket one alpha-only pixel | 1 | 1 | 0 | 1 |

Both equal-file controls are zero in decoded and all visible comparisons. The hidden RGB controls invert RGB beneath alpha zero; the alpha-only controls change the first row-major partial-alpha pixel by 64 without changing its RGB. They are controlled edits, not defects found in the public assets. The black canvas completely hides both black heart shapes, so zero visible changed pixels emphatically does not mean identical assets. The different-sized pair is incompatible even before compositing.

Pillow and OpenCV agree exactly on the eight decoded RGBA arrays. The indexed PNGs also agree with direct PLTE/tRNS expansion of decoded indices. All 24 measured opaque comparisons agree with independent integer source-over compositing, NumPy changed-pixel masks and SciPy eight-connected counts and boxes. Eleven actual installed Python/CLI/strict MCP cases agree field-for-field (eight visible and three original-source controls). All eight original descriptors expose the correct zero/partial alpha counts; original white-matte color-query results equal their explicit white exports. The opaque exports no longer expose that alpha notice.

An original nonopaque source, different dimensions, 16-bit grayscale, unsupported TIFF, animated GIF and source-side/area/byte limits still abstain under the existing contract, even when a small crop is requested in the source-limit cases. A tagged opaque ICC fixture compared with itself returns zero in decoded RGB coordinates, without making a display/profile conversion claim. The actual tested transparent assets are 8-bit stills with no ICC/gamma/chromaticity/APNG chunks. Do not treat the explicit manual conversion as a way to silently bypass original-source limits, profiles or high-depth behavior.

## Reproduce

Use installed BlindSight 0.36.0 at [21ab3623](https://github.com/sathvikc/blindsight/tree/21ab3623472bec3f1b39b5da6b27c94ad9e3ffed), Python 3.12.16, Pillow 13.0.0, NumPy 2.5.5, OpenCV 4.14.0.94, SciPy 1.17.0 (evaluation only), Inkscape 1.4. Download the four exact pinned sources listed in freeze.json into a writable scratch directory. Put the previously frozen cap/format/ICC controls in the adjacent `color-batch-research` scratch directory from the [color query reuse replay](../color-query-reuse/README.md); the full receipt lists each expected hash. Run:

```sh
D=/path/to/blindsight/benchmark/transparent-asset-comparison
cd /tmp/transparent-asset-study
python "$D/freeze.py"
cmp freeze.json "$D/freeze.json"
OMP_THREAD_LIMIT=1 python "$D/measure.py"
cmp proof.json "$D/proof.json"
```

[Actual full receipt](proof.json), including the independent masks, result digests, exact alpha/control responses and transports. Existing manual explicit compositing answers the visible comparison question without a new API. Raw-channel equality is a separate question and requires an explicit choice to count invisible changes. No automatic matte, new detector, runtime, dependency, API or version change is justified by this audit.
