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
"""Lesson 08.1 reference solution: Hosted Remote MCP & local MCP Toolbox toolsets."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from urllib.parse import urlparse

import yaml

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams  # noqa: E402
from google.adk.tools.toolbox_toolset import ToolboxToolset  # noqa: E402
from kc_ai_lab.catalog_ops import HOSTED_MCP_ENDPOINTS  # noqa: E402
from kc_ai_lab.config import load_config  # noqa: E402

_MUTATING_PREFIXES: tuple[str, ...] = ("create_", "update_", "delete_")


def build_hosted_mcp_toolsets(
    *,
    readonly: bool = True,
    protocol_version: str = "2026-07-28",
) -> dict[str, McpToolset]:
    """Return 3 `McpToolset` instances with least-privilege `tool_filter` allowlists."""
    result: dict[str, McpToolset] = {}
    for url, tools in HOSTED_MCP_ENDPOINTS.items():
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError(f"Hosted MCP URL must be HTTPS: {url!r}")
        allowlist = (
            [t for t in tools if not t.startswith(_MUTATING_PREFIXES)]
            if readonly
            else list(tools)
        )
        result[url] = McpToolset(
            connection_params=StreamableHTTPConnectionParams(
                url=url,
                headers={"MCP-Protocol-Version": protocol_version},
                timeout=30.0,
            ),
            tool_filter=allowlist,
        )
    return result


def build_toolbox_dataplex_toolset(server_url: str = "http://127.0.0.1:5000") -> ToolboxToolset:
    """Return a `ToolboxToolset` exposing the verified `search_aspect_types` prebuilt tool."""
    parsed = urlparse(server_url)
    if parsed.scheme not in {"https", "http"} or not parsed.netloc:
        raise ValueError(f"Invalid Toolbox URL: {server_url!r}")
    if parsed.scheme == "http" and parsed.hostname not in {"127.0.0.1", "localhost"}:
        raise ValueError(f"Non-loopback plaintext HTTP rejected: {server_url!r}")
    return ToolboxToolset(server_url=server_url, tool_names=["search_aspect_types"])


def render_lineage_toolbox_yaml(project_id: str) -> str:
    """Render MCP Toolbox `--config` YAML mapping `datalineage-search-lineage` -> `search_lineage`."""
    clean = project_id.strip()
    if not clean:
        raise ValueError("`project_id` must be non-empty.")
    doc = {
        "sources": {"kc-lineage": {"kind": "datalineage", "project": clean}},
        "tools": {
            "search_lineage": {
                "kind": "datalineage-search-lineage",
                "source": "kc-lineage",
                "description": "Search Data Lineage links for a fully qualified asset name.",
            }
        },
        "toolsets": {"kc_lineage_readonly": ["search_lineage"]},
    }
    return yaml.safe_dump(doc, sort_keys=False)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print solution plan.")
    parser.add_argument("--dry-run", action="store_true", help="Self-verify solution offline.")
    parser.parse_args(list(argv) if argv is not None else None)

    cfg = load_config()
    label = cfg.masked_project_id if cfg.is_valid_project else "example-project"
    ro = build_hosted_mcp_toolsets(readonly=True)
    assert len(ro) == 3
    dp_tools = list(ro["https://dataplex.googleapis.com/mcp/data-products"].tool_filter or ())
    assert all(not t.startswith(_MUTATING_PREFIXES) for t in dp_tools)
    assert "get_operation" in dp_tools
    tb = build_toolbox_dataplex_toolset()
    parsed = yaml.safe_load(render_lineage_toolbox_yaml(label))
    assert parsed["tools"]["search_lineage"]["kind"] == "datalineage-search-lineage"

    print(
        json.dumps(
            {
                "lesson": "08.1",
                "status": "verified",
                "hosted_endpoints": len(ro),
                "readonly_data_product_tools": dp_tools,
                "toolbox_type": type(tb).__name__,
                "lineage_tool_kind": parsed["tools"]["search_lineage"]["kind"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
