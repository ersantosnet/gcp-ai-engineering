#!/usr/bin/env python3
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
"""Lesson l03_3 6-stage CLI runner for AgentTool hierarchical composition."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.tools import AgentTool

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    if not offline:
        return lesson_agent.root_agent

    from adk_lab.fakes import FakeBigQueryClient

    bq = FakeBigQueryClient(project=cfg.project_id or "my-project-id")

    def fetch_category_metrics(category: str) -> dict[str, Any]:
        """Offline stand-in querying seeded TheLook revenue rows for one category."""
        rows = bq.query(
            "SELECT category, orders, revenue_usd FROM order_items JOIN products LIMIT 5",
            maximum_bytes_billed=50 * 1024 * 1024,
        )
        matched = [r for r in rows if str(r.get("category", "")).lower() == category.strip().lower()]
        return {"category": category, "mode": "[offline]", "rows": matched or rows[:1]}

    offline_specialist = lesson_agent.sql_specialist.model_copy(
        update={"tools": [fetch_category_metrics]}
    )
    return lesson_agent.root_agent.model_copy(
        update={"tools": [AgentTool(agent=offline_specialist, include_plugins=False)]}
    )


def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Prove AgentTool rejects name/description kwargs and derives schema from the wrapped agent."""
    _ = cfg
    prefix = "[offline] " if offline else ""
    lines: list[str] = []

    try:
        AgentTool(agent=lesson_agent.sql_specialist, name="custom")  # type: ignore[call-arg]
        raise AssertionError("Expected TypeError when passing unsupported `name=` kwarg to AgentTool.")
    except TypeError as exc:
        lines.append(
            f"{prefix}Caught unsupported AgentTool kwarg (TypeError): {exc} "
            "-> AgentTool derives name/description strictly from `agent.name` and `agent.description`."
        )

    tool = AgentTool(agent=lesson_agent.sql_specialist, include_plugins=False)
    decl = tool._get_declaration()
    props: list[str] = []
    if decl is not None:
        if decl.parameters_json_schema and isinstance(decl.parameters_json_schema, dict):
            props = sorted(decl.parameters_json_schema.get("properties", {}).keys())
        elif decl.parameters and decl.parameters.properties:
            props = sorted(decl.parameters.properties.keys())
    lines.append(
        f"{prefix}Verified AgentTool declaration: name={getattr(decl, 'name', '')!r}, "
        f"typed_params={props} (inherited from CategoryBreakdownRequest)."
    )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name="l03_3_agents_as_tools",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Give me an executive briefing on Outerwear & Coats performance in TheLook."],
        owner_tag="basics:l03_3",
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com"),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
