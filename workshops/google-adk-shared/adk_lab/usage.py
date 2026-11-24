# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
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
"""Token cost estimation, PT burndown math, and 90-day pricing staleness warnings."""

from __future__ import annotations

import json
import warnings
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from importlib import resources
from pathlib import Path
from typing import Any

DEFAULT_MAX_AGE_DAYS = 90


@dataclass(frozen=True, slots=True)
class UsageReport:
    """Estimated token and USD usage for a single ADK lesson or agent run."""

    model: str
    prompt_tokens: int
    candidate_tokens: int
    cached_tokens: int
    total_tokens: int
    estimated_usd: float
    tier: str = "standard"
    stale_warnings: tuple[str, ...] = ()
    source_url: str = ""

    def format_summary(self) -> str:
        """Render a concise single-line token & cost summary."""
        base = (
            f"model={self.model} | tier={self.tier} | "
            f"prompt={self.prompt_tokens} (cached={self.cached_tokens}) | "
            f"output={self.candidate_tokens} | total={self.total_tokens} | "
            f"est_usd=${self.estimated_usd:.6f}"
        )
        if self.stale_warnings:
            return f"{base}\n" + "\n".join(f"[PRICING WARNING] {w}" for w in self.stale_warnings)
        return base


def load_pricing(pricing_path: Path | None = None) -> dict[str, Any]:
    """Load dated Vertex AI & Agent Platform pricing metadata from `pricing.json`."""
    if pricing_path is not None:
        raw = Path(pricing_path).read_text(encoding="utf-8")
    else:
        raw = resources.files("adk_lab").joinpath("pricing.json").read_text(encoding="utf-8")
    data = json.loads(raw)
    if not isinstance(data, dict) or "models" not in data or "agent_platform" not in data:
        raise ValueError("Invalid pricing.json schema: expected 'models' and 'agent_platform' keys.")
    return data


def check_pricing_staleness(
    entry: Mapping[str, Any],
    *,
    entry_name: str,
    max_age_days: int = DEFAULT_MAX_AGE_DAYS,
    today: date | None = None,
) -> str | None:
    """Emit a `UserWarning` and return warning text when `retrieved_date` exceeds `max_age_days`."""
    raw_date = str(entry.get("retrieved_date", "")).strip()
    source_url = str(entry.get("source_url", "")).strip()
    if not raw_date:
        msg = (
            f"Pricing entry `{entry_name}` is missing `retrieved_date`; verify current rates at "
            f"{source_url or 'https://cloud.google.com/vertex-ai/generative-ai/pricing'}."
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
    cleaned = model.strip()
    if cleaned in models:
        return cleaned, models[cleaned]
    if cleaned.startswith("publishers/google/models/"):
        short = cleaned.rsplit("/", 1)[-1]
        if short in models:
            return short, models[short]
    if "scripted" in cleaned.lower() and "scripted-offline-llm" in models:
        return "scripted-offline-llm", models["scripted-offline-llm"]
    # Fallback to gemini-3.8-flash if unknown preview variant
    if "gemini-3.8-flash" in models:
        return "gemini-3.8-flash", models["gemini-3.8-flash"]
    raise KeyError(f"Unknown model `{model}` in pricing.json.")


def estimate_usage_cost(
    model: str,
    *,
    prompt_tokens: int,
    candidate_tokens: int,
    cached_tokens: int = 0,
    tier: str = "standard",
    today: date | None = None,
    pricing_data: Mapping[str, Any] | None = None,
) -> UsageReport:
    """Estimate USD cost for token usage while checking pricing freshness."""
    pricing = pricing_data if pricing_data is not None else load_pricing()
    max_age = int(pricing.get("default_max_age_days", DEFAULT_MAX_AGE_DAYS))
    entry_name, entry = _resolve_model_entry(model, pricing)

    stale_msgs: list[str] = []
    warn_msg = check_pricing_staleness(
        entry,
        entry_name=entry_name,
        max_age_days=max_age,
        today=today,
    )
    if warn_msg:
        stale_msgs.append(warn_msg)

    norm_tier = tier.strip().lower() or "standard"
    in_rate = float(entry.get("input_per_1m_usd", 0.0))
    out_rate = float(entry.get("output_per_1m_usd", 0.0))
    cache_discount = float(entry.get("cached_input_discount", 0.0))

    effective_cached = max(0, min(cached_tokens, prompt_tokens))
    uncached_input = max(0, prompt_tokens - effective_cached)

    if norm_tier == "flex" and bool(entry.get("flex_supported", False)):
        flex_mult = 1.0 - float(entry.get("flex_discount", 0.0))
        uncached_cost = (uncached_input / 1_000_000.0) * in_rate * flex_mult
        cached_cost = (effective_cached / 1_000_000.0) * in_rate * flex_mult * (1.0 - cache_discount)
        output_cost = (max(0, candidate_tokens) / 1_000_000.0) * out_rate * flex_mult
    elif norm_tier == "batch":
        batch_mult = 1.0 - float(entry.get("batch_discount", 0.0))
        batch_cache_mult = 1.0 - float(entry.get("batch_cached_discount", cache_discount))
        uncached_cost = (uncached_input / 1_000_000.0) * in_rate * batch_mult
        cached_cost = (effective_cached / 1_000_000.0) * in_rate * batch_cache_mult
        output_cost = (max(0, candidate_tokens) / 1_000_000.0) * out_rate * batch_mult
    else:
        uncached_cost = (uncached_input / 1_000_000.0) * in_rate
        cached_cost = (effective_cached / 1_000_000.0) * in_rate * (1.0 - cache_discount)
        output_cost = (max(0, candidate_tokens) / 1_000_000.0) * out_rate

    total_usd = round(uncached_cost + cached_cost + output_cost, 8)
    total_tokens = max(0, prompt_tokens) + max(0, candidate_tokens)

    return UsageReport(
        model=model,
        prompt_tokens=max(0, prompt_tokens),
        candidate_tokens=max(0, candidate_tokens),
        cached_tokens=effective_cached,
        total_tokens=total_tokens,
        estimated_usd=total_usd,
        tier=norm_tier,
        stale_warnings=tuple(stale_msgs),
        source_url=str(entry.get("source_url", "")),
    )


def compute_pt_burndown_tokens(
    model: str,
    *,
    uncached_input_tokens: int,
    cached_input_tokens: int,
    output_tokens: int = 0,
    pricing_data: Mapping[str, Any] | None = None,
) -> float:
    """Compute Provisioned Throughput burndown tokens using each model's cached ratio.

    Gemini 3.x models burn cached tokens at 0.1 (10:1); Gemini 4 models burn at 0.05 (20:1).
    """
    pricing = pricing_data if pricing_data is not None else load_pricing()
    _, entry = _resolve_model_entry(model, pricing)
    ratio = float(entry.get("pt_cached_burndown_ratio", 1.0))
    return float(
        max(0, uncached_input_tokens)
        + max(0, cached_input_tokens) * ratio
        + max(0, output_tokens)
    )


def estimate_agent_platform_cost(
    *,
    vcpu_hours: float = 0.0,
    memory_gib_hours: float = 0.0,
    storage_gib_months: float = 0.0,
    gateway_calls: int = 0,
    session_reads: int = 0,
    session_writes: int = 0,
    today: date | None = None,
    pricing_data: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Estimate Agent Platform runtime, memory, storage, gateway, and session op costs."""
    pricing = pricing_data if pricing_data is not None else load_pricing()
    max_age = int(pricing.get("default_max_age_days", DEFAULT_MAX_AGE_DAYS))
    platform = pricing["agent_platform"]

    warn_msg = check_pricing_staleness(
        platform,
        entry_name="agent_platform",
        max_age_days=max_age,
        today=today,
    )

    vcpu_rate = float(platform["compute_vcpu_hour_usd"])
    mem_rate = float(platform["memory_gib_hour_usd"])
    storage_rate = float(platform["storage_gib_month_usd"])
    gw_per_vcpu = float(platform["gateway_calls_per_vcpu_hour"])
    reads_per_vcpu = float(platform["session_reads_per_vcpu_hour"])
    writes_per_vcpu = float(platform["session_writes_per_vcpu_hour"])

    compute_usd = max(0.0, vcpu_hours) * vcpu_rate
    memory_usd = max(0.0, memory_gib_hours) * mem_rate
    storage_usd = max(0.0, storage_gib_months) * storage_rate
    gateway_usd = (max(0, gateway_calls) / gw_per_vcpu) * vcpu_rate
    reads_usd = (max(0, session_reads) / reads_per_vcpu) * vcpu_rate
    writes_usd = (max(0, session_writes) / writes_per_vcpu) * vcpu_rate

    return {
        "compute_usd": round(compute_usd, 8),
        "memory_usd": round(memory_usd, 8),
        "storage_usd": round(storage_usd, 8),
        "gateway_usd": round(gateway_usd, 8),
        "session_ops_usd": round(reads_usd + writes_usd, 8),
        "total_usd": round(compute_usd + memory_usd + storage_usd + gateway_usd + reads_usd + writes_usd, 8),
        "stale_warnings": (warn_msg,) if warn_msg else (),
        "source_url": str(platform.get("source_url", "")),
    }
