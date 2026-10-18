"""Shared MLOps Lab Runtime Package (`workshops/agent-platform-mlops/mlops_lab`).

Provides:
- `pricing`: Real 2026 GCP Vertex AI / Gemini Enterprise Agent Platform SKU pricing.
- `labels`: Standard FinOps and TTL resource labels.
- `preflight`: Environment & ADC credential preflight checks.
- `cost_guard`: Mandatory `--yes-i-accept-costs` gate and `.mlops_lab_state.json` ledger.
- `teardown`: Deterministic `--teardown` cleanup for lesson resources.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .cost_guard import enforce_cost_guard, record_provisioned_resource
from .labels import build_resource_labels
from .preflight import PreflightConfig, load_preflight_config, verify_live_preflight
from .pricing import GCP_2026_PRICING_CATALOG, estimate_live_run_cost_usd, lookup_realistic_monthly_cost_usd
from .teardown import teardown_lesson_resources


def normalize_options_pricing(options_data: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Replace any synthetic placeholder monthly costs (`480, 360, 240, 120`) with real 2026 SKU estimates."""
    normalized: list[dict[str, Any]] = []
    for idx, row in enumerate(options_data):
        item = dict(row)
        cost = item.get("relative_monthly_cost_usd")
        if cost in {480, 360, 240, 120, 480.0, 360.0, 240.0, 120.0} or cost is None:
            item["relative_monthly_cost_usd"] = lookup_realistic_monthly_cost_usd(
                str(item.get("option_name", "")), fallback_idx=idx
            )
        normalized.append(item)
    return normalized


def save_tradeoff_chart(
    df: Any,
    lesson_id: str,
    lesson_title: str,
    caller_file: str | Path,
) -> Path:
    """Render and persist a headless Matplotlib trade-off chart to `outputs/<lesson_slug>_tradeoff.png`."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    caller_path = Path(caller_file).resolve()
    out_dir = caller_path.parent / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = lesson_id.replace(".", "_")
    out_path = out_dir / f"lesson_{slug}_tradeoff.png"

    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    ax.barh(df["option_name"], df["relative_monthly_cost_usd"], color="#1a73e8")
    ax.set_xlabel("Estimated 2026 Monthly Run Rate (USD)")
    ax.set_title(f"Lesson {lesson_id} — 2026 GCP Architecture & Cost Comparison")
    plt.tight_layout()
    fig.savefig(out_path, dpi=110)
    plt.close(fig)
    return out_path


def execute_live_sdk_verification(
    lesson_id: str,
    config: PreflightConfig,
    yes_i_accept_costs: bool,
) -> dict[str, Any]:
    """Execute real `google.cloud.aiplatform` SDK initialization & resource verification when `--live` is passed."""
    estimate = enforce_cost_guard(lesson_id, live=True, yes_i_accept_costs=yes_i_accept_costs)
    ok, msg = verify_live_preflight(config)
    if not ok:
        raise SystemExit(f"[PREFLIGHT FAILED] {msg}")

    from google.cloud import aiplatform

    labels = build_resource_labels(lesson_id, component="live-sdk")
    aiplatform.init(
        project=config.project_id,
        location=config.location,
        staging_bucket=config.staging_bucket,
    )
    models = aiplatform.Model.list(filter=f'labels.workshop="agent-platform-mlops"')
    record_provisioned_resource(
        lesson_id=lesson_id,
        resource_type="aiplatform.Session",
        resource_uri=f"projects/{config.project_id}/locations/{config.location}",
        labels=labels,
    )
    print(f"[LIVE GCP SDK] Initialized aiplatform in {config.project_id}/{config.location} (existing labeled models={len(models)}).")
    return {"status": "LIVE_VERIFIED", "estimate": estimate, "labels": labels}


__all__ = [
    "GCP_2026_PRICING_CATALOG",
    "PreflightConfig",
    "build_resource_labels",
    "enforce_cost_guard",
    "estimate_live_run_cost_usd",
    "execute_live_sdk_verification",
    "load_preflight_config",
    "lookup_realistic_monthly_cost_usd",
    "normalize_options_pricing",
    "record_provisioned_resource",
    "save_tradeoff_chart",
    "teardown_lesson_resources",
    "verify_live_preflight",
]
