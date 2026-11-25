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
"""Lesson l02_1 Exercise: Canonical eval dataset and 17-metric config validators."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

EVAL_DIR = Path(__file__).resolve().parents[2] / "reference_app" / "tests" / "eval"


def validate_eval_dataset(dataset: dict[str, Any]) -> list[str]:
    """TODO: Validate non-empty `eval_cases` with Shape A (`prompt`) or Shape B N+1 (`agent_data.turns`)."""
    raise NotImplementedError("Implement validate_eval_dataset().")


def validate_eval_config(config: dict[str, Any], ootb_metrics: set[str]) -> list[str]:
    """TODO: Validate `metrics_to_run` entries against `ootb_metrics` and declared `custom_metrics`."""
    raise NotImplementedError("Implement validate_eval_config().")


def list_shape_counts(dataset: dict[str, Any]) -> dict[str, int]:
    """TODO: Count Shape A (`shape_a`) and Shape B (`shape_b`) cases in `dataset['eval_cases']`."""
    raise NotImplementedError("Implement list_shape_counts().")


def run_checks() -> None:
    """Run local assertions verifying your exercise implementation."""
    ds = json.loads((EVAL_DIR / "datasets" / "thelook_eval_dataset.json").read_text(encoding="utf-8"))
    mt_ds = json.loads((EVAL_DIR / "datasets" / "thelook_multiturn_dataset.json").read_text(encoding="utf-8"))
    cfg = json.loads((EVAL_DIR / "eval_config.json").read_text(encoding="utf-8"))
    assert validate_eval_dataset(ds) == []
    assert validate_eval_dataset(mt_ds) == []
    assert list_shape_counts(ds) == {"shape_a": 4, "shape_b": 0}
    assert list_shape_counts(mt_ds) == {"shape_a": 0, "shape_b": 2}
    assert validate_eval_config(
        cfg,
        {"FINAL_RESPONSE_QUALITY", "TOOL_USE_QUALITY", "GROUNDING", "MULTI_TURN_TASK_SUCCESS"},
    ) == []
    print("All l02_1 exercise checks passed.")


if __name__ == "__main__":
    run_checks()
