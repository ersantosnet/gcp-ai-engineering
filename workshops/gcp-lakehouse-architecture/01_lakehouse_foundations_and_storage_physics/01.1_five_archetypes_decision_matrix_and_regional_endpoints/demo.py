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
"""Lesson 01.1 demo: Five GCP Lakehouse archetypes, scoring matrix, and regional REST endpoints."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.catalog_ops import (  # noqa: E402
    build_iceberg_rest_headers,
    probe_iceberg_rest_config,
    probe_public_datasets,
)
from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import (  # noqa: E402
    REGIONAL_ICEBERG_REST_REGIONS,
    LakehouseConfig,
    build_regional_rest_endpoint,
)

LESSON_ID = "01.1"
LESSON_TITLE = "Five GCP Lakehouse Archetypes, Decision Matrix & Regional Endpoints"
EXEC_TAG = "LIVE-CORE"
SQL_PATH = Path(__file__).resolve().parent / "demo.sql"

ARCHETYPE_MATRIX: tuple[dict[str, object], ...] = (
    {
        "archetype": "bigquery_native",
        "namespace": "Project.Dataset.Table",
        "bq_speed": 5,
        "multi_engine_rw": 1,
        "vending_and_dr": 3,
    },
    {
        "archetype": "bq_managed_iceberg",
        "namespace": "Project.Dataset.Table",
        "bq_speed": 4,
        "multi_engine_rw": 2,
        "vending_and_dr": 3,
    },
    {
        "archetype": "lakehouse_iceberg_rest",
        "namespace": "Project.Catalog.Namespace.Table",
        "bq_speed": 4,
        "multi_engine_rw": 5,
        "vending_and_dr": 5,
    },
    {
        "archetype": "custom_iceberg_legacy",
        "namespace": "Project.Dataset.Table",
        "bq_speed": 3,
        "multi_engine_rw": 3,
        "vending_and_dr": 1,
    },
    {
        "archetype": "delta_hive_or_external",
        "namespace": "Project.Dataset.Table / Hive",
        "bq_speed": 2,
        "multi_engine_rw": 3,
        "vending_and_dr": 1,
    },
)


def score_archetypes(
    *,
    w_bq_speed: float = 0.30,
    w_multi_engine_rw: float = 0.45,
    w_vending_and_dr: float = 0.25,
) -> list[tuple[str, float]]:
    """Return archetypes ranked by weighted multi-criteria suitability score."""
    total_w = w_bq_speed + w_multi_engine_rw + w_vending_and_dr
    if total_w <= 0:
        raise ValueError("Criteria weights must sum to a positive number.")
    ranked: list[tuple[str, float]] = []
    for row in ARCHETYPE_MATRIX:
        score = (
            w_bq_speed * float(row["bq_speed"])
            + w_multi_engine_rw * float(row["multi_engine_rw"])
            + w_vending_and_dr * float(row["vending_and_dr"])
        ) / total_w
        ranked.append((str(row["archetype"]), round(score, 3)))
    return sorted(ranked, key=lambda item: item[1], reverse=True)


def run_live(cfg: LakehouseConfig) -> int:
    """Verify regional REST endpoint construction and run read-only public `/v1/config` probes."""
    endpoint = build_regional_rest_endpoint(cfg.region)
    headers = build_iceberg_rest_headers(cfg.project_id, vended_credentials=True)
    print(f"Configured single-region endpoint: {endpoint}")
    print(f"Verified enumerated single regions: {len(REGIONAL_ICEBERG_REST_REGIONS)}")
    print(f"Delegation header: {headers['X-Iceberg-Access-Delegation']}")
    print("Top-ranked open multi-engine archetype:", score_archetypes()[0])

    public_results = probe_public_datasets(cfg)
    for res in public_results:
        status = "OK" if res.ok else f"FAIL ({res.error})"
        print(f"  [US Public Probe] {res.warehouse} -> HTTP {res.status_code} {status}")

    reg_res = probe_iceberg_rest_config(
        cfg,
        warehouse=cfg.iceberg_warehouse_uri,
        endpoint=endpoint,
        location=cfg.region,
    )
    print(
        f"  [Regional Probe] {reg_res.warehouse} ({reg_res.location}) -> "
        f"HTTP {reg_res.status_code} ({'OK' if reg_res.ok else reg_res.error})"
    )
    return 0 if any(r.ok for r in public_results) else 1


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 01.1 CLI."""
    top_arch, top_score = score_archetypes()[0]
    steps = (
        (
            "Score 5 Lakehouse Archetypes",
            f"Multi-engine weighted leader: {top_arch} ({top_score:.2f}/5.00)",
        ),
        (
            "Verify Regional Iceberg REST Endpoints",
            f"Enumerate {len(REGIONAL_ICEBERG_REST_REGIONS)} verified single regions "
            "(default us-central1 -> biglake.us-central1.rep.googleapis.com)",
        ),
        (
            "Compare Adjacent Ecosystem Roles",
            "Position Apache Hudi, Legacy GCE Dataproc (YARN), Apigee, DAK, and OLTP DBA tuning",
        ),
        (
            "Validate Archetype DDL (demo.sql)",
            "Compare BigQuery Native, BQ Managed Iceberg, and 4-part P.C.N.T Iceberg REST DDL",
        ),
        (
            "Probe Read-Only US Public Catalogs (live)",
            "Send x-goog-user-project + X-Iceberg-Access-Delegation: vended-credentials",
        ),
    )
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=run_live,
        sql_path=SQL_PATH,
    )


if __name__ == "__main__":
    raise SystemExit(main())
