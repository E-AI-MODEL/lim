# Use LIM in your own project

**LIM 0.3:** [Observe multiple sources and generate a measured signal](MULTI_SOURCE.md). The examples below remain the supported v1 single-source contract.

LIM's public observation collector is research infrastructure. The project interface is independent: your selected observations stay in your project directory, and your data is never added to LIM's public data branch.

## A project in three commands

Install Python 3.11+ and the declarative configuration extra:

```bash
git clone https://github.com/E-AI-MODEL/lim.git
cd lim
python -m pip install '.[config]'
```

For a local configuration:

```bash
eai-lim project init --template configuration --directory my-config
cd my-config
eai-lim project capture
# Change settings.json, or replace it with your own reviewed source.
eai-lim project capture
eai-lim project report
cat .lim/report/report.md
```

The first capture establishes the baseline. Two captures can establish a known change, not persistent structural drift. Missing or invalid selected fields are unknown. The report includes a JSON counterpart with LIM2 identifiers, source hashes and record digests. The verified packed vector index is derived in memory from the single durable ledger, not kept as a second database. Nothing is sent to EAI or an LLM.

## lim.yaml

```yaml
schema: lim-project-v1
project: my-service
source:
  adapter: file
  path: settings.json
registry: registry.json
frequency: daily
baseline:
  mode: first_capture
```

- **source:** exactly one reviewed adapter. A local file or Git object path is confined to the project. Git revisions are resolved to a commit and read without executing the repository.
- **registry:** an inline object or relative JSON/YAML file. Explicit type, source path, layer and concept ID; at most 64 fields. The example templates and [reference registries](../registries/) can be copied and modified.
- **frequency:** `manual`, `release`, `hourly` or `daily`. This declares the intended cadence for report validation; it does not install a scheduler. On hourly/daily recordings, gaps or repeated buckets prevent classification of a complete window. The release Action is the provided automated integration.
- **baseline:** `first_capture` or `expectations` with typed expected values keyed by `layer/id`. The latter tests declared expectations, not legal or policy compliance overall.

Each project configuration (including effective registry content) has a fingerprint. A changed registry, baseline or source scope needs a new ledger; no silent cross-contract comparison. YAML requires the pinned optional PyYAML extra, uses a strict safe loader, rejects anchors/aliases/tags and duplicate keys. JSON is accepted without dependencies. No generated or arbitrary Python is imported or run.

## Use cases

### A. GitHub release comparison

Inside your own existing Git checkout containing a `package.json`:

```bash
eai-lim project init --template github-release
eai-lim project release --current v1.1.0 --previous v1.0.0
cat .lim/report/report.md
```

Replace the example tags with your own reachable commits/tags. The fields default to Node engine, dependency declarations and private-package flag; customize the registry/path for Python, infrastructure or other structured declarations. With no explicit previous ref, LIM selects the nearest reachable prior tag matching `v[0-9]*`; this is not necessarily the previous published GitHub Release. A first release has no preceding capture, and establishes the baseline only. Full Git history/tags are needed; shallow clones fail closed. Explicit predecessor must be an ancestor.

### B. Configuration drift

The configuration template includes a sample source and three typed fields. Change one value, then capture/report again. Use `--ledger` and `--out` for independent series or output folders, and `project verify` for integrity and vector replay. `project verify` gives exit code 2 for a damaged, missing or empty ledger.

### C. Audit evidence

```bash
eai-lim project init --template audit --directory audit-demo
cd audit-demo
eai-lim project capture
eai-lim project report
cat .lim/report/report.md
```

The template compares selected declared controls with explicit expectations, and records the exact source SHA-256, configuration and capture identifiers. It does not certify that controls are applied, that your organization complies with a law, or that a third party agrees with the expectations.

All three complete copy-paste demonstrations are provided by `bash examples/run-quickstarts.sh`. They use synthetic local configuration and produce three real files, not research findings.

## Reference adapters

The project SDK is a static protocol in [project_adapters.py](../project_adapters.py). An adapter implements `version`, `validate(source)` and `capture(root, source, ref=None) -> Capture`. A `Capture` returns the projected document, SHA-256 of exact acquired bytes, verified or declared revision, source locator and evidence type. The common registry selects typed fields; the ledger and vector core verify and reconstruct them.

| Adapter | Source | Reference |
|---|---|---|
| `file` | Local structured JSON/YAML | Configuration/audit templates |
| `git` | JSON/YAML at a local Git commit; supports GitHub release tags | GitHub template |
| `npm` | Fixed npm registry GET, approved package and explicitly selected version or latest | [registry](../registries/npm-package-v1.json) |
| `pypi` | Fixed PyPI JSON GET, package and version or latest; distribution hashes, no artifact downloads | [registry](../registries/pypi-project-v1.json) |
| `oci` | Exported OCI descriptor JSON, declared digest/size/media type; no image execution or registry access | [registry](../registries/oci-descriptor-v1.json) |

Official references: [PyPI JSON API](https://docs.pypi.org/api/json/), [OCI descriptor specification](https://github.com/opencontainers/image-spec/blob/main/descriptor.md), [GitHub action metadata](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax). Public collection uses the existing independently configured source registry; project adapters never add records there. Arbitrary URL, sitemap crawling, registry authentication, third-party dynamic imports and generated adapter code are deliberately not shipped. Community adapters can be reviewed as normal code contributions against the SDK with bounded acquisition, source identity, schema, rights and tests. A user can also export approved structured metadata to a local file.

### Package tracking without writing an adapter

```yaml
schema: lim-project-v1
project: requests-release
source:
  adapter: pypi
  package: requests
  version: latest
registry: pypi-project-v1.json
frequency: daily
baseline:
  mode: first_capture
```

Copy `registries/pypi-project-v1.json` beside the config and run `eai-lim project capture` and `eai-lim project report`. npm accepts the same shape with its adapter/registry. An explicit pinned version measures changes to that version's published metadata; `latest` follows registry-declared current versions. No package is downloaded or run.

### Semantic registry

Each registry has its own version and adapter scope. Every mapping declares the exact path, type and layer. A registry can explicitly map equivalent source-specific string values:

```json
{"id":"runtime","path":["runtime"],"type":"string","layer":"declared",
 "aliases":{"nodejs-16":"node16"}}
```

By default those values remain distinct. An alias is a user-reviewed declaration, not something LIM invents from text. The prior [canonical EAI/LIM semantic registry](../eai_lim/semantic-registry-v1.json) remains the source of truth for its five established contracts, separately from user-project registries. The optional encoder can propose mappings but cannot admit them.

## GitHub Action

Copy [this workflow](../.github/examples/lim-on-release.yml) into your own repository. It uses read-only repository permissions, checks out the selected release and full history, compares the prior reachable version and produces JSON/Markdown in the runner workspace. There is no auto-merge, remediation, external data publication or arbitrary code execution. The only installed runtime extra is pinned PyYAML. The example prints only aggregate counts; artifact upload is enabled only for private repositories by default because public artifacts must never include private projected values. Stored artifact access and retention follow your repository policies.

Pin the action to the reviewed release or exact commit. The test workflow runs the composite action against a disposable two-tag Git fixture and verifies its produced report. Use explicit expectations for checks; a red or changed field is not a request to remediate.

## Evidence and bounds

The local project ledger is append-only, chained and verified before every report; concurrent captures fail closed. It stores selected fields and source digests, not original raw input, and is capped at 10,000 observations / 100 MB. Replaying reconstructs the exact LIM2 vector identifiers and checks the roundtrip. Hash chains show consistency relative to known bytes, not identity/authenticity if someone can rewrite all content; retain trusted snapshots and source evidence for audits.

Configuration paths are relative and confined; source files are bounded at 2 MB; selected mappings are limited and common credential-shaped paths/values rejected. This is not a security or privacy boundary; do not select secrets, personal data or raw prompts. Private reports remain in `.lim/` by default, which should be ignored by your repository. Manually exporting or sharing a report is your responsibility.

The coordinate cache remains limited to 4,096 states / 16,384 tokens per series. The CLI automatically uses the exact packed-vector fallback beyond those bounds, with required-field constraints applied before top-k. [Fallback benchmark](../project-evidence/fallback.json) proves identical unfiltered and constrained ranking at 4,100 synthetic states. No global numeric token distance or automatic equivalence is inferred.
