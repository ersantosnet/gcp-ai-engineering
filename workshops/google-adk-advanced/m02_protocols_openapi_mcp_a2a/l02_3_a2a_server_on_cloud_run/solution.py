# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Reference solution for Lesson l02_3: Build and Inspect an In-Process A2A ASGI Service."""

from __future__ import annotations

import argparse
import asyncio
import sys
from typing import Any

import httpx
from adk_lab.offline import is_offline_mode, offline_mode_context
from google.adk.a2a.utils.agent_to_a2a import to_a2a

if __package__:
    from .agent import root_agent
else:
    from agent import root_agent


def build_a2a_service(
    agent: Any,
    host: str = "127.0.0.1",
    port: int = 8001,
    rpc_path: str = "",
) -> Any:
    """Wrap `agent` into an A2A Starlette ASGI application."""
    return to_a2a(agent, host=host, port=port, protocol="http", rpc_path=rpc_path)


async def fetch_agent_card(asgi_app: Any) -> dict[str, Any]:
    """Fetch `/.well-known/agent-card.json` in-process using `httpx.ASGITransport`."""
    async with asgi_app.router.lifespan_context(asgi_app):
        transport = httpx.ASGITransport(app=asgi_app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:8001"
        ) as client:
            resp = await client.get("/.well-known/agent-card.json")
            assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
            return dict(resp.json())


async def run_checks() -> None:
    """Assert `build_a2a_service` and `fetch_agent_card` expose `thelook_fx_a2a_server` cleanly."""
    asgi_app = build_a2a_service(root_agent, host="127.0.0.1", port=8001, rpc_path="")
    card = await fetch_agent_card(asgi_app)
    assert card.get("name") == "thelook_fx_a2a_server"
    assert len(card.get("skills") or []) >= 1
    print("[offline] l02_3 solution checks passed (in-process A2A ASGI AgentCard HTTP 200 verified).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l02_3 solution.")
    parser.add_argument("--offline", action="store_true")
    args, _ = parser.parse_known_args()
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    with offline_mode_context(True):
        asyncio.run(run_checks())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
