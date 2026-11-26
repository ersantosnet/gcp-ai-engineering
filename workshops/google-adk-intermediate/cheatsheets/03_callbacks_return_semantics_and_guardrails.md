# Cheatsheet 03: Callbacks, Return Semantics, and Guardrails (ADK `2.15.0`)

Reference matrix for all eight `LlmAgent` lifecycle, model, and tool callbacks, short-circuit return contracts, Knowledge Catalog metadata gates, Cloud DLP redaction, local response caching, structured Cloud Logging, and `EventActions` in Module M04.

- **Companion material:** [Lecture 04](../lectures/04_callbacks_guardrails_dlp_and_knowledge_catalog.md) | [Architecture 04](../architectures/04_callbacks_dlp_and_knowledge_catalog_guardrail_topology.md) | [Cheatsheets Index](./README.md)

> [!IMPORTANT]
> **Repository Architecture Rule (DLP-Before-Model-Armor):** This repository runs **Cloud DLP PII de-identification in `after_tool_callback` BEFORE downstream Model Armor screening or LLM synthesis**, so raw emails, phones, SSNs, and card numbers are redacted before safety classification or logging. This ordering is an explicit **repository engineering standard**, not a vendor requirement of the Model Armor API.

## All Eight `LlmAgent` Callback Signatures and Return Contracts

Every callback attribute on `LlmAgent` accepts either a single callable or a `list[Callable]` (sync or `async`), executed in registration order until a hook returns a non-`None` short-circuit value.

| Callback Hook | Verified Signature | Return `None` | Return Non-`None` (Short-Circuit) |
| :--- | :--- | :--- | :--- |
| `before_agent_callback` | `(callback_context: Context) -> types.Content \| None` | Run the agent normally | Skip agent execution and emit the returned `Content` |
| `after_agent_callback` | `(callback_context: Context) -> types.Content \| None` | Keep agent's produced output | Append or override final agent output with returned `Content` |
| `before_model_callback` | `(callback_context: Context, llm_request: LlmRequest) -> LlmResponse \| None` | Call the Gemini model | Skip LLM network call and return the `LlmResponse` directly (local cache / prompt block) |
| `after_model_callback` | `(callback_context: Context, llm_response: LlmResponse) -> LlmResponse \| None` | Keep model response as-is | Replace model output with sanitized or modified `LlmResponse` |
| `on_model_error_callback` | `(callback_context: Context, llm_request: LlmRequest, error: Exception) -> LlmResponse \| None` | Propagate model exception | Recover gracefully by returning a fallback `LlmResponse` |
| `before_tool_callback` | `(tool: BaseTool, args: dict[str, Any], tool_context: Context) -> dict[str, Any] \| None` | Execute the tool | Skip tool execution and pass returned `dict` back to the LLM as tool output |
| `after_tool_callback` | `(tool: BaseTool, args: dict[str, Any], tool_context: Context, tool_response: dict[str, Any]) -> dict[str, Any] \| None` | Pass original tool result | Replace tool result with de-identified or filtered `dict` |
| `on_tool_error_callback` | `(tool: BaseTool, args: dict[str, Any], tool_context: Context, error: Exception) -> dict[str, Any] \| None` | Propagate tool exception | Recover by returning a structured error `dict` for the model |

## Recipe 1: Knowledge Catalog Sensitivity Pre-Check (`before_tool_callback`)

Public BigQuery datasets (`bigquery-public-data.thelook_ecommerce`) cannot hold project-owned aspects, so `infra/bootstrap.py` copies two 500-row slices into `adk_workshop` (`thelook_orders_copy` tagged `INTERNAL`; `thelook_users_copy` tagged `RESTRICTED_PII`, 7-day table expiration) with the `adk-data-sensitivity` Knowledge Catalog aspect type (`location = "global"`).

```python
from collections.abc import Mapping
from typing import Any
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext

APPROVED_LEVELS = frozenset({"PUBLIC", "INTERNAL"})


def is_table_sensitive(aspects: Mapping[str, Any]) -> bool:
    """Fail closed unless aspects explicitly approve PUBLIC or INTERNAL with no PII."""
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


def enforce_catalog_sensitivity(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: ToolContext,
) -> dict[str, Any] | None:
    table_fqn = str(args.get("table_fqn", ""))
    aspects = fetch_knowledge_catalog_aspects(table_fqn)
    tool_context.state["last_catalog_aspects"] = aspects
    if is_table_sensitive(aspects):
        tool_context.state["catalog_blocked"] = True
        return {
            "blocked": True,
            "error": f"Knowledge Catalog blocked access to sensitive table '{table_fqn}'.",
        }
    return None
```

## Recipe 2: Read-Only SQL Allowlist + Cloud DLP De-Identification

Combine `before_tool_callback` (blocks mutating verbs and foreign datasets before BigQuery executes) with `after_tool_callback` (runs Cloud DLP template `adk-thelook-pii-deid` using `replace_with_info_type_config` so raw PII becomes `[EMAIL_ADDRESS]` before synthesis).

```python
import re
from typing import Any
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext

ALLOWED_DATASETS = ("bigquery-public-data.thelook_ecommerce", "adk_workshop")
FORBIDDEN_VERBS_RE = re.compile(
    r"\b(insert|update|delete|drop|truncate|merge|alter|create)\b", re.IGNORECASE
)


def guard_sql_before_tool(
    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext
) -> dict[str, Any] | None:
    sql = str(args.get("sql", ""))
    if FORBIDDEN_VERBS_RE.search(sql) or not any(ds in sql for ds in ALLOWED_DATASETS):
        tool_context.state["last_blocked_reason"] = "sql_policy_violation"
        return {"blocked": True, "error": "Only read-only queries on allowlisted datasets are permitted."}
    return None


def deidentify_after_tool(
    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext, tool_response: dict[str, Any]
) -> dict[str, Any] | None:
    redacted_text, findings_count = run_cloud_dlp_deidentify(str(tool_response))
    if findings_count > 0:
        tool_context.state["dlp_masked"] = True
    return {
        "rows_redacted": redacted_text,
        "dlp_findings": findings_count,
        "dlp_order_rule": "dlp_before_model_armor_repo_rule",
    }
```

## Recipe 3: Local Response Cache vs. Vertex AI Context Caching

Do not conflate a client-side `before_model_callback` response cache (`l04_3`) with server-side Vertex AI explicit context caching (`ContextCacheConfig`, covered in `google-adk-advanced`).

| Dimension | Local `before_model_callback` Cache (`l04_3`) | Vertex AI Context Caching (Advanced `l03_1`) |
| :--- | :--- | :--- |
| **Where it executes** | In-process inside `before_model_callback` | Vertex AI serving infrastructure (KV-cache prefix) |
| **Model tokens billed** | `0` tokens on hit (`LlmResponse` returned directly) | `90%` input token discount on cached prefix tokens |
| **Best suited for** | Deterministic FAQ / SLA answers, health checks, exact repeat queries | Long shared system prompts, schema catalogs, and multi-turn docs |
| **Offline `ScriptedLlm` telemetry** | `local_cache_hits` increments; LLM call skipped | `cached_content_token_count == 0` offline (zero fake cache tokens) |

## Recipe 4: Structured Cloud Logging and Trace Privacy

Keep `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` in `.env` so raw prompts and tool rows are never exported to Cloud Trace spans. Emit explicit, sanitized structured dictionaries via `google.cloud.logging.Client().logger("adk_thelook_lifecycle").log_struct(...)` containing `event`, `agent`, `invocation_id`, `duration_sec`, and `severity`.

## `EventActions` Quick Reference (`l04_4`)

| `tool_context.actions` / `EventActions` Field | Type | Runtime Effect in ADK `2.15.0` |
| :--- | :--- | :--- |
| `skip_summarization` | `bool` | Stops the turn immediately after `FunctionResponse` (1 LLM turn total; `extract_final_text()` is `""` on that turn because no text synthesis ran). |
| `state_delta` | `dict[str, Any]` | Populated automatically when mutating `tool_context.state[k] = v`; committed atomically to session state. |
| `escalate` | `bool` | Exits a legacy `LoopAgent` (used by `exit_loop`). **Ignored inside ADK 2.15 `Workflow` graphs** (use `Event(route=...)` instead). |
| `transfer_to_agent` / `transfer_reason` | `str \| None` | Hands conversational control to a named peer or sub-agent. |
| `route` | `bool \| int \| str \| None` | Selects the outgoing edge on a `Workflow` `RoutingMap`. |
| `requested_tool_confirmations` | `dict[str, ToolConfirmation]` | Populated when a `FunctionTool(require_confirmation=...)` pauses execution. |

## Callback Chaining Order and Non-Deprecated BigQuery Imports

When passing a list of callbacks (for example `before_tool_callback=[enforce_catalog_sensitivity, guard_sql_before_tool]`), ADK invokes callbacks strictly left to right and halts on the first non-`None` return value. Put cheap local checks and Knowledge Catalog metadata gates before network-bound data queries so sensitive tables are blocked in milliseconds.

Always import `BigQueryToolset` from `google.adk.integrations.bigquery` (never deprecated `google.adk.tools.bigquery`) and enforce both `WriteMode.BLOCKED` and `maximum_bytes_billed >= 10_485_760`:

```python
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode

bq_toolset = BigQueryToolset(
    bigquery_tool_config=BigQueryToolConfig(
        write_mode=WriteMode.BLOCKED,
        maximum_bytes_billed=100_000_000,
    )
)
```

## Official Documentation

- [ADK Callbacks Overview](https://adk.dev/callbacks/)
- [Types of Callbacks](https://adk.dev/callbacks/types-of-callbacks/)
- [Callback Design Patterns and Best Practices](https://adk.dev/callbacks/design-patterns-and-best-practices/)
- [ADK Observability and Logging](https://adk.dev/observability/logging/)
- [De-Identifying Sensitive Data with Cloud DLP](https://docs.cloud.google.com/sensitive-data-protection/docs/deidentify-sensitive-data)
- [Knowledge Catalog Metadata Overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
