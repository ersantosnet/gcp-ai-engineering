"""Interactive Live A2A Protocol Inspector Web UI (`web_ui.py` on `127.0.0.1:8080`).

Provides a visual dashboard to:
  1. Inspect both live `/.well-known/agent-card.json` manifests (`Google ADK :8001` & `LangChain :8002`).
  2. Trigger bidirectional A2A workflows (`ADK -> LangChain` or `LangChain -> ADK`) and inspect
     the raw JSON-RPC 2.0 `message/send` request & response payloads side-by-side.
  3. Browse the live E-Commerce & Customer Operations SQLite tables (`customers`, `products`, `orders`, `support_tickets`).

Cloudtop & Security Standards:
  - Binds strictly to `127.0.0.1:8080` and prints `http://localhost:8080` for VS Code Remote SSH auto-forwarding.
  - Zero native browser blocking dialogs (`window.alert`, `window.confirm`, `window.prompt`); uses
    accessible toast notifications (`role="status"`) and safe DOM `textContent` rendering.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import os
import socket
from typing import Any
import warnings

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
import httpx
from pydantic import BaseModel
from pydantic import Field
import uvicorn

warnings.filterwarnings("ignore", message=r".*\[EXPERIMENTAL\].*")

from adk_service.a2a_server import create_adk_a2a_app
from adk_service.agent import run_adk_coordinator_workflow
from adk_service.policy_tools import set_in_process_langchain_app
from data.seed_data import ensure_database
from data.seed_data import get_dataset_snapshot
from langchain_service.a2a_client_tool import set_in_process_adk_app
from langchain_service.a2a_server import create_langchain_a2a_app
from langchain_service.lc_agent import run_langchain_agent

load_dotenv()

ADK_HOST = os.getenv("ADK_A2A_HOST", "127.0.0.1")
ADK_PORT = int(os.getenv("ADK_A2A_PORT", "8001"))
LC_HOST = os.getenv("LANGCHAIN_A2A_HOST", "127.0.0.1")
LC_PORT = int(os.getenv("LANGCHAIN_A2A_PORT", "8002"))
WEB_HOST = os.getenv("WEB_UI_HOST", "127.0.0.1")
WEB_PORT = int(os.getenv("WEB_UI_PORT", "8080"))

_RUNTIME_STATE: dict[str, Any] = {
    "mode": "in_process_asgi",
    "adk_app": None,
    "lc_app": None,
}


def _is_port_free(host: str, port: int) -> bool:
  with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
    sock.settimeout(0.3)
    return sock.connect_ex((host, port)) != 0


@asynccontextmanager
async def lifespan(app: FastAPI):
  """Seeds SQLite and starts background ADK (:8001) & LangChain (:8002) A2A servers."""
  ensure_database()
  adk_app = create_adk_a2a_app(host=ADK_HOST, port=ADK_PORT)
  lc_app = create_langchain_a2a_app(host=LC_HOST, port=LC_PORT)
  _RUNTIME_STATE["adk_app"] = adk_app
  _RUNTIME_STATE["lc_app"] = lc_app

  async with adk_app.router.lifespan_context(adk_app):
    set_in_process_adk_app(adk_app)
    set_in_process_langchain_app(lc_app)

    adk_srv = None
    lc_srv = None
    tasks: list[asyncio.Task] = []
    if _is_port_free(ADK_HOST, ADK_PORT) and _is_port_free(LC_HOST, LC_PORT):
      adk_srv = uvicorn.Server(
          uvicorn.Config(
              adk_app, host=ADK_HOST, port=ADK_PORT, log_level="warning"
          )
      )
      lc_srv = uvicorn.Server(
          uvicorn.Config(
              lc_app, host=LC_HOST, port=LC_PORT, log_level="warning"
          )
      )
      tasks.append(asyncio.create_task(adk_srv.serve()))
      tasks.append(asyncio.create_task(lc_srv.serve()))
      _RUNTIME_STATE["mode"] = "live_tcp_and_asgi"

    yield

    if adk_srv and lc_srv:
      adk_srv.should_exit = True
      lc_srv.should_exit = True
      await asyncio.gather(*tasks, return_exceptions=True)
    set_in_process_adk_app(None)
    set_in_process_langchain_app(None)


app = FastAPI(
    title="Google ADK <-> LangChain Bidirectional A2A Inspector",
    version="0.1.0",
    lifespan=lifespan,
)


class A2ARunRequest(BaseModel):
  direction: str = Field(
      default="adk_to_langchain",
      pattern="^(adk_to_langchain|langchain_to_adk)$",
  )
  prompt: str = Field(min_length=3, max_length=1500)


@app.get("/api/health")
async def api_health() -> dict[str, Any]:
  return {
      "status": "ok",
      "transport_mode": _RUNTIME_STATE["mode"],
      "adk_a2a_endpoint": f"http://{ADK_HOST}:{ADK_PORT}/.well-known/agent-card.json",
      "langchain_a2a_endpoint": f"http://{LC_HOST}:{LC_PORT}/.well-known/agent-card.json",
  }


@app.get("/api/agent-cards")
async def api_agent_cards() -> dict[str, Any]:
  adk_app = _RUNTIME_STATE["adk_app"]
  lc_app = _RUNTIME_STATE["lc_app"]
  async with httpx.AsyncClient(
      transport=httpx.ASGITransport(app=adk_app),
      base_url=f"http://{ADK_HOST}:{ADK_PORT}",
  ) as c1:
    r_adk = await c1.get("/.well-known/agent-card.json")
  async with httpx.AsyncClient(
      transport=httpx.ASGITransport(app=lc_app),
      base_url=f"http://{LC_HOST}:{LC_PORT}",
  ) as c2:
    r_lc = await c2.get("/.well-known/agent-card.json")
  return {
      "adk_agent_card": r_adk.json(),
      "langchain_agent_card": r_lc.json(),
  }


@app.get("/api/dataset")
async def api_dataset() -> dict[str, Any]:
  return get_dataset_snapshot()


@app.post("/api/run-a2a")
async def api_run_a2a(req: A2ARunRequest) -> dict[str, Any]:
  if req.direction == "adk_to_langchain":
    result = await run_adk_coordinator_workflow(req.prompt)
    return {
        "direction": "adk_to_langchain",
        "caller_agent": "AdkCustomerOpsCoordinator (Google ADK :8001)",
        "callee_agent": "LangChainDataSpecialistAgent (LangChain/LangGraph :8002)",
        "a2a_trace": result["a2a_outbound_trace"],
        "local_tool_calls": result["adk_policy_tool_calls"],
        "final_response": result["response_text"],
    }
  else:
    result = await run_langchain_agent(req.prompt)
    return {
        "direction": "langchain_to_adk",
        "caller_agent": "LangChainDataSpecialistAgent (LangChain/LangGraph :8002)",
        "callee_agent": "AdkPolicyA2aService (Google ADK :8001)",
        "a2a_trace": result.get("a2a_outbound_trace"),
        "local_tool_calls": result.get("tool_calls", []),
        "final_response": result["response_text"],
    }


INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Google ADK ↔ LangChain Bidirectional A2A Inspector</title>
  <style>
    :root {
      --bg: #0b1020;
      --panel: #131b33;
      --panel-alt: #192342;
      --border: #2a3966;
      --text: #eef2ff;
      --muted: #94a3b8;
      --adk: #38bdf8;
      --lc: #34d399;
      --accent: #818cf8;
      --success: #10b981;
      --warn: #f59e0b;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }
    header {
      padding: 18px 28px;
      background: linear-gradient(90deg, #0f172a 0%, #1e1b4b 100%);
      border-bottom: 1px solid var(--border);
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
    }
    .title-group h1 {
      margin: 0;
      font-size: 1.25rem;
      letter-spacing: -0.01em;
    }
    .title-group p {
      margin: 4px 0 0;
      font-size: 0.85rem;
      color: var(--muted);
    }
    .badge-row {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
    }
    .badge {
      padding: 6px 12px;
      border-radius: 999px;
      font-size: 0.78rem;
      font-weight: 600;
      background: var(--panel-alt);
      border: 1px solid var(--border);
    }
    .badge.adk { border-color: var(--adk); color: var(--adk); }
    .badge.lc { border-color: var(--lc); color: var(--lc); }
    main {
      max-width: 1400px;
      margin: 0 auto;
      padding: 22px 28px;
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 20px;
    }
    .full-width { grid-column: 1 / -1; }
    .card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px;
    }
    .card h2 {
      margin: 0 0 12px;
      font-size: 1rem;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }
    .direction-selector {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 12px;
      margin-bottom: 14px;
    }
    .dir-btn {
      padding: 14px;
      border-radius: 10px;
      border: 2px solid var(--border);
      background: var(--panel-alt);
      color: var(--text);
      cursor: pointer;
      text-align: left;
      transition: all 0.15s ease;
    }
    .dir-btn.active {
      border-color: var(--adk);
      background: rgba(56, 189, 248, 0.12);
    }
    .dir-btn strong { display: block; font-size: 0.92rem; margin-bottom: 4px; }
    .dir-btn span { font-size: 0.8rem; color: var(--muted); }
    textarea {
      width: 100%;
      min-height: 76px;
      padding: 12px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: #090d1a;
      color: var(--text);
      font-family: inherit;
      font-size: 0.9rem;
      margin-bottom: 12px;
    }
    .btn-row {
      display: flex;
      gap: 10px;
      align-items: center;
      flex-wrap: wrap;
    }
    button.primary {
      background: linear-gradient(135deg, #38bdf8, #6366f1);
      color: #fff;
      border: none;
      padding: 10px 20px;
      border-radius: 8px;
      font-weight: 600;
      cursor: pointer;
    }
    button.secondary {
      background: var(--panel-alt);
      color: var(--text);
      border: 1px solid var(--border);
      padding: 8px 14px;
      border-radius: 8px;
      cursor: pointer;
      font-size: 0.82rem;
    }
    pre {
      background: #070b15;
      border: 1px solid #1e293b;
      border-radius: 8px;
      padding: 12px;
      overflow-x: auto;
      font-size: 0.8rem;
      max-height: 340px;
      white-space: pre-wrap;
      word-break: break-word;
    }
    #toast-container {
      position: fixed;
      bottom: 20px;
      right: 20px;
      z-index: 9999;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .toast {
      background: #1e293b;
      border-left: 4px solid var(--success);
      color: var(--text);
      padding: 10px 16px;
      border-radius: 8px;
      box-shadow: 0 8px 24px rgba(0,0,0,0.45);
      font-size: 0.85rem;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.8rem;
    }
    th, td {
      text-align: left;
      padding: 8px 10px;
      border-bottom: 1px solid var(--border);
    }
    th { color: var(--adk); }
  </style>
</head>
<body>
  <header>
    <div class="title-group">
      <h1>🌐 Google ADK ↔ LangChain / LangGraph — Bidirectional A2A Protocol Inspector</h1>
      <p>Live Agent Card (`/.well-known/agent-card.json`) & JSON-RPC 2.0 (`message/send`) Handshake Visualizer</p>
    </div>
    <div class="badge-row">
      <span class="badge adk">Google ADK Server (`to_a2a`) :8001</span>
      <span class="badge lc">LangChain Server (`AgentExecutor`) :8002</span>
      <span class="badge" id="status-banner" role="status">Ready</span>
    </div>
  </header>

  <main>
    <section class="card full-width">
      <h2>1️⃣ Trigger Bidirectional A2A Delegation</h2>
      <div class="direction-selector">
        <button type="button" class="dir-btn active" id="btn-dir-adk" onclick="selectDirection('adk_to_langchain')">
          <strong>Direction 1: Google ADK ──[A2A]──> LangChain (:8002)</strong>
          <span>ADK Coordinator uses <code>RemoteA2aAgent</code> to query LangChain SQLite tools & computes VIP SLA credits.</span>
        </button>
        <button type="button" class="dir-btn" id="btn-dir-lc" onclick="selectDirection('langchain_to_adk')">
          <strong>Direction 2: LangChain ──[A2A]──> Google ADK (:8001)</strong>
          <span>LangChain Data Specialist scans SQLite defect rates & calls ADK Policy Server via A2A JSON-RPC.</span>
        </button>
      </div>
      <textarea id="prompt-input">Identify all delayed or defective VIP orders in the SQLite database and calculate the exact corporate SLA breach dollar credits and RMA approvals.</textarea>
      <div class="btn-row">
        <button type="button" class="primary" onclick="executeA2A()">🚀 Execute Bidirectional A2A Call</button>
        <button type="button" class="secondary" onclick="loadAgentCards()">🔄 Refresh Live Agent Cards</button>
      </div>
    </section>

    <section class="card">
      <h2>🤖 Synthesized Agent Response</h2>
      <pre id="agent-response-box">Click "Execute Bidirectional A2A Call" above to inspect the live response...</pre>
    </section>

    <section class="card">
      <h2>📡 Live A2A JSON-RPC 2.0 Wire Payload (`message/send`)</h2>
      <pre id="a2a-wire-box">Waiting for A2A handshake...</pre>
    </section>

    <section class="card">
      <h2>🪪 Google ADK Agent Card (`:8001/.well-known/agent-card.json`)</h2>
      <pre id="adk-card-box">Loading...</pre>
    </section>

    <section class="card">
      <h2>🪪 LangChain Agent Card (`:8002/.well-known/agent-card.json`)</h2>
      <pre id="lc-card-box">Loading...</pre>
    </section>

    <section class="card full-width">
      <h2>🗄️ Self-Contained SQLite Dataset Preview (`data/ecommerce_ops.sqlite3` — Delayed & Defective Orders)</h2>
      <div style="overflow-x:auto;">
        <table id="orders-table">
          <thead>
            <tr>
              <th>Order ID</th>
              <th>Customer ID</th>
              <th>SKU</th>
              <th>Total (USD)</th>
              <th>Status</th>
              <th>Days Delayed</th>
              <th>Order Date</th>
            </tr>
          </thead>
          <tbody></tbody>
        </table>
      </div>
    </section>
  </main>

  <div id="toast-container" aria-live="polite"></div>

  <script>
    let currentDirection = 'adk_to_langchain';

    function showToast(message) {
      const container = document.getElementById('toast-container');
      const toast = document.createElement('div');
      toast.className = 'toast';
      toast.setAttribute('role', 'status');
      toast.textContent = message;
      container.appendChild(toast);
      setTimeout(() => toast.remove(), 3500);
    }

    function selectDirection(dir) {
      currentDirection = dir;
      document.getElementById('btn-dir-adk').classList.toggle('active', dir === 'adk_to_langchain');
      document.getElementById('btn-dir-lc').classList.toggle('active', dir === 'langchain_to_adk');
      const promptEl = document.getElementById('prompt-input');
      if (dir === 'adk_to_langchain') {
        promptEl.value = 'Identify all delayed or defective VIP orders in the SQLite database and calculate the exact corporate SLA breach dollar credits and RMA approvals.';
      } else {
        promptEl.value = 'Scan the SQLite database for products with hardware defect rates >= 8% and consult the remote Google ADK Policy Agent via A2A to authorize supplier restock freezes.';
      }
      showToast('Switched A2A direction to: ' + dir);
    }

    async function loadAgentCards() {
      try {
        const res = await fetch('/api/agent-cards');
        const data = await res.json();
        document.getElementById('adk-card-box').textContent = JSON.stringify(data.adk_agent_card, null, 2);
        document.getElementById('lc-card-box').textContent = JSON.stringify(data.langchain_agent_card, null, 2);
      } catch (err) {
        showToast('Error loading agent cards: ' + err);
      }
    }

    async function loadDataset() {
      try {
        const res = await fetch('/api/dataset');
        const data = await res.json();
        const tbody = document.querySelector('#orders-table tbody');
        tbody.textContent = '';
        (data.orders || []).forEach(row => {
          const tr = document.createElement('tr');
          ['order_id', 'customer_id', 'sku', 'order_total_usd', 'order_status', 'days_delayed', 'order_date'].forEach(col => {
            const td = document.createElement('td');
            td.textContent = col === 'order_total_usd' ? '$' + Number(row[col]).toFixed(2) : String(row[col]);
            tr.appendChild(td);
          });
          tbody.appendChild(tr);
        });
      } catch (err) {
        showToast('Error loading dataset preview: ' + err);
      }
    }

    async function executeA2A() {
      const statusBanner = document.getElementById('status-banner');
      statusBanner.textContent = 'Running A2A Handshake...';
      const prompt = document.getElementById('prompt-input').value;
      try {
        const res = await fetch('/api/run-a2a', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({direction: currentDirection, prompt})
        });
        const data = await res.json();
        document.getElementById('agent-response-box').textContent = data.final_response || '';
        document.getElementById('a2a-wire-box').textContent = JSON.stringify(data.a2a_trace, null, 2);
        statusBanner.textContent = 'Completed (' + data.direction + ')';
        showToast('A2A JSON-RPC handshake completed!');
      } catch (err) {
        statusBanner.textContent = 'Error';
        showToast('A2A request failed: ' + err);
      }
    }

    window.addEventListener('DOMContentLoaded', () => {
      loadAgentCards();
      loadDataset();
    });
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
async def serve_index() -> HTMLResponse:
  return HTMLResponse(content=INDEX_HTML)


if __name__ == "__main__":
  print("=" * 78)
  print("🌐 Starting Interactive Google ADK <-> LangChain A2A Inspector Web UI")
  print(f"🔗 Open in Browser (VS Code Port Forwarded): http://localhost:{WEB_PORT}")
  print("=" * 78)
  uvicorn.run(app, host=WEB_HOST, port=WEB_PORT, log_level="info")
