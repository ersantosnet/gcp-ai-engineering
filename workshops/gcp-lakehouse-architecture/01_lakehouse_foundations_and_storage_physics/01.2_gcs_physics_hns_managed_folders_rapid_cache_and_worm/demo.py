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
"""Lesson 01.2 demo: Cloud Storage physics (HNS, Managed Folders, Rapid Cache, WORM, Insights)."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.pricing import GIB_PER_TIB, load_pricing  # noqa: E402

LESSON_ID = "01.2"
LESSON_TITLE = "Cloud Storage Physics: HNS, Managed Folders, Rapid Cache & WORM"
EXEC_TAG = "LIVE-CORE"
SQL_PATH = Path(__file__).resolve().parent / "demo.sql"


def compute_rapid_cache_breakeven(
    *,
    hot_dataset_tib: float = 1.0,
    monthly_reads: float = 5.0,
    inter_region_transfer: bool = True,
) -> dict[str, float | str]:
    """Deterministic Rapid Cache (formerly Anywhere Cache) monthly cost comparison."""
    if hot_dataset_tib < 0 or monthly_reads < 0:
        raise ValueError("hot_dataset_tib and monthly_reads must be non-negative.")
    pricing = load_pricing()
    gcs = pricing["gcs"]
    net = pricing["network"]

    p_cache = float(gcs["rapid_cache_per_gib_month"])
    p_ingest = float(gcs["rapid_cache_ingest_per_gib"])
    p_read = float(net["inter_region_replication_per_gib"]) if inter_region_transfer else 0.0

    hot_gib = hot_dataset_tib * GIB_PER_TIB
    cache_monthly_usd = hot_gib * (p_cache + p_ingest)
    uncached_transfer_usd = hot_gib * monthly_reads * p_read
    breakeven_reads = ((p_cache + p_ingest) / p_read) if p_read > 0 else float("inf")
    rec = (
        "ENABLE_RAPID_CACHE"
        if (p_read > 0 and cache_monthly_usd < uncached_transfer_usd)
        else "EVALUATE_BY_LATENCY_ONLY"
    )
    return {
        "hot_dataset_tib": round(hot_dataset_tib, 3),
        "monthly_reads": round(monthly_reads, 2),
        "cache_monthly_usd": round(cache_monthly_usd, 2),
        "uncached_transfer_usd": round(uncached_transfer_usd, 2),
        "breakeven_reads_per_month": round(breakeven_reads, 2) if p_read > 0 else -1.0,
        "recommendation": rec,
    }


def summarize_gcs_storage_tiers(size_tib: float = 10.0) -> list[dict[str, float | str]]:
    """Compute illustrative monthly storage cost across Standard, Nearline, Coldline, Archive."""
    gcs = load_pricing()["gcs"]
    size_gib = size_tib * GIB_PER_TIB
    tiers = (
        ("STANDARD", float(gcs["standard_per_gib_month"]), 0),
        ("NEARLINE", float(gcs["nearline_per_gib_month"]), 30),
        ("COLDLINE", float(gcs["coldline_per_gib_month"]), 90),
        ("ARCHIVE", float(gcs["archive_per_gib_month"]), 365),
    )
    return [
        {
            "storage_class": name,
            "usd_per_gib_month": rate,
            "min_retention_days": min_days,
            "monthly_usd": round(size_gib * rate, 2),
        }
        for name, rate, min_days in tiers
    ]


def run_live(cfg: LakehouseConfig) -> int:
    """Inspect the live workshop GCS bucket for HNS, UBLA, PAP, and retention posture."""
    from google.api_core.exceptions import NotFound
    from google.cloud import storage

    rc_eval = compute_rapid_cache_breakeven(hot_dataset_tib=1.0, monthly_reads=5.0)
    print(f"Rapid Cache model (1 TiB, 5 reads/mo cross-region): {rc_eval}")

    client = storage.Client(project=cfg.project_id)
    try:
        bucket = client.get_bucket(cfg.gcs_bucket)
    except NotFound:
        print(
            f"[INFO] Workshop bucket gs://{cfg.gcs_bucket} is not provisioned yet. "
            "Apply infra/ Terraform or run infra/bootstrap_lakehouse.py first."
        )
        return 0

    iam_cfg = bucket.iam_configuration
    hns_enabled = bool(getattr(bucket, "hierarchical_namespace_enabled", False))
    print(f"Bucket inspected: gs://{bucket.name}")
    print(f"  location={bucket.location} | storage_class={bucket.storage_class}")
    print(f"  ubla_enabled={iam_cfg.uniform_bucket_level_access_enabled}")
    print(f"  public_access_prevention={iam_cfg.public_access_prevention}")
    print(f"  hierarchical_namespace_enabled={hns_enabled}")
    print(f"  retention_policy_locked={bool(bucket.retention_policy_locked)}")
    print(f"  rpo={getattr(bucket, 'rpo', 'DEFAULT')}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 01.2 CLI."""
    rc = compute_rapid_cache_breakeven(hot_dataset_tib=1.0, monthly_reads=5.0)
    tiers = summarize_gcs_storage_tiers(size_tib=10.0)
    steps = (
        (
            "Verify Bucket Posture (HNS + UBLA + PAP)",
            "Require UBLA=true for Managed Folders (works on both flat and HNS buckets); PAP=enforced",
        ),
        (
            "Model Rapid Cache Break-Even",
            f"1 TiB @ 5x cross-region reads: cache=USD {rc['cache_monthly_usd']} vs "
            f"uncached=USD {rc['uncached_transfer_usd']} "
            f"(break-even={rc['breakeven_reads_per_month']} reads/mo)",
        ),
        (
            "Compare 10 TiB Storage Classes",
            f"Standard=USD {tiers[0]['monthly_usd']}/mo vs Archive=USD {tiers[-1]['monthly_usd']}/mo "
            "(illustrative pricing.json snapshot)",
        ),
        (
            "Isolate WORM & Autoclass",
            "Keep locked Bucket Lock (WORM) off mutable Iceberg snapshot buckets; "
            "use dedicated compliance archive bucket",
        ),
        (
            "Validate Storage Insights SQL (demo.sql)",
            "Classify prefix small-file hotspots (< 128 MiB) and orphan Parquet candidates",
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
