#!/usr/bin/env python3
"""Lesson 04.4 Exercise — Custom Agents, Plugin Bundles (`plugin.json`), Runnable UI Sidecars & `agentapi`."""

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


def parse_markdown_custom_agent(md_text: str) -> dict:
    """TODO: Split a custom Markdown agent file on '# ' H1 headers into a config dict."""
    raise NotImplementedError("TODO: Parse '# Description' and '# SystemPrompt' sections.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    parse_markdown_custom_agent("# Description\nTest\n# SystemPrompt\nPrompt")


if __name__ == "__main__":
    main()
