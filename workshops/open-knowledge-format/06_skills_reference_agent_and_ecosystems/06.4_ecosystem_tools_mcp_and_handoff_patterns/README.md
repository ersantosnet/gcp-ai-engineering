# 06.4 — Ecosystem Tools, MCP & Handoff Patterns

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [05 — Caching Layout and Cost: Prefix Caching, Layout Optimization, and FinOps](../../../../learning/12-prompt-and-context-engineering/05_caching_layout_and_cost.ipynb) · **Module Hub:** [Module 06 — Skills, Reference Agent & Ecosystems](../README.md) · **Lecture:** [Lecture 06](../../lectures/06_skills_reference_agent_and_ecosystems.md) · **Cheatsheet:** [Ecosystem, Security & FinOps](../../cheatsheets/06_ecosystem_security_and_finops.md)

Open standards thrive when no single vendor controls the entire toolchain. Around the core **Open Knowledge Format (OKF v0.3)** Markdown specification, a layered ecosystem has emerged spanning zero-dependency local linters, typed schema validators, time-travel trust auditors, hosted enterprise catalogs, and compact multi-agent handoff protocols.

This lesson maps the **OKF Ecosystem (`okf.md/ecosystem-map`)** across portable versus enterprise layers, compares community tools (`okflint`, `OKF-Schema`, `perishables`, `okf-cli`, `okf-mcp`) against Workshop #14's server-free Remote MCP posture, documents the exact **four capability bounds of Data Agent Kit (`curate-context`)**, and measures how **compact structured OKF handoff packets** shrink multi-agent token overhead and cost while preserving end-to-end provenance.

## 🧠 Intuition First

Two costly mistakes recur when teams adopt an open agentic ecosystem:

1. **Tool Boundary Confusion:** Asking a curation skill like Data Agent Kit (`curate-context`) to modify IAM policies, create Business Glossary terms, attach custom aspects onto `@bigquery` entries, or author `schema-join` `EntryLink`s stalls engineering sprints because those four operations are explicitly outside its capability boundary and belong to Terraform (`infra/main.tf`) or GA `dataplex_v1` (`okf_lab/catalog_bridge.py`).
2. **Transcript Bloat Across Agent Handoffs:** Passing raw 12-turn chat transcripts and full Markdown file dumps from a navigation agent (`bundle_navigator`) to an analytical or synthesis agent (`attested_analyst` -> `citation_synthesizer`) wastes prompt tokens, degrades attention over buried caveats, and obscures whether a figure was attested or stale.

Replacing a verbose multi-turn transcript ($T_{\text{raw}}$ tokens) with a compact structured **OKF handoff packet** ($T_{\text{handoff}}$ tokens carrying `concept_id`, `status`, `trust_tier`, `stale`, `attested_ok`, `receipt_id`, and grounded claims) yields a deterministic token and cost reduction factor:

$$\text{Token Reduction} = 1 - \frac{T_{\text{handoff}}}{T_{\text{raw}}}, \qquad \Delta \text{Cost} = \frac{T_{\text{raw}} - T_{\text{handoff}}}{10^{6}} \cdot c_{\text{in}}$$

```python
from okf_lab.pricing import estimate_gemini_cost_usd

raw_tokens, handoff_tokens = 14_000, 420
reduction_pct = round((1 - handoff_tokens / raw_tokens) * 100, 1)  # 97.0% reduction
saved_per_1k_runs = round(
    1_000 * estimate_gemini_cost_usd("gemini-3.8-flash", input_tokens=raw_tokens - handoff_tokens, output_tokens=0),
    2,
)
```

Notice that compact handoff packets also **improve prefix cache hit rates** because the static system prompt stays pinned while only the structured JSON handoff changes per turn.

## Portable vs. Enterprise Ecosystem & Handoff Architecture

```mermaid
flowchart TB
    subgraph PORTABLE["Portable Layer (Zero Cloud Dependencies)"]
        V["validate.py + okflint (Core/Profile/Hygiene) + OKF-Schema"]
        P["perishables (--as-of Trust Auditor) + okf-cli (35 okf/* + 26 kc/*)"]
        C["Community Tools: okf-mcp, okf-ingest (DuckDB), W4G1/okf, offline viz.html"]
    end

    subgraph ENTERPRISE["Enterprise Layer (IAM, Scale & Managed MCP)"]
        KC["Google Cloud Knowledge Catalog (GA Path A + Preview Path B)"]
        DAK["Data Agent Kit (curate-context: Bounded to Draft Curation)"]
        RMCP["3 Hosted Remote MCP Endpoints (15 Tools) + Local MCP Toolbox v0.31.0+"]
    end

    subgraph HANDOFF["Multi-Agent Compact OKF Handoff"]
        NAV["bundle_navigator (Read-Only)"] --> PKT["Compact Handoff Packet: concept_id, status, trust_tier, stale, attested_ok, receipt_id"]
        PKT --> SYN["citation_synthesizer (Low TTFT, Traceable Claims)"]
    end

    PORTABLE --> ENTERPRISE
    ENTERPRISE --> HANDOFF
```

### OKF Ecosystem Map (`okf.md/ecosystem-map`) Tool Matrix

The official ecosystem map plots tools along **Maturity** (`0`–`10`) and **Ease of Use** (`0`–`10`). Keep the architectural split between portable local tools and enterprise cloud infrastructure explicit:

| Tool / Project | Layer | Primary Role | Where It Fits in Production |
| :--- | :--- | :--- | :--- |
| **`okf_lab/validator.py` (`validate.py`)** | Portable | Core OKF v0.3 conformance (`E*`, `W120`–`W150`, `I204`–`I206`) | Mandatory CI gate on every PR |
| **`okflint`** | Portable | Tiered linter (`Core: F001–F002/R001–R002`, `Profile: F101–F106/S101–S102`, `Hygiene: L001–L003/S201/R201/F201`) | Fast pre-commit & CI hygiene (`Core`/`Profile` fail CI; `Hygiene` & `audit` exit `0`) |
| **`OKF-Schema`** | Portable | Per-`type` frontmatter validation via `_schema/` JSON/YAML/JSON5 templates | Enforces domain-specific concept templates across teams |
| **`perishables`** | Portable | Deterministic `--as-of` trust, freshness, and sandboxed `Attested Computation` auditor | Time-reproducible CI audits for compliance dates |
| **`okf-cli` (rierek)** | Portable / Bridge | `35` `okf/*` spec rules (`34` mapped + `okf/bundle/version`) + `26` `kc/*` catalog rules | Cross-checks bundle rules against Knowledge Catalog constraints |
| **`okf-mcp` *(community)*** | Portable | Community local MCP wrapper over Git OKF folders | Useful for standalone local repos; **omitted** in Workshop #14 in favor of Google Cloud's `3` hosted Remote MCP endpoints + local MCP Toolbox |
| **`okf-ingest`, `W4G1/okf`, `Knowledge Compiler`, `Prisment`, `OpenWiki`** | Portable | DuckDB ingestion, Rust TUI/CLI, compilation, and wiki generation | Specialized developer workflows around plain Markdown bundles |
| **Knowledge Catalog + `3` Hosted Remote MCP Endpoints + MCP Toolbox** | Enterprise | IAM-trimmed search, `lookupContext`, `metadataJobs`, `15` hosted MCP tools + `search_aspect_types` | Organization-wide serving plane (`05.1`–`05.4`) |
| **Data Agent Kit (`curate-context` + `discover-assets`)** | Enterprise | Guided conversational curation of Preview Context Sets | Interactive bootstrapping within explicit capability bounds |

> [!IMPORTANT]
> **Documented Capability Bounds of Data Agent Kit (`curate-context`):** Per official Google Cloud Knowledge Catalog documentation, `curate-context` **cannot**:
> 1. Certify catalog entries or modify IAM policies.
> 2. Create or edit Business Glossary terms.
> 3. Attach custom aspects directly onto source system entries such as `@bigquery`.
> 4. Author parameterized query templates, create `schema-join` `EntryLink`s, or author OSI/Ossie YAML files.
>
> Route those four responsibilities to Terraform (`infra/main.tf`), GA `dataplex_v1` scripts (`okf_lab/catalog_bridge.py`), or steward-reviewed Git PRs.

## Hands-On Walkthrough

Run [`demo.py`](./demo.py) in default `--dry-run` mode to exercise ecosystem routing, Data Agent Kit boundary checks, and compact OKF handoff compression offline:

1. **Ecosystem Layer Inventory:** Emit the structured portable vs. enterprise ecosystem catalog (`okflint`, `OKF-Schema`, `perishables`, `okf-cli`, `okf-mcp`, Knowledge Catalog Remote MCP, MCP Toolbox, Data Agent Kit).
2. **Data Agent Kit Capability Router:** Route `6` real governance tasks (drafting concept summaries, modifying IAM policies, creating glossary terms, attaching aspects to `@bigquery`, creating `schema-join` links, authoring Ossie YAML) to either `curate-context` or Terraform / `dataplex_v1` / Git steward workflows.
3. **Compact OKF Handoff vs. Raw Transcript Benchmark:** Scan `data/bundles/acme_retail_v03/`, construct a verbose simulated raw bundle dump vs. a compact structured OKF handoff packet (containing `concept_id`, `status`, `trust_tier`, `stale`, `attested_ok`, `receipt_id`, and grounded summary), and compute exact character reduction, estimated token savings, and `gemini-3.8-flash` FinOps savings over `1,000` workflow executions via `okf_lab.pricing.estimate_gemini_cost_usd()`.

### Expected `--dry-run` Output Shape

```json
{
  "lesson": "06.4_ecosystem_tools_mcp_and_handoff_patterns",
  "dry_run": true,
  "hosted_mcp_endpoint_count": 3,
  "handoff_packet": {
    "handoff_schema": "okf-handoff/v0.3",
    "bundle": "acme_retail_v03",
    "concepts": [
      {"concept_id": "computations/gross-margin-period", "status": "stable", "trust_tier": "human-reviewed", "attested_ok": true},
      {"concept_id": "metrics/gross-margin", "status": "stable", "trust_tier": "human-reviewed", "attested_ok": false},
      {"concept_id": "tables/orders", "status": "stable", "trust_tier": "human-reviewed", "attested_ok": false}
    ]
  },
  "compression_benchmark": {
    "token_reduction_pct": 94.46
  }
}
```

### Multi-Agent Handoff Design Rules

When chaining specialist agents (for example `bundle_navigator` -> `attested_analyst` -> `citation_synthesizer` in Module `07`):

1. **Drop deprecated and unknown entries early:** Filter via `scan_bundle(..., current_only=True)` before serializing the handoff packet.
2. **Carry mandatory governance keys:** Include `concept_id`, `status`, `trust_tier`, `stale`, `attested_ok`, and `receipt_id` in every handoff record so downstream synthesizers never lose provenance.
3. **Pin static system instructions first:** Keep system instructions invariant across turns to maximize prefix cache hits while varying only the compact JSON handoff payload.

### Commands

```bash
cd workshops/open-knowledge-format

# 1. Run Lesson 06.4 ecosystem map, Data Agent Kit bounds, and OKF handoff benchmark offline
uv run python 06_skills_reference_agent_and_ecosystems/06.4_ecosystem_tools_mcp_and_handoff_patterns/demo.py --dry-run

# 2. Verify exercise starter raises NotImplementedError
uv run python 06_skills_reference_agent_and_ecosystems/06.4_ecosystem_tools_mcp_and_handoff_patterns/exercise.py

# 3. Run the verified reference solution
uv run python 06_skills_reference_agent_and_ecosystems/06.4_ecosystem_tools_mcp_and_handoff_patterns/solution.py --dry-run
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime notebook walkthrough.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `route_governance_task(task_kind)` — enforce Data Agent Kit's four documented capability bounds: route `"draft_context_set_notes"` to `"data_agent_kit_curate_context"`, and route `"modify_iam_policy"`, `"create_glossary_term"`, `"attach_bigquery_aspect"`, `"create_schema_join_link"`, and `"author_ossie_yaml"` away from Data Agent Kit to Terraform / `dataplex_v1` / Git stewards.
2. `build_compact_okf_handoff(bundle_root, concept_ids, *, attested_receipts)` — build a minimal structured handoff packet containing strictly `concept_id`, `type`, `status`, `trust_tier`, `stale`, `attested_ok`, `receipt_id`, and `summary` (excluding deprecated or unknown concepts automatically).
3. `measure_handoff_savings(raw_chars, handoff_chars, *, runs=1000, model="gemini-3.8-flash")` — estimate input tokens (`chars // 4`), percentage reduction, and USD cost delta across `runs` executions using `okf_lab.pricing.estimate_gemini_cost_usd()`.

Compare your results against [`solution.py`](./solution.py).

## 💥 Break-It & Ecosystem Traps

| Anti-Pattern | What Breaks | Concrete Remedy |
| :--- | :--- | :--- |
| **Delegating IAM or Glossaries to `curate-context`** | Capability mismatch: Data Agent Kit cannot alter IAM, glossaries, `@bigquery` aspects, `schema-join` links, or Ossie YAML | Route IaC/IAM to Terraform (`infra/main.tf`), bulk aspects/links to `dataplex_v1`, and Ossie YAML to Git PRs |
| **Passing Full Bundle Markdown Across Agents** | Inflates prompt tokens by `10x`–`30x`, raises TTFT, and buries `deprecated`/`stale` flags in prose | Pass compact structured OKF handoff packets filtered by `status` and `trust_tier` |
| **Dropping `receipt_id` & `stale` in Handoffs** | Downstream synthesizer presents unattested or expired numbers as certified truth | Make `trust_tier`, `stale`, `attested_ok`, and `receipt_id` mandatory keys in every handoff packet |
| **Building a Bespoke Local FastMCP Server for Knowledge Catalog** | Adds unnecessary server maintenance, auth handling, and local port surface | Use Google Cloud's `3` hosted Remote MCP endpoints (`15` unique tools) + local MCP Toolbox `v0.31.0+` |

## Key Takeaways

- Treat the OKF ecosystem as two complementary tiers: **portable zero-cloud validators/linters** (`validate.py`, `okflint`, `OKF-Schema`, `perishables`, `okf-cli`) paired with **enterprise Knowledge Catalog & hosted Remote MCP**.
- Respect Data Agent Kit (`curate-context`)'s four documented capability bounds so IAM, glossaries, `@bigquery` aspects, and `schema-join` / Ossie authoring stay in Terraform and `dataplex_v1`.
- Replace verbose agent transcripts with **compact structured OKF handoff packets** that cut input token spend dramatically while preserving trust, freshness, and attestation receipts.

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| OKF Ecosystem Map & Tools | [OKF Ecosystem Map (`okf.md/ecosystem-map`)](https://okf.md/ecosystem-map) · [OKF Tools (`okf.md/tools`)](https://okf.md/tools) · [OKF Validator (`okf.md/validator`)](https://okf.md/validator) |
| Curate Context Sets with Data Agent Kit | [Curate Context Sets with Data Agent Kit](https://docs.cloud.google.com/knowledge-catalog/docs/curate-context-sets-data-agent-kit) · [Establish Foundational Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/establish-foundational-data-context) |
| Remote MCP & MCP Toolbox | [MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview) · [Use Remote MCP](https://docs.cloud.google.com/knowledge-catalog/docs/use-remote-mcp) · [Pre-Built Tools with MCP Toolbox](https://docs.cloud.google.com/knowledge-catalog/docs/pre-built-tools-with-mcp-toolbox) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
