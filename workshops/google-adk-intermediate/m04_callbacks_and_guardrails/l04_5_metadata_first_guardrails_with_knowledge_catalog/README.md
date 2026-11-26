# Lesson l04_5: Metadata-First Guardrails with Knowledge Catalog

> **Estimated time:** 30 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI, BigQuery, Knowledge Catalog

## Why This Matters

Scanning rows *after* BigQuery executes (post-hoc DLP) is an essential safety net, yet sensitive tables like customer PII registries should never be queried by an LLM agent in the first place. **Metadata-first governance** queries **Google Cloud Knowledge Catalog** (backed by the Dataplex Universal Catalog API) inside `before_tool_callback` to inspect table-level sensitivity aspects (`adk-data-sensitivity`) *before* submitting any BigQuery job—stopping restricted table reads at zero BigQuery byte cost.

## Learning Objectives

1. Understand why public BigQuery tables (`bigquery-public-data.thelook_ecommerce`) cannot hold project-owned custom aspects, and why `infra/seed_thelook.py` copies two 500-row 7-day-expiring tables into `adk_workshop`.
2. Inspect `adk-data-sensitivity` Knowledge Catalog aspects inside `before_tool_callback` (`enforce_catalog_sensitivity`).
3. Block `RESTRICTED_PII` / `CONFIDENTIAL_PII` tables (`adk_workshop.thelook_users_copy`) before BigQuery runs while allowing `INTERNAL` tables (`adk_workshop.thelook_orders_copy`).
4. Verify both live Dataplex aspect schemas (`classification`, `pii_columns`) and offline `FakeKnowledgeCatalogClient` schemas with a single deterministic predicate (`is_table_sensitive`).

## 🧠 Intuition First

### Why Copied TheLook Tables Are Required

- **What it does:** Before `preview_workshop_table` runs SQL, `enforce_catalog_sensitivity` validates the table identifier and reads the target table's Knowledge Catalog entry aspects. If the identifier is malformed or the aspect flags restricted or untagged data (`allowed_for_llm` explicitly disallowed, `pii_present=True`, `classification` missing or not in `APPROVED_LEVELS = {"PUBLIC", "INTERNAL"}`, or non-empty `pii_columns`), the callback returns a blocked dictionary and BigQuery is never called.
- **Why you care:** External public datasets under `bigquery-public-data.thelook_ecommerce` are read-only assets owned by Google, so you cannot attach your project's custom `adk-data-sensitivity` aspect type to them. Running `infra/seed_thelook.py --apply` copies two tiny 500-row slices (`thelook_orders_copy` tagged `INTERNAL`, `thelook_users_copy` tagged `RESTRICTED_PII`) into `<project>.adk_workshop` with 7-day expiration so live governance checks run against real project-owned catalog metadata.
- **Knob to turn:** Update the table's `adk-data-sensitivity` aspect in Knowledge Catalog to govern agent access centrally—no agent code redeploy required.
- **Python intuition:**

```python
# illustrative
aspects = fetch_aspects("adk_workshop.thelook_users_copy")
if is_table_sensitive(aspects):
    return {"blocked": True, "error": "Blocked by Knowledge Catalog"}
```

- **Worked example:** Comparing both copied tables in `<project>.adk_workshop`:

| Copied Table (`adk_workshop.*`) | Knowledge Catalog Aspect | `is_table_sensitive()` | BigQuery Bytes Billed |
| :--- | :--- | :-: | :-: |
| `thelook_users_copy` (500 rows, 7d TTL) | `classification=RESTRICTED_PII`, `pii_columns=email,first_name,last_name` | `True` (Blocked) | `0 B` |
| `thelook_orders_copy` (500 rows, 7d TTL) | `classification=INTERNAL`, `pii_columns=""` | `False` (Allowed) | `<= 20 MB` cap |

- **Go deeper:** Review [Threat Model for LLM Applications](../../../../learning/18-guardrails-security-and-llmops/01_threat_model_for_llm_apps.ipynb) and [Tools and Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb).

## Architecture

```mermaid
flowchart LR
    LLM["thelook_catalog_guard_agent"] --> BT["enforce_catalog_sensitivity<br/>before_tool_callback"]
    BT --> KC["Knowledge Catalog API<br/>adk-data-sensitivity aspect"]
    KC -->|"thelook_users_copy<br/>RESTRICTED_PII"| BLK["Return blocked dict<br/>0 BigQuery Bytes"]
    KC -->|"thelook_orders_copy<br/>INTERNAL"| BQ["preview_workshop_table<br/>BigQuery max 20 MB"]
    BLK --> LLM
    BQ --> LLM
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m04_callbacks_and_guardrails/l04_4_event_actions_and_state_deltas/agent.py
+++ m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog/agent.py
@@ -1,58 +1,133 @@
-"""Lesson l04_4: EventActions (skip_summarization, escalate) and atomic state_delta commits."""
+"""Lesson l04_5: Metadata-first before_tool_callback using Knowledge Catalog aspects."""
 
 from __future__ import annotations
 
 import os
+import re
+from collections.abc import Mapping
 from typing import Any
 
 from google.adk.agents import LlmAgent
+from google.adk.tools.base_tool import BaseTool
 from google.adk.tools.tool_context import ToolContext
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-_CATEGORY_METRICS: dict[str, dict[str, Any]] = {
-    "Outerwear & Coats": {"orders": 1420, "revenue_usd": 184250.0, "return_rate_pct": 8.4},
-    "Jeans": {"orders": 1190, "revenue_usd": 128410.5, "return_rate_pct": 6.1},
-    "Sweaters": {"orders": 980, "revenue_usd": 94120.25, "return_rate_pct": 7.2},
-}
+APPROVED_LEVELS = frozenset({"PUBLIC", "INTERNAL"})
+TABLE_FQN_RE = re.compile(r"^[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+){1,2}$")
+_CLIENTS: dict[str, Any] = {}
 
 
-def fetch_raw_kpi_snapshot(category: str, tool_context: ToolContext) -> dict[str, Any]:
-    """Return raw structured KPI JSON and skip the second summarization LLM call."""
-    metrics = _CATEGORY_METRICS.get(category, _CATEGORY_METRICS["Outerwear & Coats"])
-    tool_context.actions.skip_summarization = True
-    tool_context.state["last_kpi_category"] = category
-    tool_context.state["raw_snapshot_delivered"] = True
-    return {
-        "category": category,
-        "orders": metrics["orders"],
-        "revenue_usd": metrics["revenue_usd"],
-        "return_rate_pct": metrics["return_rate_pct"],
-        "skip_summarization": True,
-    }
+def configure_clients(*, catalog_client: Any = None, bq_client: Any = None) -> None:
+    """Inject optional Knowledge Catalog and BigQuery clients for demos and tests."""
+    _CLIENTS.update(catalog_client=catalog_client, bq_client=bq_client)
 
 
-def escalate_kpi_anomaly(
-    metric_name: str, drop_pct: float, tool_context: ToolContext
-) -> dict[str, Any]:
-    """Emit EventActions.escalate=True and persist anomaly details in session state."""
-    tool_context.actions.escalate = True
-    tool_context.state["anomaly_escalated"] = True
-    tool_context.state["escalated_metric"] = metric_name
-    return {
-        "status": "ESCALATED",
-        "metric": metric_name,
-        "drop_pct": float(drop_pct),
-    }
+def _clean_table_fqn(table_fqn: str) -> str | None:
+    """Strip optional outer backticks only and validate strict BigQuery table FQN syntax."""
+    cleaned = re.sub(r"^`([^`]+)`$", r"\1", table_fqn.strip())
+    return cleaned if TABLE_FQN_RE.fullmatch(cleaned) else None
+
+
+def is_table_sensitive(aspects: Mapping[str, Any]) -> bool:
+    """Evaluate sensitivity fields across both offline fake aspects and live Dataplex aspects."""
+    return (
+        not isinstance(aspects, Mapping)
+        or any(
+            v is not True and not (isinstance(v, str) and v.strip().lower() == "true")
+            for v in (aspects.get("data_governance.allowed_for_llm"),)
+            if v is not None
+        )
+        or bool(aspects.get("data_governance.pii_present"))
+        or not any(
+            v is not None
+            for v in (aspects.get("classification"), aspects.get("data_governance.sensitivity"))
+        )
+        or any(
+            not isinstance(v, str) or v.strip().upper() not in APPROVED_LEVELS
+            for v in (aspects.get("classification"), aspects.get("data_governance.sensitivity"))
+            if v is not None
+        )
+        or bool(str(aspects.get("pii_columns") or "").strip())
+    )
+
+
+def _fetch_table_aspects(table_fqn: str) -> dict[str, Any]:
+    """Read Knowledge Catalog sensitivity aspects for `table_fqn`."""
+    cleaned = _clean_table_fqn(table_fqn)
+    if cleaned is None:
+        return {"classification": "UNKNOWN", "pii_columns": ""}
+    catalog = _CLIENTS.get("catalog_client")
+    if catalog is not None:
+        return dict(catalog.get_entry_aspects(cleaned))
+    from google.cloud import dataplex_v1
+
+    parts = cleaned.split(".")
+    project = parts[0] if len(parts) == 3 else os.getenv("GOOGLE_CLOUD_PROJECT", "my-project-id")
+    entry_name = (
+        f"projects/{project}/locations/{os.getenv('BQ_LOCATION', 'us').lower()}/entryGroups/@bigquery/"
+        f"entries/bigquery.googleapis.com/projects/{project}/datasets/{parts[-2]}/tables/{parts[-1]}"
+    )
+    entry = dataplex_v1.CatalogServiceClient().get_entry(
+        request=dataplex_v1.GetEntryRequest(name=entry_name, view=dataplex_v1.EntryView.ALL)
+    )
+    aspect_id = os.getenv("ASPECT_TYPE_ID", "adk-data-sensitivity")
+    return next(
+        (dict(aspect.data) for key, aspect in (entry.aspects or {}).items() if aspect_id in key),
+        {"classification": "UNKNOWN", "pii_columns": ""},
+    )
+
+
+def enforce_catalog_sensitivity(
+    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext
+) -> dict[str, Any] | None:
+    """Block invalid or sensitive BigQuery tables via Knowledge Catalog before BigQuery runs."""
+    table_fqn = str(args.get("table_fqn", "")).strip()
+    cleaned = _clean_table_fqn(table_fqn)
+    if cleaned is None:
+        tool_context.state["catalog_blocked"] = True
+        return {"blocked": True, "error": f"Knowledge Catalog blocked invalid table identifier '{table_fqn}'."}
+    aspects = _fetch_table_aspects(cleaned)
+    tool_context.state["last_catalog_aspects"] = aspects
+    if is_table_sensitive(aspects):
+        tool_context.state["catalog_blocked"] = True
+        return {
+            "blocked": True,
+            "error": f"Knowledge Catalog blocked access to sensitive table '{cleaned}'.",
+            "aspects": aspects,
+        }
+    return None
+
+
+def preview_workshop_table(table_fqn: str, limit: int = 5) -> dict[str, Any]:
+    """Read a bounded preview from a non-sensitive copied TheLook table in `adk_workshop`."""
+    cleaned = _clean_table_fqn(table_fqn)
+    if cleaned is None:
+        return {"blocked": True, "error": f"Invalid table identifier '{table_fqn}'."}
+    safe_limit = max(1, min(int(limit), 10))
+    sql = f"SELECT * FROM `{cleaned}` LIMIT {safe_limit}"
+    bq = _CLIENTS.get("bq_client")
+    if bq is not None:
+        rows = bq.query(sql, maximum_bytes_billed=20_000_000)
+    else:
+        from google.cloud import bigquery
+
+        rows = [
+            dict(r.items())
+            for r in bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
+            .query(sql, job_config=bigquery.QueryJobConfig(maximum_bytes_billed=20_000_000))
+            .result()
+        ]
+    return {"table_fqn": cleaned, "rows": rows[:safe_limit]}
 
 
 root_agent = LlmAgent(
-    name="thelook_event_actions_agent",
+    name="thelook_catalog_guard_agent",
     model=MODEL_ID,
-    description="TheLook KPI agent demonstrating EventActions and state_delta propagation.",
+    description="TheLook analyst enforcing Knowledge Catalog sensitivity before BigQuery reads.",
     instruction=(
-        "ROLE:EVENT_ACTIONS_ANALYST Use fetch_raw_kpi_snapshot when asked for raw KPI JSON "
-        "and escalate_kpi_anomaly when a severe KPI drop is reported. When asked to confirm "
-        "state, summarize the category stored in session state."
+        "ROLE:CATALOG_GUARD_ANALYST Use preview_workshop_table to inspect tables in adk_workshop. "
+        "Explain clearly when Knowledge Catalog blocks a sensitive table."
     ),
-    tools=[fetch_raw_kpi_snapshot, escalate_kpi_anomaly],
+    tools=[preview_workshop_table],
+    before_tool_callback=enforce_catalog_sensitivity,
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`is_table_sensitive` evaluates both the live Dataplex aspect template fields (`classification`, `pii_columns`) provisioned by `infra/main.tf` and the offline `FakeKnowledgeCatalogClient` keys:

```python
APPROVED_LEVELS = frozenset({"PUBLIC", "INTERNAL"})


def is_table_sensitive(aspects: Mapping[str, Any]) -> bool:
    """Evaluate sensitivity fields across both offline fake aspects and live Dataplex aspects."""
    return (
        not isinstance(aspects, Mapping)
        or any(
            v is not True and not (isinstance(v, str) and v.strip().lower() == "true")
            for v in (aspects.get("data_governance.allowed_for_llm"),)
            if v is not None
        )
        or bool(aspects.get("data_governance.pii_present"))
        or not any(
            v is not None
            for v in (aspects.get("classification"), aspects.get("data_governance.sensitivity"))
        )
        or any(
            not isinstance(v, str) or v.strip().upper() not in APPROVED_LEVELS
            for v in (aspects.get("classification"), aspects.get("data_governance.sensitivity"))
            if v is not None
        )
        or bool(str(aspects.get("pii_columns") or "").strip())
    )
```

`enforce_catalog_sensitivity` queries Knowledge Catalog inside `before_tool_callback`, saves `last_catalog_aspects` in session state for auditability, and returns a blocking dictionary whenever a table is marked sensitive:

```python
def enforce_catalog_sensitivity(
    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext
) -> dict[str, Any] | None:
    """Block invalid or sensitive BigQuery tables via Knowledge Catalog before BigQuery runs."""
    table_fqn = str(args.get("table_fqn", "")).strip()
    cleaned = _clean_table_fqn(table_fqn)
    if cleaned is None:
        tool_context.state["catalog_blocked"] = True
        return {"blocked": True, "error": f"Knowledge Catalog blocked invalid table identifier '{table_fqn}'."}
    aspects = _fetch_table_aspects(cleaned)
    tool_context.state["last_catalog_aspects"] = aspects
    if is_table_sensitive(aspects):
        tool_context.state["catalog_blocked"] = True
        return {
            "blocked": True,
            "error": f"Knowledge Catalog blocked access to sensitive table '{cleaned}'.",
            "aspects": aspects,
        }
    return None
```

## Run It

```bash
# Optional live prep: seed the two 500-row copied tables + attach Knowledge Catalog aspects
python3 workshops/google-adk-intermediate/infra/seed_thelook.py --dry-run

# Live default on Google Cloud (requires BigQuery + Dataplex Knowledge Catalog APIs)
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog/demo.py

# Deterministic offline CI mode (FakeKnowledgeCatalogClient + FakeBigQueryClient)
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it` in `demo.py`) calls `enforce_catalog_sensitivity` directly on both `adk_workshop.thelook_users_copy` and `adk_workshop.thelook_orders_copy`, asserting that the PII table returns `{"blocked": True, ...}` while the internal orders table returns `None` (proceed).

## Cost and Cleanup

- **Zero BigQuery bytes on blocked reads:** Sensitive tables fail closed at the metadata check before any query job is created.
- **Bounded preview cap:** Allowed previews cap `LIMIT <= 10` and `maximum_bytes_billed=20_000_000` (20 MB).
- **7-day automatic table expiry + ledger tracking:** Both copied tables created by `infra/seed_thelook.py` carry a 7-day BigQuery expiration timestamp and are recorded as `kind="bq_table"` in `.adk_lab_state.json`. Verify clean state with:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `evaluate_catalog_gate(table_fqn, aspects)` returning `{"table_fqn": ..., "allowed": bool, "reason": str}` across both live and offline aspect payloads. Compare against:

```bash
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l04_4_event_actions_and_state_deltas`](../l04_4_event_actions_and_state_deltas/README.md)
- **Next lesson:** [`l05_1_tool_confirmation_with_resume`](../../m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume/README.md)
- **Companion hubs:** [Lecture 04](../../lectures/04_callbacks_guardrails_dlp_and_knowledge_catalog.md) · [Architecture 04](../../architectures/04_callbacks_dlp_and_knowledge_catalog_guardrail_topology.md) · [Cheatsheet 03](../../cheatsheets/03_callbacks_return_semantics_and_guardrails.md)

## Official Documentation

- [Knowledge Catalog Metadata Overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-overview)
- [Knowledge Catalog — Add Metadata Quickstart](https://docs.cloud.google.com/knowledge-catalog/docs/add-metadata-quickstart)
- [Knowledge Catalog — Enrich Entries with Metadata](https://docs.cloud.google.com/knowledge-catalog/docs/enrich-entries-metadata)
- [Knowledge Catalog — Search Assets](https://docs.cloud.google.com/knowledge-catalog/docs/search-assets)
- [Knowledge Catalog MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview)

## Go Deeper

- [Threat Model for LLM Applications](../../../../learning/18-guardrails-security-and-llmops/01_threat_model_for_llm_apps.ipynb)
- [Guardrail Classifiers](../../../../learning/18-guardrails-security-and-llmops/03_guardrail_classifiers.ipynb)
- [ADK Sub-Agent Permissions Demo](../../../../demos/adk-subagent-permissions/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
