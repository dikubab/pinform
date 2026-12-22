# Evaluating written requirements against generated solids

The unit of evaluation is one brief. Pinform asks Qwen3.5 4B for typed fields, checks them against the request, resolves defaults, enforces geometric limits and attempts CAD generation. A model error or failed STEP import counts as a failure. The reports include the actual model proposal before the checks.

## Measured development runs

| Corpus and configuration | Matches | Successful STEP read-backs | Mismatches |
| --- | ---: | ---: | --- |
| [26 original briefs](cases.json) · [rules](baseline.json) | 26/26 | 12 | None |
| Original · [first Qwen integration](qwen-initial.json) | 21/26 | 10 | Five grid interpretation errors |
| Original · [labeled grids](qwen-grid.json) | 26/26 | 12 | None |
| Original · [final Qwen pipeline](qwen.json) | 26/26 | 12 | None |
| [Six paraphrases](paraphrases.json) · [rules](rules-paraphrases.json) | 0/6 | 0 | Unrecognized wording |
| Paraphrases · [before unit and keyway fixes](paraphrases-initial.json) | 4/6 | 5 | One wrong feature, one blocked request |
| Paraphrases · [final Qwen pipeline](qwen-paraphrases.json) | 6/6 | 6 | None |

Across the two **final** development runs, 32 requests produced 32 structured model responses. All 18 valid requests passed the checks, with 244 solids across their assemblies. All 14 invalid requests stopped at the intended stage. Five were blocked by independent parsing guards. The remaining nine stopped for missing information or invalid constraints.

The original set compares its labeled fields or expected rejection stage. Its 12 accepted specifications also matched the baseline across all seven parameters. Retrieval put the expected series document in the top three for all 10 labeled queries in a five-document library. The paraphrases require all seven fields. They deliberately exercise language gaps in the baseline. Both sets were used to develop the solution, so these are regression results.

## One-pass spot check after development

Eight additional [synthetic prompts](spot-check.json) were written after the final adjustments and run once per engine. No further interpretation changes were made in response. Four are valid, with all seven parameters specified in the test labels. Four should be rejected.

| Engine | Correct builds | Correct rejections | Overall |
| --- | ---: | ---: | ---: |
| [Rules only](rules-spot-check.json) | 1/4 | 4/4 | 5/8 |
| [Qwen plus guards](qwen-spot-check.json) | 3/4 | 4/4 | 7/8 |

The remaining failure was a **false rejection**. Qwen returned a null row count for “ten contacts along one row.” The guard caught the explicit single row and asked for clarification before generating a solid. This sample is too small to estimate production performance.

## Timing and environment

| Metric across the 32 development briefs | Measured value |
| --- | ---: |
| Median local inference request, all 32 | 0.99 s |
| Median CAD + verification, 18 builds | 2.45 s |
| Median end-to-end evaluation, 18 builds | 3.51 s |
| Model input / output tokens | 17,075 / 1,597 |
| Hosted API charges | $0 |

Runs used an Apple M4 Pro, Python 3.11, CadQuery 2.6.1, Ollama 0.40.19 and local `qwen3.5:4b` (MLX, NVFP4, digest `7f3251fa6878a78a606bcb3c074283306e5ad2ea411a7774a9dd98a4bc7f2d13`). The adapter requests temperature 0, seed 42, a 4,096-token window and up to 256 generated tokens. The benchmark used a warm model. Token counts are reported by Ollama. Hardware, power and engineering effort are excluded from API charges. Timing excludes application startup and browser rendering. Some local tests ran concurrently, so treat these as indicative measurements.

## Failure analysis

1. **Grid notation.** For shorthand such as `1x2`, Qwen sometimes returned the row count without the number of columns. The independent parser blocked the build. Labeling both numbers before inference now lets Python calculate the total and catch a contradictory explicit count.
2. **Unit conversion.** A 100 mil pitch became 0.0254 mm in one response. The guard blocked the mismatch. Python now converts mils before inference and checks against the original brief.
3. **Keyway evidence.** Qwen correctly suggested no key for “Leave out the polarization notch” but paraphrased the phrase as “no polarization notch.” The previous evidence filter dropped the field and silently applied the keyed default. That assembly passed geometry checks with the wrong feature. A paraphrased cue now needs independent agreement or the request stops for clarification.

## Reproduce

Run from the repository root after starting Ollama. By design, mismatches yield exit code 1 and a JSON report. Run each command separately when comparing failing cases. The earlier reports are historical snapshots from development.

```sh
python -m pinform.evaluate --mode ollama --cad --out .pinform/original.json
python -m pinform.evaluate --mode ollama --cad --cases evals/paraphrases.json --out .pinform/paraphrases.json
python -m pinform.evaluate --mode ollama --cad --cases evals/spot-check.json --out .pinform/spot.json
```

Change the mode to `local` to measure the rule parser. A meaningful pilot would reserve an independent, engineer-labeled corpus and measure review time and errors against a native CAD template.
