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
"""Learner exercise for Lesson l02_1: Output Schema, Output Key, and Tools."""

from __future__ import annotations

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent


def classify_kpi_row(raw: dict[str, object]) -> lesson_agent.TheLookCategoryKpiRow:
    """Compute `risk_flag` and validate `raw` against `TheLookCategoryKpiRow`.

    TODO:
      1. Copy `raw` and set `risk_flag = "WATCH_RETURNS"` if `float(raw["return_rate_pct"]) >= 10.0`,
         otherwise `"HEALTHY"`.
      2. Validate and return `lesson_agent.TheLookCategoryKpiRow.model_validate(...)`.
    """
    raise NotImplementedError("TODO: implement classify_kpi_row() in l02_1/exercise.py")


def run_checks() -> None:
    healthy = classify_kpi_row(
        {"category": "Outerwear & Coats", "orders": 1420, "revenue_usd": 184250.0, "return_rate_pct": 8.4}
    )
    watch = classify_kpi_row(
        {"category": "Jeans", "orders": 1190, "revenue_usd": 128410.5, "return_rate_pct": 11.2}
    )
    assert healthy.risk_flag == "HEALTHY"
    assert watch.risk_flag == "WATCH_RETURNS"
    print("[OK] Lesson l02_1 exercise checks passed.")


if __name__ == "__main__":
    run_checks()
