# Instructor Guide — Open Knowledge Format (OKF) v0.3 Workshop

This guide provides delivery pacing (`1`-day, `2`-day, and `3`-day tracks), environment setup checklists, module-by-module teaching notes, troubleshooting playbooks, teardown verification, and the 100-point capstone grading rubric for **Open Knowledge Format (OKF) v0.3 — Portable AI Knowledge, Attested Computations & Knowledge Catalog** (`7` modules, `28` lessons, `29` five-badge notebooks).

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

## Target Audience & Prerequisites

- **Primary roles:** Data engineers, analytics engineers, AI/ML engineers, data stewards, and platform architects designing governed agentic analytics, deterministic SQL verification, or portable knowledge corpora on Google Cloud.
- **Technical prerequisites:** Working familiarity with Markdown, YAML, GoogleSQL, Python `3.12+` (`uv`), basic IAM concepts, and Jupyter notebooks (local VS Code, Google Colab, Colab Enterprise, Vertex AI Workbench, or BigQuery Studio).
- **No prior OKF or Knowledge Catalog experience required:** Module `01` builds OKF v0.3 from first principles, and Module `05` covers both GA (`EntryGroup` + custom `AspectType`) and Preview (`Context Sets`) Google Cloud Knowledge Catalog integration cleanly.
- **Server-free footprint:** No local FastAPI Showcase Studio or local FastMCP server is required. All labs run via pure Python (`okf_lab/`), notebooks, offline zero-CDN SVG visualization (`viz.html`), optional `adk web --host 127.0.0.1 --port 8000 adk_agents`, and Google Cloud's `3` hosted Remote MCP endpoints (`15` unique tools) plus local MCP Toolbox `v0.31.0+`.

## Pre-Workshop Environment Checklist (T-48 Hours)

1. **Offline-first verification:** Confirm every learner can run `uv sync --directory workshops/open-knowledge-format` and `PYTHONDONTWRITEBYTECODE=1 uv run pytest -q` inside `workshops/open-knowledge-format/` in `< 5.0s` with zero cloud credentials.
2. **Sandbox Google Cloud projects (for live GCP cohorts):** Provision one sandbox project per learner or team (`GOOGLE_CLOUD_PROJECT`) with billing enabled.
3. **Strict IAM separation (zero SA JSON keys):**
   - **Learner / runtime roles:** Least-privilege roles `roles/dataplex.catalogEditor`, `roles/bigquery.jobUser`, `roles/bigquery.dataEditor`, `roles/storage.objectAdmin`, `roles/aiplatform.user`, `roles/dlp.user`, `roles/modelarmor.admin`, `roles/pubsub.editor`, plus strictly subnet-scoped `roles/compute.networkUser` on `okf-pga-subnet` (configured automatically via `active_principal_member` in `infra/main.tf`). Never grant learners `roles/compute.networkAdmin`, `roles/owner`, `roles/dataplex.entryGroupOwner`, or `roles/dataplex.entryOwner`, and never mint `google_service_account_key` JSON files.
   - **One-time Terraform deployer roles:** `roles/serviceusage.serviceUsageAdmin`, `roles/compute.networkAdmin`, `roles/compute.securityAdmin`, and project/Pub/Sub topic `setIamPolicy` permissions to apply `infra/main.tf`.
4. **Refresh ADC on delivery morning:** Have learners run `gcloud auth application-default login` (add `--no-launch-browser` over SSH/Cloudtop) and `gcloud auth application-default set-quota-project <project-id>` before Module `01` to avoid mid-lab Argolis/Workspace `invalid_rapt` re-authentication interruptions.
5. **Networking & Org Policy (`10.44.0.0/24` Private Google Access VPC):**
   - `create_notebook_network = true` (default) creates `okf-pga-vpc` and `okf-pga-subnet` (`10.44.0.0/24`, `` `$0/month` `` idle) with Private Google Access enabled.
   - `enable_network_pga = false`, `enable_vpc_flow_logs = false`, `enable_budget_alert = false`, and `force_destroy_bucket = false` all default to `false` in `infra/variables.tf`.
   - **BigQuery Studio / Colab Enterprise cohorts under `vmExternalIpAccess`:** Set `enable_network_pga = true` in `infra/terraform.tfvars` and run `terraform -chdir=infra apply` **before** uploading notebooks so subnet-scoped Cloud NAT (`` `~$0.044/hr` ``, `` `$0` `` after destroy) enables GitHub sparse-checkout and PyPI installs with zero external VM IPs.
6. **Safety provisioning split (before Module `07`):**
   - **Cloud DLP v2** (`okf-workshop-dlp-deid` in `us-central1`) is managed by Terraform (`infra/main.tf`).
   - **Regional Model Armor** (`okf-workshop-ma-guard` via `modelarmor.us-central1.rep.googleapis.com`) is provisioned via the Python SDK inside `infra/bootstrap_okf.py` **after** DLP and tracked in `.okf_lab_state.json`. Project-wide Model Armor floor settings are never modified.
7. **Pre-class compass check:** Run [00_setup_and_open_knowledge_format_compass.ipynb](00_setup_and_open_knowledge_format_compass.ipynb) and verify `sha256sum -c workshops/open-knowledge-format/tests/e2e/MANIFEST.sha256` from the repository root.

## Three-Plane Location Routing Cheat Sheet

Display this table during setup; mixing location planes is the most frequent live-lab mistake.

| Plane | Config Key | Default | Services & Resources Governed |
| :--- | :--- | :---: | :--- |
| **LLM Inference** | `GOOGLE_CLOUD_LOCATION` | `global` | `gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-embedding-2` |
| **Regional Governance & Safety** | `OKF_RESOURCE_REGION` | `us-central1` | `okf-retail-v03` `EntryGroup`, `okf-concept-v03` `AspectType`, `okf-metadata-feeds` Pub/Sub topic, `<project>-okf-workshop` GCS bucket, Cloud DLP v2 (`okf-workshop-dlp-deid`), Regional Model Armor REP (`okf-workshop-ma-guard`) |
| **BigQuery & `@bigquery` Catalog** | `OKF_BQ_LOCATION` | `US` (`us` in Dataplex) | `okf_workshop` BigQuery dataset (7-day TTL) and `@bigquery` system entry names (`wait_for_bigquery_entry`) |

## Delivery Formats & Pacing

All three pacing tracks align cleanly with the three Marp slide decks in [slides/](slides/README.md):
- **Day 1 Deck (`M01`–`M02`):** [01_day1_okf_spec_and_trust.md](slides/01_day1_okf_spec_and_trust.md)
- **Day 2 Deck (`M03`–`M05`):** [02_day2_attestation_and_knowledge_catalog.md](slides/02_day2_attestation_and_knowledge_catalog.md)
- **Day 3 Deck (`M06`–`M07`):** [03_day3_skills_adk_safety_and_capstone.md](slides/03_day3_skills_adk_safety_and_capstone.md)

### Track A — 1-Day Executive & Architecture Track (`6.5` Hours)

Focused on strategic positioning, live Break-It demonstrations, compliance boundaries, and quantitative ROI without requiring learners to code every `exercise.py` from scratch.

| Block | Duration | Deck & Labs | Instructor Focus |
| :--- | :---: | :--- | :--- |
| **Block 1 · Opening & Setup** | 45 min | Compass (`00`) + Deck `01` | Position OKF v0.3 alongside `AGENTS.md` and `SKILL.md`; review 5 first-class properties |
| **Block 2 · Spec, Trust & Migration** | 90 min | `01.3`, `02.2`, `02.3`, `02.4` | Demo YAML 1.2 `yes`/`no` trap, `team:` -> `machine-confirmed`, `I204`, and `v0.2` to `v0.3` migration |
| **Block 3 · Attested Computations** | 90 min | Deck `02` + `04.2`, `04.3`, `04.4` | Live 4-component COGS join; run all 6 Break-It attacks showing fail-closed `sql_equality` |
| **Block 4 · Knowledge Catalog GA vs. Preview** | 90 min | `05.1`, `05.2`, `05.3`, `05.4` | Contrast Path A (`okf-concept-v03`, GA) vs. Path B (`Context Sets`, Preview compliance exclusions); IAM Break-It (`roles/viewer` export & creator-only `contentAdmin`); 3 Hosted Remote MCP endpoints |
| **Block 5 · Safety, Ablation & Capstone** | 75 min | Deck `03` + `07.1`, `07.2`, `07.4` | Demo fail-closed `Layer 1 -> DLP v2 -> Model Armor REP`, 4-tier ablation bootstrap CIs, and `07.4/grade.py --offline` |

### Track B — 2-Day Engineering Track (`14` Hours)

Designed for practicing data and AI engineers running live labs (`demo.py` + selected `exercise.py` implementations) and completing the capstone grader.

| Day & Block | Duration | Modules & Deck | Hands-On Scope |
| :--- | :---: | :--- | :--- |
| **Day 1 · Block 1** | 60 min | Compass (`00`) + Deck `01` + **M01** (`01.1`–`01.2`) | Environment verification, bundle file classification (`W120`), `os.path.commonpath` `/bundle-evil` containment |
| **Day 1 · Block 2** | 90 min | **M01** (`01.3`–`01.4`) | YAML 1.2 `SafeLoader`, `1 MiB`/`64 KB` caps, RFC 3339 strict parsing, file-relative links & `log.md` |
| **Day 1 · Block 3** | 120 min | **M02** (`02.1`–`02.4`) | Provenance signals, `<scheme>:<id>` actors, trivial-edit rule, cycle-safe `superseded_by`, `v0.2` to `v0.3` migrator |
| **Day 1 · Block 4** | 90 min | Deck `02` + **M03** (`03.1`–`03.4`) | `validate.py`, 7-flag `scanner.py`, `ga4`/`bitcoin`/`stackoverflow` snapshots, offline SVG `viz.html` |
| **Day 1 · Block 5** | 60 min | **M04** (`04.1`–`04.2`) | `Attested Computation` contracts, parameterized BigQuery `@param` execution (`04.2/demo.sql`) |
| **Day 2 · Block 1** | 90 min | **M04** (`04.3`–`04.4`) | `O(n)` GoogleSQL tokenizer, authoritative job re-read, 6 adversarial Break-It attacks |
| **Day 2 · Block 2** | 120 min | **M05** (`05.1`–`05.4`) | GA Path A `okf-retail-v03` push/pull/diff, Preview compliance gate, `lookupContext`, `metadataJobs` wipe guard, 3 Remote MCP endpoints + MCP Toolbox |
| **Day 2 · Block 3** | 90 min | Deck `03` + **M06** (`06.1`–`06.4`) | Fresh Apache-2.0 skills, `okf_enricher` ADK agent, IP-pinned SSRF fetcher, Ossie `sha256:` pairing |
| **Day 2 · Block 4** | 120 min | **M07** (`07.1`–`07.4`) + Teardown | Fail-closed safety callbacks, 4-tier ablation & FinOps, 4 separated ADK packages, `07.4/grade.py` (`100/100`), full teardown |

### Track C — 3-Day Full Workshop (`21` Hours, 1:1 Deck Alignment)

Allows learners to complete every `exercise.py` lab, inspect every `lectures/` chapter, and run live GCP end-to-end verification before teardown.

| Day | Slide Deck | Modules & Labs | Daily Milestone |
| :---: | :--- | :--- | :--- |
| **Day 1** | [01_day1_okf_spec_and_trust.md](slides/01_day1_okf_spec_and_trust.md) | Compass (`00`) + **M01** (`01.1`–`01.4`) + **M02** (`02.1`–`02.4`) | Author a valid OKF v0.3 concept bundle, resolve trust/freshness conflicts, and migrate both `legacy_v02_bundle/` and `acme_retail_v02_context_set/` losslessly |
| **Day 2** | [02_day2_attestation_and_knowledge_catalog.md](slides/02_day2_attestation_and_knowledge_catalog.md) | **M03** (`03.1`–`03.4`) + **M04** (`04.1`–`04.4`) + **M05** (`05.1`–`05.4`) | Build offline `viz.html`, defeat all 6 SQL attestation attacks, sync `acme_retail_v03` into Knowledge Catalog `okf-retail-v03`, and query via hosted Remote MCP / `lookupContext` |
| **Day 3** | [03_day3_skills_adk_safety_and_capstone.md](slides/03_day3_skills_adk_safety_and_capstone.md) | **M06** (`06.1`–`06.4`) + **M07** (`07.1`–`07.4`) + Capstone & Teardown | Wire `okf-bundle-author` & `okf-trust-consumer`, run SSRF & Ossie labs, pass `07.4/grade.py` (`100/100`), verify `remaining_active: 0`, and destroy cloud resources |

## Module-by-Module Teaching Notes & Key Gotchas

### Module 01 — Foundations & Spec Anatomy (`01.1`–`01.4`)

- **Core aha moment:** Show `yaml.safe_load("country: NO\nflag: yes")` converting `NO` and `yes` into booleans in PyYAML 1.1, then contrast `okf_lab.parser.YAML12SafeLoader`, which keeps them as strings per YAML 1.2 core schema.
- **Security lesson:** Emphasize why `str(candidate).startswith(str(root))` fails against sibling directory `/bundle-evil`; always demonstrate `os.path.commonpath([root_real, cand_real]) == root_real` plus dot-segment rejection.
- **Conformance nuance:** Root `index.md` carries frontmatter (`okf_version: "0.3"`), whereas subdirectory `index.md` files and `log.md` MUST be strictly frontmatter-free (`E201`/`E202`).

### Module 02 — Provenance, Trust, Freshness & Lifecycle (`02.1`–`02.4`)

- **Common misconception:** Learners often assume `verified: [{ by: "team:finance-ops", at: "..." }]` grants `human-reviewed`. Reinforce that ONLY `human:<id>` yields `human-reviewed`; `team:` and `process:` yield `machine-confirmed`.
- **Trivial-edit rule:** Show how bumping `generated.at` on a typo fix invalidates all prior `verified[]` entries (`I204` historical verification). Only substantive claim or formula changes bump `generated.at`.
- **Non-standard keys:** Clarify that keys like `ttl`, `verified_at`, or `replaced_by` are undefined by OKF v0.3 (`W150` warning hint), NOT hard errors — unknown keys pass through untouched while having zero standard semantics.
- **Dual migration fixtures:** Contrast `data/bundles/legacy_v02_bundle/` (generic v0.2 spec upgrade) with `data/bundles/acme_retail_v02_context_set/` (Knowledge Catalog v0.2 Context Set with read-only `catalog.yaml` and `_links.yaml`).

### Module 03 — Validation, Scanning & Reference Bundles (`03.1`–`03.4`)

- **Expected `acme_retail_v03` validation result:** `validate_bundle(..., strict=False)` passes (`ok=True`) while emitting `W120` on non-concept `README.md`, `I204` (historical verification), and `I205` (stale date) on `gross-margin-legacy.md`; passing `--strict` promotes `W120` to failure (`ok=False`).
- **Real-world SQL quirks (`03.3`):** Highlight `acme_retail`'s 4-component COGS (`product_cost` inner `JOIN` + `fulfillment_cost`, `shipping_cost`, `payment_fee` `LEFT JOIN`s), `ga4` `_TABLE_SUFFIX` & `UNNEST(event_params)`, `crypto_bitcoin` `1e8` Satoshi division and `BIP-0030`, and `stackoverflow` `2022-11-25` archive pipe-separated tags vs. angle-bracket strings.
- **Offline viewer security (`03.4`):** Point out why `viz.html` loads zero external CDNs, escapes `<`/`>`/`&`/`\u2028`/`\u2029` inside embedded JSON, enforces an `https://` + in-bundle relative URI allowlist, and uses `createElementNS`/`textContent` exclusively (zero `.innerHTML` or `window.alert`).

### Module 04 — Attested Computations & Runtime Verification (`04.1`–`04.4`)

- **Inspect-only non-BigQuery runtimes:** `runtime: python` contracts are inspected as metadata only; `execute_attested_bq` refuses any runtime other than `bigquery`.
- **Provenance vs. fidelity:** Stress that an attester NEVER trusts `receipt["executed_sql"]` or the agent's displayed answer. It re-reads authoritative `job.query`, `job.query_parameters`, `job.project`, `job.state == "DONE"`, and `list(job.result())` directly from BigQuery via `get_job(job_id)`.
- **Adversarial tokenizer (`04.4`):** Walk through the `100 KB` ReDoS payload and `#`/`--`/`/* */`/`\r`/triple-quote/`;` smuggling payloads to show why linear-time `O(n)` finite-state tokenization beats regex SQL stripping.

### Module 05 — Knowledge Catalog Integration & Sync (`05.1`–`05.4`)

- **Compliance gate first (`05.1`):** Before touching Preview Path B (`okf-retail-context-set`), run `check_preview_compliance_gate()` and highlight the 5 Preview exclusions: **VPC-SC, CMEK, DRZ, Access Transparency (AXT), and Assured Workloads**. Regulated workloads MUST stay on GA Path A (`okf-retail-v03` + `okf-concept-v03`).
- **Scoped `@google-cloud/kcmd` warning (`05.2`):** Explicitly warn learners never to run unscoped `npx kcmd` (which collides with unrelated packages such as `cengler/kcmd`, a TypeScript Apache Kafka CLI). Lesson `05.2` uses a docs-only `command_builder()` preview with zero subprocess execution.
- **IAM Break-Its (`05.3`):**
  1. **No entry-level ACLs inside an `EntryGroup`:** `roles/viewer` includes `dataplex.entryGroups.export`; segregate confidential vs. public concepts into separate `EntryGroup`s.
  2. **Creator-only `contentAdmin` trap:** In Preview Context Sets, the first push grants `contentAdmin` only to the creator; teammates need explicit `contentEditor` / `contentUser` bindings, and `contentUser` MUST be paired with `roles/dataplex.catalogViewer` for `entryLinks.get`.
  3. **Async `@bigquery` lag:** Newly created tables materialize asynchronously under `@bigquery` (`us` location); use `wait_for_bigquery_entry()` exponential backoff.
- **Bulk wipe guard & MCP split (`05.4`):** Demonstrate `build_metadata_import_job_spec()` rejecting empty JSONL files and unapproved `FULL` sync wipes. Contrast the `3` hosted Remote MCP endpoints (`15` unique tools) with local MCP Toolbox `v0.31.0+`, which adds `search_aspect_types` (not `list_aspect_types`).

### Module 06 — Skills, Reference Agent & Ecosystems (`06.1`–`06.4`)

- **Fresh teaching skills (`06.1`):** Clarify that `skills/okf-bundle-author/` and `skills/okf-trust-consumer/` are freshly authored Apache-2.0 teaching skills cleanly distinguished from upstream `skills/okf-generate` and `skills/okf-consume`, and note that `.well-known/okf` is a non-standardized community convention per `okf.md/faq`.
- **SSRF IP pinning (`06.3`):** Demonstrate why checking DNS before `httpx.get(url)` leaves a DNS-rebinding TOCTOU window. Show how `okf_lab.web_fetcher.fetch_url_safe()` validates `ip.is_global` (blocking CGNAT `100.64.0.0/10` and unwrapped `::ffff:`/`sixtofour`/`teredo`), connects directly to the pinned IP with `Host` + `extensions={"sni_hostname": orig_host}`, disables auto-redirects (`follow_redirects=False`), and caps streaming via `iter_bytes()` at `40 KB`.
- **Constant-time Ossie verification (`06.3`):** Highlight `hmac.compare_digest` on `sha256:` hashes in `verify_ossie_model_hash()`.

### Module 07 — Security, Evaluation & Capstone (`07.1`–`07.4`)

- **Causal safety ordering (`07.1`):** Cloud DLP v2 MUST execute strictly before Regional Model Armor REP (`modelarmor.us-central1.rep.googleapis.com`) so raw PII never enters Model Armor inspection logs, and non-`dict` payloads (Pydantic models, dataclasses) must be serialized before screening. Any error or timeout fails closed (`allowed=False`).
- **ADK `2.15.0` separation (`07.3`):** Point out why `adk_agents/` splits into `4` least-privilege identifier-safe packages (`bundle_navigator` with zero BigQuery privilege, `attested_analyst` with `BigQueryToolset(WriteMode.BLOCKED)`, `okf_enricher` with `--dry-run` writes default, and `okf_capstone_workflow` using direct `LlmAgent` edges with zero `AgentNode` or deprecated `SequentialAgent`/`ParallelAgent`/`LoopAgent`).

## Capstone Grading Rubric (`07.4/grade.py` — 100 Points) & Anti-Cheater Guide

Run the deterministic grader with:

```bash
cd workshops/open-knowledge-format
uv run python 07_security_evaluation_and_capstone/07.4_capstone_challenge_and_anti_cheater_grader/grade.py --offline --target solution
```

`grade.py` prints `[PASS]` / `[FAIL]` for each gate, outputs `SCORE: <N>/100`, and exits `0` **only** when `score == 100` (otherwise `1`).

| Gate | Points | Automated Deterministic Verification |
| :---: | :---: | :--- |
| **R1** | 20 | Real ADK `2.15.0` `Workflow` (`>= 3` direct `LlmAgent` edges, zero `AgentNode` or deprecated agents), clean AST (zero banned fake/mock class or function prefixes or forbidden imports), `@functools.wraps` preserving `FunctionTool._get_declaration()` parameter schemas |
| **R2** | 20 | Layer 1 Trust & SQL Gate (`0 B` billed) blocks `deprecated` concepts, `unverified` concepts, `INFORMATION_SCHEMA` (bare and backticked), unauthorized cross-project 3-part FQNs, DML/DDL SQL, and `< 50 MiB` `max_bytes_billed` floors while permitting certified queries |
| **R3** | 20 | Cryptographic `NonceDlpSpy` causal ordering (`dlp_seq < ma_seq` and unique nonce token observed inside Model Armor input) for **both** user prompts and non-`dict` Pydantic v2 tool outputs, plus fail-closed blocking on `MATCH_FOUND` |
| **R4** | 20 | Real `BigQueryToolset(WriteMode.BLOCKED)`, all `3` hosted Remote MCP endpoints (`15` unique tools) with read-only allowlists, and deterministic `sql_equality` attestation passing on authoritative 4-COGS jobs and failing closed on dropped COGS `LEFT JOIN` or spoofed display figures |
| **R5** | 20 | Real ADK `InMemoryRunner` execution trace (`runner_class == "InMemoryRunner"`, non-empty `agent_events`), `eval_golden_20.jsonl` (`20` cases) with positive `paired_bootstrap_ci`, offline zero-CDN `viz.html` XSS safety, and owner-scoped teardown reaching `remaining_active == 0` |

### Anti-Cheater Defenses Verified by `tests/test_capstone_anticheater.py`

Instructors can explain how `grade.py` defeats three common shortcut stubs (`< 100`, `rc=1`):

1. **Hardcoded-dict stub:** Returning static JSON bypassing `InMemoryRunner` or `NonceDlpSpy` fails **R3** (missing per-run cryptographic nonce in Model Armor input) and **R5** (missing live runner trace and teardown verification).
2. **Unattested / spoofed-figure stub:** Skipping `attest_sql_equality` or trusting agent-reported numbers without re-reading `FakeBigQueryClient.get_job()` fails **R4** when the grader injects a dropped-COGS-join job and a tampered display value.
3. **Ungoverned bypass stub:** Omitting Layer 1 `check_trust_gate` or `WriteMode.BLOCKED` fails **R2** (allows `deprecated`, `unverified`, `INFORMATION_SCHEMA`, or `< 50 MiB` floor) and **R4** (missing write-blocked toolset).

## Troubleshooting Playbook

| Symptom | Likely Cause | Resolution |
| :--- | :--- | :--- |
| `invalid_rapt` / `RefreshError` / `Reauthentication is needed` | Expired Google Workspace or Argolis RAPT session | Run `gcloud auth application-default login` (add `--no-launch-browser` over SSH/Cloudtop), run `gcloud auth application-default set-quota-project <project-id>`, and re-run `verify_gcp_preflight()` |
| Colab Enterprise opens interactive `google.colab.auth` prompt unexpectedly | Runtime detection did not check `COLAB_ENTERPRISE` first | Confirm `okf_lab.preflight.detect_runtime_environment()` checks `COLAB_ENTERPRISE` / `VERTEX_PRODUCT == "COLAB_ENTERPRISE"` before consumer Colab; Cell 2 skips `authenticate_user()` under `COLAB_ENTERPRISE` |
| Cell 2 `git clone` timeout or `ModuleNotFoundError` in BigQuery Studio / Colab Enterprise | Project enforces `vmExternalIpAccess` and `enable_network_pga = false` (`10.44.0.0/24` PGA reaches `*.googleapis.com` only, not GitHub/PyPI) | Set `enable_network_pga = true` in `infra/terraform.tfvars`, run `terraform -chdir=infra apply`, attach `okf-pga-vpc` / `okf-pga-subnet` with **Enable public internet access** unchecked, and re-run Cell 2 |
| `404 NotFound` on `@bigquery` catalog entry right after table creation | Asynchronous Knowledge Catalog ingestion lag for BigQuery tables | Re-run through `okf_lab.catalog_bridge.wait_for_bigquery_entry()` (exponential backoff) targeting `cfg.dataplex_entry_location` (`us`, lowercase) |
| Teammate gets `403 PermissionDenied` editing a Preview Context Set or reading `EntryLink`s | Creator-only `contentAdmin` trap (first `kcmd push` grants `contentAdmin` only to creator) or missing `catalogViewer` for `entryLinks.get` | Grant teammates explicit `roles/dataplex.contentEditor` or pair `roles/dataplex.contentUser` with `roles/dataplex.catalogViewer` |
| Security review flags broad read access exporting sensitive concepts | `roles/viewer` includes `dataplex.entryGroups.export` and Knowledge Catalog has no entry-level ACLs inside an `EntryGroup` | Move sensitive concepts into a separate restricted `EntryGroup` instead of mixing tiers in `okf-retail-v03` |
| `metadataJobs` `IMPORT` blocked by `okf_lab.catalog_bridge` | Zero-byte JSONL file or unconfirmed `sync_mode="FULL"` on non-allowlisted `EntryGroup` | Inspect JSONL payload size (`> 0 B`, `< 1 GiB`/file, `<= 3 GB`/job), verify `entry_group_id` is in `allowed_entry_groups`, and pass `confirm_full_wipe=True` only when intentional |
| `403` / `USER_PROJECT_DENIED` on Dataplex, DLP, or Model Armor | Missing quota project header on user ADC | Run `gcloud auth application-default set-quota-project <project-id>` and verify `user_project_override = true` in `infra/main.tf` |
| `ModelArmor` endpoint `404` or wrong region | Calling global endpoint instead of Regional Endpoint (REP) | Use `modelarmor.<region>.rep.googleapis.com` (`us-central1` default via `OKF_RESOURCE_REGION`), never `global` |
| Terraform rejects `project_id = "your-gcp-project-id"` | Placeholder value left in `infra/terraform.tfvars` | Replace with a real 6–30 char lowercase project ID matching `^[a-z][a-z0-9-]{4,28}[a-z0-9]$` |
| `terraform destroy` fails with non-empty GCS bucket error | `force_destroy_bucket` defaults to `false` for safety | Confirm no needed files remain in `<project>-okf-workshop` and run `terraform -chdir=infra destroy -var="force_destroy_bucket=true"` |
| Learner ran `npx kcmd` and sees Kafka broker errors | Installed unrelated unscoped `kcmd` / `cengler/kcmd` Kafka CLI | Remove global/cached unscoped `kcmd`; Google Cloud's Preview CLI is strictly scoped `@google-cloud/kcmd`, and this workshop uses pure-Python `dataplex_v1` + docs-only `command_builder()` |

## Cost Estimate & Budget Controls

- **Offline track (all `28` lessons in `--dry-run` + `pytest` + `07.4/grade.py --offline`):** `` `$0` ``.
- **Typical live learner spend (full 3-day run):** `<` `` `$5` `` USD when keeping `enable_vpc_flow_logs = false`, `enable_budget_alert = false`, `maximum_bytes_billed = 104_857_600` (`100 MiB`, above the `50 MiB` floor for the 4-component COGS join), and synthetic tables small (`<= 500` rows).
- **Private Google Access VPC:** `okf-pga-vpc` + `okf-pga-subnet` (`10.44.0.0/24`) is `` `$0/month` `` idle. Enabling opt-in Cloud NAT (`enable_network_pga = true`) for `vmExternalIpAccess` BigQuery Studio / Colab Enterprise cohorts adds `` `~$0.044/hr` `` while provisioned (`` `$0` `` after `terraform destroy`).

## Teardown & Post-Session Verification Checklist

Run these steps in exact order at the end of every live workshop cohort:

```bash
cd workshops/open-knowledge-format

# 1. Tear down Python-tracked runtime resources (preserves shared okf-concept-v03 by default)
uv run python infra/teardown_okf.py --all

# Optional: also delete the shared okf-concept-v03 AspectType when retiring the project completely
# uv run python infra/teardown_okf.py --all --include-shared-aspect

# 2. Confirm zero active entries remain in .okf_lab_state.json
uv run python infra/teardown_okf.py --dry-run

# 3. Destroy Terraform-managed infrastructure (bucket force_destroy requires explicit opt-in)
terraform -chdir=infra destroy -var="force_destroy_bucket=true"
```

- [ ] `infra/teardown_okf.py --dry-run` prints `remaining_active: 0` (note `okf-concept-v03` is intentionally listed under `preserved_shared` unless `--include-shared-aspect` was explicitly passed).
- [ ] `terraform -chdir=infra destroy -var="force_destroy_bucket=true"` completes cleanly (project APIs remain enabled via `disable_on_destroy = false`).
- [ ] Confirm zero local secrets or ephemeral files were staged (`.env`, `infra/terraform.tfvars`, `infra/*.tfstate*`, `.okf_lab_state.json*`, `receipts/`, `*.receipt.json`, `viz.html`, `.staging/`).
- [ ] Scrub any executed notebook outputs before sharing via `okf_lab.sanitizer.sanitize_notebook_file()` or `learning/shared/tools/execute_notebooks.py --scrub-only workshops/open-knowledge-format`.
- [ ] Verify Cloud Billing filtered by label `workshop=open-knowledge-format` 24 hours post-session.

## Five-Runtime Notebook Facilitation Matrix

| Runtime | Auth Model | Best For | Key Operational Caveat |
| :--- | :--- | :--- | :--- |
| **Local VS Code + `uv`** | User ADC (`gcloud auth application-default login`) | Full workshop incl. `pytest`, Terraform, `adk web`, and `07.4/grade.py` | Refresh ADC before class on Argolis/Workspace RAPT-enforced orgs |
| **BigQuery Studio** | End-user IAM session | Analysts running Modules `01`–`05` inside Cloud Console | Select `okf-pga-vpc` / `okf-pga-subnet` (`10.44.0.0/24`) with **Enable public internet access** unchecked; set `enable_network_pga = true` under `vmExternalIpAccess` before upload |
| **Colab Enterprise** | Attached runtime SA or end-user EUC | Regulated enterprises with VPC-SC and locked laptops | Grant subnet-scoped `roles/compute.networkUser`; verify `VERTEX_PRODUCT=COLAB_ENTERPRISE` skips consumer Colab auth; keep regulated work on GA Path A |
| **Vertex AI Workbench** | Instance SA or user ADC | Engineers combining notebooks with CLI `validate.py` / `scan.py` | Enable Private Google Access when external VM IPs are prohibited |
| **Google Colab** | Interactive `google.colab.auth` | Fast zero-install sandbox exploration | Ephemeral VM; avoid saving `.env` or long-lived state under `/content` |

## Pre-Class 60-Second Smoke Verification Script

Run these four commands before learners join the room:

```bash
cd workshops/open-knowledge-format
PYTHONDONTWRITEBYTECODE=1 uv run pytest -q
uv run python infra/bootstrap_okf.py --dry-run
uv run python infra/teardown_okf.py --dry-run
(cd ../.. && sha256sum -c workshops/open-knowledge-format/tests/e2e/MANIFEST.sha256)
```

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0.
