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

## Requirement coverage check

A later review found that a correct-looking solid could still ignore part of its brief. “Housing 12 mm tall” and “rated for 10 amps” were dropped in Qwen mode, and rules mode added a keyway to briefs that said “not keyed”. [Coverage checks](../pinform/coverage.py) now account for every number, stop on named features that have no parameter, reject values the brief does not name, and list any other unfamiliar word beside the model.

The [14 requirement briefs](requirements.json) come from that review and guided the fix. The [12 fresh briefs](requirements-fresh.json) were written before the first run of the new code.

| Corpus | Engine | Before | First run | Final |
| --- | --- | ---: | ---: | ---: |
| 14 requirement briefs (development) | [Rules](requirements-rules.json) | 10/14 | 14/14 | 14/14 |
| 14 requirement briefs (development) | [Qwen](requirements-qwen.json) | 8/14 | 14/14 | 14/14 |
| 12 fresh briefs | [Rules](requirements-fresh-rules.json) | 3/12 | 10/12 | 10/12 |
| 12 fresh briefs | Qwen: [first](requirements-fresh-qwen-first.json), [final](requirements-fresh-qwen.json) | 2/12 | 8/12 | 9/12 |

“Before” is commit `138ffe6` on the same briefs. Across all 26, that version built 9 wrong parts in Qwen mode and 13 in rules mode without a warning. The final version builds two in each mode, and both show a warning.

One change followed the fresh run. Qwen had filed a “6 mm mating length” under the tail, so each dimension must now be named in the brief. The final fresh score is therefore no longer independent. The three remaining Qwen misses are one false rejection (“must not have a polarisation slot”) and two builds for “glass filled” and “hooks”. Those two still build, with the unused words listed in the app. They count as failures here because the brief asked for something the part does not have.

The original 26, six and eight briefs were rerun with unchanged scores: 26/26, 6/6 and 7/8 with Qwen.

## Claude and Qwen compared

On 22 December 2026, both engines ran once over the same 80 briefs with the same code, instructions and checks. The set is the 66 briefs above plus 14 [head-to-head briefs](head-to-head.json) written after the code was frozen. Reports are in [engines](engines/). The rules were changed after this run, as described below.

| Measure | Claude Opus 5.6 | Qwen3.5 4B |
| --- | ---: | ---: |
| Handled correctly, all 80 | 74 | 69 |
| Handled correctly, 14 new briefs | 9 | 7 |
| Valid briefs read correctly by the model, before checks | 41/41 | 36/41 |
| Unsupported briefs still built, all with a warning | 2/39 | 4/39 |
| Valid briefs refused | 4/41 | 7/41 |
| Median model response | 1.72 s | 1.25 s |
| API charge for all 80 | $0.70 | $0 |

Rules alone handled 61 of 80, and 6 of the 14 new briefs. All four valid briefs refused with Claude had been read correctly. The checks rejected “keyway left off”, “4 pins each”, “a 2.54 mm part” and “0.1 inch”. With a stronger model, the rule checks became the weak point, so they were fixed next.

The older 66 briefs and the instructions were developed with Qwen. All briefs are synthetic, each engine ran once, and a difference of two on 14 briefs is too small to rank the models. “Read correctly” gives credit when a model leaves out a value that equals the default. Claude time includes the network. Qwen shared one Mac with parallel CAD builds. The charge uses list prices of $4 and $20 per million input and output tokens.

### After fixing the rule checks

The rules now read “each”, “left off”, inches, number words above sixteen and “a 2.54 mm part”. They fill in a value that the brief states plainly and the model left out. If the model gave a different value, the build still stops.

| Correct | Claude | Qwen | Rules alone |
| --- | ---: | ---: | ---: |
| First run, 80 briefs | 74 | 69 | 61 |
| Same 80 saved answers, fixed rules | 78 | 75 | 64 |
| [14 new briefs](head-to-head-2.json), live run | 14 | 12 | 9 |

The second row replays saved model answers, with no new model calls, and guided the fix. The new briefs were written while the fix was in progress and were first run after the code was final. With the fixed rules, Claude mode refused 0 of 49 valid briefs and Qwen mode 2. Of 45 unsupported briefs, Claude mode built 2 and Qwen mode 5, all with a warning. The new Claude run cost $0.12. Reports are in [after-fix](after-fix/).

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
