# Pinform · AI-assisted connector CAD

Turn a written connector requirement into an inspectable STEP assembly. A local **Qwen3.5 4B** model extracts dimensions. Python checks the proposal against engineering rules, builds independent solids in CadQuery and reopens the exported assembly in OpenCascade.

> Arrange fourteen terminals in two parallel rows on 2.00 mm centers, with no keyway.

![Pinform showing a 16-pin shrouded header generated with Qwen](examples/studio.png)

[Live model trace](examples/trace.png) · [STEP assembly](examples/Qwen-16.step) · [JSON record](examples/Qwen-16.json) · [Benchmark](evals/README.md) · [Demonstration guide](PORTFOLIO.md)

**Measured results** · The Qwen pipeline matched 32/32 development cases and 7/8 fresh spot checks, compared with 5/8 for rules on the spot checks. The 18 valid development cases produced STEP assemblies in a median 3.51 seconds including verification. All cases use synthetic data. [See the failure analysis](evals/README.md).

## Run the demo

Use Python 3.11, Node 22.12 or newer, npm and a WebGL 2 browser. For local inference, install [Ollama](https://ollama.com/) and start it. The first setup downloads the model and CAD dependencies.

```sh
# From the repository root on macOS or Linux
ollama pull qwen3.5:4b
./demo.command
```

Open [Pinform](http://127.0.0.1:8175). The first sample uses local rules. Choose **Qwen3.5 4B · Local LLM**, select **Examples → LLM demo · 14 terminals**, then **Generate model**. Open **Run details** to compare the model response with the resolved CAD parameters and inspect token counts. A failed inference raises an error. The app never silently changes engines.

Choose **Examples → Fit conflict** and generate again. The 0.8 mm hole fails. Change it to 1.1 mm and rebuild. Open **Validation**, **Sources** and **Review**. A rejected brief leaves the last successful revision intact. Exports belong to that revision. Drag to orbit, right-drag to pan and scroll to zoom.

For rules alone, run `./start.command`. For a manual install, use these commands and keep Ollama running separately if needed.

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
(cd web && npm ci && npm run build)
python -m uvicorn pinform.api:app --host 127.0.0.1 --port 8175
```

### Call the API

The [interactive API](http://127.0.0.1:8175/docs) also supports revision history, review notes and STEP, STL and JSON downloads.

```sh
curl -sS http://127.0.0.1:8175/api/designs \
  -H 'Content-Type: application/json' \
  -d '{"mode":"ollama","prompt":"Arrange fourteen terminals in two parallel rows on 2.00 mm centers, with no keyway."}' \
  | python -c 'import json,sys; d=json.load(sys.stdin); print(d.get("usage"),d.get("spec",d.get("detail")))'
```

### What the system models

One family of vertical, through-hole, shrouded male headers. Choose one or two rows, 2–20 contacts per row, square pins, 1.27 / 2.00 / 2.54 mm pitch and an optional center keyway. The series sheets supply stock width, drill, wall and tail defaults. Housing heights and feature proportions are coded design choices. All tolerances and reference sheets in this repo are synthetic.

| Example brief | Expected outcome |
| --- | --- |
| Two rows of eight contacts. 100 mil pitch. | 16 pins at 2.54 mm |
| 2 × 5, 2 mm pitch, 3 mm tails, no keyway | Compact header without the notch |
| 12 pins, single row, 1.27 mm pitch | 12 positions along one row |
| 9 pins in two rows | Request a count divisible by two |
| 8 pins, 2.54 mm pitch, 0.8 mm hole | Refuse a hole smaller than the pin diagonal plus allowance |

Use rows × columns and label each dimension. Bare unitless named dimensions are interpreted in mm. Missing row count defaults to two. New text clears pending manual edits. Changing pitch in the editor resets series-dependent fields. The JSON export records the original brief, explicit overrides and defaulted fields.

## Architecture

```mermaid
flowchart LR
    library[Scoped PDF / text sources] --> retrieval[BM25 retrieval]
    brief[Design brief] --> retrieval
    retrieval --> model[Qwen local or Claude opt-in]
    brief --> rules[Local extraction]
    model --> spec[Typed parameters]
    rules --> spec
    rules --> gate
    library --> spec
    spec --> gate[Constraints]
    gate --> cad[CadQuery feature assembly]
    cad --> test[Solid and STEP checks]
    test --> store[Revision store]
    store --> view[Three.js review]
    view --> feedback[Reviewed test cases]
```

- [Source ingestion](pinform/knowledge.py) reads administrator-selected Markdown, text or text-based PDF pages. It chunks paragraphs, hashes each file and ranks terms with BM25. Scanned PDFs need OCR upstream. Keyword retrieval supplies candidate context. Canonical document IDs then select the applicable series and rule sheets. Keep the series sheet's five decimal mm values in the documented order. The housing and QA limits are implemented in Python and must be reviewed alongside rule changes.
- [Interpretation](pinform/design.py) supports offline patterns or an opt-in schema-constrained LLM. [Qwen](pinform/ollama.py) uses [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs) with a Pydantic schema. It receives retrieved pitch equivalences. The resolver supplies nominal hole, wall and tail values after extraction. Python expands numeric grids into labeled fields and converts mils to mm. It multiplies row and column counts and checks the proposal against the original text. The deterministic guard rejects conflicts in recognized fields. The model can propose values only. Python chooses the allowed CAD operations. [Coverage checks](pinform/coverage.py) stop the build when a number or a known unsupported feature is left over, or when the model proposes a dimension the brief does not name. Other unfamiliar words do not stop the build. They are listed in the app as “not used”. Compare the brief against the resulting parameters.
- [Geometry](pinform/cad.py) creates the pocket, wall, keyway, end channels, reinforcement rails, index mark, through apertures and patterned chamfered contacts. It tessellates the same objects used to write the assembly. The JSON spec is the editable source. STEP carries named parts and solids, STL carries a mesh.
- [Review service](pinform/api.py) serializes CAD builds in a single process. It publishes a revision by renaming a completed temporary directory. The browser shows the latest successful build, its parent, sources, overrides, timing and append-only review entries. A review records a decision without authorizing manufacturing.
- [Regression runner](pinform/evaluate.py) checks retrieval, expected fields or rejection stage, and optionally geometry. See [cases](evals/cases.json). The API classifies provider, interpretation, retrieval, constraint and CAD issues separately.

### Why a rejected part is useful

With a 0.64 mm square pin, the diagonal is about 0.9051 mm. A 1.10 mm finished hole leaves about 0.1949 mm **diametral** clearance. The demo requires at least 0.10 mm clearance and 0.35 mm web between adjacent holes. These are analytic checks. A separate solid intersection tests housing versus contacts. The STEP reader then verifies topology, part count and relative volume error within one part per million. Dimensions describe the complete assembly, including rails and tails.

This is an early concept model. There is no modeled mating socket or drilled board, tolerance stack, material specification, retention feature analysis, current rating, creepage check or tooling approval. An engineer must determine fitness for use.

## Evaluation

[Compare the measured runs and failure examples](evals/README.md). The local model was exercised through Ollama on an Apple M4 Pro. The GitHub workflow builds the web client and runs deterministic tests without a model or API key.

```sh
source .venv/bin/activate
python -m pytest -q
python -m pinform.evaluate --cad --out report.json
python -m pinform.evaluate --mode ollama --cad --out .pinform/live.json
python -m pinform.evaluate --mode ollama --cad --cases evals/paraphrases.json --out .pinform/language.json
```

The runner exits with code 1 for mismatched outcomes and still writes the report. Every accepted design undergoes the actual CAD build when `--cad` is present. The evaluation uses temporary geometry files. JSON includes STEP digests, measurements, the normalized brief, structured extraction, usage and any rejection stage.

To turn feedback into a repeatable test, select **Ready for prototype** on a reviewed revision and export its JSON. Have a reviewer write a short synthetic brief expressing the approved design, including any intentional overrides.

```sh
python -m pinform.feedback PF-16-R01.json --brief "Two rows of eight pins, 2.54 mm pitch with a keyway"
python -m pinform.evaluate --cases .pinform/feedback.json --cad
```

The utility copies only target parameters and the derived series ID alongside your replacement text. Confirm the text and dimensions are safe to share before promoting a case.

## Optional Claude engine

Claude Opus 5.6 can read the brief in place of Qwen. It gets the same instructions and fields, and its answer passes the same checks. It is off by default, because it sends the brief and public pitch equivalences to Anthropic and uses paid API credit.

Sign in once with `ant auth login`, or set `ANTHROPIC_API_KEY` ([setup](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart)). Then start the app with Claude enabled and choose **Claude Opus 5.6 · Cloud** under the brief.

```sh
PINFORM_CLAUDE=1 ./demo.command
```

The [adapter](pinform/claude.py) uses structured outputs at low effort. If Claude declines a brief, the API may retry it on another Claude model. Run details shows which model answered and the estimated cost at list price. This model requires 30-day data retention, so use only briefs you may share. Lab scope blocks it. Unit tests run the real SDK against a fake network. On 14 new synthetic briefs, Claude handled 14 correctly and Qwen 12. On an earlier 80, before the rule checks were improved, they handled 74 and 69 ([comparison](evals/README.md#claude-and-qwen-compared)). Claude cost about 0.9 cents a brief.

```sh
# Paid, one request per case
PINFORM_CLAUDE=1 python -m pinform.evaluate --mode claude --cad --out .pinform/claude.json
```

## Optional OpenAI adapter

Set `OPENAI_API_KEY` through your environment or secret manager and set `PINFORM_REMOTE=1` before launch. Select OpenAI in the engine menu to send a brief and retrieved public chunks to OpenAI. Use only authorized inputs. The server uses [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) with a Pydantic schema. `PINFORM_MODEL` defaults to `gpt-4.1-mini`. Choose a compatible model available to your account. Unit tests use mocked providers. The published live evaluations use Qwen and Claude. The OpenAI adapter has no live evaluation here.

```sh
# Optional paid evaluation, one remote request per case
PINFORM_REMOTE=1 python -m pinform.evaluate --mode openai --cad --out model-report.json
```

Set `INPUT_USD_M` and `OUTPUT_USD_M` to the applicable USD rates per million tokens for simple estimates. Missing rates produce an unknown cost. The evaluator retains token counts for parsed responses, including subsequent guard rejections. Provider billing can include failed or rejected runs and different cached token rates. Reconcile invoices before reporting spend.

## Data and deployment boundary

Run one process on loopback. This is a single-user demo with no user authentication. The default scope includes direct files in `library/`. `PINFORM_SCOPE=lab` also reads `library/lab/`, disables all model adapters in the API and isolates history by scope. The lab sample is synthetic. Scope is an operator setting. Anyone who can access the same instance can see its history.

Prompts, retrieved text, models and notes live unencrypted under `.pinform/<scope>/` unless `PINFORM_DATA` changes the root. Keep real product data out of this repo and the demo. Treat JSON exports and evaluation reports as sensitive. For a shared pilot, implement identity, per-document and per-revision authorization, retention policies, encrypted storage, auditable access and isolated CAD workers with resource limits.

The included Dockerfile builds the UI and runs one non-root service. The CI workflow builds and tests the source on Linux. These configurations are provided for reproduction. Local verification used native macOS. The container supports rules and, with an API key, Claude or OpenAI. Use the native launch for Ollama because the model endpoint is fixed to loopback.

```sh
docker build -t pinform .
docker run --rm -p 127.0.0.1:8175:8175 -v pinform-data:/data pinform
```
