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
"""Lesson 07.3 reference solution: `StreamableHTTP` MCP params, A2A routes, and bypass guard."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from google.adk.tools.mcp_tool import StreamableHTTPConnectionParams  # noqa: E402
from kc_ai_lab.config import AIP122_ID_RE, load_config  # noqa: E402
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402


def build_streamable_http_params(
    url: str,
    *,
    headers: Mapping[str, str] | None = None,
    timeout_s: float = 30.0,
) -> StreamableHTTPConnectionParams:
    """Validate HTTPS URL and return `StreamableHTTPConnectionParams`."""
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError(f"Expected HTTPS StreamableHTTP MCP URL, got {url!r}.")
    if timeout_s <= 0:
        raise ValueError("`timeout_s` must be positive.")
    return StreamableHTTPConnectionParams(
        url=url,
        headers=dict(headers) if headers else None,
        timeout=timeout_s,
    )


def detect_direct_a2a_bypass(
    target_url: str,
    *,
    approved_gateway_hosts: Collection[str],
) -> bool:
    """Return True if routed via an approved Agent Gateway host; raise `ValueError` on direct-A2A bypass."""
    parsed = urlparse(target_url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError(f"A2A URL must use HTTPS with a hostname, got {target_url!r}.")
    allowed = {h.strip().lower() for h in approved_gateway_hosts if h.strip()}
    if not allowed:
        raise ValueError("`approved_gateway_hosts` must be non-empty.")
    if parsed.hostname.lower() not in allowed:
        raise ValueError(
            f"Direct A2A bypass detected for host {parsed.hostname!r}; "
            "route traffic through Agent Gateway so security policies apply."
        )
    return True


def build_a2a_endpoint_descriptors(
    gateway_base_url: str,
    *,
    agent_slug: str,
) -> dict[str, dict[str, str]]:
    """Return `GET {url}/v1/card`, `POST {url}/v1/message:send`, and `POST {url}/v1/message:stream`."""
    parsed = urlparse(gateway_base_url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError(f"Gateway base URL must use HTTPS: {gateway_base_url!r}")
    if not AIP122_ID_RE.match(agent_slug):
        raise ValueError(f"`agent_slug` must match lowercase AIP-122 format: {agent_slug!r}")
    base = f"{gateway_base_url.rstrip('/')}/agents/{agent_slug}"
    return {
        "card": {"method": "GET", "url": f"{base}/v1/card"},
        "send": {"method": "POST", "url": f"{base}/v1/message:send"},
        "stream": {"method": "POST", "url": f"{base}/v1/message:stream"},
    }


def _verify_solution() -> dict[str, Any]:
    params = build_streamable_http_params("https://dataplex.googleapis.com/mcp")
    gw_host = "gateway.us-central1.example.com"
    routes = build_a2a_endpoint_descriptors(f"https://{gw_host}/", agent_slug="kc-ai-retail")
    assert detect_direct_a2a_bypass(routes["send"]["url"], approved_gateway_hosts=(gw_host,))
    try:
        detect_direct_a2a_bypass(
            "https://bypass.us-central1.run.app/v1/message:send",
            approved_gateway_hosts=(gw_host,),
        )
    except ValueError:
        bypass_caught = True
    else:
        raise AssertionError("Direct-A2A bypass should have failed.")
    return {
        "mcp_url": params.url,
        "routes": routes,
        "bypass_caught": bypass_caught,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline verification and exit 0.")
    args = parser.parse_args(argv)

    if args.print_plan or args.dry_run:
        _ = load_config()
        print(json.dumps({"lesson": "07.3_solution", **_verify_solution()}, indent=2))
        return 0

    try:
        cfg = verify_gcp_preflight(check_live_apis=True)
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    print(
        json.dumps(
            {"lesson": "07.3_solution", "project": cfg.masked_project_id, **_verify_solution()},
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
