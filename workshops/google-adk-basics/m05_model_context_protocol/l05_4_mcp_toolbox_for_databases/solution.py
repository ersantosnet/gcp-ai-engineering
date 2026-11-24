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
"""Lesson l05_4 Reference Solution — Validating MCP Toolbox for Databases `tools.yaml`."""

from __future__ import annotations

import argparse
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml

MUTATING_SQL_RE = re.compile(r"\b(?:INSERT|UPDATE|DELETE|DROP|TRUNCATE|MERGE|CREATE|ALTER)\b", re.IGNORECASE)


def validate_toolbox_manifest(manifest_path: Path) -> dict[str, Any]:
    """Parse and validate a read-only parameterized `tools.yaml` manifest."""
    data = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("tools.yaml must parse to a mapping.")
    sources = data.get("sources")
    tools = data.get("tools")
    toolsets = data.get("toolsets")
    if not (isinstance(sources, dict) and sources):
        raise ValueError("tools.yaml must define at least one source.")
    if not (isinstance(tools, dict) and tools):
        raise ValueError("tools.yaml must define at least one tool.")
    if not (isinstance(toolsets, dict) and toolsets):
        raise ValueError("tools.yaml must define at least one toolset.")

    for name, spec in tools.items():
        stmt = str(spec.get("statement", ""))
        if MUTATING_SQL_RE.search(stmt):
            raise ValueError(f"Tool {name!r} contains forbidden mutating SQL.")
        if "@" not in stmt:
            raise ValueError(f"Tool {name!r} statement must use typed @parameters.")
        if "{" in stmt or "}" in stmt:
            raise ValueError(f"Tool {name!r} must not use brace string interpolation in SQL.")

    return {
        "sources": sorted(sources),
        "tools": sorted(tools),
        "toolsets": sorted(toolsets),
    }


def run_checks() -> None:
    """Validate the committed `tools.yaml` manifest."""
    summary = validate_toolbox_manifest(Path(__file__).resolve().parent / "tools.yaml")
    assert "thelook-bq" in summary["sources"]
    assert "top_categories_by_revenue" in summary["tools"]
    assert "thelook_analytics" in summary["toolsets"]
    print("[offline] l05_4 solution checks passed:", summary)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l05_4 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    parser.parse_known_args(argv)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
