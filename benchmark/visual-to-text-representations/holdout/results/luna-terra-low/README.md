# Independent-source holdout: lower-effort model results

**Research only · 26 December 2026 · frozen holdout `944385dfcac84425fdb024a73cacfae4ff11f330`**

## Verdict

Visual text can help smaller models, even after accounting for what they can guess without evidence. The original indexed palette and grayscale ASCII remain useful. The more descriptive named color grid did better for Luna, but did **not** consistently beat the best existing visual arm across both models, and it takes more bytes. Keep the new grid experimental. Do not replace the default BlindSight JSON or claim a general improvement yet.

## Actual matched holdout

Each model saw all twenty new real image cases in all five formats, one format per case per fresh session. We used GPT-6 Luna Low and GPT-6.1 Terra Low, five fresh text-only sessions each, identical instructions. No images, links, tools, key, previous outcomes, or source filenames were supplied. Every response was valid and retained; no retries or excluded responses. The returned transcript prompts, including whitespace and line breaks, were verified by reassembling both readback fragments (terminal LF removed). These cases are separate from the first pilot.

| Evidence | Luna Low | Terra Low | Median evidence bytes |
| --- | ---: | ---: | ---: |
| Question and choices only | 9/20 (45%) | 13/20 (65%) | 0 |
| Existing compact JSON | 13/20 (65%) | 13/20 (65%) | 726 |
| Grayscale ASCII | 13/20 (65%) | 16/20 (80%) | 825 |
| Original indexed color palette | 11/20 (55%) | 17/20 (85%) | 729 |
| New named color grid | 14/20 (70%) | 16/20 (80%) | 803 |

The no-evidence result is important. These models already answer many bounded, plausible-choice questions using priors. Uniform four-choice guessing at 25% is **not** the appropriate empirical baseline for these prompts.

### Exactly matched comparisons

Each pair below compares the same twenty real case identities. “Wins” means the first representation is correct and the comparison arm is wrong; “losses” is the reverse.

| Candidate vs question only | Luna wins/losses | Terra wins/losses |
| --- | ---: | ---: |
| JSON | 6/2 | 2/2 |
| ASCII | 5/1 | 5/2 |
| Original palette | 5/3 | 5/1 |
| Named color grid | 5/0 | 4/1 |

The named grid versus the other actual evidence:

| Compared with | Luna wins/losses | Terra wins/losses |
| --- | ---: | ---: |
| JSON | 2/1 | 3/0 |
| ASCII | 2/1 | 2/2 |
| Original palette | 6/3 | 1/2 |

Luna's named grid improved over original palette (14 versus 11 correct) and beat the no-evidence guesses on five cases without losing one in this sample. Terra's original palette remained its strongest (17 versus 16 for new grid). The new grid costs 74 extra median bytes compared with the palette (~10%). Across both models the named grid scored 30/40 versus 28/40 for palette and 29/40 for ASCII, a small descriptive difference. These are not 40 independent source images; both models saw the same twenty. The exact paired p-values in the machine-readable record are descriptive, unadjusted for multiple comparisons, and the sample is small. In particular Luna named-vs-none is 0.0625 and named-vs-palette 0.5078 under that paired test; no claim of confirmed significant improvement.

## Confidence and useful scope

Both models labeled every question-only response **low** confidence despite correct choices on 9 or 13. With visual evidence, confidence varied:

| Evidence | Luna high-confidence correct / high-confidence answers | Terra high-confidence correct / high-confidence answers |
| --- | ---: | ---: |
| JSON | 1/1 | 2/2 |
| ASCII | 3/5 | 2/2 |
| Palette | 3/5 | 5/5 |
| Named grid | 4/5 | 4/4 |

These are categorical self-reports, not calibrated probabilities. High-confidence errors still occur, and tiny bins must not become accuracy promises. Four separate synthetic controls were correct for Luna in every arm (20/20); Terra 19/20, its one miss on question only. Control results are not included in the real-image counts.

Per-category counts (only four cases each) are in the [result record](result.json). Animal and human cases account for much of Luna's gain over question only with the named grid. Terra's animals and color/spatial examples are strong with the original palette; its human and object results remain mixed. More unfamiliar data, harder distractors and open-ended answers are needed before making broad claims.

## What this means for BlindSight

- **Keep compact palette and ASCII as opt-in candidates.** Both help low-effort text models on some matched cases; the original palette is smaller and was Terra's best arm. The existing JSON projection remains valuable; no default change.
- **Treat the named grid as a research variant rather than a superior algorithm.** It communicates mnemonic colors and connected-cell patches, but its development fidelity was mixed, it uses about 10% more bytes, and it did not win consistently across models. Consider a targeted follow-up removing patch summaries, comparing more reliable hue naming or selective region crops separately, instead of making every output bigger.
- **Use the right evidence for the task.** Color and spatial questions can benefit from palette; monochrome diagrams and structural facts can favor ASCII or measured layout. Do not present a guessed hue or a visible expression as direct evidence of color or inner emotion.
- Validate on further source- and question-disjoint cases with actual tokenizers, confidence and optional abstention before integrating any public addon. This experiment alone is not a production release justification.

## Reproduce

The [frozen design and provenance](../../README.md) describe source restrictions, rights/hash manifests, code-only representation and how to regenerate. Only public-domain/CC0 sources were selected; initial and holdout individual source images are disjoint but agency families overlap. Twenty real cases, convenience sample, single annotator, four cases per category, five repeated arms, no matched direct-image vision run. No measured token counts, human confusion study or general scene recognition/identity/emotion claims. 

The [machine-readable record](result.json) preserves all 10 actual raw judge outputs, model/effort/reply durations and exact packet blob IDs, per-arm, confidence, per-category, control and matched comparison counts. It omits duplicated per-item rows, which the checked-in [scorer](../../score_holdout.py) reconstructs from the raw answers and frozen key. From the holdout directory:

```sh
python - <<'PY'
import json
from pathlib import Path
record = json.loads(Path("results/luna-terra-low/result.json").read_text())
for name, run in record["runs"].items():
    target = Path("/tmp/blindsight-holdout") / name
    target.mkdir(parents=True, exist_ok=True)
    for packet, data in run["packets"].items():
        (target / (packet + ".json")).write_text(json.dumps(data["answers"]))
PY
for d in /tmp/blindsight-holdout/*; do
  python score_holdout.py "$d" --out "$d/score.json"
done
```

Only the research branch contains these experiments and result records. The library API, version, dependencies, evolution branch and main were untouched.
