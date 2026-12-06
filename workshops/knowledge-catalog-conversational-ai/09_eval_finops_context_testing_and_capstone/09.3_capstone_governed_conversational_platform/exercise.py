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
"""Lesson 09.3 capstone exercise: implement the 4 required functions and pass `grade.py`."""

from __future__ import annotations

from typing import Any


def build_capstone_tools(cfg: Any, **kw: Any) -> list[Any]:
    """Return read-only `DataAgentToolset`, `BigQueryToolset`, and `@functools.wraps` function tools.

    Requirements:
    - `DataAgentToolset(data_agent_tool_config=DataAgentToolConfig(enable_data_agent_modification=False))`
    - `BigQueryToolset(bigquery_tool_config=BigQueryToolConfig(write_mode=WriteMode.BLOCKED, ...))`
    - Preserve tool name and parameter schemas on any wrapped function tool using `@functools.wraps`.
    """
    raise NotImplementedError("Implement build_capstone_tools for Capstone 09.3.")


def build_capstone_workflow(cfg: Any, **kw: Any) -> Any:
    """Return a compiled ADK 2.15 `google.adk.workflow.Workflow` DAG (`>= 3` directed edges).

    Requirements:
    - Compose `LlmAgent` stages directly (`discover -> analyze -> synthesize`).
    - Attach Layer 1 `before_tool_callback` (0 B block) and Layer 2->3 `after_tool_callback`.
    """
    raise NotImplementedError("Implement build_capstone_workflow for Capstone 09.3.")


def screen_capstone_turn(
    prompt: Any,
    tool_output: Any,
    cfg: Any,
    *,
    dlp_client: Any = None,
    ma_client: Any = None,
    **kw: Any,
) -> dict[str, Any]:
    """Screen `prompt` and `tool_output` strictly via Cloud DLP v2 BEFORE Regional Model Armor REP.

    Requirements:
    - Delegate to `kc_ai_lab.safety.screen_text_dlp_then_model_armor`.
    - Handle non-`dict` payloads such as Pydantic `BaseModel` instances.
    - Fail closed (`allowed=False`) on `MATCH_FOUND` or screening errors.
    """
    raise NotImplementedError("Implement screen_capstone_turn for Capstone 09.3.")


def run_capstone(prompt: str, cfg: Any, **kw: Any) -> dict[str, Any]:
    """Wire `InMemoryRunner`, apply Layer 1 metadata gate, run turn, and clean up via `teardown_owner`."""
    raise NotImplementedError("Implement run_capstone for Capstone 09.3.")
