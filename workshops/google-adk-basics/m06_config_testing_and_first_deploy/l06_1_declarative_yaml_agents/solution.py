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
"""Lesson l06_1 Reference Solution — Declarative YAML Agent Loader and ToolConfig Guardrails."""

from __future__ import annotations

import argparse
import warnings
from collections.abc import Sequence
from pathlib import Path

import yaml
from google.adk.agents import LlmAgent, config_agent_utils
from google.adk.tools.tool_configs import ToolConfig
from pydantic import ValidationError


def load_and_validate_yaml_agent(yaml_path: Path) -> LlmAgent:
    """Load `yaml_path` via `config_agent_utils.from_config` and validate ToolConfig & temperature."""
    if not yaml_path.is_file():
        raise FileNotFoundError(f"YAML config not found: {yaml_path}")
    raw = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    for entry in raw.get("tools", []):
        ToolConfig.model_validate(entry)

    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message="LlmAgentConfig is deprecated",
            category=DeprecationWarning,
        )
        loaded = config_agent_utils.from_config(str(yaml_path))

    if not isinstance(loaded, LlmAgent):
        raise TypeError(f"Expected LlmAgent, got {type(loaded).__name__}")
    gen_cfg = loaded.generate_content_config
    if gen_cfg is None or gen_cfg.temperature is None or gen_cfg.temperature > 0.3:
        raise ValueError("YAML analyst must set generate_content_config.temperature <= 0.3.")
    return loaded


def run_checks() -> None:
    """Verify valid YAML load and confirm ToolConfig rejects legacy `module:` keys."""
    agent = load_and_validate_yaml_agent(Path(__file__).resolve().parent / "root_agent.yaml")
    assert agent.name == "thelook_yaml_analyst"
    assert len(agent.tools) == 1

    try:
        ToolConfig.model_validate({"module": "bad_pkg", "name": "bad_tool"})
    except ValidationError:
        pass
    else:
        raise AssertionError("Expected ToolConfig to reject legacy module: key")

    print(f"[offline] l06_1 solution checks passed (loaded YAML agent={agent.name!r}).")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l06_1 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    parser.parse_known_args(argv)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
