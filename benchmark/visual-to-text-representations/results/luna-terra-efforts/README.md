# Blind visual-to-text pilot: Luna and Terra at two efforts

**Research only · 26 December 2026**

Following the [Astra Medium pilot](../astra-6.3-medium/README.md), the owner asked whether smaller models and lower reasoning effort can also make use of compact image representations. We repeated the same four frozen packets with GPT-6 Luna and GPT-6.1 Terra at Medium and Low. No image was supplied to a judge, and no library code or default changed.

## Actual results

Each row has 56 primary responses (14 distinct case identities, repeated in four fresh sessions) and eight control responses. Each arm has 11 primary observations, except palette which has 12.

| Model and effort | Total | ASCII | Color grid | JSON + color | JSON | Edge grid |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT-6.3 Astra Medium (previous) | 48/56 (85.7%) | 11/11 | 11/12 | 11/11 | 8/11 | 7/11 |
| GPT-6.1 Terra Medium | 30/56 (53.6%) | 5/11 | 7/12 | 5/11 | 8/11 | 5/11 |
| GPT-6.1 Terra Low | 28/56 (50.0%) | 5/11 | 6/12 | 6/11 | 7/11 | 4/11 |
| GPT-6 Luna Medium | 19/56 (33.9%) | 3/11 | 7/12 | 4/11 | 2/11 | 3/11 |
| GPT-6 Luna Low | 25/56 (44.6%) | 6/11 | 6/12 | 5/11 | 4/11 | 4/11 |

All four smaller-model/settings runs correctly answered 8/8 controls. These were limited blank and shuffled pattern questions, not a general negative-recognition benchmark. Uniform four-choice guessing has a 25% expected rate; no matched question-only model baseline has been run. No confidence scores or abstentions were requested.

**The most important finding is that the best representation depended on the model.** Indexed color helped Luna relative to our compact measured JSON projection in both effort settings. Terra used the existing JSON projection better, particularly at Medium. Combining JSON with a color grid did not consistently improve results over either constituent. Grayscale ASCII's perfect Astra result did not generalize to the less capable models. We should not replace current JSON or automatically send all formats.

### Lower effort does not predictably lower accuracy on this small pilot

Luna Low got 25/56 versus 19/56 at Medium. Direct matching of the same 56 primary prompts gives 11 correct only at Low, five correct only at Medium, 14 correct both, 26 incorrect both. Terra Low scored 28/56 versus Medium 30/56: one correct only at Low, three only at Medium, 27 correct both, 25 incorrect both. These are single runs per condition with stochastic model behavior and a small set of repeated images; they do not establish a causal gain from lowering effort or a general model ranking.

Same-case examples comparing formats across fresh sessions:

- Luna Medium, color grid versus JSON: nine shared cases, four color-only correct, one JSON-only correct, zero both correct, four both wrong.
- Luna Low, color versus JSON: nine shared cases, three color-only correct, one JSON-only, two both correct, three both wrong.
- Terra Medium, color versus JSON: nine shared cases, one color-only correct, two JSON-only, five both correct, one both wrong.
- Terra Low, color versus JSON: nine shared cases, one color-only correct, three JSON-only, four both correct, one both wrong.

These counts are in the [machine-readable result](result.json), together with all 16 raw answer sets and actual matched item and arm statistics. The exact checked-in [scorer](../../score.py) can be run for any configuration by extracting the packet responses into four JSON files. For example, from the repository's benchmark directory:

```sh
python - <<'PY'
import json
from pathlib import Path
record = json.loads(Path("results/luna-terra-efforts/result.json").read_text())
for name, run in record["runs"].items():
    target = Path("/tmp/blindsight-lower-results") / name
    target.mkdir(parents=True, exist_ok=True)
    for packet, data in run["packets"].items():
        (target / (packet + ".json")).write_text(json.dumps(data["answers"]))
PY
for d in /tmp/blindsight-lower-results/*; do
  python score.py "$d"/packet-{1,2,3,4}.json
done
```

## Recommendation for optional outputs

1. **Indexed color grid first for smaller language models.** It carries location and color information at a median 727 bytes on this fixture. Improve the quantization and preserve recognizable shape, then retest rather than introducing additional colors or increasing size arbitrarily.
2. **ASCII as a complementary or standalone opt-in.** Very useful in the Astra pilot, modest or near-guessing on Luna Medium and Terra. It cannot represent hue; one correct Astra red-flower answer cannot be attributed to direct grayscale color evidence.
3. **Keep measured JSON as the default and a strong independent option.** Terra's JSON results are an especially useful control, and its geometry/regions are directly grounded rather than inferred. The combined format consumes nearly twice the bytes of standalone color and did not consistently benefit cheaper readers.
4. **Don't ship edge art as a broad recognition feature based on this sample.** It may suit specific line-diagram or boundary questions; test that separately.

Next research should use a new source-disjoint set of unfamiliar, lawful images and a matched question-only/no-evidence control to separate model priors from visual content. Add a shuffled-grid control and visible shape versus color-specific tasks, evaluate actual token count per model and let readers abstain. Compare fixed smaller grid vs progressive detail or named region-crop output only if it answers a concrete observed miss. Keep the formats deterministic, offline, and opt-in; no model dependency in BlindSight. No feature is production-ready from this pilot alone.

## Method and limitations

Sixteen new conversations were executed sequentially, fresh context, same exact frozen text packets and wrapper, no tools requested or observed. All sixteen final answers were valid JSON. Recorded prompts matched the packet text (only terminal newline removed by the delegation wrapper). The result file preserves model, settings, actual elapsed turn duration (not inference-only time), original packet blob IDs and raw answers. The four earlier Astra conversations are separately archived. No failed answers were retried or excluded.

Source pool, forced-choice and prior/familiarity limits remain those of the original [preparation report](../../README.md): 12 real published source-disjoint images/diagrams, two synthetic visible-mouth drawings and two controls. The answers are not independent across representations because the case identities repeat, although fresh sessions prevent earlier response context. The arms differ in payload size, and no exact model tokenizer counts were measured. There is no evidence here about visual identity, actual emotions, open-ended semantics or superiority to direct image-mode models. Values are a bounded pilot for choosing what to improve, not population accuracy or calibrated confidence.

Only this research report and result record were added to the research branch. No production code, version, default, main or evolution branch changed.
