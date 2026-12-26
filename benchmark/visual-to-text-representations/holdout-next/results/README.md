# Third holdout: indexed color helps, but it is not general vision

**Research result, 26 December 2026.** The original indexed palette was the most useful representation on this harder, abstention-permitted benchmark for both low-effort text models. The result is meaningful when the model chooses to answer, but the absolute recovery is low and model-specific. Keep JSON as the default; do not add a general image-understanding API. The palette should remain an explicitly optional candidate for narrowly scoped visual questions, with further evidence before production integration.

## Actual matched results

Four fresh text-only sessions per model, sequentially, requested native GPT-6 Luna Low and GPT-6.1 Terra Low (registry-supported overrides `gpt-6-luna` and `gpt-6.1-terra`, low reasoning). Every source appears exactly once in each of its four independent contexts per model, with one format per case per context and identical question/choice order across formats. All eight finals contain all 28 valid entries; no retries, omitted answers or repaired JSON. See the [frozen preparation](../README.md), [protocol](../PROTOCOL.md) and [actual run/transport records](transports.json). Gold choices and source labels were withheld from the remote checkpoint until after all eight finals.

Each displayed score keeps the denominator at 24 actual real images; explicit abstentions are misses for real-case accuracy and are not wrong attempted answers.

| Visual evidence | Luna correct / 24 | Luna attempted (correct/attempt) | Terra correct / 24 | Terra attempted (correct/attempt) | Median payload bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Question only | 0 | 0 (undefined) | 0 | 0 (undefined) | 0 |
| Compact JSON | 4 | 7 (4/7) | 2 | 2 (2/2) | 718 |
| Grayscale ASCII | 6 | 7 (6/7) | 5 | 7 (5/7) | 825 |
| Original indexed palette | 8 | 16 (8/16) | 12 | 13 (12/13) | 726.5 |

Every question-only real item received a low-confidence abstention, not a wrong guess. The question-only result is a matched **answerability** control under this prompt, not a measurement of forced-choice prior knowledge. In the earlier forced-guess experiment, question-only was 9/20 for Luna and 13/20 for Terra. The present prompt allows abstention and uses harder questions, so absolute accuracy percentages between the two experiments are not comparable. The stronger comparison here is existing compact JSON vs the visual representation.

Luna answered more often from the palette, but eight of its sixteen attempts were incorrect. Terra's palette answered 12 of 13 attempts correctly, but still abstained on eleven cases. Do not interpret higher attempt accuracy as coverage or as a calibrated confidence guarantee.

| Same real case comparison | Luna wins/losses | Terra wins/losses |
| --- | ---: | ---: |
| JSON vs question only | 4/0 | 2/0 |
| ASCII vs question only | 6/0 | 5/0 |
| Palette vs question only | 8/0 | 12/0 |
| ASCII vs JSON | 4/2 | 3/0 |
| Palette vs JSON | 4/0 | 10/0 |

A win is correct on the first arm and not on the second; reverse is loss. Abstentions stay in the denominator. The zero losses against question-only follow from its all-abstention outcome, not a claim of no prior guesses or correctness across the population.

## Which kinds of questions worked?

There are only four real cases per category. Below are counts correct, denominators four throughout.

| Category | Luna JSON / ASCII / palette | Terra JSON / ASCII / palette |
| --- | ---: | ---: |
| Animal visible appearance/pose | 0 / 0 / 0 | 0 / 0 / 0 |
| Human visible pose | 0 / 1 / 2 | 0 / 0 / 0 |
| Object shape/details | 0 / 2 / 0 | 0 / 1 / 3 |
| Published diagram geometry | 3 / 2 / 4 | 1 / 2 / 3 |
| Color and spatial relations | 0 / 0 / 1 | 0 / 1 / 4 |
| Composition/count/layout | 1 / 1 / 1 | 1 / 1 / 2 |

Diagrams were the most consistent category for indexed color across both models. Color/spatial questions performed far better for Terra than Luna. Animal questions were not solved by either model in any arm. Human pose and object details were strongly model-dependent. There is no evidence here of reliable animal/person/object recognition, true emotion detection, identity or general semantic vision.

Self-reported high-confidence correct/total real answers: Luna JSON 1/1, ASCII 1/1, palette 2/2; Terra JSON 1/1, ASCII 2/2, palette 1/1. These tiny bins do not calibrate probabilities. Luna palette had five wrong medium-confidence responses out of ten; Terra palette had one wrong medium-confidence out of eight. The [complete score](summary.json) separates each confidence label, abstention count and same-case category result.

The four synthetic controls are kept separate. Luna correct counts: question-only 2/4, JSON 1/4, ASCII 2/4, palette 4/4. Terra: 2/4, 4/4, 3/4, 4/4. The palette handled both deliberately unanswerable controls for each model (by choosing the explicit not-discernible alternative). The other arms sometimes chose an unwarranted hidden width/color answer: Luna JSON and ASCII 1/2, Terra JSON/ASCII 2/2. Correct question-only abstention/not-discernible choices on those two controls do not establish visual knowledge.

## Decision against the frozen gate

- Indexed palette meets this holdout's numeric net gains: +8/+12 over question-only, +4/+10 over JSON for Luna/Terra respectively, with positive net gains over JSON in three categories for Luna and four for Terra, and no high-confidence wrong responses. Its 726.5-byte median is 1.2% above JSON's 718 bytes, within the predeclared +25% byte envelope. This is not an actual model-token or cost comparison.
- ASCII does not meet the cross-model +3 net-over-JSON gate (Luna +2); its useful attempted precision on Luna is not enough to claim production superiority.
- The gate also required consistency with the earlier holdout. Earlier low-effort results were mixed: Luna palette 11/20 vs JSON 13/20; Terra palette 17/20 vs JSON 13/20. Earlier diagram results for palette/JSON were Luna 3/4 vs 3/4 and Terra 4/4 vs 4/4. Hence the current gain is promising but not consistently superior across both earlier and current protocols, and cannot justify broad integration. The low absolute coverage and different abstention policy are material limitations.

**Recommendation:** preserve the original deterministic indexed-color code as the strongest opt-in research candidate for geometry-heavy diagrams and simple color/spatial questions. Keep grayscale ASCII as a compact monochrome diagnostic experiment, not a competing default. Do not implement the named-grid variant or claim broad recognition. To revisit a narrow opt-in public output, first use independent source/question-disjoint diagram and color/spatial images (at least 12 in each category), exact matched question-only/JSON/palette with fixed forced-choice and separate abstention self-report modes, and actual relevant token accounting if available. Require gains over JSON in both lower models in each targeted category, no increase in high-confidence errors, bounded deterministic payload size and clear demonstration of useful answers a caller cannot already get from measured layout/color. That is a proposed next gate, not another run or a change to this frozen study. An explicitly raw nonsemantic diagnostic representation may be useful in developer tooling, but must never be labeled an inferred object/scene answer.

## Reproduce and audit

Pre-judge sealed checkpoint `de4079df2948c76420e7e5365135c30a19701b9c`, tree `4063e7e09a9f479d8b799077a909cb7ae25d2df6`; [hash seal](../seal.json) commits the exact anonymous packets and hashes of the withheld source labels, gold and all preparation artifacts before any judge runs. All seventeen sealed files were verified byte-identical before scoring. Each packet source, fixed choice order and no-evidence segments were independently validated; remote connector fragments were fetched by the administrator and reassembled byte-for-byte with the interfragment and terminal LF. Judge contexts were each configured fresh with exactly two specified read-only connector calls as input delivery and no further tool access. This is a protocol instruction: collaboration does not expose full judge execution/tool history, so no independent attestation of the absence of additional calls is made. We preserve the exact requested model/effort, delivery prompt, packet hash and untouched final answer. No hosted-model API key, token estimates or model downloads were used.

Run from the holdout directory:

```sh
for model in luna-low terra-low; do
  python score_next.py "results/$model" "/tmp/score-$model.json"
  gzip -dc "results/$model/score.json.gz" | cmp - "/tmp/score-$model.json"
done
```

[Raw model responses and matched score rows](.) are reproducible using the sealed answer key after evaluation. The study uses actual new images but convenience selection, one annotator, repeated model/question trials, only four cases per category, one run per model/effort and no direct-image vision control. No significance claims. Only the separate research branch changes; library version/runtime/defaults/evolution/main remain untouched.

Verification: all 1,430 existing package tests passed (14 warnings); all eight previous representation tests passed. Prior pilot packets, examples, key and measurements regenerated byte-identically. New canonical inputs and packets independently recreated exactly; both strict score files replay byte-for-byte. All 45 wheel entry contents match the original research base. See [verification receipt](verification.json).
