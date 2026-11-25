# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson l06_2: Building valid ADK 2.15 MCP AppBridge UiWidgets."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from typing import Any

from adk_lab.offline import activate_offline_mode, is_offline_mode
from google.adk.events.ui_widget import UiWidget


def build_mcp_ui_widget(
    widget_id: str,
    resource_uri: str,
    tool_name: str,
    tool_args: dict[str, Any],
) -> UiWidget:
    """Return a validated ADK 2.15 MCP AppBridge `UiWidget`."""
    wid, uri, tname = widget_id.strip(), resource_uri.strip(), tool_name.strip()
    if not wid or not tname:
        raise ValueError("widget_id and tool_name must be non-empty.")
    if not uri.startswith("ui://"):
        raise ValueError(f"MCP UiWidget resource_uri must start with 'ui://', got {resource_uri!r}.")
    return UiWidget(
        id=wid,
        provider="mcp",
        payload={
            "resource_uri": uri,
            "tool": {"name": tname},
            "tool_args": dict(tool_args),
        },
    )


def run_checks(offline: bool = True) -> None:
    w = build_mcp_ui_widget("kpi-jeans", "ui://thelook/kpi-card", "render_thelook_kpi_widget", {"category": "Jeans"})
    assert w.provider == "mcp"
    assert w.payload["resource_uri"] == "ui://thelook/kpi-card"
    try:
        build_mcp_ui_widget("bad", "https://example.com/card", "t", {})
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for non-ui:// resource_uri.")
    mode_tag = "[offline]" if offline else "[checked]"
    print(f"{mode_tag} l06_2 solution checks passed: widget_id={w.id}, provider={w.provider}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l06_2 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline checks.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    activate_offline_mode(True)
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
