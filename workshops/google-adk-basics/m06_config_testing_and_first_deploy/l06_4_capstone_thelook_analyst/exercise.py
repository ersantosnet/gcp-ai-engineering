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
"""Capstone Stage 1 (`l06_4`) Exercise — Assemble & Verify TheLook Analyst End-to-End."""

from __future__ import annotations

from typing import Any

from adk_lab.config import AdkLabConfig


def build_capstone_stage1(cfg: AdkLabConfig, *, offline: bool = True) -> dict[str, Any]:
    """TODO: Assemble and run the TheLook Analyst Stage 1 capstone end-to-end.

    Must return a diagnostic dictionary containing:
      - `app`: ADK `App` with `SaveFilesAsArtifactsPlugin` registered in `app.plugins`
      - `bq_tool_config`: `BigQueryToolConfig` (`WriteMode.BLOCKED`, `maximum_bytes_billed >= 10_485_760`)
      - `session_1_state`: dict after Turn 1 (with `temp:` evicted)
      - `session_2_state`: dict for a fresh Session 2 inheriting `user:favorite_category` and `app:scenario_stage`
      - `empty_state_safe`: bool proving empty initial state renders `{user:favorite_category?}` without KeyError
      - `tools_called`: list of executed tool names (`record_analyst_focus`, `execute_sql`, `load_artifacts`)
      - `artifact_keys`: list of staged artifact keys including `thelook_executive_brief.txt`
      - `guardrails`: `{"write_blocked": True, "bytes_cap_enforced": True}`
      - `deploy_cmd`: list of strings for `adk deploy agent_engine --otel_to_cloud --python_version 3.12 ...`
      - `teardown_remaining_active`: int (`0` after isolated temp-ledger dry-run teardown)
    """
    _ = (cfg, offline)
    raise NotImplementedError(
        "TODO: Assemble TheLook Analyst Stage 1 capstone and verify with `python grade.py --target exercise.py --offline`."
    )


def run_checks() -> None:
    """Run capstone exercise assertions (raises NotImplementedError until implemented)."""
    build_capstone_stage1(AdkLabConfig.from_env(), offline=True)


if __name__ == "__main__":
    run_checks()
