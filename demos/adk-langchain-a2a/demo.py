"""One-Command Bidirectional Google ADK <-> LangChain A2A Demo (`demo.py`).

What this script does:
  1. Deterministically seeds the local SQLite database (`data/ecommerce_ops.sqlite3`).
  2. Boots BOTH A2A servers in background async Uvicorn tasks on `127.0.0.1`:
     - Google ADK A2A Server (`to_a2a`) on `http://127.0.0.1:8001`
     - LangChain / LangGraph A2A Server (`AgentExecutor`) on `http://127.0.0.1:8002`
  3. Discovers and prints both `/.well-known/agent-card.json` manifests over HTTP.
  4. Executes **Scenario 1 (Direction 1: `Google ADK -> LangChain A2A`)**:
     ADK Coordinator delegates SQLite order analytics to LangChain (`:8002`) via A2A
     and applies ADK VIP SLA compensation rules.
  5. Executes **Scenario 2 (Direction 2: `LangChain -> Google ADK A2A`)**:
     LangChain Data Specialist queries SQLite for high-defect SKUs and invokes the
     Google ADK Policy Agent (`:8001`) via A2A to authorize supplier restock holds.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import json
import os
import socket
import warnings

from dotenv import load_dotenv
import httpx
import uvicorn

# Suppress experimental ADK A2A warnings for clean CLI output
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


def _is_port_free(host: str, port: int) -> bool:
  with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
    sock.settimeout(0.3)
    return sock.connect_ex((host, port)) != 0


@asynccontextmanager
async def managed_bidirectional_a2a_servers():
  """Starts both `:8001` (ADK) and `:8002` (LangChain) Uvicorn servers or uses in-process ASGI if ports are busy."""
  adk_app = create_adk_a2a_app(host=ADK_HOST, port=ADK_PORT)
  lc_app = create_langchain_a2a_app(host=LC_HOST, port=LC_PORT)

  can_bind_tcp = _is_port_free(ADK_HOST, ADK_PORT) and _is_port_free(
      LC_HOST, LC_PORT
  )

  if can_bind_tcp:
    adk_server = uvicorn.Server(
        uvicorn.Config(
            adk_app, host=ADK_HOST, port=ADK_PORT, log_level="warning"
        )
    )
    lc_server = uvicorn.Server(
        uvicorn.Config(
            lc_app, host=LC_HOST, port=LC_PORT, log_level="warning"
        )
    )
    t1 = asyncio.create_task(adk_server.serve())
    t2 = asyncio.create_task(lc_server.serve())
    # Wait until both servers respond on /.well-known/agent-card.json
    async with httpx.AsyncClient(timeout=5.0) as client:
      for _ in range(30):
        try:
          r1 = await client.get(
              f"http://{ADK_HOST}:{ADK_PORT}/.well-known/agent-card.json"
          )
          r2 = await client.get(
              f"http://{LC_HOST}:{LC_PORT}/.well-known/agent-card.json"
          )
          if r1.status_code == 200 and r2.status_code == 200:
            break
        except Exception:
          pass
        await asyncio.sleep(0.1)
    try:
      yield {"mode": "live_tcp_uvicorn", "adk_app": adk_app, "lc_app": lc_app}
    finally:
      adk_server.should_exit = True
      lc_server.should_exit = True
      await asyncio.gather(t1, t2, return_exceptions=True)
  else:
    async with adk_app.router.lifespan_context(adk_app):
      set_in_process_adk_app(adk_app)
      set_in_process_langchain_app(lc_app)
      try:
        yield {
            "mode": "in_process_asgi",
            "adk_app": adk_app,
            "lc_app": lc_app,
        }
      finally:
        set_in_process_adk_app(None)
        set_in_process_langchain_app(None)


async def fetch_agent_cards(ctx: dict) -> tuple[dict, dict]:
  """Fetches both Agent Cards via HTTP GET `/.well-known/agent-card.json`."""
  if ctx["mode"] == "live_tcp_uvicorn":
    async with httpx.AsyncClient(timeout=10.0) as client:
      r_adk = await client.get(
          f"http://{ADK_HOST}:{ADK_PORT}/.well-known/agent-card.json"
      )
      r_lc = await client.get(
          f"http://{LC_HOST}:{LC_PORT}/.well-known/agent-card.json"
      )
      return r_adk.json(), r_lc.json()
  else:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=ctx["adk_app"]),
        base_url=f"http://{ADK_HOST}:{ADK_PORT}",
    ) as c1:
      r_adk = await c1.get("/.well-known/agent-card.json")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=ctx["lc_app"]),
        base_url=f"http://{LC_HOST}:{LC_PORT}",
    ) as c2:
      r_lc = await c2.get("/.well-known/agent-card.json")
    return r_adk.json(), r_lc.json()


async def main() -> None:
  print("=" * 82)
  print("🌐 Bidirectional Google ADK <-> LangChain / LangGraph A2A Interoperability Demo")
  print("=" * 82)

  # Step 1: Seed SQLite database
  db_path = ensure_database(force_reset=True)
  snapshot = get_dataset_snapshot(db_path)
  print(f"\n[Step 1] 🗄️  Seeded Self-Contained SQLite Dataset (`{db_path.name}`):")
  print(
      f"  • customers:       {len(snapshot['customers'])} rows\n"
      f"  • products:        {len(snapshot['products'])} rows\n"
      f"  • orders:          {len(snapshot['orders'])} rows\n"
      f"  • support_tickets: {len(snapshot['support_tickets'])} rows"
  )

  async with managed_bidirectional_a2a_servers() as ctx:
    print(
        f"\n[Step 2] 🚀 A2A Protocol Servers Active (Transport Mode: `{ctx['mode']}`):"
    )
    print(
        f"  • Google ADK A2A Server (`to_a2a`):          http://{ADK_HOST}:{ADK_PORT}/.well-known/agent-card.json"
    )
    print(
        f"  • LangChain A2A Server (`AgentExecutor`):    http://{LC_HOST}:{LC_PORT}/.well-known/agent-card.json"
    )

    adk_card, lc_card = await fetch_agent_cards(ctx)
    print(
        f"\n[Step 3] 🪪 Discovered Agent Cards (`/.well-known/agent-card.json`):"
    )
    print(
        f"  1. {adk_card.get('name')} -> URL: {adk_card.get('url')} | Description: {adk_card.get('description', '')[:85]}..."
    )
    print(
        f"  2. {lc_card.get('name')} -> URL: {lc_card.get('url')} | Skills: {[s.get('id') for s in lc_card.get('skills', [])]}"
    )

    # =========================================================================
    # Scenario 1: Direction 1 (Google ADK Coordinator -> LangChain A2A Server)
    # =========================================================================
    print("\n" + "=" * 82)
    print("🔄 SCENARIO 1 (Direction 1): Google ADK Orchestrator ──[A2A]──> LangChain Server (:8002)")
    print("=" * 82)
    prompt_1 = (
        "Identify all delayed or defective VIP orders in the SQLite database and "
        "calculate the exact corporate SLA breach dollar credits and RMA approvals."
    )
    print(f"👤 User Prompt to Google ADK (`AdkCustomerOpsCoordinator`):\n   \"{prompt_1}\"\n")
    res_1 = await run_adk_coordinator_workflow(prompt_1)
    trace_1 = res_1["a2a_outbound_trace"]
    print(
        f"📡 Outbound A2A JSON-RPC Request (`ADK -> {trace_1['target_agent_card_url']}`):\n"
        f"{json.dumps(trace_1['jsonrpc_request'], indent=2)}\n"
    )
    print(res_1["response_text"])

    # =========================================================================
    # Scenario 2: Direction 2 (LangChain Orchestrator -> Google ADK A2A Server)
    # =========================================================================
    print("\n" + "=" * 82)
    print("🔄 SCENARIO 2 (Direction 2): LangChain Specialist ──[A2A]──> Google ADK Server (:8001)")
    print("=" * 82)
    prompt_2 = (
        "Scan the SQLite database for products with hardware defect rates >= 8% and "
        "consult the remote Google ADK Policy Agent via A2A to authorize supplier restock freezes."
    )
    print(f"👤 User Prompt to LangChain (`LangChainDataSpecialistAgent`):\n   \"{prompt_2}\"\n")
    res_2 = await run_langchain_agent(prompt_2)
    trace_2 = res_2.get("a2a_outbound_trace")
    if trace_2:
      print(
          f"📡 Outbound A2A JSON-RPC Request (`LangChain -> {trace_2['target_agent_card_url']}`):\n"
          f"{json.dumps(trace_2['jsonrpc_request'], indent=2)}\n"
      )
    print(res_2["response_text"])

  print("\n" + "=" * 82)
  print("✅ Bidirectional A2A Demo Completed Successfully!")
  print("💡 Tip: Run `uv run python web_ui.py` to open the Interactive A2A Inspector UI on http://localhost:8080")
  print("=" * 82)


if __name__ == "__main__":
  asyncio.run(main())
