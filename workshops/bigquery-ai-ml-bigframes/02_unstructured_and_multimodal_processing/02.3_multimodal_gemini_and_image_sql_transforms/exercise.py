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
"""Lesson 02.3 Exercise: Multimodal Visual Filtering & Tensor Preprocessing."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig  # noqa: E402
from bq_ai_lab.sql_runner import render_sql_template  # noqa: E402


def build_multimodal_vision_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Build multimodal `AI.IF((...))` / `AI.GENERATE` and `ML.RESIZE_IMAGE` SQL steps.

    TODO:
      1. Create `${PROJECT_ID}.${BQ_DATASET}.solution_vision_pet_images` over the Cymbal Pets bucket.
      2. Run single-STRUCT multimodal `AI.IF((prompt, OBJ.GET_ACCESS_URL(pet_images.ref, 'r')))`
         and `AI.GENERATE` with `output_schema`.
      3. Verify `128 x 128` RGB tensor dimensions using `ML.RESIZE_IMAGE(ML.DECODE_IMAGE(pet_images.data), 128, 128, FALSE)`.
    """
    del cfg
    raise NotImplementedError(
        "TODO (Lesson 02.3): Implement build_multimodal_vision_steps(cfg) combining "
        "multimodal AI.IF/AI.GENERATE over ObjectRefRuntime and ML.DECODE_IMAGE/ML.RESIZE_IMAGE. "
        "See exercise.sql and solution.py."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 02.3 Exercise Scaffold.")
    parser.add_argument("--print-plan", action="store_true", help="Print exercise.sql offline.")
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 02.3 Exercise Plan ===")
        print(render_sql_template(sql_text, cfg))
        return 0

    build_multimodal_vision_steps(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
