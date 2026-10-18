"""FastAPI Production Microservice wrapping Google ADK Agent.

Exposes:
- GET /health: Liveness and readiness probe for Kubernetes / Cloud Run.
- POST /sessions: Create durable or memory-backed agent sessions.
- POST /chat: Server-Sent Events (SSE) streaming endpoint delivering real-time tokens & tool calls.
"""
import os

import json
from typing import AsyncGenerator
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agent import root_agent

app = FastAPI(
    title="ADK Production Microservice",
    description="Custom microservice exposing ADK Agents with SSE streaming and health checks.",
    version="1.0.0",
)

session_service = InMemorySessionService()
runner = Runner(
    agent=root_agent,
    session_service=session_service,
    app_name="finops_microservice_app",
)


class CreateSessionRequest(BaseModel):
    user_id: str


class ChatRequest(BaseModel):
    user_id: str
    session_id: str
    message: str


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Liveness & readiness probe for Kubernetes and Cloud Run."""
    return {
        "status": "healthy",
        "service": "adk-finops-microservice",
        "agent": root_agent.name,
        "model": os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    }


@app.post("/sessions")
async def create_session(req: CreateSessionRequest) -> dict[str, str]:
    """Provisions a new agent session."""
    session = await session_service.create_session(
        app_name="finops_microservice_app", user_id=req.user_id
    )
    return {
        "session_id": session.id,
        "user_id": session.user_id,
        "app_name": session.app_name,
    }


async def sse_event_generator(req: ChatRequest) -> AsyncGenerator[str, None]:
    """Asynchronous generator streaming Server-Sent Events (SSE)."""
    user_content = types.Content(
        role="user",
        parts=[types.Part.from_text(text=req.message)],
    )

    async for event in runner.run_async(
        user_id=req.user_id,
        session_id=req.session_id,
        new_message=user_content,
    ):
        # Stream tool calls
        for call in event.get_function_calls():
            payload = json.dumps({"event": "tool_call", "name": call.name, "args": call.args})
            yield f"data: {payload}\n\n"

        # Stream tool responses
        for resp in event.get_function_responses():
            payload = json.dumps({"event": "tool_response", "response": resp.response})
            yield f"data: {payload}\n\n"

        # Stream generated text parts
        if event.content and event.content.parts:
            for part in event.content.parts:
                if part.text:
                    payload = json.dumps({"event": "message", "text": part.text})
                    yield f"data: {payload}\n\n"

    done_payload = json.dumps({"event": "done"})
    yield f"data: {done_payload}\n\n"


@app.post("/chat")
async def chat_endpoint(req: ChatRequest) -> StreamingResponse:
    """Server-Sent Events (SSE) streaming endpoint."""
    return StreamingResponse(
        sse_event_generator(req),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
