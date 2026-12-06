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
"""Lesson 05.1 Reference Solution: dbt Core -> Knowledge Catalog & OpenLineage v1 extractor."""

from __future__ import annotations

import argparse
import importlib.util
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parent.parent
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.config import load_config  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402

_DEMO_SPEC = importlib.util.spec_from_file_location("lesson_05_1_demo", LESSON_DIR / "demo.py")
assert _DEMO_SPEC is not None and _DEMO_SPEC.loader is not None
_DEMO = importlib.util.module_from_spec(_DEMO_SPEC)
_DEMO_SPEC.loader.exec_module(_DEMO)

DEFAULT_DRY_RUN_PROJECT = _DEMO.DEFAULT_DRY_RUN_PROJECT
OPENLINEAGE_MAX_BYTES = _DEMO.OPENLINEAGE_MAX_BYTES
build_metadata_import_items = _DEMO.build_metadata_import_items
build_openlineage_run_events = _DEMO.build_openlineage_run_events
build_plan = _DEMO.build_plan
enforce_openlineage_payload_cap = _DEMO.enforce_openlineage_payload_cap
load_dbt_artifacts = _DEMO.load_dbt_artifacts
merge_dbt_manifest_and_catalog = _DEMO.merge_dbt_manifest_and_catalog
run_live_bigquery_verification = _DEMO.run_live_bigquery_verification
serialize_import_jsonl = _DEMO.serialize_import_jsonl
verify_demo_sql_guardrails = _DEMO.verify_demo_sql_guardrails


def build_openlineage_run_event(
    model: Mapping[str, Any],
    sources: Mapping[str, Any],
    *,
    project_id: str,
    dbt_project_name: str,
    event_time: str,
) -> dict[str, Any]:
    """Build and size-check a single OpenLineage v1 `COMPLETE` `RunEvent` for one dbt model."""
    events = build_openlineage_run_events(
        [model],
        sources,
        project_id=project_id,
        dbt_project_name=dbt_project_name,
        event_time=event_time,
    )
    return events[0]


def build_dbt_sync_report(
    manifest: Mapping[str, Any],
    catalog: Mapping[str, Any],
    *,
    project_id: str,
    bq_location: str = "US",
    aspect_location: str = "us-central1",
) -> dict[str, Any]:
    """Produce a verified end-to-end dbt extraction report covering JSONL & OpenLineage."""
    merged, missing = merge_dbt_manifest_and_catalog(manifest, catalog)
    metrics = manifest.get("metrics", {})
    sources = manifest.get("sources", {})
    dbt_project = str(manifest.get("metadata", {}).get("project_name", "dbt_project"))

    items = build_metadata_import_items(
        merged,
        metrics,
        project_id=project_id,
        bq_location=bq_location,
        aspect_location=aspect_location,
    )
    jsonl_text = serialize_import_jsonl(items)
    events = [
        build_openlineage_run_event(
            model,
            sources,
            project_id=project_id,
            dbt_project_name=dbt_project,
            event_time="2026-12-06T00:00:00Z",
        )
        for model in merged
    ]
    sizes = [enforce_openlineage_payload_cap(ev) for ev in events]
    coverage = (len(merged) - len(missing)) / max(1, len(merged))
    return {
        "model_count": len(merged),
        "missing_from_catalog": missing,
        "catalog_coverage": round(coverage, 4),
        "metric_count": len(metrics),
        "import_item_count": len(items),
        "jsonl_bytes": len(jsonl_text.encode("utf-8")),
        "openlineage_event_count": len(events),
        "max_openlineage_bytes": max(sizes, default=0),
    }


def verify_solution_invariants(project_id: str = DEFAULT_DRY_RUN_PROJECT) -> dict[str, Any]:
    """Run deterministic positive and negative checks on the Lesson 05.1 reference solution."""
    manifest, catalog = load_dbt_artifacts()
    report = build_dbt_sync_report(manifest, catalog, project_id=project_id)
    assert report["model_count"] == 2
    assert report["missing_from_catalog"] == ["fintech_loan_ledger"]
    assert report["catalog_coverage"] == 0.5
    assert report["metric_count"] == 1
    assert report["import_item_count"] == 2
    assert report["openlineage_event_count"] == 2
    assert 0 < report["max_openlineage_bytes"] < OPENLINEAGE_MAX_BYTES

    # Negative check: oversized OpenLineage payload must raise ValueError.
    oversized = {"eventType": "COMPLETE", "blob": "x" * OPENLINEAGE_MAX_BYTES}
    try:
        enforce_openlineage_payload_cap(oversized)
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for oversized OpenLineage RunEvent.")

    verify_demo_sql_guardrails()
    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 05.1 Reference Solution runner.")
    parser.add_argument("--print-plan", action="store_true", help="Print planned steps and exit.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline extraction assertions.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan:
        cfg = load_config()
        label = cfg.masked_project_id if cfg.is_valid_project else "<your-project-id>"
        for step in build_plan(label, cfg.bq_location, cfg.resource_region):
            print(f"  {step}")
        return 0

    if args.dry_run:
        cfg = load_config()
        proj = cfg.project_id if cfg.is_valid_project else DEFAULT_DRY_RUN_PROJECT
        report = verify_solution_invariants(project_id=proj)
        print(f"[05.1][solution][dry-run] All invariants passed: {report}")
        return 0

    cfg = verify_gcp_preflight(check_live_apis=True)
    report = verify_solution_invariants(project_id=cfg.project_id)
    sql_text, _ = verify_demo_sql_guardrails()
    rows = run_live_bigquery_verification(cfg, sql_text)
    print(f"[05.1][solution][live] project={cfg.masked_project_id} rows={len(rows)} report={report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
