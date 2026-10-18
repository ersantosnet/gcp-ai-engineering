# 🧭 Google ADK Model Routing Demo — Rule-Based vs. LLM-Based vs. Semantic (`demos/adk-model-routing`)

> **Tags:** `#cost-optimization` `#adk-cost-reduction` `#token-savings` `#latency-optimization` `#model-routing` `#semantic-routing` `#google-adk`  
> *"Route each query to the smallest model that can handle it. This balances quality, cost, and latency without a single-model compromise."*

This demo implements and benchmarks the **three canonical Model Routing patterns** in **Google Agent Development Kit (ADK)** across the three Gemini 2.5 model tiers (**`gemini-2.5-flash-lite`**, **`gemini-2.5-flash`**, and **`gemini-2.5-pro`**) using a self-contained synthetic dataset and **live `gemini-embedding-001` (`3072`-dimensional) vectors**.

---

## 🎯 Target Gemini Model Tiers

| Gemini Model Tier | Model ID | Ideal Task Categories | Input Cost / 1M Tokens | Cost Savings vs. Pro |
| :--- | :--- | :--- | :---: | :---: |
| **🟢 Gemini Flash-Lite** | `gemini-2.5-flash-lite` | **Classification, extraction, translation** (sentiment labeling, JSON field extraction, localization) | `$0.075` | **94.0% cheaper** |
| **🟡 Gemini Flash** | `gemini-2.5-flash` | **General conversation, writing, summarisation** (executive emails, meeting notes summaries, Q&A) | `$0.150` | **88.0% cheaper** |
| **🔵 Gemini Pro** | `gemini-2.5-pro` | **Complex reasoning, code gen, deep analysis** (distributed systems proofs, concurrency debugging, game theory) | `$1.250` | Baseline (`0%`) |

---

## 🔀 The Three Routing Patterns Compared

| Pattern | Implementation File | Routing Latency | Benchmark Accuracy | How It Works & Trade-Offs |
| :--- | :--- | :---: | :---: | :--- |
| **1. Rule-Based** | [`routers/rule_based_router.py`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/adk-model-routing/routers/rule_based_router.py) | **`< 1 ms`** (`~0.04ms`) | **55.6% (`5/9`)** | Hard-coded `if/else` regex keywords and character-length rules. Ultra-fast, but tricked when a simple classification prompt quotes words like `"Python code"`, or when a deep mathematical proof is under 120 characters. |
| **2. LLM-Based** | [`routers/llm_based_router.py`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/adk-model-routing/routers/llm_based_router.py) | **`500 ms+`** (`~730ms`) | **100.0% (`9/9`)** | Invokes a dedicated classifier LLM (`gemini-2.5-flash-lite` with structured JSON schema `LLMRouterClassificationSchema`). Understands nuance and multi-intent prompts, but adds `500ms+` latency and an extra LLM call. |
| **3. Semantic (Recommended)** | [`routers/semantic_router.py`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/adk-model-routing/routers/semantic_router.py) | **`~5 ms`** (`~0.42ms` vector match) | **100.0% (`9/9`)** | Pre-embeds 24 synthetic anchor utterances (`EXEMPLAR_UTTERANCES`) into a `(24, 3072)` matrix via **live `gemini-embedding-001`** and matches incoming query vectors via cosine similarity search. Near-instant, scalable, and accurate. |

```mermaid
flowchart LR
    Q["Incoming User Query"]

    subgraph ROUTER["Semantic Vector Router (Recommended Default)"]
        EMB["Live gemini-embedding-001<br/>(3072-dim Vector)"]
        SIM["Cosine Similarity Search (~0.4ms)<br/>against 24 Anchor Utterances"]
        EMB --> SIM
    end

    LITE["🟢 GeminiFlashLiteAgent<br/>(gemini-2.5-flash-lite)<br/>Classification • Extraction • Translation"]
    FLASH["🟡 GeminiFlashAgent<br/>(gemini-2.5-flash)<br/>Conversation • Writing • Summarisation"]
    PRO["🔵 GeminiProAgent<br/>(gemini-2.5-pro)<br/>Complex Reasoning • Code Gen • Analysis"]

    Q --> EMB
    SIM -- "Cluster:PRO" --> PRO
    SIM -- "Cluster:FLASH" --> FLASH
    SIM -- "Cluster:FLASH_LITE" --> LITE
```

---

## 🚀 Quickstart (3 Ways to Run)

### 1. One-Command CLI Demo & 9-Query Benchmark (`demo.py`)
Runs **1 concrete end-to-end ADK example of each of the 3 routing patterns** followed by the **9-query evaluation benchmark table**:

```bash
cd demos/adk-model-routing
uv sync
uv run python demo.py
```

### 2. Interactive Side-by-Side Model Routing Web UI (`web_ui.py` on `:8081`)
Launches the visual comparison dashboard on `http://127.0.0.1:8081` (auto-forwarded by VS Code Remote SSH on Cloudtop) to test any prompt across **Rule-Based**, **LLM-Based**, and **Semantic Routing** side-by-side:

```bash
cd demos/adk-model-routing
uv run python web_ui.py
# Open http://localhost:8081 in your browser
```

### 3. Native ADK Web UI (`adk web` with `before_model_callback`)
Uses `semantic_routing_before_model_callback` in [`adk_router_agent/agent.py`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/adk-model-routing/adk_router_agent/agent.py) to dynamically override `llm_request.model` on each turn:

```bash
cd demos/adk-model-routing
uv run adk web --host 127.0.0.1 --port 8000
```

---

## 🧪 Running Automated Pytest Suite

```bash
cd demos/adk-model-routing
uv run pytest -v
```
