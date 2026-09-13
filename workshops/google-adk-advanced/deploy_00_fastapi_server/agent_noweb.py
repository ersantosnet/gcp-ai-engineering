"""Standalone Offline Runner for FastAPI Production Microservice.

Demonstrates:
1. Running in-process integration tests against the FastAPI application using TestClient.
2. Probing `GET /health` to verify Kubernetes liveness / readiness checks.
3. Creating a session via `POST /sessions`.
4. Streaming conversational events and tool invocations via `POST /chat` over Server-Sent Events (SSE).
"""

import json
from dotenv import load_dotenv
from fastapi.testclient import TestClient

from server import app

load_dotenv()


def main() -> None:
    print("=" * 75)
    print("  ADK ADVANCED: FASTAPI PRODUCTION MICROSERVICE (SSE STREAMING)")
    print("=" * 75)

    client = TestClient(app)

    # -------------------------------------------------------------------------
    # TEST 1: Health Check (Liveness Probe)
    # -------------------------------------------------------------------------
    print("\n[Step 1] Testing Liveness / Readiness Probe: GET /health...")
    health_resp = client.get("/health")
    print(f"  HTTP Status Code: {health_resp.status_code}")
    print(f"  Health Payload:   {health_resp.json()}")
    assert health_resp.status_code == 200
    assert health_resp.json()["status"] == "healthy"
    print("  ✓ Liveness probe passed successfully!")

    # -------------------------------------------------------------------------
    # TEST 2: Create Session
    # -------------------------------------------------------------------------
    print("\n[Step 2] Provisioning Session: POST /sessions...")
    session_req = {"user_id": "finops_analyst_01"}
    session_resp = client.post("/sessions", json=session_req)
    print(f"  HTTP Status Code: {session_resp.status_code}")
    session_data = session_resp.json()
    session_id = session_data["session_id"]
    print(f"  Session Created:  ID: {session_id} | User: {session_data['user_id']}")
    assert session_resp.status_code == 200
    assert session_id is not None
    print("  ✓ Session created successfully!")

    # -------------------------------------------------------------------------
    # TEST 3: Streaming Chat (Server-Sent Events - SSE)
    # -------------------------------------------------------------------------
    print("\n[Step 3] Dispatching Streaming Request: POST /chat (Server-Sent Events)...")
    chat_payload = {
        "user_id": "finops_analyst_01",
        "session_id": session_id,
        "message": "What is our current monthly spend on account 01A2B3-4C5D6E?",
    }
    print(f"  Request Payload:  {chat_payload}")

    with client.stream("POST", "/chat", json=chat_payload) as response:
        print(f"  HTTP Status Code: {response.status_code}")
        print(f"  Content-Type:     {response.headers.get('content-type')}")
        assert response.status_code == 200

        print("\n  [Inbound SSE Stream Events]:")
        for line in response.iter_lines():
            if line and line.startswith("data: "):
                raw_data = line[6:]
                try:
                    event_data = json.loads(raw_data)
                    event_type = event_data.get("event")
                    if event_type == "tool_call":
                        print(f"    🛠️  [SSE Tool Call]: {event_data.get('name')}({event_data.get('args')})")
                    elif event_type == "tool_response":
                        print(f"    📥 [SSE Tool Response]: {event_data.get('response')}")
                    elif event_type == "message":
                        print(f"    🤖 [SSE Token Chunk]: {event_data.get('text')}")
                    elif event_type == "done":
                        print("    🏁 [SSE Stream Complete]: Stream terminated gracefully.")
                except json.JSONDecodeError:
                    print(f"    -> Raw Line: {line}")

    print("\n" + "=" * 75)
    print("✅ FastAPI Microservice Deployment Verified Successfully!")
    print("=" * 75)


if __name__ == "__main__":
    main()
