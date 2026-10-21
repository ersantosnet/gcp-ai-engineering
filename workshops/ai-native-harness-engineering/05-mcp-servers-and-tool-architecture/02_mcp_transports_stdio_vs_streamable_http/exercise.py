#!/usr/bin/env python3
"""Lesson 05.2 Exercise — MCP Transports: Local `Stdio` vs. Stateless `Streamable HTTP` (`2026-07-28` Spec)."""

from __future__ import annotations

from pathlib import Path
import sys

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from shared_harness_lab import (
    compound_reliability,
    compute_pareto_frontier,
    simulate_prefix_cache_turns,
)


def build_streamable_http_headers(method: str, tool_name: str, region: str = "us-central1") -> dict:
    """TODO: Build Stateless Streamable HTTP MCP observability headers."""
    raise NotImplementedError("TODO: Return dict with MCP-Protocol-Version, Mcp-Method, Mcp-Name, Mcp-Param-Region.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    build_streamable_http_headers("tools/call", "score_adr")


if __name__ == "__main__":
    main()
