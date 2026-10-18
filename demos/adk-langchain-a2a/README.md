# 🌐 Bidirectional Google ADK ↔ LangChain Interoperability via A2A (`demos/adk-langchain-a2a`)

> **Tags:** `#a2a-interoperability` `#cross-framework-agents` `#architecture-integration` `#microservice-agents` `#google-adk` `#langchain`

This production-ready demo showcases **bidirectional cross-framework communication** between **Google Agent Development Kit (ADK)** and **LangChain / LangGraph** using the open **Agent2Agent (A2A) Protocol** (`/.well-known/agent-card.json` + JSON-RPC 2.0 `message/send`), backed by a **self-contained E-Commerce & Customer Operations SQLite dataset** generated automatically in code.

---

## 🏗️ Architectural Highlights

1. **Direction 1 (`Google ADK ──[A2A]──> LangChain :8002`):**
   - **Caller:** [`AdkCustomerOpsCoordinator`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/adk-langchain-a2a/adk_service/agent.py) (`google.adk.agents.LlmAgent`) configured with [`RemoteA2aAgent`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/adk-langchain-a2a/adk_service/agent.py) pointing to `http://127.0.0.1:8002/.well-known/agent-card.json`.
   - **Callee:** [`LangChainDataSpecialistAgent`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/adk-langchain-a2a/langchain_service/a2a_server.py) wrapped in `LangChainA2aAgentExecutor(AgentExecutor)` on Port `8002`, querying `data/ecommerce_ops.sqlite3` via `@tool` SQL functions (`get_delayed_vip_orders`, `detect_high_defect_products`, `query_ecommerce_sql`).
   - **Result:** ADK retrieves delayed/defective VIP orders from LangChain over A2A and applies local ADK corporate SLA compensation rules (`evaluate_refund_and_sla_policy`).

2. **Direction 2 (`LangChain ──[A2A]──> Google ADK :8001`):**
   - **Caller:** [`LangChainDataSpecialistAgent`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/adk-langchain-a2a/langchain_service/lc_agent.py) equipped with the LangChain `@tool` [`consult_adk_policy_agent_via_a2a`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/adk-langchain-a2a/langchain_service/a2a_client_tool.py).
   - **Callee:** [`AdkPolicyA2aService`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/adk-langchain-a2a/adk_service/a2a_server.py) exposed as a Starlette A2A microservice on Port `8001` via ADK's `to_a2a(...)` utility.
   - **Result:** LangChain scans SQLite for high-defect hardware SKUs (`>= 8%` defect rate) and invokes the ADK Policy Server over A2A to issue mandatory supplier restock freezes (`evaluate_supplier_restock_hold`).

3. **Self-Contained Synthetic E-Commerce SQLite Dataset ([`data/seed_data.py`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/adk-langchain-a2a/data/seed_data.py)):**
   - Deterministically creates `data/ecommerce_ops.sqlite3` (gitignored) with `customers` (8 rows), `products` (6 rows), `orders` (12 rows), and `support_tickets` (8 rows), protected by a strict read-only `SELECT`/`mode=ro` SQL guardrail.

```mermaid
flowchart LR
    subgraph ADK["Google ADK Service (:8001)"]
        ADK_COORD["AdkCustomerOpsCoordinator<br/>(LlmAgent + RemoteA2aAgent)"]
        ADK_SRV["AdkPolicyA2aService<br/>(Exposed via to_a2a)"]
    end

    subgraph LC["LangChain / LangGraph Service (:8002)"]
        LC_SRV["LangChainDataSpecialistAgent<br/>(Starlette + AgentExecutor)"]
        LC_A2A["consult_adk_policy_agent_via_a2a<br/>(LangChain @tool A2A Client)"]
    end

    DB[("SQLite Database<br/>ecommerce_ops.sqlite3")]

    ADK_COORD -- "1. ADK -> LangChain<br/>A2A JSON-RPC (:8002)" --> LC_SRV
    LC_A2A -- "2. LangChain -> ADK<br/>A2A JSON-RPC (:8001)" --> ADK_SRV
    LC_SRV --> DB
```

---

## 🚀 Quickstart (3 Ways to Run)

### 1. One-Command End-to-End CLI Demo (`demo.py`)
Automatically seeds the SQLite database, starts both A2A servers (`:8001` & `:8002`), inspects both Agent Cards, and executes both `ADK -> LangChain` and `LangChain -> ADK` scenarios:

```bash
cd demos/adk-langchain-a2a
uv sync
uv run python demo.py
```

### 2. Interactive Live A2A Protocol Inspector Web UI (`web_ui.py` on `:8080`)
Starts the FastAPI + HTML/JS visual inspector on `http://127.0.0.1:8080` (automatically forwarded by VS Code Remote SSH on Cloudtop) so you can toggle between **Direction 1 (`ADK -> LangChain`)** and **Direction 2 (`LangChain -> ADK`)**, inspect live `/.well-known/agent-card.json` manifests, and view raw JSON-RPC `message/send` wire payloads:

```bash
cd demos/adk-langchain-a2a
uv run python web_ui.py
# Open http://localhost:8080 in your browser
```

### 3. Multi-Terminal Mode with `adk web` (`:8000`)
If you want to explore `adk_service` inside the native ADK Developer UI (`adk web`):

```bash
# Terminal 1: Start the LangChain A2A Server on 127.0.0.1:8002
cd demos/adk-langchain-a2a
uv run python -m langchain_service.a2a_server

# Terminal 2: Launch ADK Web UI on 127.0.0.1:8000
cd demos/adk-langchain-a2a
uv run adk web --host 127.0.0.1 --port 8000
```

---

## 🧪 Running Automated Tests

```bash
cd demos/adk-langchain-a2a
uv run pytest -v
```
