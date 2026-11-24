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
"""Lesson l06_1 Exercise — Declarative YAML Agent Loader and ToolConfig Guardrails."""

from __future__ import annotations

from pathlib import Path

from google.adk.agents import LlmAgent


def load_and_validate_yaml_agent(yaml_path: Path) -> LlmAgent:
    """TODO 1: Load `yaml_path` via `config_agent_utils.from_config` and validate its guardrails.

    Requirements:
      - Confirm `yaml_path.is_file()` and contains zero `module:` keys under `tools:`.
      - Load the agent with `config_agent_utils.from_config(str(yaml_path))`.
      - Verify `isinstance(loaded, LlmAgent)` and `loaded.generate_content_config.temperature <= 0.3`.
    """
    raise NotImplementedError("TODO 1: Implement load_and_validate_yaml_agent(yaml_path).")


def run_checks() -> None:
    """Run exercise assertions (raises NotImplementedError until implemented)."""
    load_and_validate_yaml_agent(Path(__file__).resolve().parent / "root_agent.yaml")


if __name__ == "__main__":
    run_checks()
