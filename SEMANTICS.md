# Semantic normalization without a generative model

LIM's vector index compares typed fields. It cannot infer whether two labels from different providers mean the same thing. This extension deliberately separates a deterministic semantic adapter and a small encoder that can propose new mappings.

```text
source contract + structured evidence
        │
        ├── reviewed field/value mapping ──→ typed LIM projection ──→ vector index
        │
        └── unfamiliar label + meaning + type + layer ──→ local MiniLM suggestions
                                                            │
                                                 human/source review only
```

## Route 1 — deterministic semantic adapter

The [versioned registry artifact](eai_lim/semantic-registry-v1.json) is consumed directly by the implementation. It contains 19 canonical concepts and 20 reviewed field bindings covering five source contracts. All are domain-neutral, apart from the specialized visible training controls in the public example. A mapping is scoped to its source contract and exact field path. For example, EAIwork's declared input binding is not evidence that the worker actually consumed that input, GitHub's declared runtime is not an observed worker, and an interface release label is not a verified software version. Distinct incompatible concepts are not merged merely because their words are similar.

| Source contract | Reviewed scope |
|---|---|
| [EAIwork trace export](https://github.com/E-AI-MODEL/EAIwork-/blob/2d9467552ca3ad32b03cf112ccb1f7cbb7f287e6/packages/operations/src/trace.ts) | task kind/effect, dependencies, input source, evidence links, execution preference, completed worker-version-adapter tuples |
| [GitHub action metadata](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax) | configured runtime and main entry point |
| [GitHub workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) | declared prerequisite jobs, runner constraints, action references and timeout in minutes |
| [Teachable Machine panel](https://github.com/E-AI-MODEL/lim/blob/a422f12534c990b65945f75e28d1c94841f8d5ef/series-evidence/teachable-machine.json) | visible epochs, batch size, learning rate, release label |
| [OpenTelemetry service conventions](https://opentelemetry.io/docs/specs/semconv/resource/service/) and [deployment attributes](https://opentelemetry.io/docs/specs/semconv/registry/attributes/deployment/) | reported service name, service version and deployment environment |

EAIwork completed worker bindings are derived explicitly from completed attempts; they are not a separately exported property. The dependency concept represents declared prerequisite identities only; different execution/condition policies remain source-specific. Data types are checked, sets sorted and deduplicated, missing or incompatible values become unknown. Unregistered field values are not retained. The source receipt records the path, concept, entity, layer, type and status.

The deterministic CLI uses only the Python standard library:

```sh
python semantic_adapter.py --contract eaiwork-trace-v1 < exact-traces.jsonl
python semantic_adapter.py --contract github-action-metadata-v1 < parsed-action-metadata.jsonl
python semantic_adapter.py --contract teachable-machine-panel-v1 < panel-readings.jsonl
```

For flat reviewed GitHub workflow or OpenTelemetry fields, use the relevant contract and explicit entity. A caller must establish the correct source contract/version before projecting. The adapter does not fetch arbitrary source records or execute workflow commands.

The `index_projection` helper admits typed registry results into the existing LIM2 vector store. A source contract is part of the semantic search method, preserving comparison boundaries. It validates each mapping receipt, rejects extra fields, and retains the source hash. The existing longitudinal mission API's field-specific execution labels are not a general semantic history or alignment engine; do not use that API to infer execution drift on arbitrary semantic projections. Cross-provider equivalence, unit conversion and task identity require additional explicitly reviewed crosswalks. A model candidate cannot be passed directly as a verified projection.

## Route 2 — optional local MiniLM candidate encoder

Source: [sentence-transformers/all-MiniLM-L6-v2 at the pinned revision](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/855bcf54d21334332f75db10bdd48970ff0ef547/onnx). The publisher model card identifies the license as Apache-2.0. This English encoder has six transformer layers and 384-dimensional representations; it is not a generative LLM or an external inference service. The quantized ONNX model is 23,046,789 bytes and the tokenizer 466,247 bytes. LIM's source code contains our own typed mapping and candidate rules, **not our own trained model weights**.

The independently optional dependencies are in `requirements-semantic-encoder.txt`. A local download is explicit; the repository contains no third-party weights. The exact graph and tokenizer SHA-256 must match before inference.

```sh
python -m pip install -r requirements-semantic-encoder.txt
mkdir -p model
curl -L --fail -o model/model_quint8_avx2.onnx https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/855bcf54d21334332f75db10bdd48970ff0ef547/onnx/model_quint8_avx2.onnx
curl -L --fail -o model/tokenizer.json https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/855bcf54d21334332f75db10bdd48970ff0ef547/tokenizer.json
python minilm_suggest.py --model-dir model < term-queries.jsonl
```

Model SHA-256: `b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21`.
Tokenizer SHA-256: `be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037`.

The encoder cleans bounded labels/descriptions, pools and normalizes model outputs and ranks compatible concepts by cosine similarity. Candidate selection also checks layer and value kind. A score is not a probability; a suggestion is not equivalent meaning. The optional router calls the reviewed mapping first, abstains on conflicts and only uses the encoder for unknown terms. Its unreviewed outputs always have `accepted_mapping: null`. It never writes the mapping registry, vector store, or approval state.

## Controlled comparison

The 100 author-written cases (English, no training or calibration on these cases) contain registered fields, novel paraphrases, negative examples with confusable terminology, type/layer conflicts and missing context. Model thresholds were fixed before this test (cosine .40, margin .04; lexical baseline Jaccard .20, margin .05). This is a controlled capability/negative test, not independently authored field validation or evidence that these thresholds generalize.

| Test | Deterministic | Token overlap candidate | MiniLM candidate |
|---|---:|---:|---:|
| 20 registered fields | 20 correctly mapped | 5 proposed correctly | 16 proposed correctly |
| 38 novel descriptions | 38 unmapped | 25 correct suggestions | 36 correct suggestions |
| Negative examples (22) | 22 unmapped | 6 false suggestions | 9 false suggestions |
| Wrong context / missing layer (20) | 20 unmapped or incompatible | 20 abstained | 20 abstained |

The novel 38 yield 36 correct, 0 wrong and 2 abstentions for MiniLM; the lexical baseline yields 25 correct, 1 wrong and 12 abstentions. MiniLM finds the reference concept in its top three for all 38, but that is not automatic classification. The nine false suggestions among negative examples are a serious reason to retain the explicit review boundary. Examples include misleading numerical units and conceptually different version/name fields. The candidate route is not promoted to authoritative mapping, and the benchmark does not establish Dutch or multilingual performance.

See [benchmark.json](semantic-evidence/benchmark.json) for actual local per-query CPU times and thresholds, [cases.json](semantic-evidence/cases.json) for labels, and [predictions.json](semantic-evidence/predictions.json) for per-case outputs. Reproduce (optional dependencies and pinned local artifacts required):

```sh
python -m unittest
python benchmark_semantics.py --model-dir model
```

## Source replay and vector integration

The deterministic adapter was also exercised on 500 actual exporter-generated simulated EAIwork records, with 22,545 mapped field values and 3,815 unknowns. All 500 projections matched a direct extraction and all 500 LIM2 vector-store readbacks reproduced exactly the admitted projection. Unknowns were not presented as findings.

The [four pinned action manifests](semantic-evidence/action-metadata-extracts.json) show configured Node 20 → Node 24, with the same main entry point. Those are release configuration observations, not proof of actual execution. The 25 prior actual Teachable Machine visible readings all matched the canonical field values and vector-store readbacks; these were deliberate controlled changes, not discovery of vendor drift. [Source replay](semantic-evidence/source-replay.json).

```sh
# generate source fixture inputs first; see SERIES.md
python benchmark_series.py
python validate_semantic_sources.py
```

The two routes are separate by design. Deterministic mapping is the default. The MiniLM route is a local, optional discovery aid that is slower and can generate incorrect suggestions. Adding new reviewed mappings can reduce future inference and keeps LIM's evidence and self-alignment principles intact.
