# ⚡ Lesson: Context Caching & Event Compaction (`ContextCacheConfig` & `EventsCompactionConfig`)

> ⏱️ **Estimated Time:** 30 mins | 📊 **Level:** Advanced | 💰 **Cost:** Free Tier / Vertex AI

> [!NOTE]
> **Experimental ADK 2.x APIs (`@experimental`):** Both `ContextCacheConfig` and `EventsCompactionConfig` carry ADK's `@experimental` decorator in `google-adk 2.x`.

## 💡 Why This Matters

Long-running multi-turn agents accumulate huge token costs and latency from two sources:
1. **Repeated Static Prefixes:** Large system instructions, policy handbooks, and tool schemas sent on every turn.
2. **Unbounded Event History:** Hundreds of prior user/model/tool events re-sent on every invocation.

ADK's `App` container solves both via **`ContextCacheConfig`** (caching static prefixes starting on Turn 2 when the prefix is $\ge 4,096$ tokens on Gemini 3, saving up to 90% on cached input tokens) and **`EventsCompactionConfig`** (periodically summarizing older invocations while preserving recent `overlap_size` turns verbatim).

## 🎯 Learning Objectives

1. **Configure `ContextCacheConfig` on `App`:** Set `cache_intervals`, `ttl_seconds`, and `min_tokens=4096` and understand why caching starts on Turn 2+.
2. **Configure `EventsCompactionConfig` on `App`:** Bound multi-turn conversation history with `compaction_interval` and `overlap_size`.
3. **Inspect `cached_content_token_count`:** Verify cache hits via `event.usage_metadata.cached_content_token_count` across multi-turn executions.

## 🌟 Architecture & Flow

```mermaid
sequenceDiagram
    autonumber
    participant User
    participant App as ADK App (ContextCacheConfig + EventsCompactionConfig)
    participant Cache as Gemini Context Cache (>= 4,096 tokens)
    participant LLM as Gemini 3.8 Flash

    User->>App: Turn 1 Query
    App->>Cache: Create CachedContent for 4,096+ token System Prefix
    App->>LLM: Generate Content (Turn 1)
    LLM-->>User: Response 1

    User->>App: Turn 2 Query
    App->>LLM: Reuse Cached Prefix (cached_content_token_count = 4096)
    LLM-->>User: Response 2 (Up to 90% Cached Token Discount)

    User->>App: Turn 3 Query (Reaches compaction_interval=3)
    App->>App: Compact older invocations (keep overlap_size=1)
    LLM-->>User: Response 3
```

## 🚀 How to Run

```bash
cd workshops/google-adk-advanced/context_00_caching_and_compaction
uv run python agent_noweb.py --offline
```

## 📚 Official Documentation & References

- [Google ADK Context Caching](https://adk.dev/context/caching/)
- [Google ADK Context Compaction](https://adk.dev/context/compaction/)
- [Production Demo: `demos/adk-context-caching/`](../../../demos/adk-context-caching/README.md)
