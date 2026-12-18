---
marp: true
theme: default
paginate: true
header: "Open Knowledge Format (OKF v0.3) — Day 3 Deck"
footer: "Copyright 2026 Eri Santos · Apache-2.0"
---

# Skills, ADK 2.15 Agents, Safety & Capstone
### Day 3: Ecosystems, SSRF-Hardened Ingestion, Fail-Closed Gates & Grading

**Author:** Eri Santos
**Modules Covered:** `M06` Skills, Reference Agent & Ecosystems · `M07` Security, Evaluation & Capstone

---

## Fresh Apache-2.0 Agent Skills & Discovery (`06.1`)

Workshop #14 ships two clean, collision-free Apache-2.0 teaching skills cleanly separated from upstream `okf-generate`/`okf-consume` prompt text:

| Workshop Skill | Deterministic Script | Responsibility |
| :--- | :--- | :--- |
| **`skills/okf-bundle-author/`** | `scripts/validate.py` (`okf_lab.validator.main`) | Authoring YAML 1.2 frontmatter, RFC 3339 dates, file-relative links, `Attested Computation`, v0.2->v0.3 migration |
| **`skills/okf-trust-consumer/`** | `scripts/scan.py` (`okf_lab.scanner.main`) | Progressive disclosure, trust tiers (`team:` -> `machine-confirmed`), trivial-edit rule, 4-level conflict resolution, attestation gating |

- **Cross-platform install:** `agy plugin install`, Claude Code plugin marketplace, Codex CLI, or manual copy to `~/.agents/skills/`.
- **Discovery conventions:** `AGENTS.md`, `llms.txt`, MCP server cards, and `.well-known/okf` (**explicitly a non-standardized community convention** per `okf.md/faq`, not a normative `SPEC.md` rule).

---

## Building the `okf_enricher` ADK `2.15.0` Agent (`06.2`)

Modeled on upstream `src/reference_agent/` while enforcing workshop safety invariants:

- **Sharded BigQuery discovery:** Collapses date-sharded families with `_SHARD_SUFFIX_RE` (`^(?P<prefix>.+?)(?P<suffix>\d{6,8})$`) into single wildcard concept files (e.g., `tables/events_.md`).
- **Write safety defaults:** `plan_enrichment_write(..., dry_run=True)` previews changes before touching disk.
- **Non-shrinkage guard:** Rejects writes that delete existing `# Schema` fields or `sources[]` entries.
- **Zero fabricated trust:** Enrichment agents set `generated: { by, at }` and are strictly forbidden from fabricating `verified[]` events.
- **Cost-efficient index summaries:** Uses **`gemini-3.5-flash-lite`** (`$0.10`/`$0.40` per 1M tokens) to synthesize one-sentence `index.md` descriptions.

---

## IP-Pinned SSRF Defense & Apache Ossie `0.1.1` Pairing (`06.3`)

### 1. SSRF-Hardened Streaming Web Fetcher (`okf_lab/web_fetcher.py`, Control `F-02`)

- **Scheme & allowlist:** `https://` only + host/path allowlists and deny substrings.
- **Global IP validation:** Resolves DNS and validates **every** returned IP with `ip.is_global`, explicitly blocking private, loopback, link-local (`169.254.169.254`), **CGNAT `100.64.0.0/10`**, and unwrapped IPv6 `::ffff:`/`sixtofour`/`teredo`.
- **Connection IP pinning:** Connects to `https://{pinned_ip}:{port}{path}` with `Host` header + `sni_hostname` extension (defeats DNS rebinding TOCTOU).
- **Bounded transport:** `follow_redirects=False` (re-validated up to `3` hops), `5s`/`10s` timeouts, streaming `iter_bytes()` capped at **`40 KB`**.

### 2. Apache Ossie `0.1.1` Two-Stage Semantic Pairing (`data/ossie_model_sample/`)

- **Stage 1:** `semantic_model` + `semantic_model_version: "sha256:..."` + `#<kind>:<name>` link fragments.
- **Stage 2:** Bounded query surface (`metric`, `dimensions`, `default_time_dimension`).
- **Constant-time integrity check:** Verified strictly with **`hmac.compare_digest`** (`verify_ossie_model_hash`).

---

## OKF Ecosystem Map & Compact Multi-Agent Handoffs (`06.4`)

The OKF ecosystem splits into two complementary layers:

- **Portable Layer (zero cloud dependency):** `validate.py`, `okflint`, `OKF-Schema`, `perishables`, `okf-cli`, `okf-ingest`, `W4G1/okf`, `Knowledge Compiler`, `Prisment`, `viz.html`.
- **Enterprise Layer (IAM & fleet scale):** Google Cloud Knowledge Catalog (`okf-concept-v03` GA & Preview Context Sets), `metadataJobs`, `metadataFeeds`, Hosted Remote MCP, MCP Toolbox, Data Agent Kit (`curate-context` cannot certify entries, edit IAM, create glossaries, write `@bigquery` aspects, author parameterized query templates, or create `schema-join` links).
- **Structured Handoffs:** Passing compact OKF-structured handoff packets instead of raw multi-turn prompt dumps trims token overhead and reduces time-to-first-token (TTFT) across multi-model pipelines.

---

## Indirect Prompt Injection & Fail-Closed 3-Layer Safety (`07.1`)

External OKF Markdown bodies, YAML frontmatter, third-party skills, and fetched web docs are **untrusted data** (`OWASP ASI01` / `ASI02`).

```text
Untrusted OKF/Web Text -> Spotlighting Delimiters -> Layer 1 Trust/SQL Gate (0 B) -> Layer 2 Cloud DLP v2 -> Layer 3 Regional Model Armor REP -> Verdict
```

- **Spotlighting:** Wraps untrusted content inside `<<<OKF_UNTRUSTED_CONTENT>>>` / `<<<END_OKF_UNTRUSTED_CONTENT>>>`, neutralizing embedded delimiter tags.
- **Layer 1 Trust & SQL Gate (`0 B` billed):** Blocks deprecated/unknown/unverified concepts, unattested claims, DML/DDL SQL, `INFORMATION_SCHEMA` (bare or backticked), and unauthorized 3-part FQNs before any query executes.
- **Layer 2 Cloud DLP v2 (`okf-workshop-dlp-deid`):** Always runs **before** Layer 3 over deterministically serialized prompts AND non-`dict` tool outputs (Pydantic v2 models, dataclasses, lists, sets).
- **Layer 3 Regional Model Armor REP (`modelarmor.us-central1.rep.googleapis.com`):** Fails **closed** (`allowed=False`) on `MATCH_FOUND`, `FAILURE`/`PARTIAL`, timeout, or exception.

---

## Four Separated ADK `2.15.0` Agent Packages (`07.3`)

Every package under `adk_agents/` is identifier-safe, loads `data/bundles/` lazily at tool-call time, defaults to `gemini-3.8-flash`, and uses zero deprecated `SequentialAgent`/`ParallelAgent`/`LoopAgent`/`AgentNode` wrappers:

| Package | Role | Key Guardrail |
| :--- | :--- | :--- |
| **`bundle_navigator`** | Read-only bundle & MCP explorer | **Zero BigQuery execution tools or write privilege** |
| **`attested_analyst`** | Parameterized BigQuery analyst | `BigQueryToolset(WriteMode.BLOCKED)` + `sql_equality` + `before_tool_callback` / `after_tool_callback` |
| **`okf_enricher`** | OKF v0.3 concept author | `dry_run=True` default + non-shrinkage guard + zero fabricated `verified` |
| **`okf_capstone_workflow`** | Compiled `Workflow` DAG | `Workflow(edges=[(START, navigate_stage), (navigate_stage, analyst_stage), (analyst_stage, synthesize_stage)])` with direct `LlmAgent` edges |

---

## 4-Tier Ablation & FinOps Measurement (`07.2`)

Evaluating `20` deterministic cases in `data/eval_golden_20.jsonl` across four tiers (`T0` raw prompt -> `T1` unfiltered OKF -> `T2` trust-filtered OKF -> `T3` attested & governed OKF):

- **Core Metrics:** `accuracy`, **`unattested_claim_rate`**, **`stale_citation_rate`**, and `avg_prompt_tokens`.
- **Statistical Rigor:** Deterministic `paired_bootstrap_ci()` (`seed=42`, 95% CI and one-sided p-value) proves improvement over raw prompts.
- **FinOps Discipline (`okf_lab/pricing.py` + `pricing.json`):**
  - `90`-day staleness guard on dated pricing metadata (`2026-12-11`).
  - `thoughts_billed_as: "output"` (`gemini-3.8-flash`: `$0.30`/`$2.50` per 1M tokens; `gemini-3.5-flash-lite`: `$0.10`/`$0.40`; `gemini-4-argon`: `$1.25`/`$10.00`).
  - BigQuery on-demand `$6.25`/TiB (`10 MiB`/table floor); `okf-pga-vpc` (`10.44.0.0/24`) `$0/month` idle; opt-in Cloud NAT `~$0.044/hr`.

---

## 100-Point Anti-Cheater Capstone Rubric (`07.4/grade.py`)

Five deterministic `20`-point gates verify genuine architecture — hardcoded dicts, bypassed attesters, and ungoverned stubs score `< 100` (`rc=1`):

1. **R1 (20 pts):** Real ADK `2.15.0` `Workflow` (`>= 3` direct `LlmAgent` edges, zero `AgentNode`), clean AST, `@functools.wraps` `FunctionTool` schema preservation.
2. **R2 (20 pts):** Layer 1 Trust & SQL Gate (`0 B`) blocks deprecated/unverified concepts, `INFORMATION_SCHEMA`, cross-project FQNs, DML/DDL, and `< 50 MiB` caps.
3. **R3 (20 pts):** Cryptographic `NonceDlpSpy` proves `dlp_seq < ma_seq` and nonce propagation into Model Armor for both prompts AND non-`dict` Pydantic tool outputs + fail-closed `MATCH_FOUND`.
4. **R4 (20 pts):** Real `BigQueryToolset(WriteMode.BLOCKED)` + `15` hosted MCP tools + deterministic `sql_equality` catching dropped COGS `LEFT JOIN` and spoofed display values.
5. **R5 (20 pts):** Real `InMemoryRunner` trace, `eval_golden_20.jsonl` positive bootstrap CI, zero-CDN `viz.html` XSS defense, and owner-scoped teardown (`remaining_active == 0`).

---

## Final Teardown & Verification Checklist

```bash
# 1. From workshops/open-knowledge-format/: capstone grader, offline suite (< 5.0s) & teardown dry-run
cd workshops/open-knowledge-format
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python 07_security_evaluation_and_capstone/07.4_capstone_challenge_and_anti_cheater_grader/grade.py --offline
PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/ -q
.venv/bin/python infra/teardown_okf.py --dry-run

# 2. From repository root: immutable E2E seal and master workshop gates
(cd ../.. && sha256sum -c workshops/open-knowledge-format/tests/e2e/MANIFEST.sha256)
(cd ../.. && tools/.venv/bin/python tools/verify_workshop.py open-knowledge-format --strict-docs)
```
