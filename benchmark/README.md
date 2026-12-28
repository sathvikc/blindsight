# Benchmark

Compare answers from a text descriptor with answers from the original image, and estimate input token counts separately. These scripts do not call a model.

## Reproduce the historical score

```sh
python benchmark/score.py --scorecard benchmark/scorecard.csv
```

The checked-in scorecard covers one graded pass on 11 images and 36 questions. The factual subset scored 25/27 for descriptors and 25.5/27 for images; these are historical results, not a general accuracy claim. Keep the original scorecard, ground truth and test sheet intact.

## Run a new evaluation

Choose a fresh output directory so prior grades are never overwritten:

```sh
python benchmark/run_benchmark.py --images examples/images \
    --out benchmark/out/run-1 --questions examples/questions.json
python benchmark/make_test_sheet.py --ground-truth benchmark/ground_truth.json \
    --results benchmark/out/run-1 --out benchmark/out/run-1
# Grade each row in benchmark/out/run-1/scorecard.csv.
python benchmark/score.py --scorecard benchmark/out/run-1/scorecard.csv
```

Use the same questions in both conditions. Record the models, settings and actual answers. Grade each answer as 1 (correct), 0.5 (partial) or 0 (wrong). Leave unanswered cells blank; the scorer shows separate counts and rejects invalid grades or question types. Incomplete counts do not establish a paired comparison.

`make_test_sheet.py` defaults to `benchmark/out` and refuses to overwrite either grading artifact, even with an explicit output directory. Choose a new directory for every run.

## Estimate input tokens

```sh
python benchmark/token_savings.py --images examples/images --results examples/results
```

The script retains the historical image-token formulas and counts descriptor text with o200k_base when tiktoken is installed (otherwise a rough character-count estimate). These are model-specific assumptions for reproducibility, not current pricing, billed token counts or a guarantee of savings. Some small images can use fewer tokens than their descriptors. Use matching image and descriptor files; cached descriptors may reflect an older extractor.

See [benchmark evidence](../docs/reference/benchmarks.md) for the reported measurements and their limits.
