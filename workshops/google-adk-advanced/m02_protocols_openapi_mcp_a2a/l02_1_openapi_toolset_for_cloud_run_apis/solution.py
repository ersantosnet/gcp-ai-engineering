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
"""Reference solution for Lesson l02_1: Filtered Read-Only OpenAPIToolset with SSRF Guard."""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Callable, Sequence
from typing import Any

from adk_lab.offline import is_offline_mode, offline_mode_context
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.tools.openapi_tool import OpenAPIToolset

if __package__:
    from .agent import OPENAPI_SPEC, id_token_header_provider
else:
    from agent import OPENAPI_SPEC, id_token_header_provider


def build_filtered_openapi_toolset(
    spec_dict: dict[str, Any],
    allowed_operations: Sequence[str],
    token_provider: Callable[[ReadonlyContext], dict[str, str]] | None = None,
) -> OpenAPIToolset:
    """Return a least-privilege OpenAPIToolset restricting operations and blocking SSRF."""
    return OpenAPIToolset(
        spec_dict=spec_dict,
        tool_filter=list(allowed_operations),
        header_provider=token_provider,
        allow_private_network_access=False,
    )


async def run_checks() -> None:
    """Verify operation filtering and SSRF rejection of loopback http://127.0.0.1:8080."""
    filtered = build_filtered_openapi_toolset(
        OPENAPI_SPEC,
        allowed_operations=["get_thelook_product"],
        token_provider=id_token_header_provider,
    )
    tools = await filtered.get_tools()
    names = [t.name for t in tools]
    assert names == ["get_thelook_product"], f"Expected only ['get_thelook_product'], got {names}"

    loopback_spec = {
        "openapi": "3.0.3",
        "info": {"title": "Loopback Probe", "version": "1.0.0"},
        "servers": [{"url": "http://127.0.0.1:8080"}],
        "paths": {
            "/admin/secrets": {
                "get": {
                    "operationId": "read_local_admin",
                    "responses": {"200": {"description": "ok"}},
                }
            }
        },
    }
    ssrf_toolset = build_filtered_openapi_toolset(loopback_spec, ["read_local_admin"])
    ssrf_tools = await ssrf_toolset.get_tools()
    blocked_err = ""
    try:
        res = await ssrf_tools[0].run_async(args={}, tool_context=None)  # type: ignore[arg-type]
        if isinstance(res, dict) and "error" in res:
            blocked_err = str(res["error"])
    except ValueError as exc:
        blocked_err = str(exc)
    assert "Blocked host: 127.0.0.1" in blocked_err, f"Expected SSRF block, got {blocked_err!r}"
    print("[offline] l02_1 solution checks passed (tool_filter + 127.0.0.1 SSRF rejection verified).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l02_1 solution.")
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
