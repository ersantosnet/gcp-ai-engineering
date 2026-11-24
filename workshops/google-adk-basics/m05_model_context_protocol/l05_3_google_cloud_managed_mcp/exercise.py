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
"""Lesson l05_3 Exercise — Read-Only Google Cloud Managed BigQuery MCP Toolset & IAM CEL."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from google.adk.tools.mcp_tool import McpToolset


def build_readonly_bq_mcp_toolset(header_provider: Callable[[Any], dict[str, str]]) -> McpToolset:
    """TODO 1: Create an `McpToolset` targeting `https://bigquery.googleapis.com/mcp`.

    Requirements:
      - Use `StreamableHTTPConnectionParams(url="https://bigquery.googleapis.com/mcp", timeout=30.0)`.
      - Attach `header_provider=header_provider`.
      - Restrict `tool_filter` strictly to read-only BigQuery MCP tools including `execute_sql_readonly`
        and excluding `execute_sql`.
    """
    raise NotImplementedError("TODO 1: Implement build_readonly_bq_mcp_toolset(header_provider).")


def build_readonly_iam_condition() -> str:
    """TODO 2: Return the IAM CEL condition enforcing read-only BigQuery MCP access.

    Expected expression:
      `tool.isReadOnly == true && resource.service == "bigquery.googleapis.com"`
    """
    raise NotImplementedError("TODO 2: Implement build_readonly_iam_condition().")


def run_checks() -> None:
    """Run exercise assertions (raises NotImplementedError until implemented)."""
    cond = build_readonly_iam_condition()
    assert "tool.isReadOnly == true" in cond


if __name__ == "__main__":
    run_checks()
