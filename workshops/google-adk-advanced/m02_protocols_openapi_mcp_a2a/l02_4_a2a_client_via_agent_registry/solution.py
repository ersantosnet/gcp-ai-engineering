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
"""Reference solution for Lesson l02_4: Agent Registry Resource Formatting & AgentCard Validation."""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Mapping
from typing import Any

import httpx
from adk_lab.offline import is_offline_mode, offline_mode_context
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.agents import LlmAgent


def format_registry_agent_resource(project_id: str, location: str, agent_id: str) -> str:
    """Format and validate a canonical Google Cloud Agent Registry agent resource name."""
    proj = project_id.strip()
    loc = location.strip()
    aid = agent_id.strip()
    if not proj or not loc or not aid:
        raise ValueError("project_id, location, and agent_id must all be non-empty.")
    return f"projects/{proj}/locations/{loc}/agents/{aid}"


def validate_agent_card_endpoints(card_dict: Mapping[str, Any]) -> tuple[bool, str]:
    """Validate that an A2A AgentCard advertises non-empty skills and valid HTTP(S) endpoint(s)."""
    skills = card_dict.get("skills")
    if not isinstance(skills, list) or not skills:
        return False, "missing_skills"

    urls: list[str] = []
    direct_url = card_dict.get("url")
    if isinstance(direct_url, str) and direct_url.strip():
        urls.append(direct_url.strip())
    interfaces = card_dict.get("supportedInterfaces") or card_dict.get("supported_interfaces") or []
    if isinstance(interfaces, list):
        for iface in interfaces:
            if isinstance(iface, Mapping) and isinstance(iface.get("url"), str):
                urls.append(iface["url"].strip())
    if not urls or not all(u.startswith(("http://", "https://")) for u in urls):
        return False, "invalid_or_missing_endpoint_url"
    return True, "valid"


async def run_checks() -> None:
    """Assert canonical Agent Registry resource formatting and validation of a real `to_a2a` card."""
    res = format_registry_agent_resource("my-project-id", "us-central1", "thelook-fx-specialist")
    assert res == "projects/my-project-id/locations/us-central1/agents/thelook-fx-specialist"
    try:
        format_registry_agent_resource("", "us-central1", "thelook-fx-specialist")
        raise AssertionError("Expected ValueError for empty project_id.")
    except ValueError:
        pass

    fx_agent = LlmAgent(
        name="sol_fx_a2a_agent",
        model="gemini-3.8-flash",
        description="Converts TheLook regional currency totals over A2A.",
    )
    asgi_app = to_a2a(fx_agent, host="127.0.0.1", port=8001, protocol="http")
    async with asgi_app.router.lifespan_context(asgi_app), httpx.AsyncClient(
        transport=httpx.ASGITransport(app=asgi_app), base_url="http://127.0.0.1:8001"
    ) as client:
        card = dict((await client.get("/.well-known/agent-card.json")).json())

    assert validate_agent_card_endpoints(card) == (True, "valid")
    assert validate_agent_card_endpoints({"name": "bad", "skills": []}) == (False, "missing_skills")
    print("[offline] l02_4 solution checks passed (Registry URI & live to_a2a AgentCard validated).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l02_4 solution.")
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
