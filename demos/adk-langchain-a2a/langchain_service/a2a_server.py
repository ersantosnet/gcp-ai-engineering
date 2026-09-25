"""LangChain A2A Protocol Server (`127.0.0.1:8002`).

Wraps the LangChain / LangGraph SQL & Data Specialist Agent inside an A2A `AgentExecutor`
and exposes a Starlette ASGI application with:
  - `GET /.well-known/agent-card.json` — Standard A2A Agent Card discovery manifest
  - `POST /`                           — Standard A2A JSON-RPC 2.0 endpoint (`message/send`)
"""

from __future__ import annotations

import os
import uuid

from a2a.server.agent_execution import AgentExecutor
from a2a.server.agent_execution import RequestContext
from a2a.server.events.event_queue import EventQueue
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import Part
from google.adk.a2a import _compat
from starlette.applications import Starlette

from data.seed_data import ensure_database
from langchain_service.lc_agent import run_langchain_agent


def build_langchain_agent_card_dict(
    host: str = "127.0.0.1", port: int = 8002
) -> dict:
  """Returns the JSON dictionary representation of the LangChain A2A Agent Card."""
  return {
      "name": "LangChainDataSpecialistAgent",
      "description": (
          "LangChain / LangGraph SQL & Data Analytics Specialist with read-only access "
          "to the E-Commerce Operations SQLite database (customers, products, orders, support_tickets) "
          "and outbound A2A consultation to the Google ADK Policy Agent."
      ),
      "url": f"http://{host}:{port}/",
      "version": "1.0.0",
      "defaultInputModes": ["text/plain"],
      "defaultOutputModes": ["text/plain"],
      "capabilities": {"streaming": False},
      "skills": [
          {
              "id": "vip_order_sql_analytics",
              "name": "VIP Order & Ticket SQL Analytics",
              "description": (
                  "Queries SQLite orders, customers, and support_tickets tables to identify "
                  "delayed or defective VIP Platinum and VIP Gold orders."
              ),
              "tags": ["sql", "sqlite", "orders", "vip", "langchain"],
          },
          {
              "id": "product_defect_anomaly_scan",
              "name": "Product Defect & Supplier Anomaly Detection",
              "description": (
                  "Identifies SKUs exceeding hardware defect thresholds and calculates total revenue exposure."
              ),
              "tags": ["sql", "defects", "inventory", "langgraph"],
          },
      ],
  }


class LangChainA2aAgentExecutor(AgentExecutor):
  """Bridges incoming A2A JSON-RPC requests to the LangChain / LangGraph Agent."""

  async def execute(
      self, context: RequestContext, event_queue: EventQueue
  ) -> None:
    ensure_database()
    user_input = ""
    if hasattr(context, "get_user_input"):
      user_input = context.get_user_input() or ""

    if not user_input and getattr(context, "message", None):
      parts = getattr(context.message, "parts", [])
      texts = []
      for part in parts:
        if hasattr(part, "text") and part.text:
          texts.append(part.text)
        elif hasattr(part, "root") and hasattr(part.root, "text"):
          texts.append(part.root.text)
      user_input = "\n".join(texts)

    # Mark incoming A2A task with [A2A_HOP=1] when called by a remote orchestrator (e.g., ADK RemoteA2aAgent)
    # unless the caller explicitly asked LangChain to orchestrate a forward A2A call to ADK.
    result = await run_langchain_agent(user_input)
    reply_text = result["response_text"]

    reply_message = _compat.make_message(
        message_id=f"lc-msg-{uuid.uuid4().hex[:10]}",
        role="agent",
        parts=[Part(text=reply_text)],
        task_id=context.task_id,
        context_id=context.context_id,
    )
    await event_queue.enqueue_event(reply_message)

  async def cancel(
      self, context: RequestContext, event_queue: EventQueue
  ) -> None:
    cancel_message = _compat.make_message(
        message_id=f"lc-cancel-{uuid.uuid4().hex[:8]}",
        role="agent",
        parts=[Part(text="LangChain A2A task canceled.")],
        task_id=context.task_id,
        context_id=context.context_id,
    )
    await event_queue.enqueue_event(cancel_message)


def create_langchain_a2a_app(
    host: str = "127.0.0.1", port: int = 8002
) -> Starlette:
  """Creates the Starlette ASGI application serving the LangChain A2A Agent on `:8002`."""
  ensure_database()
  app = Starlette()
  card_dict = build_langchain_agent_card_dict(host=host, port=port)
  agent_card = _compat.parse_agent_card(card_dict)
  _compat.attach_a2a_routes_to_app(
      app,
      agent_card=agent_card,
      agent_executor=LangChainA2aAgentExecutor(),
      task_store=InMemoryTaskStore(),
  )
  return app


app = create_langchain_a2a_app(
    host=os.getenv("LANGCHAIN_A2A_HOST", "127.0.0.1"),
    port=int(os.getenv("LANGCHAIN_A2A_PORT", "8002")),
)

if __name__ == "__main__":
  import uvicorn

  host = os.getenv("LANGCHAIN_A2A_HOST", "127.0.0.1")
  port = int(os.getenv("LANGCHAIN_A2A_PORT", "8002"))
  print(f"🚀 Starting LangChain A2A Server on http://{host}:{port}")
  print(f"🪪 Agent Card URL: http://{host}:{port}/.well-known/agent-card.json")
  uvicorn.run(app, host=host, port=port, log_level="info")
