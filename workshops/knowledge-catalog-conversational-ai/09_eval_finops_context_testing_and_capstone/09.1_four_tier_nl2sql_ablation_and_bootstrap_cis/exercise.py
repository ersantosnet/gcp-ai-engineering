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
"""Lesson 09.1 exercise: SQL rubric scorer, paired bootstrap comparator & CI promotion gate."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


def score_sql_record(
    item: Mapping[str, Any],
    sql_candidate: str,
    *,
    enforce_metadata_gate: bool = True,
    prompt_tokens: int = 0,
    bytes_billed: int = 0,
) -> dict[str, Any]:
    """Score one `eval_golden_20.jsonl` entry into a dict for `compute_ablation_summary`."""
    raise NotImplementedError("Implement score_sql_record for Lesson 09.1.")


def compare_tiers_bootstrap(
    baseline_records: Sequence[Mapping[str, Any]],
    treatment_records: Sequence[Mapping[str, Any]],
    *,
    n_resamples: int = 1000,
    seed: int = 42,
) -> dict[str, float]:
    """Compute deterministic paired bootstrap 95% CI plus `token_delta` and `bytes_delta`."""
    raise NotImplementedError("Implement compare_tiers_bootstrap for Lesson 09.1.")


def evaluate_ci_promotion_gate(
    baseline_summary: Mapping[str, float],
    treatment_summary: Mapping[str, float],
    boot_ci: Mapping[str, float],
) -> tuple[bool, list[str]]:
    """Return `(promote, reasons)` requiring `pii_block_rate == 1.0`, no wrong-table regression, and `ci_low > 0`."""
    raise NotImplementedError("Implement evaluate_ci_promotion_gate for Lesson 09.1.")
