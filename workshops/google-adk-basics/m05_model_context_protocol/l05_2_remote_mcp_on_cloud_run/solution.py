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
"""Lesson l05_2 Reference Solution — Streamable HTTP Cloud Run MCP Toolset Builder."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from urllib.parse import urlparse

from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams


def build_cloud_run_mcp_toolset(service_url: str) -> McpToolset:
    """Build an authenticated `McpToolset` over GA `StreamableHTTPConnectionParams`."""
    parsed = urlparse(service_url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.path.endswith("/mcp"):
        raise ValueError(f"Streamable HTTP MCP URL must use http(s) and end with /mcp: {service_url!r}")
    if parsed.port == 8000:
        raise ValueError("Port 8000 is reserved for `adk web`; bind local MCP servers to 8081 or 8082.")

    def _headers(readonly_context: ReadonlyContext) -> dict[str, str]:
        if service_url.startswith("https://"):
            from google.auth.transport.requests import Request
            from google.oauth2 import id_token

            audience = service_url.removesuffix("/mcp")
            token = id_token.fetch_id_token(Request(), audience)
            return {"Authorization": f"Bearer {token}"}
        return {"X-ADK-Session-Id": readonly_context.session.id}

    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(url=service_url.strip(), timeout=15.0),
        header_provider=_headers,
    )


def run_checks() -> None:
    """Verify Streamable HTTP config, non-8000 guard, and header_provider attachment."""
    try:
        build_cloud_run_mcp_toolset("http://127.0.0.1:8000/mcp")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for port 8000 collision")

    try:
        build_cloud_run_mcp_toolset("http://127.0.0.1:8081/sse")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for legacy /sse path")

    ts = build_cloud_run_mcp_toolset("http://127.0.0.1:8081/mcp")
    assert isinstance(ts._connection_params, StreamableHTTPConnectionParams)
    assert ts._header_provider is not None
    print("[offline] l05_2 solution checks passed (StreamableHTTPConnectionParams on 127.0.0.1:8081/mcp).")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l05_2 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    parser.parse_known_args(argv)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
