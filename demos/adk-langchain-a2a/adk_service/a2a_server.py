"""Google ADK A2A Protocol Server (`127.0.0.1:8001`).

Exposes `adk_policy_specialist_agent` (`AdkPolicyA2aService`) as an Agent2Agent (A2A)
Starlette microservice using ADK's `to_a2a(...)` utility (`google.adk.a2a.utils.agent_to_a2a`),
augmented with `AdkResilientA2aExecutor` so incoming `message/send` requests from LangChain
execute ADK policy tools reliably both with live Gemini credentials and in offline environments.
"""

from __future__ import annotations

import os
import uuid

from a2a.server.agent_execution import AgentExecutor
from a2a.server.agent_execution import RequestContext
from a2a.server.events.event_queue import EventQueue
from a2a.types import Part
from google.adk.a2a import _compat
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from starlette.applications import Starlette

from adk_service.agent import adk_policy_specialist_agent
from adk_service.agent import run_adk_policy_specialist_locally
from data.seed_data import ensure_database


class AdkResilientA2aExecutor(AgentExecutor):
  """Executes incoming A2A requests against the Google ADK Policy Specialist Agent."""

  def __init__(self, runner=None):
    super().__init__()
    self._runner = runner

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

    result = await run_adk_policy_specialist_locally(user_input)
    reply_text = result["response_text"]

    reply_message = _compat.make_message(
        message_id=f"adk-msg-{uuid.uuid4().hex[:10]}",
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
        message_id=f"adk-cancel-{uuid.uuid4().hex[:8]}",
        role="agent",
        parts=[Part(text="Google ADK A2A task canceled.")],
        task_id=context.task_id,
        context_id=context.context_id,
    )
    await event_queue.enqueue_event(cancel_message)


def create_adk_a2a_app(host: str = "127.0.0.1", port: int = 8001) -> Starlette:
  """Uses Google ADK's `to_a2a()` to expose `adk_policy_specialist_agent` on `:8001`."""
  ensure_database()
  return to_a2a(
      adk_policy_specialist_agent,
      host=host,
      port=port,
      protocol="http",
      agent_executor_factory=lambda runner: AdkResilientA2aExecutor(runner),
  )


app = create_adk_a2a_app(
    host=os.getenv("ADK_A2A_HOST", "127.0.0.1"),
    port=int(os.getenv("ADK_A2A_PORT", "8001")),
)

if __name__ == "__main__":
  import uvicorn

  host = os.getenv("ADK_A2A_HOST", "127.0.0.1")
  port = int(os.getenv("ADK_A2A_PORT", "8001"))
  print(f"🚀 Starting Google ADK A2A Server (`to_a2a`) on http://{host}:{port}")
  print(f"🪪 Agent Card URL: http://{host}:{port}/.well-known/agent-card.json")
  uvicorn.run(app, host=host, port=port, log_level="info")
