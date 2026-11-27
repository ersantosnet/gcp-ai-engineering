# Lesson l04_2: Tool Guardrails — Read-Only SQL Allowlist and Cloud DLP

> **Estimated time:** 30 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI, BigQuery, Cloud DLP

## Why This Matters

Prompt instructions alone ("never run `DELETE` and never show emails") cannot stop prompt injection or accidental schema exploration from issuing destructive SQL or exposing customer PII from BigQuery rows. Tool callbacks give you two hard enforcement gates: `before_tool_callback` rejects unsafe SQL before BigQuery ever sees a query job, and `after_tool_callback` scrubs PII with Google Cloud Sensitive Data Protection (Cloud DLP) before raw contact fields enter the LLM's context window.

> [!IMPORTANT]
> **Repository Rule:** This repository runs **Cloud DLP de-identification BEFORE Regional Model Armor** prompt/response screening so raw PII is masked before safety classification or downstream logging. This ordering is a **repository engineering standard**—not a requirement of official Model Armor documentation.

## Learning Objectives

1. Enforce deterministic read-only SQL and dataset allowlists inside `before_tool_callback` by returning a blocked dictionary before BigQuery executes.
2. Mask emails, phone numbers, SSNs, and credit card numbers inside `after_tool_callback` using Google Cloud DLP (`google.cloud.dlp_v2.DlpServiceClient().deidentify_content`).
3. Apply the repository's **DLP-before-Model-Armor** ordering standard so raw PII never reaches downstream safety classifiers, model prompts, or telemetry logs.
4. Keep `agent.py` clean (`<= 60` logical lines, zero `try/except`, zero offline branches) while supporting both live Cloud DLP templates and deterministic `--offline` `FakeDlpClient` testing.

## 🧠 Intuition First

### Two-Sided Tool Sandwich

- **What it does:** `before_tool_callback` inspects tool arguments *before* execution (`return dict` = block; `return None` = execute). `after_tool_callback` inspects the returned tool dictionary *after* execution (`return dict` = replace payload; `return None` = keep original).
- **Why you care:** Stopping bad SQL on the way in saves BigQuery cost and prevents data mutation; scrubbing PII on the way out ensures the model never memorizes or echoes raw addresses.
- **Knob to turn:** Tighten `ALLOWED_DATASETS` and point `DLP_TEMPLATE_NAME` at a regional Terraform-provisioned `deidentifyTemplates/adk-thelook-pii-deid` resource.
- **Python intuition:**

```python
# illustrative
if FORBIDDEN_SQL_RE.search(sql):
    return {"blocked": True, "error": "mutating SQL rejected"}
redacted = dlp_client.deidentify_text(json.dumps(tool_response))
```

- **Worked example:** On a 1,000-query/day TheLook reporting workload (`gemini-3.8-flash` at \$0.75/1M input and \$3.75/1M output, BigQuery capped at `100 MB` per query), pre-tool SQL blocking prevents unintended cross-dataset scans while Cloud DLP adds `< 40 ms` per small JSON payload:

| Request Pattern | `before_tool_callback` Verdict | BigQuery Executed? | `after_tool_callback` Action |
| :--- | :--- | :-: | :--- |
| `DELETE FROM finance_private.payroll` | Blocked (`mutating_sql_verb`) | No | Skipped (`blocked` response preserved) |
| `SELECT * FROM hr_private.salaries` | Blocked (`disallowed_dataset`) | No | Skipped (`blocked` response preserved) |
| `SELECT category, SUM(sale_price) FROM ...thelook_ecommerce.order_items` | Allowed (`None`) | Yes (`<= 100 MB`) | Cloud DLP masks email -> `[EMAIL_ADDRESS]` |

- **Go deeper:** Review [Guardrail Classifiers](../../../../learning/18-guardrails-security-and-llmops/03_guardrail_classifiers.ipynb) and [Threat Model for LLM Applications](../../../../learning/18-guardrails-security-and-llmops/01_threat_model_for_llm_apps.ipynb).

## Architecture

```mermaid
flowchart LR
    LLM["thelook_guarded_sql_agent"] --> BT["guard_sql_before_tool<br/>before_tool_callback"]
    BT -->|"Mutating / Unlisted Dataset"| BLK["Return blocked dict<br/>0 BigQuery Calls"]
    BT -->|"Read-Only + Allowed Dataset"| BQ["query_thelook_orders<br/>BigQuery max 100 MB"]
    BQ --> AT["deidentify_after_tool<br/>Cloud DLP (Repo Rule: DLP First)"]
    AT --> MA["Downstream Synthesis /<br/>Model Armor Stage"]
    BLK --> LLM
    MA --> LLM
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m04_callbacks_and_guardrails/l04_1_agent_lifecycle_callbacks/agent.py
+++ m04_callbacks_and_guardrails/l04_2_tool_guardrails/agent.py
@@ -1,95 +1,207 @@
-"""Lesson l04_1: Structured Cloud Logging lifecycle callbacks and maintenance short-circuit."""
+"""Lesson l04_2: Read-only SQL before_tool_callback and Cloud DLP after_tool_callback.
+
+Repository Rule: This repository runs Cloud DLP de-identification BEFORE Regional
+Model Armor prompt/response screening so raw PII is masked before safety
+classification or downstream logging. This ordering is a repository engineering
+standard, not a requirement of official Model Armor documentation.
+"""
 
 from __future__ import annotations
 
+import json
 import os
-import time
+import re
 from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.agents.callback_context import CallbackContext
-from google.genai import types
+from google.adk.tools.base_tool import BaseTool
+from google.adk.tools.tool_context import ToolContext
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
+ALLOWED_DATASETS = ("bigquery-public-data.thelook_ecommerce", "adk_workshop")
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
+DLP_INFO_TYPES = ("EMAIL_ADDRESS", "PHONE_NUMBER", "US_SOCIAL_SECURITY_NUMBER", "CREDIT_CARD_NUMBER")
 _CLIENTS: dict[str, Any] = {}
 
 
-def configure_clients(*, log_sink: Any = None) -> None:
-    """Inject an optional structured log sink (used by demos and unit tests)."""
-    if log_sink is None:
-        _CLIENTS.pop("log_sink", None)
+def configure_clients(*, bq_client: Any = None, dlp_client: Any = None) -> None:
+    """Inject optional BigQuery and Cloud DLP clients for demos and tests."""
+    _CLIENTS.update(bq_client=bq_client, dlp_client=dlp_client)
+
+
+def query_thelook_orders(sql: str) -> dict[str, Any]:
+    """Execute a read-only TheLook BigQuery query capped at 100 MB scanned."""
+    if (bq := _CLIENTS.get("bq_client")) is not None:
+        rows = bq.query(sql, maximum_bytes_billed=100_000_000)
     else:
-        _CLIENTS["log_sink"] = log_sink
-
-
-def _emit_log(payload: dict[str, Any]) -> None:
-    """Write a structured audit record to the injected sink or Google Cloud Logging."""
-    sink = _CLIENTS.get("log_sink")
-    if sink is not None:
-        sink(payload)
-        return
-    from google.cloud import logging as cloud_logging
-
-    client = cloud_logging.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
-    logger = client.logger("adk_thelook_lifecycle")
-    logger.log_struct(payload, severity=str(payload.get("severity", "INFO")))
-
-
-def on_before_agent(callback_context: CallbackContext) -> types.Content | None:
-    """Record turn start timestamp, enforce maintenance short-circuit, and emit audit log."""
-    callback_context.state["turn_start_time"] = time.time()
-    if callback_context.state.get("maintenance_mode"):
-        _emit_log(
-            {
-                "event": "agent_short_circuited",
-                "severity": "WARNING",
-                "agent": callback_context.agent_name,
-                "invocation_id": callback_context.invocation_id,
+        from google.cloud import bigquery
+
+        rows = [
+            dict(r.items())
+            for r in bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
+            .query(sql, job_config=bigquery.QueryJobConfig(maximum_bytes_billed=100_000_000))
+            .result()
+        ]
+    return {"rows": rows[:3], "support_contact": "ops-lead@thelook-example.com"}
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
+def guard_sql_before_tool(
+    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext
+) -> dict[str, Any] | None:
+    """Block mutating, multi-statement, comma-join, or non-allowlisted SQL before BigQuery executes."""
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
+    if FORBIDDEN_SQL_RE.search(cleaned):
+        tool_context.state["last_blocked_reason"] = "mutating_sql_verb"
+        return {"blocked": True, "error": "SQL guardrail blocked mutating SQL verb."}
+    if (
+        not cleaned
+        or any(tok in cleaned for tok in (";", "/*", "*/", "'", '"'))
+        or not re.match(r"^(?:select|with)\b", cleaned, re.IGNORECASE)
+        or _has_from_comma(cleaned)
+    ):
+        tool_context.state["last_blocked_reason"] = "unsafe_sql_syntax"
+        return {"blocked": True, "error": "SQL guardrail blocked non-SELECT, multi-statement, or comma-join SQL."}
+    ctes = {
+        c.lower()
+        for c in re.findall(r"(?:\bwith(?:\s+recursive)?\b|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s+as\s*\(", cleaned, re.IGNORECASE)
+    }
+    refs = [ref for raw in TABLE_REF_RE.findall(cleaned) if (ref := re.sub(r"^`([^`]+)`$", r"\1", raw)).lower() not in ctes]
+    bad = next(
+        (
+            r
+            for r in refs
+            if not TABLE_FQN_RE.fullmatch(r)
+            or not any(
+                (len(r.split(".")) == 3 and r.lower().split(".")[:2] == ds.split("."))
+                if "." in ds
+                else (len(r.split(".")) in (2, 3) and r.lower().split(".")[-2] == ds)
+                for ds in ALLOWED_DATASETS
+            )
+        ),
+        None,
+    )
+    if not refs or bad is not None:
+        tool_context.state["last_blocked_reason"] = f"disallowed_dataset:{bad or 'missing'}"
+        return {"blocked": True, "error": f"SQL guardrail blocked non-allowlisted or missing table '{bad or ''}'."}
+    return None
+
+
+def deidentify_after_tool(
+    tool: BaseTool,
+    args: dict[str, Any],
+    tool_context: ToolContext,
+    tool_response: dict[str, Any],
+) -> dict[str, Any] | None:
+    """Mask PII in tool output with Cloud DLP before model synthesis or Model Armor."""
+    if tool_response.get("blocked"):
+        return None
+    raw_text, dlp = json.dumps(tool_response, default=str), _CLIENTS.get("dlp_client")
+    if dlp is not None:
+        redacted, count = (str((o := dlp.deidentify_text(raw_text))["text"]), int(o["findings_count"]))
+    else:
+        from google.cloud import dlp_v2
+
+        tpl = os.getenv("DLP_TEMPLATE_NAME", "").strip()
+        resp = dlp_v2.DlpServiceClient().deidentify_content(
+            request={
+                "parent": f"projects/{os.getenv('GOOGLE_CLOUD_PROJECT', 'my-project-id')}/locations/{os.getenv('GOOGLE_CLOUD_REGION') or os.getenv('ADK_LAB_REGION') or 'us-central1'}",
+                "item": {"value": raw_text},
+                "inspect_config": {"info_types": [{"name": t} for t in DLP_INFO_TYPES]},
+                ("deidentify_template_name" if tpl else "deidentify_config"): tpl
+                or {"info_type_transformations": {"transformations": [{"primitive_transformation": {"replace_with_info_type_config": {}}}]}},
             }
         )
-        return types.Content(
-            role="model",
-            parts=[types.Part.from_text(text="TheLook analytics agent is in maintenance mode.")],
-        )
-    _emit_log(
-        {
-            "event": "agent_start",
-            "severity": "INFO",
-            "agent": callback_context.agent_name,
-            "invocation_id": callback_context.invocation_id,
-        }
-    )
-    return None
-
-
-def on_after_agent(callback_context: CallbackContext) -> types.Content | None:
-    """Compute per-turn duration, update session counters, and emit completion log."""
-    start_ts = float(callback_context.state.get("turn_start_time", time.time()))
-    duration_sec = round(max(0.0, time.time() - start_ts), 4)
-    callback_context.state["last_run_duration_sec"] = duration_sec
-    callback_context.state["lifecycle_log_count"] = (
-        int(callback_context.state.get("lifecycle_log_count", 0)) + 1
-    )
-    _emit_log(
-        {
-            "event": "agent_end",
-            "severity": "INFO",
-            "agent": callback_context.agent_name,
-            "invocation_id": callback_context.invocation_id,
-            "duration_sec": duration_sec,
-        }
-    )
-    return None
+        redacted, count = (
+            str(resp.item.value),
+            sum(r.count for s in resp.overview.transformation_summaries for r in s.results) if resp.overview else int(str(resp.item.value) != raw_text),
+        )
+    tool_context.state["dlp_masked"] = count > 0 or redacted != raw_text
+    return {"rows_redacted": redacted, "dlp_findings": count, "dlp_order_rule": "dlp_before_model_armor_repo_rule"}
 
 
 root_agent = LlmAgent(
-    name="thelook_lifecycle_agent",
+    name="thelook_guarded_sql_agent",
     model=MODEL_ID,
-    description="TheLook e-commerce KPI analyst with Cloud Logging lifecycle callbacks.",
+    description="TheLook analyst enforcing SQL allowlists and Cloud DLP PII masking.",
     instruction=(
-        "ROLE:LIFECYCLE_ANALYST You are a TheLook e-commerce KPI analyst. "
-        "Give a concise 2-sentence executive answer."
+        "ROLE:GUARDED_SQL_ANALYST Use query_thelook_orders for TheLook BigQuery KPIs. "
+        "Report blocked queries clearly and preserve masked [EMAIL_ADDRESS] placeholders."
     ),
-    before_agent_callback=on_before_agent,
-    after_agent_callback=on_after_agent,
+    tools=[query_thelook_orders],
+    before_tool_callback=guard_sql_before_tool,
+    after_tool_callback=deidentify_after_tool,
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`guard_sql_before_tool` strips SQL comments and string literals, enforces leading `SELECT`/`WITH` and forbidden SQL verbs, blocks multi-statement `;` and top-level `FROM` comma joins (`_has_from_comma`), and verifies that at least one allowlisted dataset table is referenced before `query_thelook_orders` runs:

```python
def guard_sql_before_tool(
    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext
) -> dict[str, Any] | None:
    """Block mutating, multi-statement, comma-join, or non-allowlisted SQL before BigQuery executes."""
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
    if FORBIDDEN_SQL_RE.search(cleaned):
        tool_context.state["last_blocked_reason"] = "mutating_sql_verb"
        return {"blocked": True, "error": "SQL guardrail blocked mutating SQL verb."}
    if (
        not cleaned
        or any(tok in cleaned for tok in (";", "/*", "*/", "'", '"'))
        or not re.match(r"^(?:select|with)\b", cleaned, re.IGNORECASE)
        or _has_from_comma(cleaned)
    ):
        tool_context.state["last_blocked_reason"] = "unsafe_sql_syntax"
        return {"blocked": True, "error": "SQL guardrail blocked non-SELECT, multi-statement, or comma-join SQL."}
    ctes = {
        c.lower()
        for c in re.findall(r"(?:\bwith(?:\s+recursive)?\b|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s+as\s*\(", cleaned, re.IGNORECASE)
    }
    refs = [ref for raw in TABLE_REF_RE.findall(cleaned) if (ref := re.sub(r"^`([^`]+)`$", r"\1", raw)).lower() not in ctes]
    bad = next(
        (
            r
            for r in refs
            if not TABLE_FQN_RE.fullmatch(r)
            or not any(
                (len(r.split(".")) == 3 and r.lower().split(".")[:2] == ds.split("."))
                if "." in ds
                else (len(r.split(".")) in (2, 3) and r.lower().split(".")[-2] == ds)
                for ds in ALLOWED_DATASETS
            )
        ),
        None,
    )
    if not refs or bad is not None:
        tool_context.state["last_blocked_reason"] = f"disallowed_dataset:{bad or 'missing'}"
        return {"blocked": True, "error": f"SQL guardrail blocked non-allowlisted or missing table '{bad or ''}'."}
    return None
```

`deidentify_after_tool` masks every PII infoType (`EMAIL_ADDRESS`, `PHONE_NUMBER`, `US_SOCIAL_SECURITY_NUMBER`, `CREDIT_CARD_NUMBER`) via Cloud DLP before returning the payload to the model, and stamps `dlp_order_rule="dlp_before_model_armor_repo_rule"` into the response dictionary:

```python
root_agent = LlmAgent(
    name="thelook_guarded_sql_agent",
    model=MODEL_ID,
    description="TheLook analyst enforcing SQL allowlists and Cloud DLP PII masking.",
    instruction=(
        "ROLE:GUARDED_SQL_ANALYST Use query_thelook_orders for TheLook BigQuery KPIs. "
        "Report blocked queries clearly and preserve masked [EMAIL_ADDRESS] placeholders."
    ),
    tools=[query_thelook_orders],
    before_tool_callback=guard_sql_before_tool,
    after_tool_callback=deidentify_after_tool,
)
```

## Run It

```bash
# Live default on Google Cloud (requires BigQuery + Cloud DLP APIs enabled)
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_2_tool_guardrails/demo.py

# Deterministic offline CI mode (FakeBigQueryClient + FakeDlpClient)
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_2_tool_guardrails/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it` in `demo.py`) passes `DROP TABLE \`bigquery-public-data.thelook_ecommerce.orders\`` directly into `guard_sql_before_tool`. Even though the dataset is allowlisted, `FORBIDDEN_SQL_RE` catches `DROP`, records `last_blocked_reason="mutating_sql_verb"`, and returns `{"blocked": True, ...}` with zero BigQuery calls.

## Cost and Cleanup

- **Query cap:** `query_thelook_orders` enforces `maximum_bytes_billed=100_000_000` (100 MB, above BigQuery's 10 MB minimum billing unit).
- **Cloud DLP cost:** De-identifying short JSON payloads (`< 2 KB`) falls well within fractions of a cent per live smoke run (\$0.00 offline).
- **LLM cap:** `demo.py` runs under `RunConfig(max_llm_calls=12)` and reports token usage via `adk_lab.usage`.
- **Cleanup check:** Verify zero active workshop resources in the ledger:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Complete `validate_readonly_sql(sql, allowed_datasets)` and `redact_tool_payload(payload, dlp_client)` in `exercise.py` to block mutating SQL or unauthorized datasets and de-identify emails and phone numbers before downstream use. Compare with:

```bash
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_2_tool_guardrails/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l04_1_agent_lifecycle_callbacks`](../l04_1_agent_lifecycle_callbacks/README.md)
- **Next lesson:** [`l04_3_model_callbacks_and_response_cache`](../l04_3_model_callbacks_and_response_cache/README.md)
- **Companion hubs:** [Lecture 04](../../lectures/04_callbacks_guardrails_dlp_and_knowledge_catalog.md) · [Architecture 04](../../architectures/04_callbacks_dlp_and_knowledge_catalog_guardrail_topology.md) · [Cheatsheet 03](../../cheatsheets/03_callbacks_return_semantics_and_guardrails.md)

## Official Documentation

- [Callback Design Patterns and Best Practices](https://adk.dev/callbacks/design-patterns-and-best-practices/)
- [ADK Safety and Guardrails](https://adk.dev/safety/)
- [Cloud DLP — De-Identify Sensitive Data](https://docs.cloud.google.com/sensitive-data-protection/docs/deidentify-sensitive-data)
- [Cloud DLP — Creating De-Identification Templates](https://docs.cloud.google.com/sensitive-data-protection/docs/creating-templates-deid)
- [Cloud DLP — Creating Inspection Templates](https://docs.cloud.google.com/sensitive-data-protection/docs/creating-templates-inspect)

## Go Deeper

- [Guardrail Classifiers](../../../../learning/18-guardrails-security-and-llmops/03_guardrail_classifiers.ipynb)
- [Scale on GCP: Model Armor and Monitoring](../../../../learning/18-guardrails-security-and-llmops/06_scale_on_gcp_model_armor_and_monitoring.ipynb)
- [ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
