# 07.4 — `CheckGroundingClient` & Declarative A2UI (`v0.8` / `v0.9`) Bridge

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [Eval-Driven Development](../../../../learning/14-evaluation-and-llm-as-judge/01_eval_driven_development.ipynb)
> **Companion Workshop Cross-Link:** For full multi-component interactive agent frontends, see [Google ADK Advanced — A2UI & Enterprise Patterns](../../../google-adk-advanced/README.md).

Even when a BigQuery Data Agent executes accurate SQL over certified tables, the final natural-language narrative can still hallucinate unsupported claims — rounding incorrectly, inventing a causal explanation not present in the data, or contradicting a Knowledge Catalog glossary rule. Checking the prose **after** generation against the exact retrieved glossary definitions and SQL result rows closes that last gap before executives read the answer.

This lesson verifies agent responses claim by claim using Google ADK's keyword-only **`CheckGroundingClient`** (`google.adk.integrations.discovery_engine`), respects its **`200`-fact limit** (`GroundingLimits(max_facts=200)`) and **`4,096`-token cap**, handles every **`GroundingStatus`** outcome cleanly, and maps grounded scores and citations into a declarative **A2UI (`v0.8` / `v0.9`)** surface payload.

## 🧠 Intuition First

Think of `CheckGroundingClient` as an independent copy editor sitting between your analyst agent and the executive dashboard:

1. **The agent writes a candidate answer (`answer_candidate`).**
2. **You hand the copy editor only the verified evidence (`facts: Sequence[FactChunk]`)** — Knowledge Catalog glossary definitions loaded from `data/glossary_seed.json`, SOP rules, and compact BigQuery query result summaries.
3. **The Grounded Generation API (`groundingConfigs/check`) decomposes the answer into claims** and scores each claim against `citation_threshold` (default `0.6`). Claims backed by evidence receive inline citation indices and claim-level support scores; unsupported embellishments pull down `support_score` so your UI can flag or hold the response.
4. **Declarative A2UI (`v0.8` / `v0.9`) renders the verified payload safely:** Instead of generating raw HTML/JS strings (which invite XSS), the agent emits structured JSON component trees — KPI cards, citation badges, Vega-Lite charts, and warning banners when `support_score < 0.6`.

> [!NOTE]
> Importing or instantiating `CheckGroundingClient` in `google-adk==2.15.0` emits an expected runtime notice: `UserWarning: [EXPERIMENTAL] feature CHECK_GROUNDING is enabled.` Do not suppress all warnings globally; inspect `GroundingResult.status` explicitly on every call so experimental API errors degrade transparently.

## Grounding Verification & A2UI Rendering Pipeline

```mermaid
flowchart LR
    KC["Knowledge Catalog Glossary & Aspects"] --> FC["FactChunk Packager (<= 200 facts)"]
    BQ["Certified BigQuery Query Rows"] --> FC
    ANS["Candidate Agent Narrative"] --> TOK{"<= 4,096 Token Cap?"}
    FC --> TOK
    TOK -->|"Exceeds 4,096 tokens"| REJ["GroundingStatus.REJECTED_TOO_LONG"]
    TOK -->|"Within budget"| CG["CheckGroundingClient (Keyword-Only __init__)"]
    CG --> RES["GroundingResult (status, support_score, num_claims, metadata)"]
    RES -->|"OK & support_score >= 0.6"| A2UI_OK["A2UI v0.8/v0.9 Verified KPI Card + Citations"]
    RES -->|"Low score / API_ERROR"| A2UI_WARN["A2UI Warning Banner + Steward Review CTA"]
```

## Verified `CheckGroundingClient` Signature & Limits

Every parameter of `CheckGroundingClient.__init__` is **strictly keyword-only (`*`)** — passing `project_id` positionally immediately raises `TypeError`:

```python
from google.adk.integrations.discovery_engine import (
    CheckGroundingClient,
    FactChunk,
    GroundingLimits,
    GroundingResult,
    GroundingStatus,
)

client = CheckGroundingClient(
    project_id=cfg.project_id,
    location="global",
    grounding_config="default_grounding_config",
    citation_threshold=0.6,
    enable_claim_level_score=True,
    limits=GroundingLimits(max_facts=200),
)
```

| Type / Parameter | Verified Contract | Operational Guardrail |
| :--- | :--- | :--- |
| `CheckGroundingClient(*, ...)` | Strictly keyword-only (`*`) | Calling `CheckGroundingClient("my-proj")` raises `TypeError` |
| `citation_threshold` | `float = 0.6` | Raise toward `0.75` for regulated finance/actuarial summaries |
| `enable_claim_level_score` | `bool = True` | Enables per-claim support scoring inside `GroundingMetadata` |
| `limits` | `GroundingLimits(max_facts=200)` | Must satisfy `max_facts > 0`; hard cap `200` facts per call |
| **Token Cap** | `4,096` tokens | Truncate or summarize wide query result sets before calling `check_grounding_async` |
| `FactChunk(*, text, title=None, link=None, attributes=...)` | Keyword-only fact payload | Attach `title` (glossary term / table FQN) and `attributes={"tier": "P2"}` for traceable citations |
| `check_grounding_async(*, answer_candidate, facts)` | Async keyword-only method | Always release the underlying client via `await client.close()` in `finally:` |

### Handling Every `GroundingStatus` Enum Value

| `GroundingStatus` | Value | Recommended App / A2UI Action |
| :--- | :--- | :--- |
| `GroundingStatus.OK` | `'ok'` | Compare `support_score >= citation_threshold`; render verified badge + citations |
| `GroundingStatus.SKIPPED_NO_FACTS` | `'skipped_no_facts'` | Do **not** label as grounded; prompt user that zero evidence chunks were attached |
| `GroundingStatus.SKIPPED_EMPTY` | `'skipped_empty'` | Nothing to score; handle empty model response as generation retry |
| `GroundingStatus.REJECTED_TOO_LONG` | `'rejected_too_long'` | Candidate exceeded the `4,096`-token limit; summarize claims or verify section by section |
| `GroundingStatus.API_ERROR` | `'api_error'` | Surface `result.error` in telemetry and display an unverified inline notice (never fake `OK`) |

## Pre-Flight Token Budget Estimate

Before sending `answer_candidate` to `check_grounding_async`, apply a fast local character-based upper bound (`~4` chars/token) with headroom so oversized responses are split cleanly rather than rejected at the RPC boundary:

```python
MAX_GROUNDING_TOKENS = 4_096
est_tokens = max(1, (len(answer_candidate) + 3) // 4)
within_budget = est_tokens <= MAX_GROUNDING_TOKENS
```

## Declarative A2UI (`v0.8` / `v0.9`) Bridge

When your published Gemini Enterprise agent (Lesson 07.2) returns both grounded prose and structured KPI citations, A2UI (`v0.8` and `v0.9`) replaces fragile Markdown tables with typed, host-rendered JSON components (`Card`, `Text`, `Badge`, `List`). Because the host client owns rendering, A2UI eliminates `innerHTML` injection and adapts cleanly to light/dark themes and screen readers. Explore full multi-turn A2UI component catalogues and Cloud Run hosting in [`../../../google-adk-advanced/README.md`](../../../google-adk-advanced/README.md).

## Hands-On Walkthrough

### Combining Glossary Facts and Query Result Facts

In production conversational analytics, populate `facts: Sequence[FactChunk]` from **two** complementary sources while staying strictly under `GroundingLimits(max_facts=200)`:

1. **Semantic facts (Knowledge Catalog):** Attach only the glossary terms, SOP excerpts, and column definitions relevant to the current turn (for example, the 7 terms in `data/glossary_seed.json`), tagged with `attributes={"source": "knowledge_catalog_glossary"}`.
2. **Numerical facts (BigQuery output):** Serialize compact, aggregated query result rows (such as top 20 regions/categories with exact currency totals and `order_date` filter bounds), tagged with `attributes={"source": "bigquery_query_result", "job_id": job_id}`. Never dump thousands of raw detail rows into `FactChunk`s.

### Sample Declarative A2UI (`v0.9`) Grounded Card Payload

```json
{
  "a2uiVersion": "0.9",
  "surfaceId": "kc-ai-grounded-answer",
  "components": [
    {
      "id": "root-card",
      "type": "Card",
      "props": {"title": "Governed Analytics Answer", "elevation": 1},
      "children": ["status-badge", "answer-body", "citations-list"]
    },
    {
      "id": "status-badge",
      "type": "Badge",
      "props": {"label": "GROUNDED (0.92)", "severity": "success", "supportScore": 0.92}
    }
  ]
}
```

### Commands

```bash
# 1. Print glossary FactChunks, keyword-only contract, and A2UI v0.9 bridge payload (offline)
uv run python 07_gemini_enterprise_federated_search_and_a2a/07.4_check_grounding_client_and_a2ui_bridge/demo.py --print-plan

# 2. Verify positional TypeError, 200-fact limit, 4,096-token guard, and A2UI schema (offline)
uv run python 07_gemini_enterprise_federated_search_and_a2a/07.4_check_grounding_client_and_a2ui_bridge/demo.py --dry-run

# 3. Call live Discovery Engine CheckGroundingClient.check_grounding_async (requires ADC)
uv run python 07_gemini_enterprise_federated_search_and_a2a/07.4_check_grounding_client_and_a2ui_bridge/demo.py
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime walkthrough including live async grounding invocation and `finally: await client.close()` cleanup.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `glossary_to_fact_chunks(glossary_seed, *, max_facts=200)` — convert `data/glossary_seed.json` terms into keyword-only `FactChunk` objects, raising `ValueError` if `max_facts <= 0` or `max_facts > 200`.
2. `build_grounding_client(project_id, *, location='global', citation_threshold=0.6, max_facts=200)` — instantiate `CheckGroundingClient` strictly with keyword arguments and `GroundingLimits(max_facts=max_facts)`.
3. `build_a2ui_grounding_card(answer_text, result, *, schema_version='0.9', citation_threshold=0.6)` — produce a declarative A2UI (`v0.8` or `v0.9`) JSON card reflecting `GroundingResult.status`, `support_score`, and `num_facts_evaluated`.

Compare against [`solution.py`](./solution.py) and run `--dry-run`.

## 💥 Break-It & Production Guardrails

| Failure Mode | Trigger in Lab | Observed Guardrail / Error | Production Mitigation |
| :--- | :--- | :--- | :--- |
| **Positional `__init__` call** | Call `CheckGroundingClient("example-project")` | Raises `TypeError` immediately | Always pass keyword arguments (`project_id=...`, `limits=GroundingLimits(max_facts=200)`) |
| **Fact overflow (> 200)** | Pass 250 raw table rows as separate `FactChunk`s | Exceeds `200`-fact limit | Pack aggregated KPI rows + matched glossary terms (`<= 200` chunks total) |
| **Candidate > 4,096 tokens** | Send a 20,000-character narrative | Returns `GroundingStatus.REJECTED_TOO_LONG` | Check estimated token count first and chunk multi-section memos per heading |
| **Treating `SKIPPED_NO_FACTS` as safe** | Only check `result.status != GroundingStatus.API_ERROR` | Ungrounded answer displays as "verified" | Require `result.status is GroundingStatus.OK` **and** `support_score >= citation_threshold` |
| **Leaked async gRPC channel** | Omit `await client.close()` after `check_grounding_async` | ResourceWarning / socket exhaustion under load | Wrap live calls in `try ... finally: await client.close()` |
| **Invalid A2UI version** | Emit arbitrary schema version `"9.9"` | Host client drops surface | Validate `schema_version in {"0.8", "0.9"}` before streaming A2UI payloads |

## Key Takeaways

- **Keyword-only contract:** Always construct `CheckGroundingClient` and `FactChunk` using explicit keyword arguments, paired with `GroundingLimits(max_facts=200)` and a `4,096`-token budget guard.
- **Fail closed on status:** Treat only `GroundingStatus.OK` with `support_score >= citation_threshold` as verified; surface `SKIPPED_NO_FACTS`, `REJECTED_TOO_LONG`, and `API_ERROR` explicitly.
- **Render declaratively with A2UI:** Translate `GroundingResult` metadata into `v0.8`/`v0.9` A2UI JSON cards for safe, accessible enterprise presentation.

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Knowledge Catalog — Business Glossary Quickstart | [Business Glossary Quickstart](https://docs.cloud.google.com/knowledge-catalog/docs/quickstart-business-glossary) |
| Knowledge Catalog — Retrieve Data Context | [Retrieve Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/retrieve-data-context) |
| Gemini Enterprise — Grounding Check API | [projects.locations.groundingConfigs/check](https://docs.cloud.google.com/gemini/enterprise/docs/reference/rest/v1/projects.locations.groundingConfigs/check) |
| Gemini Enterprise — A2UI Component Gallery | [A2UI Component Gallery Reference](https://docs.cloud.google.com/gemini/enterprise/docs/a2ui-agents/a2ui-component-gallery-reference) |
| Gemini Enterprise — Register & Manage A2UI Agent | [Register and Manage an A2UI Agent](https://docs.cloud.google.com/gemini/enterprise/docs/a2ui-agents/register-and-manage-an-a2ui-agent) |
| Google ADK — Grounding | [ADK Grounding Documentation](https://adk.dev/grounding/) |
| Google ADK — A2UI Integration | [ADK A2UI Integration](https://adk.dev/integrations/a2ui/) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
