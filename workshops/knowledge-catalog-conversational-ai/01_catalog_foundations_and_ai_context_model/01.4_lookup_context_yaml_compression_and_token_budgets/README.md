# Lesson 01.4 — `lookup_context` YAML Compression & Token Budgets

Finding the right five BigQuery tables with `search_entries` is only half of the discovery problem. If you fetch each entry with `lookup_entry(view=EntryView.ALL)` and dump the raw Protocol Buffer JSON straight into a Gemini system prompt, repeated resource URIs, system timestamps, boilerplate keys, and nested braces eat thousands of input tokens before the user even asks a follow-up question. `CatalogServiceClient.lookup_context` replaces ad-hoc aspect stitching with a single LLM-ready, budget-bounded RPC returning compact YAML, XML, or JSON.

**Foundations Bridge:** [05 — Caching Layout and Cost: Prefix Caching, Layout Optimization, and FinOps](../../../../learning/12-prompt-and-context-engineering/05_caching_layout_and_cost.ipynb) covers how prompt serialization order, prefix stability, and token pruning compound into dramatic per-query cost savings.

## 🧠 Intuition First

Suppose you ask a librarian for the cooking time of three recipes. Calling `lookup_entry(view=EntryView.ALL)` is like getting photocopies of all three books' copyright pages, ISBN barcodes, library stamp logs, and publisher addresses taped around the actual ingredients. Every extra character pays twice in an analytics agent:

1. **Direct Input Token Cost & Latency:** Prompt prefill time and per-token billing scale directly with serialized context length—and in multi-turn conversations (or multi-step ADK tool loops), bloated metadata gets re-sent across turns unless tightly compressed and prefix-cached.
2. **Attention Dilution ("Lost in the Middle"):** When a table's critical semantic warning (`Exclude status IN ('Cancelled', 'Returned')`) sits buried inside 400 lines of storage-tier timestamps and Protobuf metadata keys, the model is far more likely to overlook it and write an unfiltered `SUM(net_amount)`.

`lookup_context` solves both problems server-side in a single call for up to **10 resources** (`MAX_LOOKUP_CONTEXT_RESOURCES = 10`): it selects relevant schemas, descriptions, custom aspects, linked glossary terms, and verified data relationships, drops RPC envelope noise, and formats the result as compact YAML, XML, or JSON constrained by your soft `context_budget`.

```mermaid
flowchart LR
    C["Candidate Entry Names (1 to 10)"] --> P["validate_lookup_context_resources()"]
    P --> R1["Raw Path: N x lookup_entry (EntryView.ALL JSON)"]
    P --> R2["Context Path: 1 x lookup_context (format=yaml, context_budget)"]
    R1 --> B1["Verbose Envelope + Timestamps + Quotes"]
    R2 --> B2["Compact YAML + Linked Semantics + Budget Cap"]
    B2 --> G["Gemini Prompt (gemini-3.8-flash)"]
    B2 --> V["plot_context_compression (dpi=100)"]
```

## Verified `LookupContextRequest` Contract (`google-cloud-dataplex==2.22.0`)

Relying on guessed `options` keys causes silent no-ops or `400 InvalidArgument` failures at runtime. Every field below is empirically verified directly on `dataplex_v1.LookupContextRequest` in `google-cloud-dataplex==2.22.0`:

| Proto Field | Type | Required | Contract & Bounds |
| :--- | :--- | :---: | :--- |
| `name` | `str` | Yes | `projects/{project_id}/locations/{location}` (lowercase, e.g., `us` or `global`). |
| `resources` | `Sequence[str]` | Yes | Between **`1` and `10`** full Dataplex entry resource names. Passing `0` or `> 10` raises a validation error. |
| `context` | `str` | No | Optional natural-language prompt hint helping the service prioritize relevant aspects and columns. |
| `options` | `dict[str, str]` | No | Map supporting verified keys `"format"` (`"yaml"`, `"xml"`, or `"json"`) and `"context_budget"` (positive integer string representing character budget). |

The response object (`LookupContextResponse`) exposes a single string field: `response.context`.

> [!WARNING]
> **Avoid Conceptual Labels & Undocumented Keys in `options`:** Documentation guides sometimes refer conceptually to **`BASIC`** and **`STANDARD`** context views, but neither is a valid proto `options` key on `LookupContextRequest`. Similarly, `all_schema_fields` is **undocumented in `google-cloud-dataplex==2.22.0`** and must not be passed in production requests. Always call `kc_ai_lab.catalog_ops.lookup_entry_context()`, which enforces both the 10-resource cap and strict `options` validation.

### Calling `lookup_entry_context` via `kc_ai_lab`

```python
from kc_ai_lab.catalog_ops import (
    build_bigquery_entry_name,
    get_catalog_client,
    lookup_entry_context,
)

resources = [
    build_bigquery_entry_name(cfg.project_id, cfg.bq_location, cfg.bq_dataset, table)
    for table in ("retail_fct_orders_certified", "thelook_products_copy")
]
client = get_catalog_client(cfg)
response = lookup_entry_context(
    client,
    project_id=cfg.project_id,
    location=cfg.dataplex_entry_location,
    resources=resources,
    context="Compute Net Realized Margin by category excluding Cancelled and Returned orders.",
    output_format="yaml",
    context_budget=4000,
)
print(response.context)
```

### Choosing Between `yaml`, `xml`, and `json`

| Format | Token Overhead | Best Use Case | Trade-Off |
| :--- | :--- | :--- | :--- |
| **`yaml`** (default) | Lowest (no repeated closing tags, braces, or quoted keys) | General NL2SQL prompts and multi-table context packs under tight token budgets | Indentation-sensitive if edited manually. |
| **`xml`** | Medium-High (explicit `<tag>...</tag>` delimiters) | Prompts mixing untrusted prose descriptions with strict tag boundaries | Uses more output/input tokens per column. |
| **`json`** | Medium (quotes, commas, and braces on every object) | Downstream deterministic parsing before re-rendering custom prompt layouts | Higher punctuation overhead than YAML. |

## Measuring Compression & Per-10k-Query FinOps Impact

A fast, conservative rule of thumb for English/YAML/JSON metadata is roughly 4 characters per token (`math.ceil(len(text) / 4)`), which you should verify against live `usage_metadata.prompt_token_count` when tuning production SLAs. Compression ratio and monthly savings follow directly in Python using `kc_ai_lab.pricing.estimate_gemini_cost_usd`:

```python
import math
from kc_ai_lab.pricing import estimate_gemini_cost_usd

def estimate_tokens(text: str) -> int:
    return math.ceil(len(text) / 4) if text else 0

raw_tokens = estimate_tokens(raw_entry_json)
yaml_tokens = estimate_tokens(lookup_context_yaml)
savings_pct = round((1.0 - yaml_tokens / max(1, raw_tokens)) * 100.0, 2)

raw_10k_usd = estimate_gemini_cost_usd("gemini-3.8-flash", input_tokens=raw_tokens * 10_000, output_tokens=0)
yaml_10k_usd = estimate_gemini_cost_usd("gemini-3.8-flash", input_tokens=yaml_tokens * 10_000, output_tokens=0)
```

Notice why compression compounds beyond raw input price:

- **Single RPC vs N RPCs:** Fetching 8 candidate tables via `lookup_entry` issues 8 sequential or fan-out RPCs; one `lookup_context` call bundles all 8 entries together.
- **Deterministic Ordering Helps Prefix Caching:** Sort `resources` deterministically before calling `lookup_context` so repeated questions over the same certified domain tables emit stable prompt prefixes (see Lesson 09.2 and the caching foundations notebook).
- **Visual Verification at `dpi=100`:** Both `demo.py` (with `--output-plot`) and `demo.ipynb` render side-by-side raw vs compressed token bars using `kc_ai_lab.plots.plot_context_compression(..., title=..., output_path=...)` with the headless `Agg` backend so Cloudtop scripts never block waiting for an X11 display.

### Recommended `context_budget` Tiers

| Query Complexity | Candidate Tables | Suggested `context_budget` (chars) | Approximate Token Cap | Model Tier Pair |
| :--- | :---: | :---: | :---: | :--- |
| Single-table KPI lookup | 1–2 | `2000`–`3500` | ~500–900 tokens | `gemini-3.5-flash-lite` |
| Standard 2–4 table join | 2–5 | `4000`–`8000` | ~1,000–2,000 tokens | `gemini-3.8-flash` |
| Cross-vertical synthesis | 6–10 | `10000`–`16000` | ~2,500–4,000 tokens | `gemini-3.8-flash` / `gemini-4-argon` |

### Side-by-Side Payload Shape: Raw `Entry` JSON vs Compact YAML

Compare how the exact same single column (`int_accr_bp`) serializes across both paths:

```json
{
  "name": "int_accr_bp",
  "dataType": "INT64",
  "mode": "NULLABLE",
  "description": "Annual interest rate in basis points (divide by 10000.0)",
  "metadataType": "PRIMITIVE",
  "annotations": {
    "displayName": "int_accr_bp",
    "sourceSystem": "BIGQUERY"
  }
}
```

Versus compact YAML delivered for prompt grounding:

```yaml
int_accr_bp: INT64 — Annual interest rate in basis points (divide by 10000.0)
```

Every repeated field preserves 100% of the SQL-relevant signal (column name, type, and unit scaling) while shedding braces, quotes, redundant `displayName`/`sourceSystem` labels, and deep nesting. Across four tables in `kc_ai_workshop`, running `demo.py --dry-run` demonstrates over 70% token reduction on local protobuf-JSON vs YAML serialization, and running `demo.py` live records the exact server-side `lookup_context` reduction against your project's `@bigquery` entries.

## Lesson Files & Hands-On Workflow

| File | Role |
| :--- | :--- |
| [`demo.py`](./demo.py) | Validates `LookupContextRequest` bounds (`1..10`), checks strict `options` keys, benchmarks serialized `dataplex_v1.Entry` JSON vs compact YAML offline (and real `lookup_entry` vs `lookup_context` live), computes `gemini-3.8-flash` cost delta, and optionally writes a `dpi=100` PNG via `--output-plot`. |
| [`demo.ipynb`](./demo.ipynb) | Five-runtime interactive notebook comparing live `lookup_entry(EntryView.ALL)` vs `lookup_context(format="yaml")`, rendering the inline Matplotlib compression chart, and reporting cost savings. |
| [`exercise.py`](./exercise.py) | Learner stubs for chunking `> 10` candidate entries into valid batches, rejecting undocumented `options` keys, and computing compression ratios + USD deltas. |
| [`solution.py`](./solution.py) | Reference implementation supporting `--print-plan`, `--dry-run`, and live `lookup_context` execution. |

```bash
uv run python -B 01_catalog_foundations_and_ai_context_model/01.4_lookup_context_yaml_compression_and_token_budgets/demo.py --print-plan
uv run python -B 01_catalog_foundations_and_ai_context_model/01.4_lookup_context_yaml_compression_and_token_budgets/demo.py --dry-run
uv run python -B 01_catalog_foundations_and_ai_context_model/01.4_lookup_context_yaml_compression_and_token_budgets/demo.py
```

## 💥 Break-It & Production Guardrails

- **Sending 11 Resources in One Call:** Passing `11` entries from an uncapped search page immediately triggers `400 InvalidArgument` on the server (and `ValueError` locally inside `validate_lookup_context_resources`). Either cap `search_entries(page_size=10)` or batch into chunks of `<= 10` and divide `context_budget` proportionally across chunks.
- **Passing Undocumented Keys (`view="STANDARD"`, `all_schema_fields="true"`):** Reject any `options` dict containing keys outside `{"format", "context_budget"}` before calling the API. Conceptual guide tiers are not wire-protocol parameters.
- **Setting `context_budget` Too Low (`< 500` chars) on Wide Tables:** An overly aggressive soft budget strips custom semantic warnings or glossary descriptions before finishing the column list. Always assert in your eval suite (Module 09) that critical business rules survive your chosen `context_budget`.
- **Cross-Region Mismatch on `LookupContextRequest.name`:** Pass the lowercase Dataplex location matching the requested BigQuery resources (e.g., `us` for `US` tables) rather than hardcoding `us-central1` when querying multi-region datasets, and catch `GoogleAPICallError` cleanly with diagnostic logging if a single resource is unreachable.
- **Unclosed Matplotlib Figures in Long-Running Services:** Always call `plot_context_compression(..., close=True)` (or explicitly call `plt.close(fig)` after `display(fig)` in notebooks) to prevent memory growth across repeated profiling runs.

## Official Knowledge Catalog Documentation

| Topic | Official Documentation Link |
| :--- | :--- |
| AI Context Overview | [About Context](https://docs.cloud.google.com/knowledge-catalog/docs/about-context) |
| Retrieving Context (`lookup_context`) | [Retrieve Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/retrieve-data-context) |
| Underlying Aspect Model | [About Aspects](https://docs.cloud.google.com/knowledge-catalog/docs/about-aspects) |
| API Quotas & Request Limits | [Quotas and Limits](https://docs.cloud.google.com/knowledge-catalog/docs/quotas) |
| Hosted Remote MCP Exposure | [Use Remote MCP](https://docs.cloud.google.com/knowledge-catalog/docs/use-remote-mcp) |

## Next Module

Proceed to [Module 02 — Business Glossaries, Relationships & Context Sets](../../02_business_glossaries_relationships_and_context_sets/README.md) starting with [Lesson 02.1 — Business Glossaries & Column EntryLinks](../../02_business_glossaries_relationships_and_context_sets/02.1_business_glossaries_and_column_entry_links/README.md).

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
