# 🧰 Google ADK Tool Types Showcase (`demos/adk-tools-showcase/`)

> **Tags:** `#tool-engineering` `#human-in-the-loop` `#operational-safety` `#agent-extensibility` `#stateful-tools` `#google-adk`  
> **Platform:** Google Agent Development Kit (`google-adk`)  
> **Grounding:** NotebookLM **P1** (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825` — *Gemini Enterprise Agent Platform Guides & Reference*)

---

## 💡 What This Demo Showcases

When building production agents with **Google ADK**, different capabilities require different tool abstractions—ranging from simple stateless Python functions to stateful session tools, sub-agents wrapped as tools, human-in-the-loop (HITL) approval gates, and dynamically generated toolsets.

This demo implements an **E-Commerce Order & Support Concierge (`ecommerce_concierge_agent`)** backed by a zero-setup synthetic dataset ([`synthetic_data.py`](./tools_showcase_agent/synthetic_data.py)) that demonstrates all **5 core ADK tool paradigms** side-by-side:

| # | Tool Paradigm | ADK Class / Primitive | Implemented Tool | Key Behavior & When to Use |
| :-: | :--- | :--- | :--- | :--- |
| **1** | **Simple Function Tool** | `FunctionTool(func)` | [`search_product_catalog`](./tools_showcase_agent/tools.py) | Stateless Python function; ADK automatically extracts JSON Schema from type hints and docstrings. |
| **2** | **Stateful Context Tool** | `ToolContext` (`tool_context.state`) | [`manage_session_cart`](./tools_showcase_agent/tools.py) | Reads and mutates per-session state (`cart`, `cart_total_usd`, `tool_audit_log`) while hiding `tool_context` from the LLM parameter schema. |
| **3** | **Agent-as-a-Tool** | `AgentTool(agent=...)` | [`return_policy_specialist`](./tools_showcase_agent/agent.py) | Wraps a specialist `LlmAgent` as a synchronous callable tool so the root orchestrator stays in control of the conversation turn. |
| **4** | **HITL Confirmation & Long-Running Tools** | `FunctionTool(..., require_confirmation=...)` & `LongRunningFunctionTool` | [`issue_order_refund`](./tools_showcase_agent/tools.py) & [`dispatch_warehouse_replacement`](./tools_showcase_agent/tools.py) | Enforces conditional manager confirmation (`amount_usd > $500`) before issuing large refunds, and yields non-blocking tickets for async warehouse jobs. |
| **5** | **Dynamic Toolset** | `BaseToolset` subclass | [`OrderManagementToolset`](./tools_showcase_agent/toolsets.py) | Dynamically supplies grouped domain tools (`get_order_status`, `apply_promo_code`) via `async def get_tools()`. |

---

## 🏗️ Architecture & Tool Dispatch Flow

```mermaid
flowchart TD
    subgraph Entrypoints ["1. Developer Entrypoints"]
        DryRun["demo.py --dry-run<br/>(Deterministic <1s Verification)"]
        LiveLLM["demo.py --live-llm<br/>(Multi-Turn InMemoryRunner)"]
        AdkWeb["adk web . --host 127.0.0.1 --port 8000<br/>(Interactive Web UI)"]
    end

    subgraph Orchestrator ["2. Root Orchestrator Agent"]
        Root["ecommerce_concierge_agent<br/>(LlmAgent / gemini-2.5-flash)"]
    end

    subgraph Tools ["3. The 5 Google ADK Tool Paradigms"]
        T1["1. Simple FunctionTool<br/>search_product_catalog()"]
        T2["2. Stateful ToolContext<br/>manage_session_cart(tool_context)"]
        T3["3. AgentTool<br/>AgentTool(return_policy_specialist)"]
        T4["4. Confirmation & LongRunning<br/>FunctionTool(issue_order_refund, require_confirmation)<br/>LongRunningFunctionTool(dispatch_warehouse_replacement)"]
        T5["5. Dynamic BaseToolset<br/>OrderManagementToolset.get_tools()"]
    end

    subgraph Store ["4. Synthetic In-Memory Store (synthetic_data.py)"]
        Catalog[("PRODUCTS<br/>5 Catalog SKUs")]
        State[("Session State<br/>tool_context.state['cart']")]
        Policies[("RETURN_POLICY_RULES<br/>30d Refund / 365d Warranty")]
        Orders[("ORDERS & PROMO_CODES<br/>ORD-9001..ORD-9004")]
    end

    DryRun --> Tools
    LiveLLM --> Root
    AdkWeb --> Root

    Root --> T1 --> Catalog
    Root --> T2 --> State
    Root --> T3 --> Policies
    Root --> T4 --> Orders
    Root --> T5 --> Orders
```

---

## ⚡ Quickstart

### 1. Run the Deterministic 5-Tool Verification (`--dry-run`, `<1s`, Zero Cost)
```bash
cd demos/adk-tools-showcase
uv run python demo.py --dry-run
```

### 2. Run the Automated Unit Test Suite (`pytest`)
```bash
cd demos/adk-tools-showcase
uv run pytest -v
```

### 3. Run Live Multi-Turn Gemini Orchestration (`--live-llm`)
```bash
cd demos/adk-tools-showcase
cp .env.example .env  # Configure GOOGLE_CLOUD_PROJECT or GOOGLE_API_KEY
uv run python demo.py --live-llm
```

### 4. Launch the Interactive ADK Web Playground (`adk web` on Cloudtop)
Binds to `127.0.0.1:8000` for automatic VS Code Remote SSH port forwarding:
```bash
cd demos/adk-tools-showcase
uv run adk web . --host 127.0.0.1 --port 8000
```
Open **`http://localhost:8000`**, select **`tools_showcase_agent`**, and try these sample prompts:
1. **Simple `FunctionTool` + `ToolContext` Cart:** *"Search electronics for OLED products and add 1 `SKU-MONITOR-4K` and 2 `SKU-HEADPHONES-ANC` to my cart."*
2. **Dynamic `BaseToolset`:** *"Check the status of order `ORD-9004` and apply promo code `VIP20`."*
3. **Specialist `AgentTool` + `LongRunningFunctionTool`:** *"Ask the return policy specialist whether order `ORD-9003` (delivered 45 days ago with a dead pixel column) can get a cash refund or a warranty replacement, then dispatch the replacement."*
4. **Conditional Confirmation `FunctionTool`:** *"Refund order `ORD-9001` (\$249) vs. order `ORD-9002` (\$1,299) to see the >\$500 confirmation guardrail."*

---

## 🔍 Code Walkthrough by Tool Type

### 1. Simple `FunctionTool` ([`tools.py`](./tools_showcase_agent/tools.py))
```python
from google.adk.tools import FunctionTool

def search_product_catalog(query: str, category: str) -> dict:
    """Searches the synthetic e-commerce product catalog by keyword and category."""
    ...

product_search_tool = FunctionTool(search_product_catalog)
```

### 2. Stateful `ToolContext` Tool ([`tools.py`](./tools_showcase_agent/tools.py))
```python
from google.adk.tools import FunctionTool, ToolContext

def manage_session_cart(action: str, sku: str, quantity: int, tool_context: ToolContext) -> dict:
    """Mutates tool_context.state['cart'] without exposing tool_context to the LLM."""
    cart = dict(tool_context.state.get("cart", {}))
    ...
    tool_context.state["cart"] = cart
    return {"status": "SUCCESS", "cart_items": list(cart.values())}

cart_context_tool = FunctionTool(manage_session_cart)
```

### 3. Sub-Agent as a Tool (`AgentTool`) ([`agent.py`](./tools_showcase_agent/agent.py))
```python
from google.adk.agents import Agent
from google.adk.tools import AgentTool

policy_specialist_agent = Agent(
    name="return_policy_specialist",
    model="gemini-2.5-flash",
    instruction="Evaluate order return and warranty eligibility...",
    tools=[lookup_policy_rules],
)

policy_agent_tool = AgentTool(agent=policy_specialist_agent)
```

### 4. Conditional Confirmation & `LongRunningFunctionTool` ([`tools.py`](./tools_showcase_agent/tools.py))
```python
from google.adk.tools import FunctionTool, LongRunningFunctionTool

def needs_manager_approval(order_id: str, amount_usd: float, reason: str) -> bool:
    return float(amount_usd) > 500.00

refund_confirmation_tool = FunctionTool(
    issue_order_refund,
    require_confirmation=needs_manager_approval,
)

warehouse_long_running_tool = LongRunningFunctionTool(dispatch_warehouse_replacement)
```

### 5. Dynamic `BaseToolset` ([`toolsets.py`](./tools_showcase_agent/toolsets.py))
```python
from google.adk.tools.base_toolset import BaseToolset

class OrderManagementToolset(BaseToolset):
    async def get_tools(self, readonly_context=None):
        return [FunctionTool(get_order_status), FunctionTool(apply_promo_code)]
```
