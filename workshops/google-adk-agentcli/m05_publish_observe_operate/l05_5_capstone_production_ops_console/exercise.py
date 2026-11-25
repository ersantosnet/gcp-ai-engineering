# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise 5.5 (Stage 4 Capstone): End-to-end production readiness verifier & Ops Console integration."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def verify_deployment_and_loader(workshop_dir: Path) -> dict[str, Any]:
    """Verify `reference_app/` `NestedAgentLoader` discovery, Cloud Run Dockerfile hygiene, and GKE dry-run manifests."""
    raise NotImplementedError(
        "Implement verify_deployment_and_loader() in exercise.py (see solution.py for reference)."
    )


def verify_eval_and_observability(workshop_dir: Path) -> dict[str, Any]:
    """Verify canonical eval schemas, `.env.example` privacy capture default, and `agent_events` SQL."""
    raise NotImplementedError(
        "Implement verify_eval_and_observability() in exercise.py (see solution.py for reference)."
    )


def compute_finops_and_ledger_hygiene(
    workshop_dir: Path,
    *,
    detailed_rows: list[dict[str, Any]] | None = None,
    focus_rows: list[dict[str, Any]] | None = None,
    ledger_path: Path | None = None,
) -> dict[str, Any]:
    """Aggregate Detailed & Preview FOCUS billing rows (preserving `unattributed`) and run ledger teardown round-trip."""
    raise NotImplementedError(
        "Implement compute_finops_and_ledger_hygiene() in exercise.py (see solution.py for reference)."
    )


def build_production_readiness_bundle(
    workshop_dir: Path,
    *,
    offline: bool = True,
) -> dict[str, Any]:
    """Combine all 5 Stage 4 production readiness planes including live in-process Ops Console `TestClient` checks."""
    raise NotImplementedError(
        "Implement build_production_readiness_bundle() in exercise.py (see solution.py for reference)."
    )


def run_checks() -> None:
    """Verify Stage 4 capstone readiness bundle contract."""
    workshop_dir = Path(__file__).resolve().parent.parent.parent
    bundle = build_production_readiness_bundle(workshop_dir, offline=True)
    for key in ("deployment_targets", "eval_gates", "observability", "finops", "ops_console"):
        assert key in bundle


if __name__ == "__main__":
    run_checks()
