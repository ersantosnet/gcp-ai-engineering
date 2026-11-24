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
"""Lesson l01_4 6-stage CLI runner exercising ADK `App` and CLI invariants."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.apps import App
from pydantic import ValidationError

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    _ = (cfg, offline)
    return lesson_agent.app


def validate_nested_lesson_path(module_dir: str, lesson_dir: str) -> None:
    """Validate that module and lesson folder names are valid Python identifiers for NestedAgentLoader."""
    if not module_dir.isidentifier() or not lesson_dir.isidentifier():
        raise ValueError(
            f"NestedAgentLoader requires Python-identifier folder names; "
            f"got {module_dir!r}/{lesson_dir!r} (use mNN_slug/lNN_M_slug)."
        )


def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Demonstrate invalid App names, digit-leading folder traps, and local loopback hygiene."""
    _ = cfg
    prefix = "[offline] " if offline else ""
    lines: list[str] = []

    try:
        App(name="01.4-bad-app", root_agent=lesson_agent.root_agent)
    except (ValidationError, ValueError) as exc:
        lines.append(
            f"{prefix}Caught invalid App.name error ({type(exc).__name__}): "
            "App.name must be a valid Python identifier matching the lesson package."
        )

    try:
        validate_nested_lesson_path("01_agent_foundations", "01_1_hello")
    except ValueError as exc:
        lines.append(f"{prefix}Caught NestedAgentLoader folder trap (ValueError): {exc}")

    lines.append(
        f"{prefix}Local CLI hygiene: always bind `adk web` / `adk api_server` to "
        "`127.0.0.1` and keep `.adk/` local SQLite/artifact caches in `.gitignore`."
    )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name="l01_4_app_and_adk_cli",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Explain the difference between `adk telemetry disable` and "
            "`ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` when running this App locally."
        ],
        owner_tag="basics:l01_4",
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
