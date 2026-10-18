"""FinOps Cost Guardrail & Resource Ledger (`mlops_lab.cost_guard`)."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from .pricing import estimate_live_run_cost_usd

STATE_FILE = Path(__file__).resolve().parent.parent / ".mlops_lab_state.json"


def enforce_cost_guard(lesson_id: str, live: bool, yes_i_accept_costs: bool) -> dict[str, float | str]:
    """Ensure `--live` runs only proceed when `--yes-i-accept-costs` is explicitly supplied."""
    estimate = estimate_live_run_cost_usd(lesson_id)
    if live and not yes_i_accept_costs:
        print(
            f"[COST GUARDRAIL BLOCKED] Lesson {lesson_id} requested `--live` GCP execution without `--yes-i-accept-costs`.\n"
            f"  Estimated single-run cost : ${estimate['estimated_single_run_usd']:.2f} USD\n"
            f"  Hourly ceiling            : ${estimate['max_hourly_ceiling_usd']:.2f} USD/hr\n"
            f"  Re-run with `--live --yes-i-accept-costs` to confirm cloud billing, or use `--plan` (default) for $0 offline mode.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    return estimate


def record_provisioned_resource(lesson_id: str, resource_type: str, resource_uri: str, labels: dict[str, str]) -> None:
    """Append a provisioned resource entry to the local `.mlops_lab_state.json` ledger for deterministic `--teardown`."""
    entries: list[dict] = []
    if STATE_FILE.exists():
        try:
            entries = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            entries = []
    entries.append(
        {
            "lesson_id": lesson_id,
            "resource_type": resource_type,
            "resource_uri": resource_uri,
            "labels": labels,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    STATE_FILE.write_text(json.dumps(entries, indent=2), encoding="utf-8")
