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
"""Lesson l06_2 Exercise — Deterministic In-Memory Agent Contract Testing."""

from __future__ import annotations

from typing import Any


def run_in_memory_contract_test(revenue_usd: float, cost_usd: float) -> dict[str, Any]:
    """TODO 1: Run `thelook_testable_analyst` via `InMemoryRunner` + `ScriptedLlm`.

    Requirements:
      - Script a tool call to `calculate_gross_margin` with `revenue_usd` and `cost_usd`,
        followed by a final response reporting the margin.
      - Re-fetch the session via `get_session()` and verify `state["last_margin_pct"]`
        equals `round(((revenue_usd - cost_usd) / revenue_usd) * 100.0, 2)`.
      - Return `{"tools_called": [...], "last_margin_pct": ..., "final_text": ...}`.
    """
    raise NotImplementedError("TODO 1: Implement run_in_memory_contract_test(revenue_usd, cost_usd).")


def run_checks() -> None:
    """Run exercise assertions (raises NotImplementedError until implemented)."""
    res = run_in_memory_contract_test(184250.0, 105022.5)
    assert res["last_margin_pct"] == 43.0


if __name__ == "__main__":
    run_checks()
