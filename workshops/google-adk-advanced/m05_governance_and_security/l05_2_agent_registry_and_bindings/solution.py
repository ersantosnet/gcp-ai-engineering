# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson l05_2: Agent Registry URN validation and GKE MCP annotations."""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence

from adk_lab.offline import activate_offline_mode, is_offline_mode

_URN_RE = re.compile(r"^urn:(agent|mcp|endpoint|skill):[a-z0-9][a-z0-9._:-]+$")


def validate_registry_urn(urn: str) -> str:
    """Validate and return an Agent Registry URN (`urn:{agent,mcp,endpoint,skill}:...`)."""
    cleaned = urn.strip()
    if not _URN_RE.fullmatch(cleaned):
        raise ValueError(f"Invalid Agent Registry URN: {urn!r}")
    return cleaned


def build_gke_mcp_annotations(service_name: str) -> dict[str, str]:
    """Build GKE auto-registration annotations for an MCP server Service."""
    clean_name = service_name.strip()
    if not clean_name:
        raise ValueError("service_name must be non-empty.")
    return {
        "registry.gke.io/functional-type": "MCP_SERVER",
        "app.kubernetes.io/name": clean_name,
    }


def run_checks(offline: bool = True) -> None:
    urn = validate_registry_urn("urn:mcp:my-project-id:us-central1:thelook-kpi-mcp")
    assert urn.startswith("urn:mcp:")
    ann = build_gke_mcp_annotations("thelook-kpi-mcp")
    assert ann["registry.gke.io/functional-type"] == "MCP_SERVER"
    try:
        validate_registry_urn("urn:unknown:bad")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for unsupported URN namespace.")
    mode_tag = "[offline]" if offline else "[checked]"
    print(f"{mode_tag} l05_2 solution checks passed: urn={urn}, ann={ann}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l05_2 reference solution.")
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
