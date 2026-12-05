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
"""Lesson 06.3 Exercise: Governed LogisticRegression Pipeline & Registry Round-Trip."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig  # noqa: E402
from bq_ai_lab.sql_runner import render_sql_template  # noqa: E402


def train_and_register_churn_pipeline(cfg: BqAiConfig) -> dict[str, Any]:
    """Train, persist, reload, and label `solution_06_3_telecom_churn_logreg`.

    TODO:
      1. Connect a partial-ordering BigFrames session (`from bigframes import BigQueryOptions`).
      2. Split `telecom_churn_events` deterministically (`subscriber_id <= 'SUB-00080'` vs `>`).
      3. Build a `bigframes.ml.pipeline.Pipeline` with `ColumnTransformer` (`StandardScaler` +
         `OneHotEncoder`) and `LogisticRegression(class_weight="balanced", max_iterations=5)`.
      4. Persist via `pipe.to_gbq(f"{cfg.project_id}.{cfg.bq_dataset}.solution_06_3_telecom_churn_logreg", replace=True)`,
         reload with `session.read_gbq_model(...)`, attach labels via `ALTER MODEL`, record in
         `bq_ai_lab.ledger`, and return evaluation summary metrics.
    """
    raise NotImplementedError(
        "TODO (Lesson 06.3): Implement train_and_register_churn_pipeline(cfg) using "
        "bigframes.ml Pipeline, to_gbq(), read_gbq_model(), and ALTER MODEL. See solution.py."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 06.3 Exercise Scaffold.")
    parser.add_argument("--print-plan", action="store_true", help="Print exercise plan offline.")
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 06.3 Exercise Plan ===")
        print(render_sql_template(sql_text, cfg))
        return 0

    train_and_register_churn_pipeline(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
