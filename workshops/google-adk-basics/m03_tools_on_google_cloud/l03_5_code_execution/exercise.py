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
"""Learner exercise for Lesson l03_5: Exact Quantitative Analysis with BuiltInCodeExecutor."""

from __future__ import annotations

from google.adk.agents import LlmAgent


def compute_thelook_unit_economics(
    orders: int,
    gross_revenue: float,
    return_rate_pct: float,
    cogs_ratio: float,
) -> dict[str, float]:
    """Compute exact AOV, net revenue after returns, and net gross profit rounded to 2 decimals.

    TODO:
      1. Validate `orders > 0`, `gross_revenue >= 0`, `0.0 <= return_rate_pct <= 100.0`,
         and `0.0 <= cogs_ratio <= 1.0`; raise `ValueError` otherwise.
      2. Compute:
         - `aov = round(gross_revenue / orders, 2)`
         - `net_revenue = round(gross_revenue * (1.0 - return_rate_pct / 100.0), 2)`
         - `net_gross_profit = round(net_revenue * (1.0 - cogs_ratio), 2)`
      3. Return `{"aov": aov, "net_revenue": net_revenue, "net_gross_profit": net_gross_profit}`.
    """
    raise NotImplementedError("TODO: implement compute_thelook_unit_economics() in l03_5/exercise.py")


def build_code_execution_agent(model: str = "gemini-3.8-flash") -> LlmAgent:
    """Create a quantitative TheLook `LlmAgent` with `BuiltInCodeExecutor()` and `temperature=0.1`.

    TODO:
      Return an `LlmAgent` with `code_executor=BuiltInCodeExecutor()` and
      `generate_content_config=types.GenerateContentConfig(temperature=0.1, max_output_tokens=512)`.
    """
    raise NotImplementedError("TODO: implement build_code_execution_agent() in l03_5/exercise.py")


def run_checks() -> None:
    metrics = compute_thelook_unit_economics(1420, 184250.0, 8.4, 0.42)
    assert metrics == {"aov": 129.75, "net_revenue": 168773.0, "net_gross_profit": 97888.34}
    agent = build_code_execution_agent()
    assert agent.code_executor is not None
    print("[OK] Lesson l03_5 exercise checks passed.")


if __name__ == "__main__":
    run_checks()
