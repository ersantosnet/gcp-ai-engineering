#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson 08.4 Exercise: Mandatory DLP-Before-Model-Armor Gate & Governed Banking View.

Complete the TODO functions below, then compare against `solution.py`.
Run `--print-plan` to inspect the exercise scaffold offline.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig  # noqa: E402
from bq_ai_lab.safety import SafetyVerdict  # noqa: E402
from bq_ai_lab.sql_runner import render_sql_template  # noqa: E402


def build_governed_banking_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Build SQL steps creating `solution_banking_safe_summary_view` and verifying zero PII leaks.

    TODO:
      1. Create `solution_banking_safe_summary_view` masking `@example.com` emails and
         `555-01xx` phones and assigning `triage_priority` (`'CRITICAL_BLOCK'` vs `'STANDARD'`).
      2. Aggregate row counts by `triage_priority` and `segment`.
      3. Assert zero residual `@example.com` or `555-01xx` matches in `redacted_narrative`.
    """
    del cfg
    raise NotImplementedError(
        "TODO (Lesson 08.4): Implement build_governed_banking_steps(cfg) and "
        "screen_isolated_banking_turn(payload, cfg). See exercise.sql and solution.py."
    )


def screen_isolated_banking_turn(
    payload: Any,
    cfg: BqAiConfig,
    *,
    direction: str = "prompt",
) -> SafetyVerdict:
    """Screen any banking text or non-dict tool output through Cloud DLP v2 strictly BEFORE Regional Model Armor.

    TODO:
      Invoke `bq_ai_lab.safety.screen_text_dlp_then_model_armor()` using hyphenated AIP-122
      templates (`bq-ai-workshop-dlp-deid`, `bq-ai-workshop-ma-guard`) on
      `modelarmor.{region}.rep.googleapis.com`, verify `audit_trace` order, and never mutate
      project-wide floor settings.
    """
    del payload, cfg, direction
    raise NotImplementedError(
        "TODO (Lesson 08.4): Implement screen_isolated_banking_turn() using "
        "`bq_ai_lab.safety.screen_text_dlp_then_model_armor`."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 08.4 Exercise Scaffold.")
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Print exercise objectives and exercise.sql skeleton offline.",
    )
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 08.4 Exercise Plan ===")
        print(
            f"Templates: dlp={cfg.dlp_template_id} | model_armor={cfg.model_armor_template_id} | "
            f"endpoint={cfg.model_armor_endpoint}"
        )
        print(render_sql_template(sql_text, cfg))
        return 0

    build_governed_banking_steps(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
