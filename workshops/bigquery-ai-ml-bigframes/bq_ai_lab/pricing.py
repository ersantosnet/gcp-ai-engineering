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
"""Deterministic FinOps cost estimation and 90-day pricing staleness warnings."""

from __future__ import annotations

import json
import warnings
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from importlib import resources
from pathlib import Path
from typing import Any

DEFAULT_MAX_AGE_DAYS: int = 90
BYTES_PER_TIB: int = 1024**4  # 1,099,511,627,776 bytes
MIN_BILLABLE_BYTES_PER_TABLE: int = 10 * 1024 * 1024  # 10 MiB


@dataclass(frozen=True, slots=True)
class CostEstimate:
    """Deterministic itemized USD estimate for a BigQuery AI / ML workload."""

    bytes_scanned: int
    billed_bytes_floor: int
    bq_scan_usd: float
    docai_usd: float
    llm_tokens_usd: float
    rank_usd: float
    tabfm_usd: float
    total_usd: float
    stale_warnings: tuple[str, ...] = ()

    def format_summary(self) -> str:
        """Render a compact single-line FinOps breakdown."""
        base = (
            f"bytes_scanned={self.bytes_scanned} | billed_floor={self.billed_bytes_floor} | "
            f"bq=${self.bq_scan_usd:.6f} | docai=${self.docai_usd:.6f} | "
            f"llm=${self.llm_tokens_usd:.6f} | rank=${self.rank_usd:.6f} | "
            f"tabfm=${self.tabfm_usd:.6f} | total=${self.total_usd:.6f}"
        )
        if self.stale_warnings:
            return base + "\n" + "\n".join(f"[PRICING WARNING] {w}" for w in self.stale_warnings)
        return base


def load_pricing(pricing_path: Path | None = None) -> dict[str, Any]:
    """Load dated reference pricing metadata from `bq_ai_lab/pricing.json`."""
    if pricing_path is not None:
        raw = Path(pricing_path).read_text(encoding="utf-8")
    else:
        raw = resources.files("bq_ai_lab").joinpath("pricing.json").read_text(encoding="utf-8")
    data = json.loads(raw)
    required = ("bigquery", "document_ai", "tabfm", "ranker", "models")
    if not isinstance(data, dict) or any(k not in data for k in required):
        raise ValueError(f"Invalid pricing.json schema: expected keys {required}.")
    return data


def check_pricing_staleness(
    entry: Mapping[str, Any],
    *,
    entry_name: str,
    max_age_days: int = DEFAULT_MAX_AGE_DAYS,
    today: date | None = None,
) -> str | None:
    """Emit a `UserWarning` and return text when `retrieved_date` exceeds `max_age_days`."""
    raw_date = str(entry.get("retrieved_date", "")).strip()
    source_url = str(entry.get("source_url", "")).strip()
    if not raw_date:
        msg = (
            f"Pricing entry `{entry_name}` is missing `retrieved_date`; verify current rates at "
            f"{source_url or 'https://cloud.google.com/bigquery/pricing'}."
        )
        warnings.warn(msg, UserWarning, stacklevel=2)
        return msg

    retrieved = date.fromisoformat(raw_date)
    ref_today = date.today() if today is None else today
    age_days = (ref_today - retrieved).days
    if age_days > max_age_days:
        msg = (
            f"Pricing entry `{entry_name}` retrieved on {raw_date} is {age_days} days old "
            f"(exceeds {max_age_days}-day freshness threshold). Verify latest rates at {source_url}."
        )
        warnings.warn(msg, UserWarning, stacklevel=2)
        return msg
    return None


def _resolve_model_entry(
    model: str,
    pricing: Mapping[str, Any],
) -> tuple[str, Mapping[str, Any]]:
    models = pricing.get("models", {})
    cleaned = (model or "").strip()
    if cleaned in models:
        return cleaned, models[cleaned]
    if "/models/" in cleaned:
        short = cleaned.rsplit("/models/", 1)[-1]
        if short in models:
            return short, models[short]
    if "gemini-3.8-flash" in models:
        return "gemini-3.8-flash", models["gemini-3.8-flash"]
    raise KeyError(f"Unknown model {model!r} in pricing.json.")


def estimate_workload_cost(
    bytes_scanned: int = 0,
    tables_referenced: int = 1,
    docai_pages: int = 0,
    prompt_tokens: int = 0,
    output_tokens: int = 0,
    model: str = "gemini-3.8-flash",
    rank_records: int = 0,
    tabfm_rows: int = 0,
    *,
    today: date | None = None,
    pricing_data: Mapping[str, Any] | None = None,
) -> CostEstimate:
    """Compute a deterministic FinOps cost breakdown across BigQuery, DocAI, Gemini, Ranker & TabFM."""
    pricing = pricing_data if pricing_data is not None else load_pricing()
    max_age = int(pricing.get("default_max_age_days", DEFAULT_MAX_AGE_DAYS))

    stale_msgs: list[str] = []

    def _check(entry: Mapping[str, Any], name: str) -> None:
        warn = check_pricing_staleness(entry, entry_name=name, max_age_days=max_age, today=today)
        if warn and warn not in stale_msgs:
            stale_msgs.append(warn)

    bq_cfg = pricing["bigquery"]
    docai_cfg = pricing["document_ai"]
    tabfm_cfg = pricing["tabfm"]
    rank_cfg = pricing["ranker"]
    model_name, model_cfg = _resolve_model_entry(model, pricing)

    clean_bytes = max(0, int(bytes_scanned))
    clean_tables = max(0, int(tables_referenced))
    clean_pages = max(0, int(docai_pages))
    clean_prompt = max(0, int(prompt_tokens))
    clean_output = max(0, int(output_tokens))
    clean_rank = max(0, int(rank_records))
    clean_tabfm_rows = max(0, int(tabfm_rows))

    min_per_table = int(bq_cfg.get("min_billable_bytes_per_table", MIN_BILLABLE_BYTES_PER_TABLE))
    billed_bytes_floor = max(clean_bytes, clean_tables * min_per_table)
    bq_scan_usd = 0.0
    if billed_bytes_floor > 0:
        _check(bq_cfg, "bigquery")
        bq_rate_per_tib = float(bq_cfg.get("on_demand_per_tib_usd", 6.25))
        bq_scan_usd = round((billed_bytes_floor / BYTES_PER_TIB) * bq_rate_per_tib, 8)

    docai_usd = 0.0
    if clean_pages > 0:
        _check(docai_cfg, "document_ai")
        docai_rate = float(docai_cfg.get("layout_parser_per_page_usd", 0.01))
        docai_usd = round(clean_pages * docai_rate, 8)

    llm_tokens_usd = 0.0
    if clean_prompt > 0 or clean_output > 0:
        _check(model_cfg, model_name)
        in_rate = float(model_cfg.get("input_per_1m_usd", 0.0))
        out_rate = float(model_cfg.get("output_per_1m_usd", 0.0))
        llm_tokens_usd = round(
            (clean_prompt / 1_000_000.0) * in_rate + (clean_output / 1_000_000.0) * out_rate,
            8,
        )

    rank_usd = 0.0
    if clean_rank > 0:
        _check(rank_cfg, "ranker")
        rank_rate = float(rank_cfg.get("per_1k_records_usd", 1.0))
        rank_usd = round((clean_rank / 1_000.0) * rank_rate, 8)

    tabfm_usd = 0.0
    if clean_tabfm_rows > 0:
        _check(tabfm_cfg, "tabfm")
        avg_tokens = float(tabfm_cfg.get("avg_tokens_per_row", 64))
        tok_rate = float(tabfm_cfg.get("token_per_1m_usd", 0.75))
        compute_rate = float(tabfm_cfg.get("compute_per_1k_rows_usd", 0.02))
        token_component = ((clean_tabfm_rows * avg_tokens) / 1_000_000.0) * tok_rate
        compute_component = (clean_tabfm_rows / 1_000.0) * compute_rate
        tabfm_usd = round(token_component + compute_component, 8)

    if not stale_msgs and billed_bytes_floor == 0 and clean_pages == 0 and clean_prompt == 0 and clean_output == 0 and clean_rank == 0 and clean_tabfm_rows == 0:
        # Still check root pricing freshness on zero-volume calls so staleness checks remain deterministic
        _check(bq_cfg, "bigquery")

    total_usd = round(bq_scan_usd + docai_usd + llm_tokens_usd + rank_usd + tabfm_usd, 8)
    return CostEstimate(
        bytes_scanned=clean_bytes,
        billed_bytes_floor=billed_bytes_floor,
        bq_scan_usd=bq_scan_usd,
        docai_usd=docai_usd,
        llm_tokens_usd=llm_tokens_usd,
        rank_usd=rank_usd,
        tabfm_usd=tabfm_usd,
        total_usd=total_usd,
        stale_warnings=tuple(stale_msgs),
    )


__all__ = [
    "BYTES_PER_TIB",
    "DEFAULT_MAX_AGE_DAYS",
    "MIN_BILLABLE_BYTES_PER_TABLE",
    "CostEstimate",
    "check_pricing_staleness",
    "estimate_workload_cost",
    "load_pricing",
]
