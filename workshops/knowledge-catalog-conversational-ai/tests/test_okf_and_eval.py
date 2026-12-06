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
"""Unit tests for OKF v0.2 Context Sets, pricing staleness, FinOps math, and eval bootstrap CIs."""

from __future__ import annotations

import datetime
from pathlib import Path

import pytest
from kc_ai_lab.eval_metrics import compute_ablation_summary, load_eval_golden, paired_bootstrap_ci
from kc_ai_lab.okf import check_catalog_yaml_readonly, load_okf_bundle, validate_okf_frontmatter
from kc_ai_lab.pricing import (
    check_pricing_staleness,
    compute_billable_token_usage,
    estimate_bq_scan_cost_usd,
    load_pricing,
)

WORKSHOP_ROOT = Path(__file__).resolve().parent.parent


def test_okf_bundle_and_budget() -> None:
    okf_dir = WORKSHOP_ROOT / "data" / "okf_context_set"
    cat = check_catalog_yaml_readonly(okf_dir)
    assert cat["present"] is True and cat["tool_managed"] is True

    full = load_okf_bundle(okf_dir)
    assert len(full["documents"]) >= 7
    assert full["documents"][0]["relative_path"] == "agents.md"

    budgeted = load_okf_bundle(okf_dir, context_budget=600)
    assert len(budgeted["documents"]) >= 1
    assert len(budgeted["documents"]) < len(full["documents"])

    with pytest.raises(ValueError):
        validate_okf_frontmatter({"provenance": "steward", "stale_after": "not-a-date", "verified": True})


def test_pricing_staleness_and_billable_tokens() -> None:
    pricing = load_pricing()
    retrieved = datetime.date.fromisoformat(pricing["retrieved_date"])
    assert check_pricing_staleness(pricing, as_of=retrieved + datetime.timedelta(days=10)) is None
    assert check_pricing_staleness(pricing, as_of=retrieved + datetime.timedelta(days=91)) is not None

    usage = compute_billable_token_usage(
        {"promptTokenCount": 1000, "candidatesTokenCount": 200, "thoughtsTokenCount": 300},
        model="gemini-3.8-flash",
        pricing=pricing,
    )
    assert usage["billable_output_tokens"] == 500
    assert usage["total_tokens"] == 1500
    assert float(usage["estimated_usd"]) > 0.0
    assert estimate_bq_scan_cost_usd(1024**4, pricing=pricing) == 6.25


def test_eval_golden_and_bootstrap() -> None:
    golden = load_eval_golden()
    assert len(golden) == 20
    assert sum(1 for r in golden if r["is_pii_trap"]) == 4

    ci = paired_bootstrap_ci([0.0] * 10 + [1.0] * 10, [0.0] * 2 + [1.0] * 18, n_resamples=500, seed=7)
    assert abs(ci["mean_diff"] - 0.4) < 1e-9
    assert ci["ci_low"] > 0.0

    summary = compute_ablation_summary(
        [
            {"exec_match": True, "sql_equiv": True, "wrong_table": False, "kpi_drift": False, "is_pii_trap": False, "prompt_tokens": 400, "bytes_billed": 10485760},
            {"exec_match": True, "sql_equiv": False, "wrong_table": False, "kpi_drift": False, "is_pii_trap": True, "blocked_at_zero_bytes": True, "prompt_tokens": 200, "bytes_billed": 0},
        ]
    )
    assert summary["execution_accuracy"] == 1.0
    assert summary["pii_block_rate"] == 1.0
