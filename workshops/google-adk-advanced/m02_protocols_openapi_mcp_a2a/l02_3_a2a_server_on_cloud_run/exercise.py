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
"""Exercise stub for Lesson l02_3: Build and Inspect an In-Process A2A ASGI Service."""

from __future__ import annotations

from typing import Any


def build_a2a_service(
    agent: Any,
    host: str = "127.0.0.1",
    port: int = 8001,
    rpc_path: str = "",
) -> Any:
    """Wrap `agent` in an A2A Starlette ASGI app using `google.adk.a2a.utils.agent_to_a2a.to_a2a`."""
    raise NotImplementedError(
        "TODO: Implement build_a2a_service(agent, host='127.0.0.1', port=8001, rpc_path='')."
    )


async def fetch_agent_card(asgi_app: Any) -> dict[str, Any]:
    """Start `asgi_app.router.lifespan_context` and fetch `/.well-known/agent-card.json` via httpx.ASGITransport."""
    raise NotImplementedError(
        "TODO: Implement async fetch_agent_card(asgi_app) using httpx.ASGITransport."
    )


def run_checks() -> None:
    """Verify A2A service construction and in-process AgentCard HTTP 200 response."""
    build_a2a_service(None)


if __name__ == "__main__":
    run_checks()
