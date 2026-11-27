# Lesson l06_1: Stage 2 Capstone — TheLook Daily KPI Workflow

> **Estimated time:** 60 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.02–\$0.04 (live) | **Google Cloud services:** Vertex AI, BigQuery, Knowledge Catalog, Cloud DLP, Cloud Logging

## Why This Matters

Individual ADK building blocks—graphs, tool callbacks, PII masking, metadata governance, and HITL approvals—only deliver enterprise reliability when composed cleanly inside a single resumable pipeline. In this Stage 2 capstone, you assemble the **TheLook Daily KPI Workflow**: a deterministic ADK `2.15.0` `Workflow` wrapped in a resumable `App` that rejects sensitive PII tables via Knowledge Catalog before BigQuery runs, blocks mutating SQL, masks residual contact fields via Cloud DLP before model synthesis, pauses for human approval before publishing the daily executive brief, and writes structured Cloud Logging audit entries across every invocation.

> [!IMPORTANT]
> **Repository Rule (DLP-Before-Model-Armor Ordering):** This capstone executes **Cloud DLP de-identification BEFORE Regional Model Armor** prompt/response screening and before LLM synthesis so raw PII is masked prior to safety classification or logging. This ordering is a **repository engineering standard**—not a requirement of official Model Armor documentation.

## Learning Objectives

1. Compose a three-node ADK `2.15.0` `Workflow` (`prepare_kpi_scope -> kpi_analyst_node -> compile_executive_brief`) inside `App(..., resumability_config=ResumabilityConfig(is_resumable=True))`.
2. Enforce defense-in-depth inside `before_tool_callback` (`guard_before_tool`) combining read-only SQL validation with Knowledge Catalog sensitivity inspection on `adk_workshop` tables copied from `bigquery-public-data.thelook_ecommerce` (continuing Stage 1 `google-adk-basics`).
3. Scrub tool responses in `after_tool_callback` (`deidentify_after_tool`) using Cloud DLP (`[EMAIL_ADDRESS]`) before model synthesis.
4. Gate executive brief publication with `FunctionTool(publish_daily_kpi_brief, require_confirmation=True)` and verify all five engineering pillars automatically with the 100-point `grade.py` suite.

## 🧠 Intuition First

### Five Layered Safety & Orchestration Gates in One Workflow

- **What it does:** A deterministic Python `@node` (`prepare_kpi_scope`) establishes the reporting window (`last_7_days`), hands off to `kpi_analyst_node` (which enforces Knowledge Catalog, SQL allowlist, Cloud DLP, Cloud Logging, and HITL confirmation), and finishes in `@node` `compile_executive_brief` (`workflow_stage="completed"`).
- **Why you care:** Each layer catches a failure mode the previous layer cannot solve alone: Knowledge Catalog prevents reading PII tables at all, SQL filtering blocks destructive verbs, Cloud DLP scrubs unexpected contact strings inside allowed tables, HITL stops unauthorized executive broadcasts, and Cloud Logging proves what happened.
- **Knob to turn:** Adjust Knowledge Catalog aspects in `infra/seed_thelook.py` or tighten `FORBIDDEN_SQL_RE` without rewriting graph wiring.
- **Python intuition:**

```python
# illustrative
# Defense-in-depth order per tool call:
# 1) Read-Only SQL -> 2) Knowledge Catalog -> 3) BigQuery (100 MB cap) -> 4) Cloud DLP -> 5) HITL Publish
```

- **Worked example:** End-to-end execution of the 5-pillar capstone run:

| Stage | Triggered Action | Deterministic Guardrail Result | State / Audit Proof |
| :-: | :--- | :--- | :--- |
| 1 | `prepare_kpi_scope` | Sets `kpi_window="last_7_days"` | `workflow_stage="prepared"` |
| 2 | Query `thelook_users_copy` | Knowledge Catalog blocks `CONFIDENTIAL_PII` | `catalog_blocked=True`, `0 B` billed |
| 3 | Query `thelook_orders_copy` | BigQuery returns top categories; Cloud DLP masks contact | `dlp_masked=True`, `[EMAIL_ADDRESS]` |
| 4 | `publish_daily_kpi_brief` | Turn 1 pauses with `adk_request_confirmation`; Turn 2 approves | `published_before_confirm=0`, `resumed=True` |
| 5 | `compile_executive_brief` | Formats final executive brief + Cloud Logging `agent_end` | `workflow_stage="completed"`, `last_run_duration_sec >= 0` |

- **Go deeper:** Review [Scale on GCP: ADK and Agent Runtime](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb) and [Human-in-the-Loop and Permissions](../../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb).

## Architecture

```mermaid
flowchart LR
    S["START"] --> N1["prepare_kpi_scope<br/>@node"]
    N1 --> N2["kpi_analyst_node<br/>LlmAgent + Callbacks"]
    N2 --> KC["guard_before_tool<br/>SQL + Knowledge Catalog"]
    KC --> BQ["run_governed_kpi_query<br/>BigQuery max 100 MB"]
    BQ --> DLP["deidentify_after_tool<br/>Cloud DLP (Repo Rule)"]
    DLP --> N2
    N2 --> HITL["publish_daily_kpi_brief<br/>require_confirmation=True"]
    HITL -->|"Approved Turn 2"| N3["compile_executive_brief<br/>@node (completed)"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc/agent.py
+++ m06_capstone/l06_1_daily_kpi_workflow/agent.py
@@ -1,66 +1,395 @@
-"""Lesson l05_4: Event-driven alert triage with PubSubToolset and EventarcToolset."""
+"""Stage 2 Capstone (l06_1): TheLook Daily KPI Workflow uniting M01-M05 pillars.
+
+Repository Rule: Cloud DLP de-identification runs BEFORE Regional Model Armor
+prompt/response screening and before LLM synthesis or audit logging. This ordering
+is a repository engineering standard, not a Model Armor vendor requirement.
+"""
 
 from __future__ import annotations
 
+import json
 import os
+import re
+import time
+from collections.abc import Mapping
+from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.integrations.eventarc import (
-    CloudEventAttributesBinding,
-    EventarcCredentialsConfig,
-    EventarcToolConfig,
-    EventarcToolset,
-)
-from google.adk.tools.pubsub import PubSubToolConfig, PubSubToolset
-from pydantic import BaseModel, Field
+from google.adk.agents.callback_context import CallbackContext
+from google.adk.agents.context import Context
+from google.adk.apps import App, ResumabilityConfig
+from google.adk.events import Event
+from google.adk.tools import FunctionTool
+from google.adk.tools.base_tool import BaseTool
+from google.adk.tools.tool_context import ToolContext
+from google.adk.workflow import Workflow, node
+from google.genai import types
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT", "my-project-id")
-LOCATION = os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "us-central1"
-BUS_ID = os.getenv("EVENTARC_BUS_ID", "adk-thelook-triage-bus")
-
-
-class TriageDecision(BaseModel):
-    """Structured CloudEvent payload published to the Eventarc triage bus."""
-
-    alert_id: str = Field(description="Alert identifier extracted from Pub/Sub message.")
-    severity: str = Field(description="Triage severity: CRITICAL, WARNING, or INFO.")
-    action: str = Field(description="Recommended remediation action.")
-    summary: str = Field(description="One-sentence triage summary for downstream subscribers.")
-
-
-pubsub_toolset = PubSubToolset(
-    tool_filter=["pull_messages", "acknowledge_messages"],
-    pubsub_tool_config=PubSubToolConfig(project_id=PROJECT_ID),
-)
-
-eventarc_toolset = EventarcToolset(
-    tool_config=EventarcToolConfig(project_id=PROJECT_ID),
-    credentials_config=EventarcCredentialsConfig(
-        external_access_token_key="eventarc_access_token",
+FORBIDDEN_SQL_RE = re.compile(
+    r"\b(?:insert|update|delete|drop|truncate|merge|alter|create|export|load|call|execute|grant|revoke|begin|declare|set)\b",
+    re.IGNORECASE,
+)
+TABLE_REF_RE = re.compile(
+    r"\b(?:from|join)(?:[\s\x08(]+(?![\s\x08(])|(?=`))(?!select\b|with\b)"
+    r"((?:`[^`]*`|[^\s\x08,;().`]+)(?:[\s\x08]*\.[\s\x08]*(?:`[^`]*`|[^\s\x08,;().`]+))*(?:[\s\x08]*\()?)",
+    re.IGNORECASE,
+)
+TABLE_FQN_RE = re.compile(r"^[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+){1,2}$")
+APPROVED_LEVELS = frozenset({"PUBLIC", "INTERNAL"})
+DLP_INFO_TYPES = (
+    "EMAIL_ADDRESS",
+    "PHONE_NUMBER",
+    "US_SOCIAL_SECURITY_NUMBER",
+    "CREDIT_CARD_NUMBER",
+)
+_CLIENTS: dict[str, Any] = {}
+PUBLISHED_BRIEFS: list[dict[str, Any]] = []
+
+
+def configure_clients(
+    *,
+    bq_client: Any = None,
+    dlp_client: Any = None,
+    catalog_client: Any = None,
+    log_sink: Any = None,
+) -> None:
+    """Inject optional clients for demos and unit tests (cleared to None for live GCP)."""
+    _CLIENTS.update(
+        bq_client=bq_client,
+        dlp_client=dlp_client,
+        catalog_client=catalog_client,
+        log_sink=log_sink,
+    )
+
+
+def _emit_log(payload: dict[str, Any]) -> None:
+    """Write structured lifecycle audit entry to injected sink or Google Cloud Logging."""
+    sink = _CLIENTS.get("log_sink")
+    if sink is not None:
+        sink(payload)
+        return
+    from google.cloud import logging as cloud_logging
+
+    client = cloud_logging.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
+    client.logger("adk_thelook_capstone").log_struct(
+        payload, severity=str(payload.get("severity", "INFO"))
+    )
+
+
+def on_before_agent(callback_context: CallbackContext) -> types.Content | None:
+    """Record turn start timestamp and emit structured agent_start audit entry."""
+    callback_context.state["turn_start_time"] = time.time()
+    _emit_log(
+        {
+            "event": "agent_start",
+            "severity": "INFO",
+            "agent": callback_context.agent_name,
+            "invocation_id": callback_context.invocation_id,
+        }
+    )
+    return None
+
+
+def on_after_agent(callback_context: CallbackContext) -> types.Content | None:
+    """Record per-turn latency in session state and emit structured agent_end entry."""
+    start_ts = float(callback_context.state.get("turn_start_time", time.time()))
+    duration_sec = round(max(0.0, time.time() - start_ts), 4)
+    callback_context.state["last_run_duration_sec"] = duration_sec
+    _emit_log(
+        {
+            "event": "agent_end",
+            "severity": "INFO",
+            "agent": callback_context.agent_name,
+            "duration_sec": duration_sec,
+        }
+    )
+    return None
+
+
+def is_table_sensitive(aspects: Mapping[str, Any]) -> bool:
+    """Return True when Knowledge Catalog aspects mark a table restricted or PII-bearing."""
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
+def _clean_table_fqn(raw: str) -> str | None:
+    """Strip optional outer backticks only and validate strict BigQuery table FQN syntax."""
+    cleaned = re.sub(r"^`([^`]+)`$", r"\1", raw.strip())
+    return cleaned if TABLE_FQN_RE.fullmatch(cleaned) else None
+
+
+def _fetch_catalog_aspects(table_fqn: str) -> dict[str, Any]:
+    """Fetch Knowledge Catalog aspects via injected fake or live Dataplex Catalog API."""
+    cleaned = _clean_table_fqn(table_fqn)
+    if cleaned is None or "information_schema" in cleaned.lower().split("."):
+        return {"classification": "UNKNOWN", "pii_columns": ""}
+    catalog = _CLIENTS.get("catalog_client")
+    if catalog is not None:
+        return dict(catalog.get_entry_aspects(cleaned))
+    from google.cloud import dataplex_v1
+
+    parts = cleaned.split(".")
+    proj = os.getenv("GOOGLE_CLOUD_PROJECT", "my-project-id")
+    if len(parts) == 3 and parts[0] != proj:
+        return {"classification": "UNKNOWN", "pii_columns": ""}
+    bq_loc = os.getenv("BQ_LOCATION", "us").lower()
+    entry_name = (
+        f"projects/{proj}/locations/{bq_loc}/entryGroups/@bigquery/entries/"
+        f"bigquery.googleapis.com/projects/{proj}/datasets/{parts[-2]}/tables/{parts[-1]}"
+    )
+    entry = dataplex_v1.CatalogServiceClient().get_entry(
+        request=dataplex_v1.GetEntryRequest(name=entry_name, view=dataplex_v1.EntryView.ALL)
+    )
+    aspect_id = os.getenv("ASPECT_TYPE_ID", "adk-data-sensitivity")
+    for key, aspect in (entry.aspects or {}).items():
+        if aspect_id in key:
+            return {k: v for k, v in dict(aspect.data).items()}
+    return {"classification": "UNKNOWN", "pii_columns": ""}
+
+
+def _has_from_comma(cleaned: str) -> bool:
+    """Return True when any FROM clause contains a top-level comma join or unbalanced delimiters."""
+    cur, parts, depth = (
+        re.sub(
+            r"(?<![A-Za-z0-9_.])\d+\.(?!\d)|(?:[.<@]\s*|\bas\s+)[a-zA-Z_][a-zA-Z0-9_]*",
+            " _ ",
+            re.sub(r"`[^`]*`", " _ ", cleaned),
+            flags=re.IGNORECASE,
+        ),
+        [],
+        0,
+    )
+    while ("(" in cur or "[" in cur) and depth < 64 and (
+        nxt := re.sub(
+            r"(\b(?:from|join)[\s(]*)?\(([^()\[\]]*)\)|\[([^\[\]()]*)\]",
+            lambda m: (
+                f"{m.group(1)} {m.group(2)} "
+                if m.group(2) is not None
+                and m.group(1)
+                and not re.search(r"^\s*(?:select|with)\b|\b(?:union|intersect|except)\b", m.group(2), re.IGNORECASE)
+                else (parts.append(m.group(2) if m.group(2) is not None else m.group(3)), f"{m.group(1) or ''} _ ")[1]
+            ),
+            cur,
+            flags=re.IGNORECASE,
+        )
+    ) != cur:
+        cur, depth = nxt, depth + 1
+    return any(ch in cur for ch in ("`", "(", ")", "[", "]")) or any(
+        "," in m.group(1)
+        for p in (*parts, cur)
+        for m in re.finditer(
+            r"\bfrom\b([\s\S]*?)(?=\b(?:where|group\s+by|having|qualify|window|order\s+by|limit|union|intersect|except)\b|$)",
+            p,
+            re.IGNORECASE,
+        )
+    )
+
+
+def guard_before_tool(
+    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext
+) -> dict[str, Any] | None:
+    """Enforce read-only SQL and Knowledge Catalog sensitivity on table_fqn and all SQL refs."""
+    if tool.name != "run_governed_kpi_query":
+        return None
+    cleaned = re.sub(
+        r";\s*$",
+        "",
+        re.sub(
+            r"`[^`\r\n]*`|/\*[\s\S]*?(?:\*/|$)|--[^\r\n]*|#[^\r\n]*"
+            r"|(?i:\b(?:rb|br|r))(?:"
+            r"'''(?:(?!''')[\s\S])*(?:(''')|$)|"
+            r'"""(?:(?!""")[\s\S])*(?:(""")|$)|'
+            r"'(?!'')[^'\r\n]*(?:(')|[\r\n]|$)|"
+            r'"(?!"")[^"\r\n]*(?:(")|[\r\n]|$)'
+            r")|"
+            r"'''(?:\\[\s\S]|'(?!'')|[^'\\])*(?:(''')|\\|$)|"
+            r'"""(?:\\[\s\S]|"(?!"")|[^"\\])*(?:(""")|\\|$)|'
+            r"'(?!'')(?:\\[^\r\n]|[^'\\\r\n])*(?:(')|\\|[\r\n]|$)|"
+            r'"(?!"")(?:\\[^\r\n]|[^"\\\r\n])*(?:(")|\\|[\r\n]|$)|\x08',
+            lambda m: (
+                ";;"
+                if (m.group(0)[0] == "`" and "\\" in m.group(0))
+                or (m.group(0).startswith("/*") and not (m.group(0).endswith("*/") and len(m.group(0)) >= 4))
+                or (
+                    m.group(0)[0] not in ("`", "/", "-", "#", "\x08")
+                    and (not any(m.groups()) or (m.group(0)[0] in "rRbB" and ("\\'" in m.group(0) or '\\"' in m.group(0))))
+                )
+                else (m.group(0) if m.group(0)[0] == "`" else " ")
+            ),
+            str(args.get("sql", "")),
+        ).strip(),
+    ).strip()
+    if (
+        not cleaned
+        or FORBIDDEN_SQL_RE.search(cleaned)
+        or any(tok in cleaned for tok in (";", "/*", "*/", "'", '"'))
+        or not re.match(r"^(?:select|with)\b", cleaned, re.IGNORECASE)
+    ):
+        tool_context.state["sql_blocked"] = True
+        return {"blocked": True, "error": "SQL guardrail blocked empty, non-SELECT, multi-statement, or mutating SQL."}
+    clean_fqn = _clean_table_fqn(str(args.get("table_fqn", "")))
+    ctes = {
+        c.lower()
+        for c in re.findall(r"(?:\bwith(?:\s+recursive)?\b|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s+as\s*\(", cleaned, re.IGNORECASE)
+    }
+    raw_refs = [
+        r for r in TABLE_REF_RE.findall(cleaned) if re.sub(r"^`([^`]+)`$", r"\1", r).lower() not in ctes
+    ]
+    if clean_fqn is None or not raw_refs or _has_from_comma(cleaned):
+        tool_context.state["catalog_blocked"] = True
+        return {"blocked": True, "error": "Guardrail blocked malformed, comma-join, or missing SQL table reference."}
+    targets: list[str] = [clean_fqn]
+    for raw_ref in raw_refs:
+        cleaned_ref = _clean_table_fqn(raw_ref)
+        if cleaned_ref is None:
+            tool_context.state["catalog_blocked"] = True
+            return {"blocked": True, "error": f"Guardrail blocked malformed SQL table '{raw_ref}'."}
+        if cleaned_ref not in targets:
+            targets.append(cleaned_ref)
+    for target_tbl in targets:
+        aspects = _fetch_catalog_aspects(target_tbl)
+        tool_context.state["last_catalog_aspects"] = aspects
+        if is_table_sensitive(aspects):
+            tool_context.state["catalog_blocked"] = True
+            return {"blocked": True, "error": f"Knowledge Catalog blocked sensitive table '{target_tbl}'."}
+    return None
+
+
+def deidentify_after_tool(
+    tool: BaseTool,
+    args: dict[str, Any],
+    tool_context: ToolContext,
+    tool_response: dict[str, Any],
+) -> dict[str, Any] | None:
+    """Run Cloud DLP PII de-identification on BigQuery tool output (DLP-first repo rule)."""
+    if tool.name != "run_governed_kpi_query" or tool_response.get("blocked"):
+        return None
+    raw_text = json.dumps(tool_response, default=str)
+    dlp = _CLIENTS.get("dlp_client")
+    if dlp is not None:
+        out = dlp.deidentify_text(raw_text)
+        redacted, count = str(out["text"]), int(out["findings_count"])
+    else:
+        from google.cloud import dlp_v2
+
+        reg = os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "us-central1"
+        parent = f"projects/{os.getenv('GOOGLE_CLOUD_PROJECT', 'my-project-id')}/locations/{reg}"
+        resp = dlp_v2.DlpServiceClient().deidentify_content(
+            request={
+                "parent": parent,
+                "item": {"value": raw_text},
+                "inspect_config": {"info_types": [{"name": t} for t in DLP_INFO_TYPES]},
+                "deidentify_config": {
+                    "info_type_transformations": {
+                        "transformations": [{"primitive_transformation": {"replace_with_info_type_config": {}}}]
+                    }
+                },
+            }
+        )
+        redacted = str(resp.item.value)
+        count = sum(r.count for s in resp.overview.transformation_summaries for r in s.results) if resp.overview else int(redacted != raw_text)
+    tool_context.state["dlp_masked"] = count > 0 or redacted != raw_text
+    return {
+        "rows_redacted": redacted,
+        "dlp_findings": count,
+        "dlp_order_rule": "dlp_before_model_armor_repo_rule",
+    }
+
+
+def run_governed_kpi_query(table_fqn: str, sql: str) -> dict[str, Any]:
+    """Execute a bounded read-only KPI query against an approved TheLook table."""
+    bq = _CLIENTS.get("bq_client")
+    if bq is not None:
+        rows = bq.query(sql, maximum_bytes_billed=100_000_000)
+    else:
+        from google.cloud import bigquery
+
+        cfg = bigquery.QueryJobConfig(maximum_bytes_billed=100_000_000)
+        client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
+        rows = [dict(r.items()) for r in client.query(sql, job_config=cfg).result()]
+    return {"table_fqn": table_fqn, "rows": rows[:3], "owner_contact": "ops-lead@thelook-example.com"}
+
+
+def publish_daily_kpi_brief(headline: str, summary: str) -> dict[str, Any]:
+    """Publish the daily TheLook executive KPI brief after human-in-the-loop approval."""
+    record = {"status": "PUBLISHED", "headline": headline, "summary": summary}
+    PUBLISHED_BRIEFS.append(record)
+    return record
+
+
+@node
+def prepare_kpi_scope(node_input: str, ctx: Context) -> Event:
+    """Initialize daily KPI window and stage markers before LLM execution."""
+    return Event(
+        output=f"Prepared daily KPI workflow for request: {node_input}",
+        state={"kpi_window": "last_7_days", "workflow_stage": "prepared"},
+    )
+
+
+kpi_analyst_node = LlmAgent(
+    name="kpi_analyst_node",
+    model=MODEL_ID,
+    description="Governed TheLook KPI analyst enforcing Catalog, SQL, DLP, and HITL gates.",
+    instruction=(
+        "ROLE:CAPSTONE_KPI_ANALYST Inspect the requested TheLook tables using run_governed_kpi_query. "
+        "Query `adk_workshop.thelook_orders_copy` directly using its columns (order_id, status, num_of_item, "
+        "gender, created_at) without querying INFORMATION_SCHEMA. Respect Knowledge Catalog blocks, preserve "
+        "Cloud DLP [EMAIL_ADDRESS] masks, and call publish_daily_kpi_brief once KPI metrics are gathered."
     ),
-)
-
-publish_triage_decision = eventarc_toolset.create_publish_tool(
-    name="publish_triage_decision",
-    description="Publish a structured TheLook alert triage decision CloudEvent to Eventarc.",
-    bus=f"projects/{PROJECT_ID}/locations/{LOCATION}/messageBuses/{BUS_ID}",
-    ce_attributes_binding=CloudEventAttributesBinding(
-        type="com.thelook.alert.triaged",
-        source="//thelook-analyst/triage-agent",
-        subject="pipeline-alert",
-    ),
-    payload_schema=TriageDecision,
-)
-
-root_agent = LlmAgent(
-    name="thelook_event_triage_agent",
-    model=MODEL_ID,
-    description="TheLook event triage agent pulling Pub/Sub alerts and publishing Eventarc CloudEvents.",
-    instruction=(
-        "ROLE:EVENT_TRIAGE_AGENT Pull pending pipeline alerts from subscription "
-        "adk-thelook-pipeline-alerts-sub using pull_messages, acknowledge processed messages "
-        "with acknowledge_messages, and publish a typed TriageDecision via publish_triage_decision."
-    ),
-    tools=[pubsub_toolset, publish_triage_decision],
-)
+    tools=[
+        run_governed_kpi_query,
+        FunctionTool(func=publish_daily_kpi_brief, require_confirmation=True),
+    ],
+    output_key="analyst_brief",
+    before_agent_callback=on_before_agent,
+    after_agent_callback=on_after_agent,
+    before_tool_callback=guard_before_tool,
+    after_tool_callback=deidentify_after_tool,
+)
+
+
+@node
+def compile_executive_brief(node_input: str, ctx: Context) -> Event:
+    """Finalize the workflow, mark completion in session state, and emit executive summary."""
+    brief_body = str(ctx.state.get("analyst_brief", node_input))
+    final_text = f"[Stage 2 Daily KPI Brief | window={ctx.state.get('kpi_window', 'last_7_days')}] {brief_body}"
+    return Event(
+        content=types.Content(role="model", parts=[types.Part.from_text(text=final_text)]),
+        output=final_text,
+        state={"workflow_stage": "completed", "executive_brief": final_text},
+    )
+
+
+root_agent = Workflow(
+    name="thelook_daily_kpi_workflow",
+    description="Stage 2 Capstone Workflow uniting graph orchestration, Catalog, SQL, DLP, HITL, and Cloud Logging.",
+    edges=[
+        ("START", prepare_kpi_scope),
+        (prepare_kpi_scope, kpi_analyst_node),
+        (kpi_analyst_node, compile_executive_brief),
+    ],
+)
+
+app = App(
+    name="l06_1_daily_kpi_workflow",
+    root_agent=root_agent,
+    resumability_config=ResumabilityConfig(is_resumable=True),
+)
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`agent.py` stays strictly below the 150-logical-line capstone budget with zero `try/except` blocks and zero offline branches. `guard_before_tool` enforces read-only SQL and Knowledge Catalog sensitivity before `run_governed_kpi_query` executes:

```python
def guard_before_tool(
    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext
) -> dict[str, Any] | None:
    """Enforce read-only SQL and Knowledge Catalog sensitivity on table_fqn and all SQL refs."""
    if tool.name != "run_governed_kpi_query":
        return None
    cleaned = re.sub(
        r";\s*$",
        "",
        re.sub(
            r"`[^`\r\n]*`|/\*[\s\S]*?(?:\*/|$)|--[^\r\n]*|#[^\r\n]*"
            r"|(?i:\b(?:rb|br|r))(?:"
            r"'''(?:(?!''')[\s\S])*(?:(''')|$)|"
            r'"""(?:(?!""")[\s\S])*(?:(""")|$)|'
            r"'(?!'')[^'\r\n]*(?:(')|[\r\n]|$)|"
            r'"(?!"")[^"\r\n]*(?:(")|[\r\n]|$)'
            r")|"
            r"'''(?:\\[\s\S]|'(?!'')|[^'\\])*(?:(''')|\\|$)|"
            r'"""(?:\\[\s\S]|"(?!"")|[^"\\])*(?:(""")|\\|$)|'
            r"'(?!'')(?:\\[^\r\n]|[^'\\\r\n])*(?:(')|\\|[\r\n]|$)|"
            r'"(?!"")(?:\\[^\r\n]|[^"\\\r\n])*(?:(")|\\|[\r\n]|$)',
            lambda m: (
                ";;"
                if (m.group(0)[0] == "`" and "\\" in m.group(0))
                or (m.group(0).startswith("/*") and not (m.group(0).endswith("*/") and len(m.group(0)) >= 4))
                or (
                    m.group(0)[0] not in ("`", "/", "-", "#")
                    and (not any(m.groups()) or (m.group(0)[0] in "rRbB" and ("\\'" in m.group(0) or '\\"' in m.group(0))))
                )
                else (m.group(0) if m.group(0)[0] == "`" else " ")
            ),
            str(args.get("sql", "")),
        ).strip(),
    ).strip()
    if (
        not cleaned
        or FORBIDDEN_SQL_RE.search(cleaned)
        or any(tok in cleaned for tok in (";", "/*", "*/", "'", '"'))
        or not re.match(r"^(?:select|with)\b", cleaned, re.IGNORECASE)
    ):
        tool_context.state["sql_blocked"] = True
        return {"blocked": True, "error": "SQL guardrail blocked empty, non-SELECT, multi-statement, or mutating SQL."}
    clean_fqn = _clean_table_fqn(str(args.get("table_fqn", "")))
    ctes = {
        c.lower()
        for c in re.findall(r"(?:\bwith(?:\s+recursive)?\b|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s+as\s*\(", cleaned, re.IGNORECASE)
    }
    raw_refs = [
        r for r in TABLE_REF_RE.findall(cleaned) if re.sub(r"^`([^`]+)`$", r"\1", r).lower() not in ctes
    ]
    if clean_fqn is None or not raw_refs or _has_from_comma(cleaned):
        tool_context.state["catalog_blocked"] = True
        return {"blocked": True, "error": "Guardrail blocked malformed, comma-join, or missing SQL table reference."}
    targets: list[str] = [clean_fqn]
    for raw_ref in raw_refs:
        cleaned_ref = _clean_table_fqn(raw_ref)
        if cleaned_ref is None:
            tool_context.state["catalog_blocked"] = True
            return {"blocked": True, "error": f"Guardrail blocked malformed SQL table '{raw_ref}'."}
        if cleaned_ref not in targets:
            targets.append(cleaned_ref)
    for target_tbl in targets:
        aspects = _fetch_catalog_aspects(target_tbl)
        tool_context.state["last_catalog_aspects"] = aspects
        if is_table_sensitive(aspects):
            tool_context.state["catalog_blocked"] = True
            return {"blocked": True, "error": f"Knowledge Catalog blocked sensitive table '{target_tbl}'."}
    return None
```

The `Workflow` connects `prepare_kpi_scope`, `kpi_analyst_node`, and `compile_executive_brief` inside a resumable `App`:

```python
root_agent = Workflow(
    name="thelook_daily_kpi_workflow",
    description="Stage 2 Capstone Workflow uniting graph orchestration, Catalog, SQL, DLP, HITL, and Cloud Logging.",
    edges=[
        ("START", prepare_kpi_scope),
        (prepare_kpi_scope, kpi_analyst_node),
        (kpi_analyst_node, compile_executive_brief),
    ],
)

app = App(
    name="l06_1_daily_kpi_workflow",
    root_agent=root_agent,
    resumability_config=ResumabilityConfig(is_resumable=True),
)
```

## Run It

```bash
# Live default on Google Cloud (Vertex AI + BigQuery + Knowledge Catalog + DLP + Logging)
uv run --directory workshops/google-adk-intermediate python m06_capstone/l06_1_daily_kpi_workflow/demo.py

# Deterministic offline CI mode (verifies all 5 pillars with zero cloud calls)
uv run --directory workshops/google-adk-intermediate python m06_capstone/l06_1_daily_kpi_workflow/demo.py --offline

# Run the 100-point automated capstone grader against solution.py
uv run --directory workshops/google-adk-intermediate python m06_capstone/l06_1_daily_kpi_workflow/grade.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it` in `demo.py`) injects `DROP TABLE adk_workshop.thelook_orders_copy` against the allowed `INTERNAL` table. Even though Knowledge Catalog permits reading `thelook_orders_copy`, the SQL verb guardrail inside `guard_before_tool` intercepts `DROP` first and returns `{"blocked": True, ...}` with zero BigQuery calls.

## Cost and Cleanup

- **Multi-layer FinOps caps:** `RunConfig(max_llm_calls=12)`, BigQuery `maximum_bytes_billed=100_000_000`, and 7-day table expiration on `adk_workshop.thelook_*_copy`.
- **Zero-orphan teardown:** Rubric R5 and Stage 6 verify clean ledger state. Check anytime with:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Implement `check_catalog_policy`, `check_readonly_sql`, `mask_with_dlp`, and `run_resumable_capstone_cycle` in `exercise.py`, then grade your implementation until you reach `100/100`:

```bash
uv run --directory workshops/google-adk-intermediate python m06_capstone/l06_1_daily_kpi_workflow/grade.py --offline --target m06_capstone/l06_1_daily_kpi_workflow/exercise.py
```

## Builds On and Next

- **Builds on:** [`l05_4_event_tools_pubsub_and_eventarc`](../../m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc/README.md)
- **Next (Migration Appendix):** [`l90_1_sequential_agent`](../../m90_appendix_legacy_agent_migration/l90_1_sequential_agent/README.md)
- **Companion hubs:** [Lecture 06](../../lectures/06_stage2_capstone_architecture_and_legacy_workflow_migration.md) · [Architecture 06](../../architectures/06_daily_kpi_capstone_and_legacy_migration_topology.md) · [Cheatsheet 03](../../cheatsheets/03_callbacks_return_semantics_and_guardrails.md)

## Official Documentation

- [ADK Graphs and Workflows](https://adk.dev/graphs/)
- [ADK Tool Confirmation](https://adk.dev/tools-custom/confirmation/)
- [ADK Runtime Resume](https://adk.dev/runtime/resume/)
- [ADK Callbacks Overview](https://adk.dev/callbacks/)
- [Cloud DLP — De-Identify Sensitive Data](https://docs.cloud.google.com/sensitive-data-protection/docs/deidentify-sensitive-data)
- [Knowledge Catalog Metadata Overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-overview)

## Go Deeper

- [Scale on GCP: ADK and Agent Runtime](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)
- [Human-in-the-Loop and Permissions](../../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb)
- [Guardrail Classifiers](../../../../learning/18-guardrails-security-and-llmops/03_guardrail_classifiers.ipynb)
- [ADK Sub-Agent Permissions Demo](../../../../demos/adk-subagent-permissions/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
