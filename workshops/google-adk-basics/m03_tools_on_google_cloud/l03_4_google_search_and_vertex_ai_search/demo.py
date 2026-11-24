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
"""Lesson l03_4 6-stage CLI runner comparing Google Search and Vertex AI Search grounding."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.tools import VertexAiSearchTool

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    _ = (cfg, offline)
    return lesson_agent.root_agent


def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Demonstrate missing VertexAiSearchTool datastore validation and single-tool grounding limits."""
    _ = cfg
    prefix = "[offline] " if offline else ""
    lines: list[str] = []

    try:
        VertexAiSearchTool()
        raise AssertionError("Expected ValueError when neither data_store_id nor search_engine_id is set.")
    except ValueError as exc:
        lines.append(
            f"{prefix}Caught missing VertexAiSearchTool datastore error (ValueError): {exc}"
        )

    lines.append(
        f"{prefix}Multi-tool grounding rule: Gemini restricts mixing built-in grounding tools "
        "(`google_search`, `VertexAiSearchTool`) directly with custom function tools on one agent; "
        "isolate each grounding tool on a dedicated specialist wrapped in `AgentTool(include_plugins=False)` "
        "(or opt into `bypass_multi_tools_limit=True` when supported)."
    )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name="l03_4_google_search_and_vertex_ai_search",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Compare industry apparel e-commerce return-rate benchmarks against "
            "TheLook's internal return window and supervisor refund threshold."
        ],
        owner_tag="basics:l03_4",
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
