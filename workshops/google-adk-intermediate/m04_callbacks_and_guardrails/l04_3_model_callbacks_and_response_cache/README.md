# Lesson l04_3: Model Callbacks, Local Response Cache, and Usage Telemetry

> **Estimated time:** 25 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Vertex AI

## Why This Matters

Analytics portals receive repetitive SLA, glossary, and health-check questions alongside accidental 50 KB copy-pasted CSV dumps that blow token budgets in a single turn. Intercepting model traffic with `before_model_callback` lets you short-circuit exact FAQ hits at zero token cost and reject oversized prompts locally, while `after_model_callback` captures real `usage_metadata` token counts without relying on fabricated metrics.

## Learning Objectives

1. Short-circuit exact-match queries inside `before_model_callback` by returning an `LlmResponse` directly with zero Gemini tokens billed.
2. Enforce a deterministic prompt character cap (`MAX_PROMPT_CHARS`) before sending bytes to Vertex AI.
3. Capture real `usage_metadata` (`prompt_token_count`, `candidates_token_count`, `cached_content_token_count`) inside `after_model_callback`.
4. Distinguish client-side **local response caching** (`before_model_callback`) from server-side **Vertex AI explicit context caching** (`ContextCacheConfig` in `google-adk-advanced`).

## 🧠 Intuition First

### Local Response Cache vs. Vertex AI Context Caching

- **What it does:** `before_model_callback` inspects `LlmRequest` right before ADK calls Gemini. Returning an `LlmResponse` skips the network round-trip; returning `None` lets the request hit Vertex AI and then passes the reply through `after_model_callback`.
- **Why you care:** Client-side caching eliminates 100% of LLM tokens for exact repeated prompts (SLA questions, health probes), while Vertex AI Context Caching (covered in `google-adk-advanced` `l03_1`) caches large shared *prefixes* server-side so novel user questions still get fresh reasoning at reduced input-token cost.
- **Knob to turn:** Adjust `MAX_PROMPT_CHARS` and populate `LOCAL_RESPONSE_CACHE` (or back it with Redis/Memorystore) for high-frequency static lookups.
- **Python intuition:**

```python
# illustrative
effective_cost = (1 - hit_rate) * per_miss_cost_usd
# At 35% FAQ hit rate, 1,000 turns cost only 650 Gemini calls.
```

- **Worked example:** Comparing both caching mechanisms side by side for TheLook analytics traffic:

| Mechanism | Where It Runs | What Is Cached | Token Billing on Hit | Best For |
| :--- | :--- | :--- | :--- | :--- |
| Local Response Cache (`before_model_callback`) | Client process / Redis | Complete final answer for exact/semantic match | `0` prompt, `0` output (`cached_content_token_count = 0`) | SLA rules, static glossaries, health checks |
| Vertex AI Context Caching (`ContextCacheConfig`) | Vertex AI server KV-cache | Large shared system prompt / schema prefix | Discounted cached input tokens + normal output tokens | Novel SQL questions sharing huge table schemas |

- **Go deeper:** Review [ADK Context Caching Demo](../../../../demos/adk-context-caching/README.md) and [Memory and State](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb).

## Architecture

```mermaid
flowchart LR
    U["User Prompt"] --> BM["cache_and_guard_before_model<br/>before_model_callback"]
    BM -->|"len > 2000"| BLK["Return LlmResponse<br/>Prompt Blocked (0 tokens)"]
    BM -->|"Exact Cache Hit"| HIT["Return LlmResponse<br/>Local Cache Hit (0 tokens)"]
    BM -->|"Cache Miss"| LLM["Gemini 3.8 Flash<br/>Vertex AI"]
    LLM --> AM["record_usage_after_model<br/>after_model_callback"]
    AM --> ST["Session State<br/>last_token_metrics"]
    HIT --> OUT["Final Response"]
    BLK --> OUT
    ST --> OUT
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m04_callbacks_and_guardrails/l04_2_tool_guardrails/agent.py
+++ m04_callbacks_and_guardrails/l04_3_model_callbacks_and_response_cache/agent.py
@@ -1,207 +1,96 @@
-"""Lesson l04_2: Read-only SQL before_tool_callback and Cloud DLP after_tool_callback.
-
-Repository Rule: This repository runs Cloud DLP de-identification BEFORE Regional
-Model Armor prompt/response screening so raw PII is masked before safety
-classification or downstream logging. This ordering is a repository engineering
-standard, not a requirement of official Model Armor documentation.
-"""
+"""Lesson l04_3: Model callbacks with client-side response cache, prompt cap, and usage telemetry."""
 
 from __future__ import annotations
 
-import json
 import os
-import re
 from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.tools.base_tool import BaseTool
-from google.adk.tools.tool_context import ToolContext
+from google.adk.agents.callback_context import CallbackContext
+from google.adk.models.llm_request import LlmRequest
+from google.adk.models.llm_response import LlmResponse
+from google.genai import types
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-ALLOWED_DATASETS = ("bigquery-public-data.thelook_ecommerce", "adk_workshop")
-FORBIDDEN_SQL_RE = re.compile(
-    r"\b(?:insert|update|delete|drop|truncate|merge|alter|create|export|load|call|execute|grant|revoke|begin|declare|set)\b",
-    re.IGNORECASE,
-)
-TABLE_REF_RE = re.compile(
-    r"\b(?:from|join)(?:[\s\x08(]+(?![\s\x08(])|(?=`))(?!select\b|with\b)"
-    r"((?:`[^`]*`|[^\s\x08,;().`]+)(?:[\s\x08]*\.[\s\x08]*(?:`[^`]*`|[^\s\x08,;().`]+))*(?:[\s\x08]*\()?)",
-    re.IGNORECASE,
-)
-TABLE_FQN_RE = re.compile(r"^[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+){1,2}$")
-DLP_INFO_TYPES = ("EMAIL_ADDRESS", "PHONE_NUMBER", "US_SOCIAL_SECURITY_NUMBER", "CREDIT_CARD_NUMBER")
-_CLIENTS: dict[str, Any] = {}
+MAX_PROMPT_CHARS = 2000
+LOCAL_RESPONSE_CACHE: dict[str, str] = {
+    "thelook sla": (
+        "TheLook Analytics SLA: maximum_bytes_billed <= 100 MB per query and zero raw PII."
+    ),
+    "health check": (
+        "TheLook analyst model callback layer is healthy (local cache hit, 0 tokens billed)."
+    ),
+}
 
 
-def configure_clients(*, bq_client: Any = None, dlp_client: Any = None) -> None:
-    """Inject optional BigQuery and Cloud DLP clients for demos and tests."""
-    _CLIENTS.update(bq_client=bq_client, dlp_client=dlp_client)
+def _latest_user_text(llm_request: LlmRequest) -> str:
+    """Extract the most recent user text message from `llm_request.contents`."""
+    for content in reversed(llm_request.contents or []):
+        if content.role != "user":
+            continue
+        chunks = [str(p.text) for p in (content.parts or []) if getattr(p, "text", None)]
+        if chunks:
+            return " ".join(chunks).strip()
+    return ""
 
 
-def query_thelook_orders(sql: str) -> dict[str, Any]:
-    """Execute a read-only TheLook BigQuery query capped at 100 MB scanned."""
-    if (bq := _CLIENTS.get("bq_client")) is not None:
-        rows = bq.query(sql, maximum_bytes_billed=100_000_000)
-    else:
-        from google.cloud import bigquery
-
-        rows = [
-            dict(r.items())
-            for r in bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
-            .query(sql, job_config=bigquery.QueryJobConfig(maximum_bytes_billed=100_000_000))
-            .result()
-        ]
-    return {"rows": rows[:3], "support_contact": "ops-lead@thelook-example.com"}
-
-
-def _has_from_comma(cleaned: str) -> bool:
-    """Return True when any FROM clause contains a top-level comma join or unbalanced delimiters."""
-    cur, parts, depth = (
-        re.sub(
-            r"(?<![A-Za-z0-9_.])\d+\.(?!\d)|(?:[.<@]\s*|\bas\s+)[a-zA-Z_][a-zA-Z0-9_]*",
-            " _ ",
-            re.sub(r"`[^`]*`", " _ ", cleaned),
-            flags=re.IGNORECASE,
-        ),
-        [],
-        0,
+def cache_and_guard_before_model(
+    callback_context: CallbackContext, llm_request: LlmRequest
+) -> LlmResponse | None:
+    """Block oversized prompts and serve exact local cache hits before calling Gemini."""
+    prompt_text = _latest_user_text(llm_request)
+    if len(prompt_text) > MAX_PROMPT_CHARS:
+        callback_context.state["prompt_blocked"] = True
+        return LlmResponse(
+            content=types.Content(
+                role="model",
+                parts=[
+                    types.Part.from_text(
+                        text=(
+                            f"Prompt blocked locally: {len(prompt_text)} chars exceeds "
+                            f"MAX_PROMPT_CHARS ({MAX_PROMPT_CHARS})."
+                        )
+                    )
+                ],
+            )
+        )
+    normalized = prompt_text.lower()
+    if normalized in LOCAL_RESPONSE_CACHE:
+        callback_context.state["local_cache_hits"] = (
+            int(callback_context.state.get("local_cache_hits", 0)) + 1
+        )
+        return LlmResponse(
+            content=types.Content(
+                role="model",
+                parts=[types.Part.from_text(text=LOCAL_RESPONSE_CACHE[normalized])],
+            )
+        )
+    callback_context.state["local_cache_misses"] = (
+        int(callback_context.state.get("local_cache_misses", 0)) + 1
     )
-    while ("(" in cur or "[" in cur) and depth < 64 and (
-        nxt := re.sub(
-            r"(\b(?:from|join)[\s(]*)?\(([^()\[\]]*)\)|\[([^\[\]()]*)\]",
-            lambda m: (
-                f"{m.group(1)} {m.group(2)} "
-                if m.group(2) is not None
-                and m.group(1)
-                and not re.search(r"^\s*(?:select|with)\b|\b(?:union|intersect|except)\b", m.group(2), re.IGNORECASE)
-                else (parts.append(m.group(2) if m.group(2) is not None else m.group(3)), f"{m.group(1) or ''} _ ")[1]
-            ),
-            cur,
-            flags=re.IGNORECASE,
-        )
-    ) != cur:
-        cur, depth = nxt, depth + 1
-    return any(ch in cur for ch in ("`", "(", ")", "[", "]")) or any(
-        "," in m.group(1)
-        for p in (*parts, cur)
-        for m in re.finditer(
-            r"\bfrom\b([\s\S]*?)(?=\b(?:where|group\s+by|having|qualify|window|order\s+by|limit|union|intersect|except)\b|$)",
-            p,
-            re.IGNORECASE,
-        )
-    )
-
-
-def guard_sql_before_tool(
-    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext
-) -> dict[str, Any] | None:
-    """Block mutating, multi-statement, comma-join, or non-allowlisted SQL before BigQuery executes."""
-    cleaned = re.sub(
-        r";\s*$",
-        "",
-        re.sub(
-            r"`[^`\r\n]*`|/\*[\s\S]*?(?:\*/|$)|--[^\r\n]*|#[^\r\n]*"
-            r"|(?i:\b(?:rb|br|r))(?:"
-            r"'''(?:(?!''')[\s\S])*(?:(''')|$)|"
-            r'"""(?:(?!""")[\s\S])*(?:(""")|$)|'
-            r"'(?!'')[^'\r\n]*(?:(')|[\r\n]|$)|"
-            r'"(?!"")[^"\r\n]*(?:(")|[\r\n]|$)'
-            r")|"
-            r"'''(?:\\[\s\S]|'(?!'')|[^'\\])*(?:(''')|\\|$)|"
-            r'"""(?:\\[\s\S]|"(?!"")|[^"\\])*(?:(""")|\\|$)|'
-            r"'(?!'')(?:\\[^\r\n]|[^'\\\r\n])*(?:(')|\\|[\r\n]|$)|"
-            r'"(?!"")(?:\\[^\r\n]|[^"\\\r\n])*(?:(")|\\|[\r\n]|$)|\x08',
-            lambda m: (
-                ";;"
-                if (m.group(0)[0] == "`" and "\\" in m.group(0))
-                or (m.group(0).startswith("/*") and not (m.group(0).endswith("*/") and len(m.group(0)) >= 4))
-                or (
-                    m.group(0)[0] not in ("`", "/", "-", "#", "\x08")
-                    and (not any(m.groups()) or (m.group(0)[0] in "rRbB" and ("\\'" in m.group(0) or '\\"' in m.group(0))))
-                )
-                else (m.group(0) if m.group(0)[0] == "`" else " ")
-            ),
-            str(args.get("sql", "")),
-        ).strip(),
-    ).strip()
-    if FORBIDDEN_SQL_RE.search(cleaned):
-        tool_context.state["last_blocked_reason"] = "mutating_sql_verb"
-        return {"blocked": True, "error": "SQL guardrail blocked mutating SQL verb."}
-    if (
-        not cleaned
-        or any(tok in cleaned for tok in (";", "/*", "*/", "'", '"'))
-        or not re.match(r"^(?:select|with)\b", cleaned, re.IGNORECASE)
-        or _has_from_comma(cleaned)
-    ):
-        tool_context.state["last_blocked_reason"] = "unsafe_sql_syntax"
-        return {"blocked": True, "error": "SQL guardrail blocked non-SELECT, multi-statement, or comma-join SQL."}
-    ctes = {
-        c.lower()
-        for c in re.findall(r"(?:\bwith(?:\s+recursive)?\b|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s+as\s*\(", cleaned, re.IGNORECASE)
-    }
-    refs = [ref for raw in TABLE_REF_RE.findall(cleaned) if (ref := re.sub(r"^`([^`]+)`$", r"\1", raw)).lower() not in ctes]
-    bad = next(
-        (
-            r
-            for r in refs
-            if not TABLE_FQN_RE.fullmatch(r)
-            or not any(
-                (len(r.split(".")) == 3 and r.lower().split(".")[:2] == ds.split("."))
-                if "." in ds
-                else (len(r.split(".")) in (2, 3) and r.lower().split(".")[-2] == ds)
-                for ds in ALLOWED_DATASETS
-            )
-        ),
-        None,
-    )
-    if not refs or bad is not None:
-        tool_context.state["last_blocked_reason"] = f"disallowed_dataset:{bad or 'missing'}"
-        return {"blocked": True, "error": f"SQL guardrail blocked non-allowlisted or missing table '{bad or ''}'."}
     return None
 
 
-def deidentify_after_tool(
-    tool: BaseTool,
-    args: dict[str, Any],
-    tool_context: ToolContext,
-    tool_response: dict[str, Any],
-) -> dict[str, Any] | None:
-    """Mask PII in tool output with Cloud DLP before model synthesis or Model Armor."""
-    if tool_response.get("blocked"):
-        return None
-    raw_text, dlp = json.dumps(tool_response, default=str), _CLIENTS.get("dlp_client")
-    if dlp is not None:
-        redacted, count = (str((o := dlp.deidentify_text(raw_text))["text"]), int(o["findings_count"]))
-    else:
-        from google.cloud import dlp_v2
-
-        tpl = os.getenv("DLP_TEMPLATE_NAME", "").strip()
-        resp = dlp_v2.DlpServiceClient().deidentify_content(
-            request={
-                "parent": f"projects/{os.getenv('GOOGLE_CLOUD_PROJECT', 'my-project-id')}/locations/{os.getenv('GOOGLE_CLOUD_REGION') or os.getenv('ADK_LAB_REGION') or 'us-central1'}",
-                "item": {"value": raw_text},
-                "inspect_config": {"info_types": [{"name": t} for t in DLP_INFO_TYPES]},
-                ("deidentify_template_name" if tpl else "deidentify_config"): tpl
-                or {"info_type_transformations": {"transformations": [{"primitive_transformation": {"replace_with_info_type_config": {}}}]}},
-            }
-        )
-        redacted, count = (
-            str(resp.item.value),
-            sum(r.count for s in resp.overview.transformation_summaries for r in s.results) if resp.overview else int(str(resp.item.value) != raw_text),
-        )
-    tool_context.state["dlp_masked"] = count > 0 or redacted != raw_text
-    return {"rows_redacted": redacted, "dlp_findings": count, "dlp_order_rule": "dlp_before_model_armor_repo_rule"}
+def record_usage_after_model(
+    callback_context: CallbackContext, llm_response: LlmResponse
+) -> LlmResponse | None:
+    """Record real token counts from `llm_response.usage_metadata` into session state."""
+    usage: Any = getattr(llm_response, "usage_metadata", None)
+    callback_context.state["last_token_metrics"] = {
+        "prompt_token_count": int(getattr(usage, "prompt_token_count", 0) or 0),
+        "candidates_token_count": int(getattr(usage, "candidates_token_count", 0) or 0),
+        "cached_content_token_count": int(getattr(usage, "cached_content_token_count", 0) or 0),
+    }
+    return None
 
 
 root_agent = LlmAgent(
-    name="thelook_guarded_sql_agent",
+    name="thelook_model_callback_agent",
     model=MODEL_ID,
-    description="TheLook analyst enforcing SQL allowlists and Cloud DLP PII masking.",
+    description="TheLook analyst with local response cache, prompt cap, and token telemetry.",
     instruction=(
-        "ROLE:GUARDED_SQL_ANALYST Use query_thelook_orders for TheLook BigQuery KPIs. "
-        "Report blocked queries clearly and preserve masked [EMAIL_ADDRESS] placeholders."
+        "ROLE:MODEL_CB_ANALYST Answer TheLook e-commerce KPI questions concisely in two sentences."
     ),
-    tools=[query_thelook_orders],
-    before_tool_callback=guard_sql_before_tool,
-    after_tool_callback=deidentify_after_tool,
+    before_model_callback=cache_and_guard_before_model,
+    after_model_callback=record_usage_after_model,
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`cache_and_guard_before_model` enforces `MAX_PROMPT_CHARS` first and checks `LOCAL_RESPONSE_CACHE` second so oversized payloads never reach the model:

```python
def cache_and_guard_before_model(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> LlmResponse | None:
    """Block oversized prompts and serve exact local cache hits before calling Gemini."""
    prompt_text = _latest_user_text(llm_request)
    if len(prompt_text) > MAX_PROMPT_CHARS:
        callback_context.state["prompt_blocked"] = True
        return LlmResponse(
            content=types.Content(
                role="model",
                parts=[
                    types.Part.from_text(
                        text=(
                            f"Prompt blocked locally: {len(prompt_text)} chars exceeds "
                            f"MAX_PROMPT_CHARS ({MAX_PROMPT_CHARS})."
                        )
                    )
                ],
            )
        )
    normalized = prompt_text.lower()
    if normalized in LOCAL_RESPONSE_CACHE:
        callback_context.state["local_cache_hits"] = (
            int(callback_context.state.get("local_cache_hits", 0)) + 1
        )
        return LlmResponse(
            content=types.Content(
                role="model",
                parts=[types.Part.from_text(text=LOCAL_RESPONSE_CACHE[normalized])],
            )
        )
    callback_context.state["local_cache_misses"] = (
        int(callback_context.state.get("local_cache_misses", 0)) + 1
    )
    return None
```

On every cache miss, `record_usage_after_model` stores real `usage_metadata` counts (note that offline `ScriptedLlm` reports `cached_content_token_count=0` with zero fabricated cache hits):

```python
def record_usage_after_model(
    callback_context: CallbackContext, llm_response: LlmResponse
) -> LlmResponse | None:
    """Record real token counts from `llm_response.usage_metadata` into session state."""
    usage: Any = getattr(llm_response, "usage_metadata", None)
    callback_context.state["last_token_metrics"] = {
        "prompt_token_count": int(getattr(usage, "prompt_token_count", 0) or 0),
        "candidates_token_count": int(getattr(usage, "candidates_token_count", 0) or 0),
        "cached_content_token_count": int(getattr(usage, "cached_content_token_count", 0) or 0),
    }
    return None
```

## Run It

```bash
# Live default on Google Cloud (1 local cache hit + 1 live Vertex AI call)
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_3_model_callbacks_and_response_cache/demo.py

# Deterministic offline CI mode (proves Turn 1 skips ScriptedLlm completely)
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_3_model_callbacks_and_response_cache/demo.py --offline

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it` in `demo.py`) sends a synthetic prompt larger than `MAX_PROMPT_CHARS` (2,000 characters). `cache_and_guard_before_model` detects the length violation locally, sets `state["prompt_blocked"] = True`, and returns a deterministic refusal `LlmResponse` without calling Vertex AI.

## Cost and Cleanup

- **Zero-token hits:** Prompt 1 (`"thelook sla"`) consumes `0` tokens in both live and offline runs; only Prompt 2 calls Gemini under `RunConfig(max_llm_calls=12)`.
- **No fabricated cache credits:** `after_model_callback` records the exact `cached_content_token_count` returned by the model (`0` when Vertex AI explicit context caching is not configured).
- **Cleanup check:** Confirm zero active ledger entries:

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `build_local_cache_callback(cache, max_chars=1000)` to enforce a prompt length cap and exact-match local cache counters. Validate with:

```bash
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_3_model_callbacks_and_response_cache/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l04_2_tool_guardrails`](../l04_2_tool_guardrails/README.md)
- **Next lesson:** [`l04_4_event_actions_and_state_deltas`](../l04_4_event_actions_and_state_deltas/README.md)
- **Companion hubs:** [Lecture 04](../../lectures/04_callbacks_guardrails_dlp_and_knowledge_catalog.md) · [Architecture 04](../../architectures/04_callbacks_dlp_and_knowledge_catalog_guardrail_topology.md) · [Cheatsheet 03](../../cheatsheets/03_callbacks_return_semantics_and_guardrails.md)

## Official Documentation

- [ADK Callbacks Overview](https://adk.dev/callbacks/)
- [Types of Callbacks](https://adk.dev/callbacks/types-of-callbacks/)
- [Callback Design Patterns and Best Practices](https://adk.dev/callbacks/design-patterns-and-best-practices/)
- [ADK RunConfig Reference](https://adk.dev/runtime/runconfig/)

## Go Deeper

- [Memory and State](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb)
- [ADK Context Caching Demo](../../../../demos/adk-context-caching/README.md)
- [ADK Model Routing Demo](../../../../demos/adk-model-routing/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
