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
"""Learner exercise for Lesson l03_3: Agents as Tools (`AgentTool`)."""

from __future__ import annotations

from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent


def wrap_specialist_as_tool(specialist: LlmAgent) -> AgentTool:
    """Wrap `specialist` in a warning-free ADK 2.15 `AgentTool`.

    TODO:
      Return `AgentTool(agent=specialist, include_plugins=False)` so ADK 2.15's
      nested runner executes cleanly with zero `DeprecationWarning`s.
    """
    raise NotImplementedError("TODO: implement wrap_specialist_as_tool() in l03_3/exercise.py")


def run_checks() -> None:
    tool = wrap_specialist_as_tool(lesson_agent.sql_specialist)
    assert tool.name == "thelook_sql_specialist"
    assert tool.include_plugins is False
    print("[OK] Lesson l03_3 exercise checks passed.")


if __name__ == "__main__":
    run_checks()
