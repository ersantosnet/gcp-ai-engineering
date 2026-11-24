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
"""Lesson l05_2 Exercise — Streamable HTTP Cloud Run MCP Toolset Builder."""

from __future__ import annotations

from google.adk.tools.mcp_tool import McpToolset


def build_cloud_run_mcp_toolset(service_url: str) -> McpToolset:
    """TODO 1: Build an authenticated `McpToolset` over GA `StreamableHTTPConnectionParams`.

    Requirements:
      - Reject URLs that do not end with `/mcp` (`ValueError`).
      - Reject local `:8000` URLs that clash with `adk web` (`ValueError`).
      - Use `StreamableHTTPConnectionParams` (never deprecated `SseConnectionParams`).
      - Attach a `header_provider` callable returning OIDC Bearer headers for `https://`
        or `{"X-ADK-Session-Id": context.session.id}` for loopback URLs.
    """
    raise NotImplementedError("TODO 1: Implement build_cloud_run_mcp_toolset(service_url).")


def run_checks() -> None:
    """Run exercise assertions (raises NotImplementedError until implemented)."""
    build_cloud_run_mcp_toolset("http://127.0.0.1:8081/mcp")


if __name__ == "__main__":
    run_checks()
