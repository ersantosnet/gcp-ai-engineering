"""Lesson 07.3 (`exercise.py`) — Starter Exercise for Managed Spark & BigQuery MCP Servers.

Complete the TODO in `build_public_mcp_toolsets` to:
1. Build OAuth2 Bearer and `x-goog-user-project` headers for Google Cloud Hosted MCP endpoints.
2. Configure `McpToolset` with `StreamableHTTPConnectionParams` for:
   - `https://dataproc.googleapis.com/mcp`
   - `https://bigquery.googleapis.com/mcp`
3. Attach read-only `tool_filter` allowlists and wire both toolsets into a Google ADK 2.x
   `LlmAgent` using `model="gemini-3.8-flash"`.
"""

from __future__ import annotations

import os
from typing import Any

from spark_ml_lab import LabConfig

MANAGED_SPARK_MCP_URL = "https://dataproc.googleapis.com/mcp"
BIGQUERY_MCP_URL = "https://bigquery.googleapis.com/mcp"


def build_public_mcp_toolsets(
    cfg: LabConfig,
    *,
    allow_mutations: bool = False,
) -> dict[str, Any]:
    """Configure Google Cloud Hosted Managed Spark & BigQuery `McpToolset` instances."""
    _ = (cfg, allow_mutations)
    raise NotImplementedError(
        "TODO (Lesson 07.3): Configure McpToolset with StreamableHTTPConnectionParams "
        "targeting https://dataproc.googleapis.com/mcp and https://bigquery.googleapis.com/mcp "
        "with x-goog-user-project headers and read-only tool_filter allowlists."
    )


def main() -> None:
    """Run Lesson 07.3 starter exercise."""
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")
    cfg = LabConfig.from_env()
    spec = build_public_mcp_toolsets(cfg)
    print(f"Configured public MCP toolsets: {spec}")


if __name__ == "__main__":
    main()
