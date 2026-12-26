# Text-only pilot result: GPT-6.3 Astra (Medium)

**Research only · 26 December 2026 · frozen packet commit `88eeff581f2d59721c151c4b49b69dcf11922558`**

## Verdict

The converted art is useful enough to test further. On this small, pre-specified pilot, ordinary grayscale ASCII was especially promising. Indexed color was also useful, and supplementing the existing measured JSON with indexed color corrected several answers. Nothing here establishes general-purpose image recognition or justifies replacing the existing BlindSight outputs.

### Actual blind evaluation

Four sequential, fresh text-only conversations on the same model and reasoning effort each received one frozen packet, with no source images, links, answer key, previous judge responses or other context in the prompt. Each was instructed to use no tools and return a single set of choices. The returned transcripts show only the prompt and a final JSON response. All four answers passed the expected key/choice check. The recorded prompt matches the frozen packet except for removal of its final newline; internal spaces and line breaks are intact. No responses were retried or selected.

| Representation | Correct / primary observations | Payload median (bytes) |
| --- | ---: | ---: |
| Luminance ASCII | 11/11 | 855 |
| Indexed RGB grid | 11/12 | 727 |
| JSON + indexed RGB grid | 11/11 | 1,399 |
| Existing visual JSON projection | 8/11 | 688 |
| Canny edge grid | 7/11 | 816 |

Overall **48/56** primary observations were correct (85.7%). Both negative controls were correctly recognized in all four packets (8/8); the controls are reported separately. Per-arm counts, raw responses, model setting, packet blob IDs and precise paired counts are in [the result record](result.json). Uniform random four-choice guessing has a 25% expected rate, not an empirical matched guessing/no-evidence model baseline.

Same-case comparisons are more informative than comparing different slices of the dataset:

- ASCII versus existing JSON: among eight shared cases, ASCII alone was correct on two, JSON alone on zero, both on six.
- Indexed RGB versus existing JSON: among nine shared cases, RGB alone was correct on two, JSON alone on one, both on six.
- Combined JSON+RGB versus JSON: among eight shared cases, combined alone was correct on three, JSON alone on zero, both on five.
- Combined JSON+RGB versus RGB: both were correct on all nine shared cases. The combined form used about twice the median bytes of its standalone color grid.
- ASCII versus RGB: in nine shared cases ASCII alone was correct on one and both were correct on eight. ASCII and JSON+RGB tied on all eight shared cases.

These are descriptive counts, not independent statistical proof. The result can be reproduced with the frozen [scorer](../../score.py) (from repository root: `python benchmark/visual-to-text-representations/score.py benchmark/visual-to-text-representations/results/astra-6.3-medium/packet-{1,2,3,4}.json`). Each of the four [raw answer files](.) is preserved. The [preparation report](../../README.md) is the pre-evaluation description and contains the class labels, source and fidelity methodology.

## What we should do next

1. Test grayscale ASCII and indexed RGB first on a genuinely new source-disjoint holdout, including unfamiliar photographs and diagrams, open-ended as well as choices, with a matched no-evidence model control. Current JSON should remain the default. These two outputs can be opt-in research candidates for models that cannot accept images.
2. Keep the combined format optional, only when complementary evidence is needed. Its cost in bytes is clear; its advantage over the standalone color grid was not established on the shared cases here.
3. Keep the edge grid as a specialist candidate, particularly for deliberately selected diagram geometry. Do not add it as the default simply for variety.
4. Measure actual per-model token counts and confidence or abstention on the next pilot. We measured payload bytes, not tokens. Validate across at least one different model if the next holdout supports the improvement.

## Limits

There were only 14 primary case identities (12 published sources and two synthetic visible mouth-shape drawings) repeated across different arms/fresh contexts, not 56 independent images. A few widely circulated photos and plausible choices may support recognition by familiarity or prior knowledge. The two negative controls are limited pattern questions; forced choices offer no explicit abstain option. The rotation exposes each case in four of the five formats, with only 11–12 observations per arm. No matched text-only question-without-evidence or direct image-mode model comparison was run; there is no evidence of superior performance versus vision models. In particular 11/11 is an observed small-sample result, not a general accuracy guarantee. Visible expression questions concern observed mouth shape or teeth, not identity or a person's actual emotions. Representations are code-generated without a language or vision model; the downstream model is used only for this separately controlled evaluation. No production output, runtime dependency, default behavior or library version changed.

No integration or release is implied by this pilot.
