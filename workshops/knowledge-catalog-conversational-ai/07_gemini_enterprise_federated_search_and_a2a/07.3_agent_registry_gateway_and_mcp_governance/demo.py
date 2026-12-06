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
"""Lesson 07.3 demo: Agent Registry, Agent Gateway, StreamableHTTP MCP, and direct-A2A bypass guard."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Collection, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from google.adk.tools.mcp_tool import StreamableHTTPConnectionParams  # noqa: E402
from kc_ai_lab.catalog_ops import HOSTED_MCP_ENDPOINTS, validate_regional_alignment  # noqa: E402
from kc_ai_lab.config import load_config  # noqa: E402
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402

DEFAULT_GATEWAY_HOST = "agent-gateway.us-central1.example.com"

READONLY_CATALOG_TOOLS: tuple[str, ...] = (
    "search_entries",
    "lookup_context",
    "lookup_entry",
)

CONNECTOR_VS_AGENT_MATRIX: tuple[dict[str, str], ...] = (
    {
        "dimension": "Table Blast Radius",
        "unscoped_connector": "All IAM-readable tables (includes staging dumps)",
        "scoped_data_agent": "Curated domain subset (<=20 recommended, 100 hard cap)",
    },
    {
        "dimension": "KPI Consistency",
        "unscoped_connector": "Ad-hoc NL2SQL per turn",
        "scoped_data_agent": "P1 @param ExampleQuery + P2 GlossaryTerm",
    },
    {
        "dimension": "Cost Controls",
        "unscoped_connector": "Project/user quotas only",
        "scoped_data_agent": "big_query_max_billed_bytes >= 50 MiB + data-agent-id labels",
    },
    {
        "dimension": "Recommended Audience",
        "unscoped_connector": "Data engineers doing interactive discovery",
        "scoped_data_agent": "Executives, finance, risk, and self-service analysts",
    },
)


def build_mcp_connection_params(url: str, *, timeout_s: float = 30.0) -> StreamableHTTPConnectionParams:
    """Create a validated HTTPS `StreamableHTTPConnectionParams` instance."""
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError(f"MCP StreamableHTTP URL must use HTTPS with a host, got {url!r}.")
    if timeout_s <= 0:
        raise ValueError("`timeout_s` must be > 0.")
    return StreamableHTTPConnectionParams(url=url, timeout=timeout_s)


def verify_gateway_enforced(target_url: str, *, approved_gateway_hosts: Collection[str]) -> dict[str, Any]:
    """Fail closed when an A2A URL points directly at an agent, bypassing Agent Gateway policies."""
    parsed = urlparse(target_url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError(f"A2A target URL must be HTTPS with a valid hostname: {target_url!r}.")
    approved_lower = {h.strip().lower() for h in approved_gateway_hosts if h.strip()}
    host = parsed.hostname.lower()
    if host not in approved_lower:
        raise ValueError(
            f"DIRECT-A2A BYPASS BLOCKED: host {host!r} is not in approved Agent Gateway hosts "
            f"{sorted(approved_lower)}. Direct A2A skips Agent Gateway policies."
        )
    return {"enforced": True, "gateway_host": host, "path": parsed.path}


def build_a2a_routes(base_url: str) -> dict[str, dict[str, str]]:
    """Construct canonical A2A v1 HTTP route descriptors (`card`, `send`, `stream`)."""
    clean = base_url.rstrip("/")
    return {
        "card": {"method": "GET", "url": f"{clean}/v1/card"},
        "send": {"method": "POST", "url": f"{clean}/v1/message:send"},
        "stream": {"method": "POST", "url": f"{clean}/v1/message:stream"},
    }


def build_registry_inventory(project_label: str, gateway_region: str) -> dict[str, Any]:
    """Build the governed Agent Registry + Gateway binding specification."""
    validate_regional_alignment("global", gateway_region)
    mcp_entries: list[dict[str, Any]] = []
    for url, tools in HOSTED_MCP_ENDPOINTS.items():
        params = build_mcp_connection_params(url)
        allowed_for_analyst = [t for t in tools if t in READONLY_CATALOG_TOOLS or t == "search_lineage"]
        mcp_entries.append(
            {
                "transport": "StreamableHTTP",
                "endpoint": params.url,
                "total_tools": len(tools),
                "analyst_readonly_filter": allowed_for_analyst,
                "write_tools_withheld": len(tools) - len(allowed_for_analyst),
            }
        )
    governed_a2a_url = f"https://{DEFAULT_GATEWAY_HOST}/agents/kc-ai-certified-analyst"
    gw_check = verify_gateway_enforced(
        governed_a2a_url,
        approved_gateway_hosts=(DEFAULT_GATEWAY_HOST,),
    )
    return {
        "registry_parent": f"projects/{project_label}/locations/{gateway_region}",
        "gateway_enforcement": gw_check,
        "a2a_routes": build_a2a_routes(governed_a2a_url),
        "hosted_mcp_servers": mcp_entries,
        "total_unique_hosted_tools": sum(len(t) for t in HOSTED_MCP_ENDPOINTS.values()),
        "connector_vs_agent_matrix": list(CONNECTOR_VS_AGENT_MATRIX),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print Registry/Gateway plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Verify StreamableHTTP & bypass guard offline.")
    args = parser.parse_args(argv)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        label = cfg.masked_project_id if cfg.is_valid_project else "example-project"
        inventory = build_registry_inventory(label, cfg.resource_region)
        bypass_blocked = False
        try:
            verify_gateway_enforced(
                "https://raw-agent-direct.us-central1.run.app",
                approved_gateway_hosts=(DEFAULT_GATEWAY_HOST,),
            )
        except ValueError:
            bypass_blocked = True
        assert bypass_blocked, "Expected direct-A2A bypass URL to be rejected."
        print(
            json.dumps(
                {
                    "lesson": "07.3",
                    "direct_a2a_bypass_blocked": bypass_blocked,
                    **inventory,
                },
                indent=2,
            )
        )
        return 0

    try:
        cfg = verify_gcp_preflight(
            check_live_apis=True,
            required_apis=("agentregistry.googleapis.com", "dataplex.googleapis.com"),
        )
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    inventory = build_registry_inventory(cfg.masked_project_id, cfg.resource_region)
    print(json.dumps({"lesson": "07.3", "api_ready": True, **inventory}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
