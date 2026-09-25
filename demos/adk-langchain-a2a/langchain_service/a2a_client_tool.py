"""LangChain A2A Client Tool (`LangChain -> Google ADK A2A Server`).

Enables the LangChain / LangGraph SQL Specialist Agent (running on Port 8002)
to discover and invoke the Google ADK Policy & Operations A2A Server (running on Port 8001)
using the open Agent2Agent (A2A) JSON-RPC protocol (`/.well-known/agent-card.json` + `message/send`).
"""

from __future__ import annotations

import asyncio
import json
import os
from typing import Any
import uuid

import httpx
from langchain_core.tools import tool

DEFAULT_ADK_A2A_URL = os.getenv("ADK_A2A_BASE_URL", "http://127.0.0.1:8001")

# Optional in-process ASGI app override used by unit tests when not binding TCP sockets
_IN_PROCESS_ADK_ASGI_APP: Any = None


def set_in_process_adk_app(app: Any) -> None:
  """Registers an in-process Starlette ASGI app for zero-socket unit testing."""
  global _IN_PROCESS_ADK_ASGI_APP
  _IN_PROCESS_ADK_ASGI_APP = app


def _extract_text_from_a2a_result(payload: dict[str, Any]) -> str:
  """Extracts human-readable text from an A2A v0.3 or v1.0 JSON-RPC response payload."""
  result = payload.get("result", payload)
  if isinstance(result, dict):
    # Check status.message.parts (Task object)
    status = result.get("status", {})
    if isinstance(status, dict):
      msg = status.get("message", {})
      if isinstance(msg, dict):
        parts = msg.get("parts", [])
        texts = [
            p.get("text", "")
            for p in parts
            if isinstance(p, dict) and p.get("text")
        ]
        if texts:
          return "\n".join(texts)

    # Check artifacts[].parts[]
    artifacts = result.get("artifacts", [])
    if isinstance(artifacts, list):
      art_texts: list[str] = []
      for art in artifacts:
        if isinstance(art, dict):
          for part in art.get("parts", []):
            if isinstance(part, dict) and part.get("text"):
              art_texts.append(part["text"])
      if art_texts:
        return "\n".join(art_texts)

    # Check history[].parts[] (last agent message)
    history = result.get("history", [])
    if isinstance(history, list):
      for item in reversed(history):
        if isinstance(item, dict) and item.get("role") in ("agent", "ROLE_AGENT", 2):
          parts = item.get("parts", [])
          texts = [
              p.get("text", "")
              for p in parts
              if isinstance(p, dict) and p.get("text")
          ]
          if texts:
            return "\n".join(texts)

    # Direct Message object parts
    parts = result.get("parts", [])
    if isinstance(parts, list):
      texts = [
          p.get("text", "")
          for p in parts
          if isinstance(p, dict) and p.get("text")
      ]
      if texts:
        return "\n".join(texts)

  return json.dumps(result, indent=2)


async def send_a2a_message_to_adk_async(
    policy_question: str,
    adk_base_url: str | None = None,
) -> dict[str, Any]:
  """Discovers the ADK Agent Card on `:8001` and sends an A2A `message/send` JSON-RPC request."""
  base_url = (adk_base_url or DEFAULT_ADK_A2A_URL).rstrip("/")
  # Attach [A2A_HOP=1] anti-recursion guard so the ADK specialist uses local policy tools
  guarded_prompt = (
      f"[A2A_HOP=1] {policy_question}"
      if "[A2A_HOP=" not in policy_question
      else policy_question
  )

  rpc_request = {
      "jsonrpc": "2.0",
      "id": f"lc-to-adk-{uuid.uuid4().hex[:8]}",
      "method": "message/send",
      "params": {
          "message": {
              "messageId": f"msg-{uuid.uuid4().hex[:10]}",
              "role": "user",
              "parts": [{"kind": "text", "text": guarded_prompt}],
          }
      },
  }

  client_kwargs: dict[str, Any] = {"timeout": 30.0}
  if _IN_PROCESS_ADK_ASGI_APP is not None:
    client_kwargs["transport"] = httpx.ASGITransport(app=_IN_PROCESS_ADK_ASGI_APP)
    client_kwargs["base_url"] = base_url

  async with httpx.AsyncClient(**client_kwargs) as client:
    card_url = (
        "/.well-known/agent-card.json"
        if _IN_PROCESS_ADK_ASGI_APP is not None
        else f"{base_url}/.well-known/agent-card.json"
    )
    rpc_url = "/" if _IN_PROCESS_ADK_ASGI_APP is not None else f"{base_url}/"

    card_resp = await client.get(card_url)
    card_resp.raise_for_status()
    agent_card = card_resp.json()

    rpc_resp = await client.post(rpc_url, json=rpc_request)
    rpc_resp.raise_for_status()
    rpc_payload = rpc_resp.json()

  extracted_text = _extract_text_from_a2a_result(rpc_payload)
  return {
      "direction": "LangChain -> Google ADK (A2A JSON-RPC)",
      "target_agent_card_url": f"{base_url}/.well-known/agent-card.json",
      "discovered_agent_name": agent_card.get("name", "AdkPolicyA2aService"),
      "jsonrpc_request": rpc_request,
      "jsonrpc_response": rpc_payload,
      "adk_policy_answer": extracted_text,
  }


@tool
def consult_adk_policy_agent_via_a2a(policy_question: str) -> str:
  """Consult the remote Google ADK Policy & Operations Agent over the Agent2Agent (A2A) protocol (`http://127.0.0.1:8001`).

  Use this tool whenever you need corporate policy adjudication, VIP SLA breach compensation
  approval, or supplier restock hold authorization from the Google ADK agent.
  """
  try:
    try:
      loop = asyncio.get_running_loop()
    except RuntimeError:
      loop = None

    if loop and loop.is_running():
      # Run in a worker thread with its own event loop if called from a sync tool wrapper inside an async loop
      import concurrent.futures

      with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        result = pool.submit(
            lambda: asyncio.run(send_a2a_message_to_adk_async(policy_question))
        ).result(timeout=35)
    else:
      result = asyncio.run(send_a2a_message_to_adk_async(policy_question))

    return json.dumps(
        {
            "a2a_protocol": "HTTP/JSON-RPC 2.0 (message/send)",
            "target_agent": result["discovered_agent_name"],
            "agent_card_endpoint": result["target_agent_card_url"],
            "adk_policy_decision": result["adk_policy_answer"],
        },
        indent=2,
    )
  except Exception as exc:
    return json.dumps(
        {
            "a2a_protocol": "HTTP/JSON-RPC 2.0 (message/send)",
            "status": "error",
            "error": str(exc),
        },
        indent=2,
    )
