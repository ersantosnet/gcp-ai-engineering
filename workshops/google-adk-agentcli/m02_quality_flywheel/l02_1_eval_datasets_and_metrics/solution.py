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
"""Lesson l02_1 Reference Solution: Canonical eval dataset and 17-metric config validators."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.offline import is_offline_mode, offline_mode_context
from google.agents.cli._agent_platform_types import types as ap_types
from google.agents.cli.eval.cmd_generate import split_case_history

EVAL_DIR = Path(__file__).resolve().parents[2] / "reference_app" / "tests" / "eval"
OOTB_METRICS: set[str] = {
    "FINAL_RESPONSE_MATCH",
    "FINAL_RESPONSE_QUALITY",
    "FINAL_RESPONSE_REFERENCE_FREE",
    "GECKO_TEXT2IMAGE",
    "GECKO_TEXT2VIDEO",
    "GENERAL_QUALITY",
    "GROUNDING",
    "HALLUCINATION",
    "INSTRUCTION_FOLLOWING",
    "MULTI_TURN_GENERAL_QUALITY",
    "MULTI_TURN_TASK_SUCCESS",
    "MULTI_TURN_TEXT_QUALITY",
    "MULTI_TURN_TOOL_USE_QUALITY",
    "MULTI_TURN_TRAJECTORY_QUALITY",
    "SAFETY",
    "TEXT_QUALITY",
    "TOOL_USE_QUALITY",
}


def validate_eval_dataset(dataset: dict[str, Any]) -> list[str]:
    """Validate non-empty `eval_cases` containing Shape A (`prompt`) or Shape B N+1 (`agent_data.turns`)."""
    cases = dataset.get("eval_cases")
    if not isinstance(cases, list) or not cases:
        return ["Dataset missing non-empty 'eval_cases' list."]

    errors: list[str] = []
    for idx, case in enumerate(cases):
        if not isinstance(case, dict):
            errors.append(f"Case {idx} must be a dict.")
            continue
        if "prompt" not in case and "agent_data" not in case:
            errors.append(f"Case {idx} missing both 'prompt' and 'agent_data.turns'.")
            continue
        try:
            typed_case = ap_types.EvalCase.model_validate(case)
            split_case_history(typed_case)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Case {idx} failed EvalCase / N+1 validation: {exc}")
    return errors


def validate_eval_config(config: dict[str, Any], ootb_metrics: set[str]) -> list[str]:
    """Validate `metrics_to_run` names against `ootb_metrics` plus declared `custom_metrics`."""
    metrics = config.get("metrics_to_run")
    if not isinstance(metrics, list) or not metrics:
        return ["Config missing non-empty 'metrics_to_run' list."]

    declared_custom = {
        str(item["name"]).strip()
        for item in (config.get("custom_metrics") or [])
        if isinstance(item, dict) and isinstance(item.get("name"), str) and item["name"].strip()
    }
    allowed = set(ootb_metrics) | declared_custom
    return [
        f"Unsupported metric {m!r}."
        for m in metrics
        if not isinstance(m, str) or m not in allowed
    ]


def list_shape_counts(dataset: dict[str, Any]) -> dict[str, int]:
    """Count Shape A (`prompt`) and Shape B (`agent_data.turns`) cases in `eval_cases`."""
    counts = {"shape_a": 0, "shape_b": 0}
    for case in dataset.get("eval_cases") or []:
        if not isinstance(case, dict):
            continue
        prompt_val = case.get("prompt")
        turns_val = (case.get("agent_data") or {}).get("turns") if isinstance(case.get("agent_data"), dict) else None
        if isinstance(prompt_val, dict) and prompt_val.get("parts"):
            counts["shape_a"] += 1
        elif isinstance(turns_val, list) and len(turns_val) > 0:
            counts["shape_b"] += 1
    return counts


def run_checks(*, offline: bool = False) -> None:
    """Verify reference eval datasets, config validation, and shape counting."""
    prefix = "[offline] " if offline else ""
    ds = json.loads((EVAL_DIR / "datasets" / "thelook_eval_dataset.json").read_text(encoding="utf-8"))
    mt_ds = json.loads((EVAL_DIR / "datasets" / "thelook_multiturn_dataset.json").read_text(encoding="utf-8"))
    cfg = json.loads((EVAL_DIR / "eval_config.json").read_text(encoding="utf-8"))
    assert len(OOTB_METRICS) == 17
    assert validate_eval_dataset(ds) == []
    assert validate_eval_dataset(mt_ds) == []
    assert validate_eval_config(cfg, OOTB_METRICS) == []
    counts = list_shape_counts(ds)
    mt_counts = list_shape_counts(mt_ds)
    assert counts == {"shape_a": 4, "shape_b": 0}, counts
    assert mt_counts == {"shape_a": 0, "shape_b": 2}, mt_counts
    assert validate_eval_dataset({"cases": []})
    assert validate_eval_config({"metrics_to_run": ["unknown_metric"]}, OOTB_METRICS)
    print(
        f"{prefix}All l02_1 solution checks passed "
        f"(17 OOTB metrics, single_turn={counts}, multi_turn={mt_counts})."
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify lesson reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    with offline_mode_context(True):
        run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
