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
"""Lesson 08.1 demo: 3 Hosted Remote MCP endpoints (15 unique tools) & local MCP Toolbox."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams  # noqa: E402
from google.adk.tools.toolbox_toolset import ToolboxToolset  # noqa: E402
from kc_ai_lab.catalog_ops import HOSTED_MCP_ENDPOINTS  # noqa: E402
from kc_ai_lab.config import load_config  # noqa: E402
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402

MCP_PROTOCOL_VERSION: str = "2026-07-28"
MIN_TOOLBOX_VERSION: str = "v0.31.0"
PREBUILT_DATAPLEX_TOOL: str = "search_aspect_types"
MUTATING_PREFIXES: tuple[str, ...] = ("create_", "update_", "delete_")
DEFAULT_TOOLBOX_URL: str = "http://127.0.0.1:5000"


def filter_readonly_tools(tools: Sequence[str]) -> list[str]:
    """Strip mutating `create_*`, `update_*`, and `delete_*` MCP tools for analyst agents."""
    return [name for name in tools if not name.startswith(MUTATING_PREFIXES)]


def build_hosted_mcp_toolsets(
    *,
    readonly: bool = True,
    protocol_version: str = MCP_PROTOCOL_VERSION,
    timeout_s: float = 30.0,
) -> dict[str, McpToolset]:
    """Construct real ADK `McpToolset` instances for all 3 hosted Knowledge Catalog MCP servers."""
    if timeout_s <= 0:
        raise ValueError("`timeout_s` must be > 0.")
    toolsets: dict[str, McpToolset] = {}
    for endpoint, all_tools in HOSTED_MCP_ENDPOINTS.items():
        parsed = urlparse(endpoint)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError(f"Hosted MCP endpoint must use HTTPS: {endpoint!r}")
        selected = filter_readonly_tools(all_tools) if readonly else list(all_tools)
        params = StreamableHTTPConnectionParams(
            url=endpoint,
            headers={"MCP-Protocol-Version": protocol_version},
            timeout=timeout_s,
        )
        toolsets[endpoint] = McpToolset(connection_params=params, tool_filter=selected)
    return toolsets


def build_toolbox_dataplex_toolset(
    server_url: str = DEFAULT_TOOLBOX_URL,
    *,
    tool_names: Sequence[str] = (PREBUILT_DATAPLEX_TOOL,),
) -> ToolboxToolset:
    """Create an ADK `ToolboxToolset` backed by `toolbox-adk==1.4.0` (HTTPS or loopback HTTP)."""
    parsed = urlparse(server_url)
    is_loopback = parsed.hostname in {"127.0.0.1", "localhost"}
    if parsed.scheme not in {"https", "http"} or not parsed.netloc:
        raise ValueError(f"Invalid MCP Toolbox server URL: {server_url!r}")
    if parsed.scheme == "http" and not is_loopback:
        raise ValueError(f"Plaintext HTTP is restricted to loopback hosts, got {server_url!r}")
    cleaned = [t.strip() for t in tool_names if t.strip()]
    if not cleaned:
        raise ValueError("`tool_names` must contain at least one tool name.")
    return ToolboxToolset(server_url=server_url, tool_names=cleaned)


def render_lineage_toolbox_yaml(project_id: str) -> str:
    """Render declarative MCP Toolbox `--config` YAML mapping `datalineage-search-lineage`."""
    if not project_id.strip():
        raise ValueError("`project_id` must be non-empty.")
    spec = {
        "sources": {
            "kc-lineage-source": {
                "kind": "datalineage",
                "project": project_id.strip(),
            }
        },
        "tools": {
            "search_lineage": {
                "kind": "datalineage-search-lineage",
                "source": "kc-lineage-source",
                "description": (
                    "Search upstream and downstream Data Lineage links for a fully qualified name."
                ),
            }
        },
        "toolsets": {"kc_lineage_readonly": ["search_lineage"]},
    }
    return yaml.safe_dump(spec, sort_keys=False)


def build_demo_summary(project_label: str) -> dict[str, Any]:
    """Assemble and validate both Hosted Remote MCP and local MCP Toolbox bindings."""
    readonly_sets = build_hosted_mcp_toolsets(readonly=True)
    full_sets = build_hosted_mcp_toolsets(readonly=False)
    toolbox_ts = build_toolbox_dataplex_toolset(DEFAULT_TOOLBOX_URL)
    lineage_yaml = render_lineage_toolbox_yaml(project_label)
    parsed_yaml = yaml.safe_load(lineage_yaml)

    unique_tools = {t for tools in HOSTED_MCP_ENDPOINTS.values() for t in tools}
    if len(unique_tools) != 15:
        raise AssertionError(f"Expected 15 unique hosted MCP tools, got {len(unique_tools)}")

    return {
        "lesson": "08.1",
        "protocol_version": MCP_PROTOCOL_VERSION,
        "hosted_endpoint_count": len(readonly_sets),
        "total_unique_hosted_tools": len(unique_tools),
        "endpoints": [
            {
                "url": url,
                "full_tool_count": len(full_sets[url].tool_filter or ()),
                "readonly_tools": list(ts.tool_filter or ()),
            }
            for url, ts in readonly_sets.items()
        ],
        "mcp_toolbox": {
            "min_binary_version": MIN_TOOLBOX_VERSION,
            "prebuilt_stdio_cmd": "toolbox --prebuilt dataplex --stdio",
            "required_env": "DATAPLEX_PROJECT",
            "prebuilt_tool": PREBUILT_DATAPLEX_TOOL,
            "toolset_class": type(toolbox_ts).__name__,
            "lineage_yaml_tool_kind": parsed_yaml["tools"]["search_lineage"]["kind"],
            "lineage_yaml_exposed_name": "search_lineage",
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print MCP & Toolbox plan.")
    parser.add_argument("--dry-run", action="store_true", help="Instantiate toolsets offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        label = cfg.masked_project_id if cfg.is_valid_project else "example-project"
        print(json.dumps(build_demo_summary(label), indent=2))
        return 0

    try:
        cfg = verify_gcp_preflight(
            check_live_apis=True,
            required_apis=("dataplex.googleapis.com", "datalineage.googleapis.com"),
        )
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    summary = build_demo_summary(cfg.masked_project_id)
    summary["live_apis_verified"] = True
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
