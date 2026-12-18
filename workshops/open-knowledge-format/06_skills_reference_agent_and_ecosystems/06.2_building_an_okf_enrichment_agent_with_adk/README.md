# 06.2 — Building an OKF Enrichment Agent with ADK

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [02 · Production Tool Execution: Schemas, Idempotency, and Concurrency ⚡](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb) · **Module Hub:** [Module 06 — Skills, Reference Agent & Ecosystems](../README.md) · **Lecture:** [Lecture 06](../../lectures/06_skills_reference_agent_and_ecosystems.md) · **ADR:** [ADR-06](../../architectures/06_adr_skills_ossie_and_ssrf_web_ingestion.md)

Hand-writing Open Knowledge Format (OKF v0.3) documentation for hundreds of BigQuery tables does not scale, yet letting an unconstrained LLM overwrite existing concept files in Git is equally dangerous: models routinely summarize away critical `# Schema` tables, drop provenance `sources[]`, fabricate `verified[]` sign-offs, or explode daily date-sharded tables (`events_20210101`..`events_20210131`) into dozens of duplicate Markdown files.

Upstream `open-knowledge-format` demonstrates a two-pass reference enrichment loop (`src/reference_agent/`). This lesson dissects and exercises Workshop #14's hardened **Google ADK `2.15.0`** counterpart at **`adk_agents/okf_enricher/`**, combining BigQuery shard collapsing (`_SHARD_SUFFIX_RE`), **dry-run-by-default diffs**, strict **non-shrinkage guards**, **zero fabricated `verified[]` enforcement**, and low-cost **`gemini-3.5-flash-lite`** `index.md` synthesis.

## 🧠 Intuition First

Why do enrichment agents need deterministic tool-level invariants rather than polite prompt instructions? Because tool code executes unconditionally on every proposed write, whereas prompt reminders degrade over long multi-step turns:

1. **Shard Collapsing (`_SHARD_SUFFIX_RE`):** Before authoring table concepts, matching `^(?P<prefix>.+?)(?P<suffix>\d{6,8})$` merges `events_20210101` through `events_20210131` into a single canonical concept (`tables/events_.md`) with explicit `_TABLE_SUFFIX` guidance.
2. **Non-Shrinkage Guard:** Updating `tables/orders.md` must be **monotonically additive or preserving** for structured contracts — `plan_enrichment_write()` rejects any edit that drops `# Schema`/`## Schema`, removes `## Computation`, deletes previously recorded `sources[]` resources, or blanks out an existing body.
3. **Authorship vs. Verification Separation:** An automated enricher sets `generated: { by: "okf-enricher/0.3", at: "..." }` and is **strictly forbidden** from adding or modifying `verified[]` records. Trust promotion happens strictly during independent review.
4. **Tiered Model Routing for `index.md` Synthesis:** Using `gemini-3.5-flash-lite` (`` `$0.10` `` input / `` `$0.40` `` output per 1M tokens) instead of `gemini-4-argon` (`` `$1.25` `` / `` `$10.00` ``) for one-sentence directory descriptions saves over `12x` on input tokens and `25x` on output tokens:

$$\text{Output Cost Ratio} = \frac{10.00 \text{ USD/1M}}{0.40 \text{ USD/1M}} = 25\times, \qquad \text{Input Cost Ratio} = \frac{1.25 \text{ USD/1M}}{0.10 \text{ USD/1M}} = 12.5\times$$

```python
from okf_lab.pricing import estimate_gemini_cost_usd

lite_cost = estimate_gemini_cost_usd("gemini-3.5-flash-lite", input_tokens=20_000, output_tokens=1_000)
pro_cost = estimate_gemini_cost_usd("gemini-4-argon", input_tokens=20_000, output_tokens=1_000)
savings_ratio = round(pro_cost / lite_cost, 1)  # 14.6x cheaper per index regeneration run
```

Defaulting every write tool to **`dry_run=True`** ensures human reviewers inspect a unified diff before a single byte touches disk.

## ADK `2.15.0` Enrichment Agent & Guardrail Pipeline

```mermaid
flowchart TB
    BQ["BigQuery Schema Inventory (Raw Tables)"] --> SHARD["BigQuerySource Sharding Walker (_SHARD_SUFFIX_RE)"]
    SHARD --> AGENT["ADK 2.15 LlmAgent: okf_enricher (gemini-3.8-flash)"]
    AGENT --> PLAN["Tool: plan_enrichment_write(..., dry_run=True)"]
    PLAN --> G1{"Guard 1: Any Fabricated or Altered verified[]?"}
    G1 -->|"Yes"| REJ["Reject (allowed=False, written=False)"]
    G1 -->|"No"| G2{"Guard 2: Dropped # Schema, ## Computation, or sources[]?"}
    G2 -->|"Yes"| REJ
    G2 -->|"No"| G3{"Guard 3: YAML 1.2 & RFC 3339 Valid?"}
    G3 -->|"No"| REJ
    G3 -->|"Yes"| DIFF["Emit Unified Diff + Trivial-Edit Check (bump_generated_at)"]
    DIFF --> IDX["Tool: summarize_directory_for_index (gemini-3.5-flash-lite) + preview_index_regeneration"]
```

### `adk_agents/okf_enricher/` Tool & Guardrail Matrix

| Component | Exact Symbol in `adk_agents/okf_enricher/agent.py` | Default Behavior & Invariants |
| :--- | :--- | :--- |
| **ADK Agent Package** | `root_agent` / `build_agent()` (`LlmAgent`, `name="okf_enricher"`) | Runs on `DEFAULT_GEMINI_MODEL` (`gemini-3.8-flash`); lazy bundle resolution (zero import-time file reads); `@functools.wraps` preserves ADK `FunctionTool` JSON schemas |
| **Safe Write Planner** | `plan_enrichment_write(concept_id, proposed_frontmatter, proposed_body, bundle_path="", dry_run=True)` | Defaults to **`dry_run=True`**; rejects fabricated/altered `verified[]`; rejects dropping `# Schema`/`## Schema`, `## Computation`, or `sources[]`; validates RFC 3339 & YAML 1.2 round-trip; computes `bump_generated_at` via `should_bump_generated_at()` |
| **Low-Cost Index Synthesizer** | `summarize_directory_for_index(directory_rel_path, concept_ids, use_llm=False)` | Targets **`gemini-3.5-flash-lite`** (`SUMMARY_MODEL`); returns deterministic offline summary when `use_llm=False` |
| **Index Regeneration Preview** | `preview_index_regeneration(bundle_path="", dry_run=True)` | Preserves root `index.md` frontmatter (`okf_version: "0.3"`) while keeping all subdirectory `index.md` files strictly frontmatter-free |

> [!IMPORTANT]
> **Trivial-Edit Rule & Historical Verification Warning:** When `plan_enrichment_write()` approves a substantive update to a previously verified concept (such as `tables/orders.md`), it computes `bump_generated_at=True` and sets `historical_verification_warning=True`, signaling that bumping `generated.at` will turn existing `verified[]` entries historical (`I204`) until re-reviewed. Whitespace-only or formatting fixes leave `bump_generated_at=False`.

## Hands-On Walkthrough

Run [`demo.py`](./demo.py) in default `--dry-run` mode to exercise the real `adk_agents/okf_enricher/` package completely offline with zero disk writes:

1. **Inspect ADK `2.15.0` Agent & Tools:** Import `adk_agents.okf_enricher.agent.root_agent`, verify its `name`, `model`, `SUMMARY_MODEL` (`gemini-3.5-flash-lite`), and `3` wrapped tools (`plan_enrichment_write`, `summarize_directory_for_index`, `preview_index_regeneration`).
2. **Collapse BigQuery Date Shards:** Group a synthetic BigQuery table catalog (`events_20261101`..`events_20261105`, `orders`, `order_lines`, `audit_202610`, `audit_202611`) via `_SHARD_SUFFIX_RE = re.compile(r"^(?P<prefix>.+?)(?P<suffix>\d{6,8})$")`.
3. **Exercise All Guardrails on `tables/orders.md` (`dry_run=True`):**
   - **Pass case (additive update):** Preserve `## Schema`, `sources[]`, and existing `verified[]` verbatim while adding a new operational note -> `allowed=True`, `written=False`, unified diff produced.
   - **Break-It 1 (dropped `## Schema`):** Remove `## Schema` -> blocked with non-shrinkage violation.
   - **Break-It 2 (dropped `sources`):** Remove `sources` -> blocked with non-shrinkage violation.
   - **Break-It 3 (fabricated `verified`):** Propose a brand-new concept with `verified: [{ by: "human:auto-bot", at: "2026-12-01T00:00:00Z" }]` -> blocked with anti-fabrication violation.
4. **Preview `index.md` Synthesis (`dry_run=True`):** Call `preview_index_regeneration(str(BUNDLE_V03_DIR), dry_run=True)` and verify root `index.md` keeps frontmatter while subdirectory `index.md` files start with `# ` (zero frontmatter).

### Expected `--dry-run` Output Shape

```json
{
  "lesson": "06.2_building_an_okf_enrichment_agent_with_adk",
  "dry_run": true,
  "adk_agent": {
    "name": "okf_enricher",
    "model": "gemini-3.8-flash",
    "summary_model": "gemini-3.5-flash-lite",
    "tool_count": 3
  },
  "guardrail_results": {
    "safe_additive_allowed": true,
    "safe_additive_written": false,
    "safe_additive_historical_warning": true,
    "dropped_schema_allowed": false,
    "dropped_sources_allowed": false,
    "fabricated_verified_allowed": false
  },
  "index_synthesis": {
    "index_count": 7,
    "root_index_has_frontmatter": true,
    "all_subdir_indexes_frontmatter_free": true
  }
}
```

### Enrichment Review Workflow

When operating `adk_agents/okf_enricher/` against a live BigQuery dataset and Git repository:

1. **Collapse date shards first:** Run `_SHARD_SUFFIX_RE` over dataset tables so `events_YYYYMMDD` families produce one `tables/events_.md` concept with `_TABLE_SUFFIX` instructions.
2. **Inspect every unified diff in `dry_run=True`:** Check `bump_generated_at` and `historical_verification_warning` before toggling `dry_run=False`.
3. **Never auto-certify drafts:** Leave `verified[]` untouched so human domain stewards attach `human:<id>` sign-offs in pull-request review.
4. **Regenerate indexes cheaply:** Synthesize one-sentence directory summaries with `gemini-3.5-flash-lite` while verifying all subdirectory `index.md` files stay frontmatter-free.

### Commands

```bash
cd workshops/open-knowledge-format

# 1. Run Lesson 06.2 ADK okf_enricher & guardrail walkthrough offline
uv run python 06_skills_reference_agent_and_ecosystems/06.2_building_an_okf_enrichment_agent_with_adk/demo.py --dry-run

# 2. Verify exercise starter raises NotImplementedError
uv run python 06_skills_reference_agent_and_ecosystems/06.2_building_an_okf_enrichment_agent_with_adk/exercise.py

# 3. Run the verified reference solution
uv run python 06_skills_reference_agent_and_ecosystems/06.2_building_an_okf_enrichment_agent_with_adk/solution.py --dry-run
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime notebook walkthrough.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `plan_sharded_concept_targets(table_names)` — collapse `YYYYMM`/`YYYYMMDD` table shards with `_SHARD_SUFFIX_RE` and return sorted canonical OKF concept IDs (`tables/<prefix>` for sharded families, `tables/<name>` for unsharded tables).
2. `verify_enrichment_guardrails(bundle_root)` — call `plan_enrichment_write(..., dry_run=True)` against `tables/orders.md` on (a) a safe additive update, (b) a `# Schema`-dropping attack, (c) a `sources`-dropping attack, and (d) a new concept fabricating `verified[]`, confirming only (a) is allowed and zero files are written.
3. `audit_index_regeneration_preview(bundle_root)` — call `preview_index_regeneration(str(bundle_root), dry_run=True)` and verify root `index.md` begins with `---` (`okf_version: "0.3"`) while every subdirectory `index.md` starts without frontmatter (`not content.startswith("---")`).

Compare your results against [`solution.py`](./solution.py).

## 💥 Break-It & Enrichment Traps

| Attack / Failure | Proposed Enrichment Payload | Observed Guardrail Outcome | Why It Matters |
| :--- | :--- | :--- | :--- |
| **Schema Shrinkage** | LLM rewrites `tables/orders.md` into a 3-sentence summary, omitting `## Schema` | `allowed=False`, violation: drops existing `# Schema` / `## Schema` | Prevents loss of column types and nullability contracts |
| **Provenance Erasure** | Enrichment removes `sources[]` from frontmatter | `allowed=False`, violation: drops existing `sources` metadata | Preserves verifiable lineage and `usage_count` credibility signals |
| **Self-Certification (`verified[]`)** | Enricher adds `verified: [{ by: "human:llm", at: "..." }]` on a newly drafted file | `allowed=False`, violation: fabricated `verified` entries are forbidden | Prevents automated drafts from masquerading as `human-reviewed` truth |
| **Unreviewed Disk Overwrite** | Calling write tool with `dry_run=False` by default | Blocked by signature default `dry_run=True` | Forces human diff review (`unified_diff`) prior to commit |
| **Subdirectory `index.md` Frontmatter** | Stamping YAML frontmatter into `tables/index.md` | Prevented by `regenerate_indexes()`; otherwise fails validator with `E201` | Keeps OKF v0.3 bundle valid under `validate_bundle()` |

## Key Takeaways

- Enforce **non-shrinkage** (`# Schema`, `## Computation`, `sources[]`), **zero fabricated `verified[]`**, and **`dry_run=True` defaults** deterministically in ADK tool code (`adk_agents/okf_enricher/agent.py`), never solely in prompt prose.
- Collapse BigQuery `YYYYMM`/`YYYYMMDD` shards via `_SHARD_SUFFIX_RE` before creating table concepts.
- Route one-sentence `index.md` summaries to **`gemini-3.5-flash-lite`** for `> 12x` lower synthesis cost while preserving frontmatter-free subdirectory indexes.

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Upstream Reference Agent & BigQuery Source | [`src/reference_agent/agent.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/agent.py) · [`src/reference_agent/sources/bigquery.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/sources/bigquery.py) |
| Reference Agent Bundle Tools & Index Synthesizer | [`src/reference_agent/tools/bundle_tools.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/tools/bundle_tools.py) · [`src/reference_agent/bundle/synthesizer.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/bundle/synthesizer.py) |
| Build an Agent to Enrich Metadata (Knowledge Catalog) | [Build Agent to Enrich Metadata](https://docs.cloud.google.com/knowledge-catalog/docs/build-agent-to-enrich-metadata) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
