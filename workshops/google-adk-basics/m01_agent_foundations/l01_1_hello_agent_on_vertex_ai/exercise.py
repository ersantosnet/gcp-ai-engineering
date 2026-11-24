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
"""Learner exercise for Lesson l01_1: Hello Agent on Vertex AI."""

from __future__ import annotations

from google.adk.agents import LlmAgent


def build_thelook_analyst(name: str, model: str) -> LlmAgent:
    """Build a declarative TheLook analyst LlmAgent with an identifier-safe name.

    TODO:
      1. Validate that `name` is a valid Python identifier (`name.isidentifier()`)
         and not the reserved `"user"` identifier; raise `ValueError` otherwise.
      2. Return an `LlmAgent` configured with `name`, `model`, a concise
         `description`, and an `instruction` scoping the agent to
         `bigquery-public-data.thelook_ecommerce` without fabricating live rows.
    """
    raise NotImplementedError("TODO: implement build_thelook_analyst() in l01_1/exercise.py")


def validate_agent_mode(mode: str) -> bool:
    """Return True if `mode` is a valid ADK 2.15 `LlmAgent.mode` literal.

    TODO:
      Return True only when `mode` is one of `'chat'`, `'task'`, or `'single_turn'`.
    """
    raise NotImplementedError("TODO: implement validate_agent_mode() in l01_1/exercise.py")


def run_checks() -> None:
    agent = build_thelook_analyst("thelook_analyst", "gemini-3.8-flash")
    assert agent.name.isidentifier()
    assert validate_agent_mode("chat") is True
    assert validate_agent_mode("task") is True
    assert validate_agent_mode("single_turn") is True
    assert validate_agent_mode("strict_pydantic") is False
    print("[OK] Lesson l01_1 exercise checks passed.")


if __name__ == "__main__":
    run_checks()
