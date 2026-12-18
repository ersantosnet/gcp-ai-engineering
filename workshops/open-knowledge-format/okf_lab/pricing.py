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
"""Dated GCP pricing loader, 90-day staleness guard, FinOps cost math, and eval bootstrap helpers."""

from __future__ import annotations

import datetime
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
from okf_lab.config import WORKSHOP_ROOT

PRICING_JSON_PATH: Path = Path(__file__).resolve().parent / "pricing.json"
EVAL_GOLDEN_PATH: Path = WORKSHOP_ROOT / "data" / "eval_golden_20.jsonl"
PRICING_STALENESS_DAYS: int = 90
BYTES_PER_TIB: int = 1024**4
EXPECTED_GOLDEN_COUNT: int = 20


def load_pricing(path: Path | None = None) -> dict[str, Any]:
    """Load the dated pricing reference JSON."""
    target = Path(path) if path is not None else PRICING_JSON_PATH
    data = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "retrieved_date" not in data:
        raise ValueError(f"{target}: pricing table must be a JSON object with `retrieved_date`.")
    return data


def check_pricing_staleness(
    pricing_data: Mapping[str, Any],
    *,
    as_of: datetime.date | None = None,
    max_age_days: int = PRICING_STALENESS_DAYS,
) -> str | None:
    """Return a staleness warning string when `pricing.json` exceeds `max_age_days`, else None."""
    retrieved = datetime.date.fromisoformat(str(pricing_data["retrieved_date"]))
    today = as_of if as_of is not None else datetime.datetime.now(datetime.UTC).date()
    age_days = (today - retrieved).days
    if age_days > max_age_days:
        return (
            f"Pricing snapshot retrieved {retrieved.isoformat()} is {age_days} days old "
            f"(exceeds {max_age_days}-day freshness threshold); refresh pricing.json."
        )
    return None


def estimate_gemini_cost_usd(
    model: str,
    *,
    input_tokens: int,
    output_tokens: int,
    thoughts_tokens: int = 0,
    pricing: Mapping[str, Any] | None = None,
) -> float:
    """Estimate Gemini USD cost, billing `thoughtsTokenCount` at the output rate."""
    table = pricing if pricing is not None else load_pricing()
    rates = table.get("models_per_1m_tokens", {}).get(model)
    if not isinstance(rates, Mapping):
        raise ValueError(f"Unknown model {model!r} in pricing table.")
    in_cost = (max(0, input_tokens) / 1_000_000.0) * float(rates["input"])
    billable_out = max(0, output_tokens) + max(0, thoughts_tokens)
    out_cost = (billable_out / 1_000_000.0) * float(rates["output"])
    return round(in_cost + out_cost, 6)


def compute_billable_token_usage(
    usage_record: Mapping[str, Any],
    *,
    model: str = "gemini-3.8-flash",
    pricing: Mapping[str, Any] | None = None,
) -> dict[str, float | int]:
    """Compute DATA_DOCUMENTATION `billableTokenUsage` totals (`thoughtsTokenCount` as output)."""
    prompt_toks = int(usage_record.get("promptTokenCount", 0) or 0)
    cand_toks = int(usage_record.get("candidatesTokenCount", 0) or 0)
    thought_toks = int(usage_record.get("thoughtsTokenCount", 0) or 0)
    billable_output = cand_toks + thought_toks
    return {
        "prompt_tokens": prompt_toks,
        "candidates_tokens": cand_toks,
        "thoughts_tokens": thought_toks,
        "billable_output_tokens": billable_output,
        "total_tokens": prompt_toks + billable_output,
        "estimated_usd": estimate_gemini_cost_usd(
            model,
            input_tokens=prompt_toks,
            output_tokens=cand_toks,
            thoughts_tokens=thought_toks,
            pricing=pricing,
        ),
    }


def estimate_bq_scan_cost_usd(
    bytes_billed: int,
    *,
    pricing: Mapping[str, Any] | None = None,
) -> float:
    """Estimate BigQuery on-demand scan cost from `bytes_billed`."""
    table = pricing if pricing is not None else load_pricing()
    per_tib = float(table.get("bigquery_on_demand_per_tib", 6.25))
    return round((max(0, bytes_billed) / float(BYTES_PER_TIB)) * per_tib, 6)


def load_eval_golden(path: Path | None = None) -> list[dict[str, Any]]:
    """Load the deterministic OKF ablation dataset (`data/eval_golden_20.jsonl`)."""
    target = Path(path) if path is not None else EVAL_GOLDEN_PATH
    rows: list[dict[str, Any]] = []
    for line_no, raw_line in enumerate(target.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{target}:{line_no}: invalid JSONL object ({exc}).") from exc
        if not isinstance(obj, dict):
            raise ValueError(f"{target}:{line_no}: expected JSON object, got {type(obj).__name__}.")
        rows.append(obj)
    if not rows:
        raise ValueError(f"{target}: golden evaluation dataset is empty.")
    if path is None and len(rows) != EXPECTED_GOLDEN_COUNT:
        raise ValueError(
            f"{target}: expected {EXPECTED_GOLDEN_COUNT} golden evaluation cases, found {len(rows)}."
        )
    return rows


def paired_bootstrap_ci(
    baseline: Sequence[float],
    treatment: Sequence[float],
    *,
    n_resamples: int = 1000,
    alpha: float = 0.05,
    seed: int = 42,
) -> dict[str, float]:
    """Compute a deterministic paired bootstrap confidence interval for `treatment - baseline`."""
    if len(baseline) != len(treatment):
        raise ValueError(
            f"`baseline` ({len(baseline)}) and `treatment` ({len(treatment)}) must have equal length."
        )
    n = len(baseline)
    if n == 0:
        raise ValueError("`baseline` and `treatment` must be non-empty.")
    if n_resamples < 1:
        raise ValueError(f"`n_resamples` must be >= 1, got {n_resamples}.")
    if not (0.0 < alpha < 1.0):
        raise ValueError(f"`alpha` must be in (0, 1), got {alpha}.")

    diffs = np.asarray(treatment, dtype=np.float64) - np.asarray(baseline, dtype=np.float64)
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, n, size=(n_resamples, n))
    boot_means = diffs[indices].mean(axis=1)

    mean_diff = float(diffs.mean())
    ci_low = float(np.quantile(boot_means, alpha / 2.0))
    ci_high = float(np.quantile(boot_means, 1.0 - alpha / 2.0))
    p_value_one_sided = float(np.mean(boot_means <= 0.0))

    return {
        "mean_diff": round(mean_diff, 6),
        "ci_low": round(ci_low, 6),
        "ci_high": round(ci_high, 6),
        "p_value_one_sided": round(p_value_one_sided, 6),
    }


def compute_ablation_metrics(records: Sequence[Mapping[str, Any]]) -> dict[str, float]:
    """Aggregate accuracy, unattested-claim rate, stale-citation rate, and prompt token averages."""
    if not records:
        return {
            "accuracy": 0.0,
            "unattested_claim_rate": 0.0,
            "stale_citation_rate": 0.0,
            "avg_prompt_tokens": 0.0,
        }
    n = float(len(records))
    accuracy = sum(float(bool(r.get("correct", 0))) for r in records) / n
    unattested = sum(float(bool(r.get("unattested_claim", 0))) for r in records) / n
    stale = sum(float(bool(r.get("stale_citation", 0))) for r in records) / n
    avg_tokens = sum(float(r.get("prompt_tokens", 0) or 0) for r in records) / n
    return {
        "accuracy": round(accuracy, 6),
        "unattested_claim_rate": round(unattested, 6),
        "stale_citation_rate": round(stale, 6),
        "avg_prompt_tokens": round(avg_tokens, 6),
    }
