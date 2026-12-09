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
"""Dated GCP pricing loader with 90-day staleness warnings and `billableTokenUsage` math."""

from __future__ import annotations

import datetime
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

PRICING_JSON_PATH: Path = Path(__file__).resolve().parent / "pricing.json"
PRICING_STALENESS_DAYS: int = 90
BYTES_PER_TIB: int = 1024**4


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
    today = as_of if as_of is not None else datetime.datetime.now(datetime.timezone.utc).date()  # noqa: UP017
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
