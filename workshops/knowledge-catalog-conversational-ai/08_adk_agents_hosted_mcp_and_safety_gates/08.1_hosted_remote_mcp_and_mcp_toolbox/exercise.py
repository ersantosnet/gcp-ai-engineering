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
"""Lesson 08.1 exercise: build least-privilege Hosted MCP and MCP Toolbox toolsets."""

from __future__ import annotations

from typing import Any


def build_hosted_mcp_toolsets(
    *,
    readonly: bool = True,
    protocol_version: str = "2026-07-28",
) -> dict[str, Any]:
    """Return 3 `McpToolset` instances keyed by endpoint URL from `HOSTED_MCP_ENDPOINTS`.

    Requirements:
    - Use `StreamableHTTPConnectionParams` with header `MCP-Protocol-Version: protocol_version`.
    - When `readonly=True`, exclude `create_*`, `update_*`, and `delete_*` tools from `tool_filter`.
    """
    raise NotImplementedError("Implement build_hosted_mcp_toolsets for Lesson 08.1.")


def build_toolbox_dataplex_toolset(server_url: str = "http://127.0.0.1:5000") -> Any:
    """Return a `ToolboxToolset` exposing `["search_aspect_types"]`.

    Requirements:
    - Permit `https://` for any host and `http://` strictly for `127.0.0.1` / `localhost`.
    - Raise `ValueError` for non-loopback plaintext HTTP URLs.
    """
    raise NotImplementedError("Implement build_toolbox_dataplex_toolset for Lesson 08.1.")


def render_lineage_toolbox_yaml(project_id: str) -> str:
    """Render valid YAML mapping `datalineage-search-lineage` to tool name `search_lineage`."""
    raise NotImplementedError("Implement render_lineage_toolbox_yaml for Lesson 08.1.")
