# Pinform | Live walkthrough

## A 90-second demonstration

The first revision on a fresh install is a rules-based sample. Select **Qwen3.5 4B · Local LLM** under the brief to run inference. Launch with `./demo.command` after installing the prerequisites in the [README](README.md).

| Time | Action | What to explain |
| --- | --- | --- |
| 0–15 s | Choose **LLM demo · 14 terminals** and generate | “Terminals” is outside the baseline parser’s contact-count vocabulary. The local model reads the request and proposes fields. |
| 15–30 s | Open **Run details**, then **Sources** | Qwen proposes 14 contacts, two rows, 2 mm pitch and no keyway. The series sheet supplies the 0.90 mm wall, 2.80 mm tail and 0.90 mm hole. |
| 30–45 s | Expand **Validation**, then choose **Exploded** | Count 14 separate contacts and one housing. The kernel checks interference and reopens the STEP file to verify the solids. |
| 45–60 s | Choose **Fit conflict** and generate | A 0.8 mm hole cannot fit a square pin with a 0.905 mm diagonal. The previous revision stays available. |
| 60–75 s | Change the brief to a 1.1 mm hole, rebuild and export STEP | Python enforces geometry constraints. Export the JSON to show model fields, sources and overrides. |
| 75–90 s | Save a review, then open **History** | A reviewer can turn an approved revision into a sanitized regression case. |

![Local Qwen response and final CAD inputs](examples/trace.png)

## What changed after testing

Show the [first Qwen run](evals/qwen-initial.json) alongside the [current one](evals/qwen.json). Five grid cases stopped too early. Pinform now labels grid operands before inference and calculates totals in code. On the additional language cases, the first run missed a mil conversion and lost a negated keyway request. Explain why a valid solid can still implement the wrong specification.

The test cases are synthetic and informed development. The measured score belongs to the combined pipeline. Avoid extrapolating to customer acceptance, unattended design accuracy or production savings.

## A concise project description

Built an AI-assisted CAD configurator with Python, Qwen3.5, FastAPI and OpenCascade. Generated and re-imported 18 STEP assemblies from synthetic requirements with a 3.51 s median end-to-end runtime. On eight additional spot checks, the guarded LLM pipeline matched seven expected outcomes, compared with five for rules alone.

The missed case was a valid single-row design. The model omitted the row count, so the validator stopped the build. This is a useful example of trading automatic completion for a clarification when input signals conflict.

## A credible next pilot

Ask a connector engineer to choose a narrow family and annotate a held-out, permission-cleared collection. Split by design family or customer to reduce near-duplicate leakage. Agree in advance on acceptable defaults, mandatory questions, critical dimensions and escalation rules.

Compare three approaches on the same randomized briefs.

| Approach | What to measure |
| --- | --- |
| Existing CAD template or native configurator, operated by an engineer | Time to editable solid, manual interventions, feature-tree quality |
| Pinform with deterministic extraction | Coverage, false acceptance of invalid briefs, correction time, fit failures |
| Pinform with retrieval and structured LLM output | Incremental coverage on paraphrases, unsupported assumptions, latency and cost per accepted part |

Log retrieval hit rate, field-level exact match after unit normalization, clarification quality, kernel failures and reviewer decisions separately. Use paired timing and blind geometry review where feasible. Report uncertainty and investigate every unsafe acceptance before expanding scope.

**Integration boundary.** The validated parameter object and feature intent can drive a future NX adapter. A PLM adapter would resolve approved revisions and access rights, then record the output against a review workflow. This project uses CadQuery and local files. Siemens NX and Teamcenter access has not been tested.

**Decision rule.** Prefer the native template if it yields the same reviewer acceptance and lower total effort. Keep the custom language layer where it demonstrably reduces corrections or handles more valid briefs. Keep final design authority with the engineer.
