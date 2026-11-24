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
"""Lesson l01_3 6-stage CLI runner via `adk_lab.demo`."""

from __future__ import annotations

import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.agents import LlmAgent
from google.genai import types
from pydantic import ValidationError

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent
GCP_LABEL_RE = re.compile(r"^[a-z][a-z0-9_-]{0,62}$")


def validate_vertex_billing_labels(labels: Mapping[str, str]) -> None:
    """Validate that billing label keys and values conform to GCP lowercase label rules."""
    for key, val in labels.items():
        if not GCP_LABEL_RE.match(key):
            raise ValueError(
                f"Invalid Vertex AI billing label key {key!r}: must match {GCP_LABEL_RE.pattern}."
            )
        if val and not re.match(r"^[a-z0-9_-]{1,63}$", val):
            raise ValueError(
                f"Invalid Vertex AI billing label value {val!r} for key {key!r}: use lowercase letters/digits/-/_."
            )


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    _ = (cfg, offline)
    return lesson_agent.root_agent


def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Demonstrate forbidden GenerateContentConfig fields and invalid GCP billing label keys."""
    _ = cfg
    prefix = "[offline] " if offline else ""
    lines: list[str] = []

    try:
        LlmAgent(
            name="thelook_bad_config",
            model=lesson_agent.DEFAULT_MODEL,
            generate_content_config=types.GenerateContentConfig(
                system_instruction="Override instruction inside GenerateContentConfig"
            ),
        )
    except (ValidationError, ValueError) as exc:
        lines.append(
            f"{prefix}Caught forbidden GenerateContentConfig field ({type(exc).__name__}): "
            "ADK rejects `system_instruction`/`tools`/`response_schema` inside `generate_content_config`; "
            "pass them via `LlmAgent` parameters (`instruction`, `tools`, `output_schema`)."
        )

    try:
        validate_vertex_billing_labels({"CostCenter": "RetailOps"})
    except ValueError as exc:
        lines.append(
            f"{prefix}Caught invalid Vertex AI billing label (ValueError): {exc}"
        )

    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name="l01_3_generation_config_and_labels",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Explain in two sentences why low temperature and Vertex AI billing labels "
            "matter for a production TheLook KPI agent."
        ],
        owner_tag="basics:l01_3",
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
