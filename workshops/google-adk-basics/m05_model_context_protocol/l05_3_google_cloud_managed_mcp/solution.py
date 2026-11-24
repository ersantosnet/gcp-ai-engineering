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
"""Lesson l05_3 Reference Solution — Read-Only Managed BigQuery MCP Toolset & IAM CEL."""

from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence
from typing import Any

from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

READONLY_TOOLS: list[str] = [
    "list_dataset_ids",
    "get_dataset_info",
    "list_table_ids",
    "get_table_info",
    "execute_sql_readonly",
]


def build_readonly_bq_mcp_toolset(header_provider: Callable[[Any], dict[str, str]]) -> McpToolset:
    """Create an `McpToolset` targeting `https://bigquery.googleapis.com/mcp` with read-only filter."""
    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url="https://bigquery.googleapis.com/mcp",
            timeout=30.0,
        ),
        header_provider=header_provider,
        tool_filter=list(READONLY_TOOLS),
    )


def build_readonly_iam_condition() -> str:
    """Return the Google Cloud IAM CEL expression restricting MCP calls to read-only BigQuery."""
    return 'tool.isReadOnly == true && resource.service == "bigquery.googleapis.com"'


def run_checks() -> None:
    """Verify endpoint URL, read-only tool allowlist, and IAM CEL condition."""
    ts = build_readonly_bq_mcp_toolset(
        lambda _ctx: {"Authorization": "Bearer test-token", "x-goog-user-project": "my-project-id"}
    )
    assert isinstance(ts._connection_params, StreamableHTTPConnectionParams)
    assert ts._connection_params.url == "https://bigquery.googleapis.com/mcp"
    assert isinstance(ts.tool_filter, list)
    assert "execute_sql_readonly" in ts.tool_filter
    assert "execute_sql" not in ts.tool_filter
    cond = build_readonly_iam_condition()
    assert cond == 'tool.isReadOnly == true && resource.service == "bigquery.googleapis.com"'
    print("[offline] l05_3 solution checks passed:", cond)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l05_3 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    parser.parse_known_args(argv)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
