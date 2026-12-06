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
"""Illustrative public list-price loader, staleness check, and query cost estimator."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from importlib import resources
from pathlib import Path
from typing import Any

from lakehouse_lab.config import BIGQUERY_PER_TABLE_MIN_BYTES

BYTES_PER_TIB: int = 1024**4
GIB_PER_TIB: int = 1024
DEFAULT_MAX_AGE_DAYS: int = 180


def require_strict_int(value: Any, name: str, *, min_value: int | None = None) -> int:
    """Validate that `value` is a true `int` (rejecting `bool`, `float`, `NaN`, `Inf`, `str`)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"`{name}` must be an integer, got {type(value).__name__}.")
    if min_value is not None and value < min_value:
        raise ValueError(f"`{name}` must be >= {min_value}.")
    return value


def require_finite_float(
    value: Any,
    name: str,
    *,
    min_value: float | None = None,
    strict_min: bool = False,
    max_value: float | None = None,
) -> float:
    """Validate that `value` is a finite numeric scalar (rejecting `bool`, `NaN`, and `Inf`)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"`{name}` must be a finite number, got {type(value).__name__}.")
    try:
        numeric = float(value)
    except OverflowError as exc:
        raise ValueError(f"`{name}` exceeds finite float range.") from exc
    if not math.isfinite(numeric):
        raise ValueError(f"`{name}` must be finite (got {numeric!r}).")
    if min_value is not None:
        if strict_min and numeric <= min_value:
            raise ValueError(f"`{name}` must be strictly > {min_value}.")
        if not strict_min and numeric < min_value:
            raise ValueError(f"`{name}` must be >= {min_value}.")
    if max_value is not None and numeric > max_value:
        raise ValueError(f"`{name}` must be <= {max_value}.")
    return numeric


@dataclass(frozen=True, slots=True)
class CostEstimate:
    """Deterministic illustrative USD estimate for a BigQuery Lakehouse query."""

    bytes_scanned: int
    tables_referenced: int
    billed_bytes: int
    estimated_usd: float
    as_of: str

    def format_summary(self) -> str:
        """Render a concise single-line FinOps cost summary."""
        return (
            f"scanned={self.bytes_scanned}B | tables={self.tables_referenced} | "
            f"billed={self.billed_bytes}B | est=${self.estimated_usd:.6f} (as_of={self.as_of})"
        )


def load_pricing(pricing_path: Path | None = None) -> dict[str, Any]:
    """Load the dated illustrative reference pricing snapshot (`pricing.json`)."""
    if pricing_path is not None:
        raw = Path(pricing_path).read_text(encoding="utf-8")
    else:
        raw = resources.files("lakehouse_lab").joinpath("pricing.json").read_text(encoding="utf-8")
    data = json.loads(raw)
    required = ("as_of", "bigquery", "gcs", "network", "compute", "security_and_ai")
    if not isinstance(data, dict) or any(k not in data for k in required):
        raise ValueError(f"Invalid pricing.json schema; expected top-level keys {required}.")
    return data


def check_pricing_staleness(
    max_age_days: int = DEFAULT_MAX_AGE_DAYS,
    *,
    today: date | None = None,
    pricing_path: Path | None = None,
) -> tuple[bool, int]:
    """Return `(is_stale, age_days)` relative to `pricing.json['as_of']`."""
    valid_max_age = require_strict_int(max_age_days, "max_age_days", min_value=0)
    data = load_pricing(pricing_path)
    as_of = date.fromisoformat(str(data["as_of"]))
    ref_day = date.today() if today is None else today
    age_days = (ref_day - as_of).days
    return age_days > valid_max_age, age_days


def estimate_query_cost(
    bytes_billed: int,
    *,
    tables_referenced: int = 1,
    pricing_data: Mapping[str, Any] | None = None,
) -> CostEstimate:
    """Estimate on-demand BigQuery scan cost while enforcing the `10 MiB`/table billing floor."""
    valid_bytes = require_strict_int(bytes_billed, "bytes_billed", min_value=0)
    valid_tables = require_strict_int(tables_referenced, "tables_referenced", min_value=0)
    pricing = pricing_data if pricing_data is not None else load_pricing()
    bq = pricing["bigquery"]
    floor_per_table = int(bq.get("min_billable_bytes_per_table", BIGQUERY_PER_TABLE_MIN_BYTES))
    min_billed = valid_tables * floor_per_table
    effective_billed = max(valid_bytes, min_billed)
    rate_per_tib = float(bq["on_demand_per_tib"])
    est_usd = round((effective_billed / BYTES_PER_TIB) * rate_per_tib, 6)
    return CostEstimate(
        bytes_scanned=valid_bytes,
        tables_referenced=valid_tables,
        billed_bytes=effective_billed,
        estimated_usd=est_usd,
        as_of=str(pricing["as_of"]),
    )


__all__ = [
    "BYTES_PER_TIB",
    "DEFAULT_MAX_AGE_DAYS",
    "GIB_PER_TIB",
    "CostEstimate",
    "check_pricing_staleness",
    "estimate_query_cost",
    "load_pricing",
    "require_finite_float",
    "require_strict_int",
]
