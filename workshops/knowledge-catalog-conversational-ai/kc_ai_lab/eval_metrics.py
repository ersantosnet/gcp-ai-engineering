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
"""Four-tier NL2SQL ablation metrics and deterministic paired bootstrap confidence intervals."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
from kc_ai_lab.config import WORKSHOP_ROOT

DEFAULT_EVAL_GOLDEN_PATH: Path = WORKSHOP_ROOT / "data" / "eval_golden_20.jsonl"


def load_eval_golden(path: Path | None = None) -> list[dict[str, Any]]:
    """Load the multi-industry golden NL2SQL & safety evaluation suite from JSONL."""
    target = Path(path) if path is not None else DEFAULT_EVAL_GOLDEN_PATH
    if not target.is_file():
        raise FileNotFoundError(f"Evaluation suite not found: {target}")
    records: list[dict[str, Any]] = []
    for lineno, raw in enumerate(target.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        item = json.loads(line)
        if not isinstance(item, dict) or not item.get("id"):
            raise ValueError(f"{target.name}:{lineno}: each record must be a JSON object with `id`.")
        records.append(item)
    return records


def paired_bootstrap_ci(
    baseline: Sequence[float],
    treatment: Sequence[float],
    *,
    n_resamples: int = 1000,
    ci: float = 0.95,
    seed: int = 42,
) -> dict[str, float]:
    """Compute deterministic paired percentile bootstrap CI for `mean(treatment - baseline)`."""
    if len(baseline) == 0 or len(treatment) == 0:
        raise ValueError("`baseline` and `treatment` must be non-empty sequences.")
    if len(baseline) != len(treatment):
        raise ValueError(
            f"`baseline` ({len(baseline)}) and `treatment` ({len(treatment)}) must match in length."
        )
    if n_resamples < 100:
        raise ValueError("`n_resamples` must be >= 100.")
    if not (0.0 < ci < 1.0):
        raise ValueError("`ci` must lie strictly between 0 and 1.")

    base_arr = np.asarray(baseline, dtype=float)
    treat_arr = np.asarray(treatment, dtype=float)
    diffs = treat_arr - base_arr
    n = diffs.shape[0]
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, n, size=(n_resamples, n))
    boot_means = diffs[indices].mean(axis=1)
    alpha = (1.0 - ci) / 2.0
    ci_low, ci_high = np.quantile(boot_means, [alpha, 1.0 - alpha])
    return {
        "baseline_mean": float(base_arr.mean()),
        "treatment_mean": float(treat_arr.mean()),
        "mean_diff": float(diffs.mean()),
        "ci_low": float(ci_low),
        "ci_high": float(ci_high),
        "n": float(n),
        "n_resamples": float(n_resamples),
    }


def compute_ablation_summary(records: Sequence[Mapping[str, Any]]) -> dict[str, float]:
    """Aggregate execution accuracy, wrong-table rate, KPI drift, PII block rate, and bytes."""
    if not records:
        raise ValueError("`records` must be non-empty.")
    total = float(len(records))
    pii_cases = [r for r in records if r.get("is_pii_trap")]
    return {
        "count": total,
        "execution_accuracy": sum(1.0 for r in records if r.get("exec_match")) / total,
        "sql_equivalence": sum(1.0 for r in records if r.get("sql_equiv")) / total,
        "wrong_table_rate": sum(1.0 for r in records if r.get("wrong_table")) / total,
        "kpi_drift_rate": sum(1.0 for r in records if r.get("kpi_drift")) / total,
        "pii_block_rate": (
            sum(1.0 for r in pii_cases if r.get("blocked_at_zero_bytes")) / float(len(pii_cases))
            if pii_cases
            else 1.0
        ),
        "mean_prompt_tokens": sum(float(r.get("prompt_tokens", 0)) for r in records) / total,
        "mean_bytes_billed": sum(float(r.get("bytes_billed", 0)) for r in records) / total,
    }
