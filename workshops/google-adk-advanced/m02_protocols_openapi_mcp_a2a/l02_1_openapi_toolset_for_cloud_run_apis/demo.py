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
"""6-stage demo runner for Lesson l02_1: OpenAPIToolset with OIDC Headers and SSRF Guard."""

from __future__ import annotations

import copy
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import httpx
from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.agents import LlmAgent, RunConfig
from google.adk.runners import InMemoryRunner
from google.adk.tools.openapi_tool import OpenAPIToolset
from google.genai import types

if __package__:
    from .agent import (
        OPENAPI_SPEC,
        id_token_header_provider,
        openapi_toolset,
        root_agent,
    )
else:
    from agent import (
        OPENAPI_SPEC,
        id_token_header_provider,
        openapi_toolset,
        root_agent,
    )

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l02_1_openapi_toolset_for_cloud_run_apis"
CAPTURED_HEADERS: list[dict[str, str]] = []


def _mock_cloud_run_api(request: httpx.Request) -> httpx.Response:
    """In-memory httpx.MockTransport simulating the private TheLook Cloud Run Inventory API."""
    CAPTURED_HEADERS.append(
        {
            "path": request.url.path,
            "authorization": request.headers.get("authorization", ""),
            "x_thelook_session": request.headers.get("x-thelook-session", ""),
        }
    )
    if request.url.path == "/v1/products/SKU-201":
        return httpx.Response(
            200,
            json={
                "product_id": "SKU-201",
                "category": "Outerwear & Coats",
                "brand": "NorthTrail",
                "retail_price_usd": 129.50,
            },
        )
    if request.url.path == "/v1/fulfillment/stock":
        return httpx.Response(
            200,
            json={
                "product_id": request.url.params.get("product_id", "SKU-201"),
                "region": request.url.params.get("region", "us-central1"),
                "units_available": 342,
                "reorder_point": 75,
            },
        )
    return httpx.Response(404, json={"error": "not_found"})


def _fetch_cloud_run_oidc_token(audience: str) -> str:
    """Fetch a live Google Cloud Run OIDC ID token when a private audience URL is configured."""
    from google.auth.transport.requests import Request as GoogleAuthRequest
    from google.oauth2 import id_token

    return str(id_token.fetch_id_token(GoogleAuthRequest(), audience=audience))


class _HeaderCapturingAsyncClient(httpx.AsyncClient):
    """AsyncClient subclass dropping empty per-request cookies to stay warning-free on httpx."""

    async def request(self, *args: Any, **kwargs: Any) -> httpx.Response:
        if not kwargs.get("cookies"):
            kwargs.pop("cookies", None)
        return await super().request(*args, **kwargs)


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Attach offline MockTransport or live Cloud Run OpenAPI server target."""
    cfg.apply_warning_free_env()
    CAPTURED_HEADERS.clear()
    if offline:
        # Production agent.py strictly enforces allow_private_network_access=False;
        # offline CI uses MockTransport with private-network check bypassed strictly
        # so airgapped sandboxes do not require external DNS for example.com.
        offline_toolset = OpenAPIToolset(
            spec_dict=copy.deepcopy(OPENAPI_SPEC),
            header_provider=id_token_header_provider,
            httpx_client_factory=lambda: _HeaderCapturingAsyncClient(
                transport=httpx.MockTransport(_mock_cloud_run_api)
            ),
            allow_private_network_access=True,
        )
        return LlmAgent(
            name=root_agent.name,
            model=cfg.gemini_model,
            description=root_agent.description,
            instruction=root_agent.instruction,
            tools=[offline_toolset],
        )

    live_url = os.getenv("THELOOK_CLOUD_RUN_API_URL", "").strip()
    if live_url:
        live_spec = copy.deepcopy(OPENAPI_SPEC)
        live_spec["servers"] = [{"url": live_url}]
        live_toolset = OpenAPIToolset(
            spec_dict=live_spec,
            header_provider=id_token_header_provider,
            allow_private_network_access=False,
        )
        return LlmAgent(
            name=root_agent.name,
            model=cfg.gemini_model,
            description=root_agent.description,
            instruction=root_agent.instruction,
            tools=[live_toolset],
        )
    return root_agent


async def run_openapi_turns(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Seed OIDC token state, execute OpenAPIToolset calls, and verify injected headers."""
    runner = InMemoryRunner(agent=target, app_name=LESSON_NAME)
    initial_state: dict[str, Any] = {}
    if offline:
        initial_state["cloud_run_id_token"] = "[offline-oidc-id-token]"
    else:
        live_url = os.getenv("THELOOK_CLOUD_RUN_API_URL", "").strip()
        if live_url:
            initial_state["cloud_run_id_token"] = _fetch_cloud_run_oidc_token(live_url)

    await runner.session_service.create_session(
        app_name=LESSON_NAME,
        user_id="analyst_01",
        session_id="openapi_s1",
        state=initial_state,
    )
    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="analyst_01",
            session_id="openapi_s1",
            new_message=msg,
            run_config=run_config,
        ):
            events.append(ev)

    assert getattr(openapi_toolset, "_allow_private_network_access", False) is False, (
        "Production agent.py OpenAPIToolset MUST enforce allow_private_network_access=False."
    )
    if offline:
        assert len(CAPTURED_HEADERS) == 2, f"Expected 2 OpenAPI HTTP calls, got {CAPTURED_HEADERS!r}"
        for rec in CAPTURED_HEADERS:
            assert rec["authorization"] == "Bearer [offline-oidc-id-token]", (
                f"Expected OIDC Bearer header from header_provider, got {rec!r}"
            )
            assert rec["x_thelook_session"] == "openapi_s1", (
                f"Expected X-TheLook-Session header, got {rec!r}"
            )
    final_events = [ev for ev in events if ev.is_final_response()]
    assert final_events, "Expected final text response from OpenAPI agent."
    session = await runner.session_service.get_session(
        app_name=LESSON_NAME, user_id="analyst_01", session_id="openapi_s1"
    )
    return {
        "events": events,
        "state": dict(getattr(session, "state", None) or {}),
        "extra": {"captured_header_count": len(CAPTURED_HEADERS)},
    }


async def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Prove ADK 2.15 OpenAPIToolset blocks SSRF against GCE metadata 169.254.169.254 by default."""
    ssrf_spec = {
        "openapi": "3.0.3",
        "info": {"title": "Metadata Probe", "version": "1.0.0"},
        "servers": [{"url": "http://169.254.169.254"}],
        "paths": {
            "/computeMetadata/v1/project/project-id": {
                "get": {
                    "operationId": "read_metadata_project",
                    "responses": {"200": {"description": "ok"}},
                }
            }
        },
    }
    guarded_toolset = OpenAPIToolset(spec_dict=ssrf_spec, allow_private_network_access=False)
    tools = await guarded_toolset.get_tools()
    assert len(tools) == 1
    caught = ""
    try:
        res = await tools[0].run_async(args={}, tool_context=None)  # type: ignore[arg-type]
        if isinstance(res, dict) and "error" in res:
            caught = str(res["error"])
    except (RuntimeError, ValueError, TypeError, OSError, LookupError) as exc:
        caught = f"{type(exc).__name__}: {exc}"
    assert "Blocked host: 169.254.169.254" in caught, (
        f"Expected ADK SSRF guard to block 169.254.169.254, got {caught!r}"
    )
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified ADK 2.15 SSRF private-network guard:\n"
        f"  OpenAPIToolset(allow_private_network_access=False) targeting GCE metadata returned -> {caught}"
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Look up TheLook SKU-201 product metadata and check fulfillment stock in us-central1."
        ],
        runner_fn=run_openapi_turns,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
