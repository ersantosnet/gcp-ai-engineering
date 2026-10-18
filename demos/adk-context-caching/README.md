# ⚡ Google ADK Context Caching Demo — Implicit vs. Explicit Caching (`demos/adk-context-caching`)

> **Tags:** `#cost-optimization` `#adk-cost-reduction` `#token-savings` `#latency-optimization` `#context-caching` `#ttft-reduction` `#google-adk`  
> *"Avoid re-processing repeated tokens (system instructions, reference docs, long conversations) on every API call."*

This demo implements and benchmarks **Implicit Context Caching** (`90%` discount on cached tokens, enabled by default) and **Explicit Context Caching** (`60 min` / `3600s` default TTL, `90%` discount on Gemini 2.5+) in **Google Agent Development Kit (ADK)** using a self-contained **`~7,450`-token synthetic Enterprise Architecture & Security Reference Manual**.

---

## 🎯 Implicit vs. Explicit Context Caching Compared

| Feature / Dimension | **1. Implicit Caching** (`Enabled by default`) | **2A. Explicit Caching (`ADK ContextCacheConfig`)** | **2B. Explicit Caching (`Gemini API Cross-Session`)** |
| :--- | :--- | :--- | :--- |
| **Token Discount (Gemini 2.5+)** | **90% Discount** (`$0.015/1M` vs. `$0.150/1M` on Flash) | **90% Discount** (`$0.015/1M` vs. `$0.150/1M` on Flash) | **90% Discount** (`$0.015/1M` vs. `$0.150/1M` on Flash) |
| **Setup & Lifecycle** | **Zero API Setup** — place large static content at the start of `instruction` and send similar prefixes close together | Configure `App(context_cache_config=ContextCacheConfig(ttl_seconds=3600, min_tokens=2048))` | Manage explicitly via `client.caches.create()`, `update()`, and `delete()` + ADK `before_model_callback` |
| **Default Time-To-Live (TTL)** | Up to **24h in-memory** (automatic eviction) | **60 minutes (`3600s`)** (`ttl_seconds=3600`) | **60 minutes (`3600s`)** (`ttl="3600s"`, updatable dynamically) |
| **When Cache Hits Start** | Consecutive requests sharing an identical leading prefix (`>= 2,048` tokens) | **Turn 2+** of a multi-turn session (Turn 1 records prefix fingerprint) | **Turn 1 immediately** across **all user sessions** sharing `cache.name` |
| **Implementation File** | [`caching/implicit_cache_runner.py`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/adk-context-caching/caching/implicit_cache_runner.py) | [`caching/explicit_cache_runner.py`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/adk-context-caching/caching/explicit_cache_runner.py) | [`caching/explicit_cache_runner.py`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/adk-context-caching/caching/explicit_cache_runner.py) |

```mermaid
flowchart LR
    CORPUS["Synthetic Enterprise Runbook<br/>(~7,450 Tokens | >2,048 Floor)"]

    subgraph IMPLICIT["1. Implicit Caching (Default)"]
        I1["Place Static Corpus at Start of Prompt<br/>No API Setup Required"]
        I2["90% Discount on Cached Tokens"]
        I1 --> I2
    end

    subgraph EXPLICIT["2. Explicit Caching (60-Min Default TTL)"]
        E1["ADK ContextCacheConfig(ttl_seconds=3600)<br/>OR client.caches.create/update/delete"]
        E2["Guaranteed 90% Discount<br/>Reused Across Turns & Sessions"]
        E1 --> E2
    end

    CORPUS --> IMPLICIT
    CORPUS --> EXPLICIT
```

---

## 🚀 Quickstart (3 Ways to Run)

### 1. One-Command CLI Demo & Cost Benchmark (`demo.py`)
Runs **Implicit Caching**, **ADK `ContextCacheConfig` (`ttl_seconds=3600`)**, and **Cross-Session Explicit Cache (`create` / `update` / `delete`)** and prints a token & cost savings table:

```bash
cd demos/adk-context-caching
uv sync
uv run python demo.py
```

### 2. Interactive Context Caching Studio Web UI (`web_ui.py` on `:8082`)
Launches the visual dashboard on `http://127.0.0.1:8082` (auto-forwarded by VS Code Remote SSH on Cloudtop):

```bash
cd demos/adk-context-caching
uv run python web_ui.py
# Open http://localhost:8082 in your browser
```

### 3. Native ADK Web UI (`adk web` with `ContextCacheConfig`)
Uses [`adk_cache_agent/agent.py`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/adk-context-caching/adk_cache_agent/agent.py) (`App` configured with `ContextCacheConfig(ttl_seconds=3600, min_tokens=2048)`):

```bash
cd demos/adk-context-caching
uv run adk web --host 127.0.0.1 --port 8000
```

---

## 🧪 Running Automated Pytest Suite

```bash
cd demos/adk-context-caching
uv run pytest -v
```
