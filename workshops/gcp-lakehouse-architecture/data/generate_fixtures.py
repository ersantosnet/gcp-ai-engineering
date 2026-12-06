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
"""Deterministic, zero-PII synthetic multi-industry Lakehouse fixture generator.

Generates clearly labeled synthetic datasets (retail customers and orders, supply-chain
geospatial shipments, industrial IoT telemetry, finance ledger events, and temporal SCD2
dimension rows) plus optional small Parquet files for Iceberg compaction experiments.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

WORKSHOP_ROOT: Path = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_DIR: Path = WORKSHOP_ROOT / "data" / "generated"

_REGIONS: tuple[str, ...] = ("us-central1", "us-east1", "us-west1", "europe-west4")
_CHANNELS: tuple[str, ...] = ("web", "mobile", "partner_api", "store_pos")
_ORDER_STATUSES: tuple[str, ...] = ("COMPLETED", "PROCESSING", "SHIPPED", "RETURNED")
_TIERS: tuple[str, ...] = ("STANDARD", "PLUS", "ENTERPRISE")
_FACILITIES: tuple[str, ...] = ("plant-ia-01", "plant-sc-02", "plant-or-03", "plant-nl-04")
_ACCOUNTS: tuple[str, ...] = ("4000-REV", "5100-COGS", "6200-CLOUD", "6400-FREIGHT")
_COST_CENTERS: tuple[str, ...] = ("CC-RETAIL", "CC-LOGISTICS", "CC-PLATFORM", "CC-FINANCE")
_HUB_COORDS: tuple[tuple[str, float, float], ...] = (
    ("des-moines-hub", -93.6091, 41.5868),
    ("chicago-hub", -87.6298, 41.8781),
    ("atlanta-hub", -84.3880, 33.7490),
    ("seattle-hub", -122.3321, 47.6062),
)


def _make_customers(rng: np.random.Generator, count: int) -> pd.DataFrame:
    """Create clearly labeled synthetic customer rows using reserved `*.example.com` emails."""
    ids = [f"CUST-{idx:05d}" for idx in range(1, count + 1)]
    regions = rng.choice(_REGIONS, size=count)
    tiers = rng.choice(_TIERS, size=count, p=[0.6, 0.28, 0.12])
    base_dt = datetime(2025, 1, 15, tzinfo=UTC)
    offsets = rng.integers(0, 600, size=count)
    return pd.DataFrame(
        {
            "customer_id": ids,
            "display_name": [f"Synthetic Customer {idx:05d}" for idx in range(1, count + 1)],
            "synthetic_email": [f"customer.{idx:05d}@acme.example.com" for idx in range(1, count + 1)],
            "synthetic_ref_code": [f"SYNTH-REF-555-{idx:04d}" for idx in range(1, count + 1)],
            "synthetic_label": ["SYNTHETIC_DEMO_ONLY"] * count,
            "region": regions.tolist(),
            "tier": tiers.tolist(),
            "created_ts": [(base_dt + timedelta(days=int(d))).isoformat() for d in offsets],
        }
    )


def _make_orders(rng: np.random.Generator, count: int, customer_count: int) -> pd.DataFrame:
    """Create synthetic retail orders with semi-structured JSON metadata."""
    base_dt = datetime(2026, 1, 1, tzinfo=UTC)
    cust_nums = rng.integers(1, customer_count + 1, size=count)
    regions = rng.choice(_REGIONS, size=count)
    channels = rng.choice(_CHANNELS, size=count)
    statuses = rng.choice(_ORDER_STATUSES, size=count, p=[0.68, 0.12, 0.14, 0.06])
    amounts = np.round(rng.lognormal(mean=4.2, sigma=0.7, size=count), 2)
    minute_offsets = rng.integers(0, 60 * 24 * 300, size=count)

    payloads = [
        json.dumps(
            {
                "synthetic": True,
                "promo": f"CAMP-{int(rng.integers(1, 9))}",
                "items": int(rng.integers(1, 8)),
                "channel": str(channels[i]),
            },
            sort_keys=True,
        )
        for i in range(count)
    ]
    return pd.DataFrame(
        {
            "order_id": [f"ORD-{idx:06d}" for idx in range(1, count + 1)],
            "customer_id": [f"CUST-{int(c):05d}" for c in cust_nums],
            "region": regions.tolist(),
            "channel": channels.tolist(),
            "status": statuses.tolist(),
            "total_usd": amounts.tolist(),
            "order_ts": [(base_dt + timedelta(minutes=int(m))).isoformat() for m in minute_offsets],
            "payload_json": payloads,
        }
    )


def _make_shipments(rng: np.random.Generator, count: int) -> pd.DataFrame:
    """Create synthetic supply-chain shipments with WKT POINT and service-zone POLYGON geometry."""
    base_dt = datetime(2026, 2, 1, tzinfo=UTC)
    hub_indices = rng.integers(0, len(_HUB_COORDS), size=count)
    lon_jitter = rng.uniform(-0.4, 0.4, size=count)
    lat_jitter = rng.uniform(-0.4, 0.4, size=count)
    weight_kg = np.round(rng.uniform(1.5, 450.0, size=count), 2)
    hour_offsets = rng.integers(0, 24 * 240, size=count)

    hub_names: list[str] = []
    origin_wkt: list[str] = []
    zone_wkt: list[str] = []
    for i in range(count):
        name, lon, lat = _HUB_COORDS[int(hub_indices[i])]
        px = round(lon + float(lon_jitter[i]), 5)
        py = round(lat + float(lat_jitter[i]), 5)
        d = 0.08
        hub_names.append(name)
        origin_wkt.append(f"POINT({px} {py})")
        zone_wkt.append(
            f"POLYGON(({px - d:.5f} {py - d:.5f}, {px + d:.5f} {py - d:.5f}, "
            f"{px + d:.5f} {py + d:.5f}, {px - d:.5f} {py + d:.5f}, "
            f"{px - d:.5f} {py - d:.5f}))"
        )

    return pd.DataFrame(
        {
            "shipment_id": [f"SHP-{idx:06d}" for idx in range(1, count + 1)],
            "order_id": [f"ORD-{idx:06d}" for idx in range(1, count + 1)],
            "hub_name": hub_names,
            "weight_kg": weight_kg.tolist(),
            "dispatched_ts": [
                (base_dt + timedelta(hours=int(h))).isoformat() for h in hour_offsets
            ],
            "origin_point_wkt": origin_wkt,
            "service_zone_wkt": zone_wkt,
        }
    )


def _make_iot_telemetry(rng: np.random.Generator, count: int) -> pd.DataFrame:
    """Create synthetic industrial IoT telemetry measurements."""
    base_dt = datetime(2026, 6, 1, tzinfo=UTC)
    facilities = rng.choice(_FACILITIES, size=count)
    device_nums = rng.integers(1, 25, size=count)
    temps = np.round(rng.normal(loc=58.0, scale=9.5, size=count), 2)
    vib = np.round(np.abs(rng.normal(loc=1.8, scale=0.9, size=count)), 3)
    sec_offsets = rng.integers(0, 86400 * 90, size=count)
    return pd.DataFrame(
        {
            "event_id": [f"IOT-{idx:07d}" for idx in range(1, count + 1)],
            "device_id": [f"SENS-{int(d):03d}" for d in device_nums],
            "facility": facilities.tolist(),
            "event_ts": [(base_dt + timedelta(seconds=int(s))).isoformat() for s in sec_offsets],
            "temperature_c": temps.tolist(),
            "vibration_mm_s": vib.tolist(),
            "anomaly_flag": [bool(t > 80.0 or v > 4.0) for t, v in zip(temps, vib, strict=True)],
        }
    )


def _make_finance_ledger(rng: np.random.Generator, count: int) -> pd.DataFrame:
    """Create synthetic double-entry-style finance ledger CDC events."""
    base_dt = datetime(2026, 1, 1, tzinfo=UTC)
    accounts = rng.choice(_ACCOUNTS, size=count)
    centers = rng.choice(_COST_CENTERS, size=count)
    change_types = rng.choice(["INSERT", "UPSERT"], size=count, p=[0.85, 0.15])
    amounts = np.round(rng.uniform(25.0, 25000.0, size=count), 2)
    day_offsets = rng.integers(0, 320, size=count)
    return pd.DataFrame(
        {
            "entry_id": [f"FIN-{idx:06d}" for idx in range(1, count + 1)],
            "account_code": accounts.tolist(),
            "cost_center": centers.tolist(),
            "currency": ["USD"] * count,
            "amount_usd": amounts.tolist(),
            "change_type": change_types.tolist(),
            "posted_ts": [(base_dt + timedelta(days=int(d))).isoformat() for d in day_offsets],
        }
    )


def _make_customer_scd2(customer_count: int) -> pd.DataFrame:
    """Create non-overlapping temporal SCD2 intervals suitable for BigQuery `RANGE<DATE>`."""
    rows: list[dict[str, Any]] = []
    start_anchor = date(2025, 1, 1)
    mid_anchor = date(2026, 1, 1)
    end_anchor = date(2026, 12, 31)
    for idx in range(1, min(customer_count, 100) + 1):
        cid = f"CUST-{idx:05d}"
        reg = _REGIONS[idx % len(_REGIONS)]
        rows.append(
            {
                "customer_id": cid,
                "tier": "STANDARD",
                "region": reg,
                "valid_from": start_anchor.isoformat(),
                "valid_to": mid_anchor.isoformat(),
                "is_current": False,
            }
        )
        rows.append(
            {
                "customer_id": cid,
                "tier": "PLUS" if idx % 3 else "ENTERPRISE",
                "region": reg,
                "valid_from": mid_anchor.isoformat(),
                "valid_to": end_anchor.isoformat(),
                "is_current": True,
            }
        )
    return pd.DataFrame(rows)


def _write_jsonl(df: pd.DataFrame, path: Path) -> None:
    lines = [json.dumps(rec, sort_keys=True) for rec in df.to_dict(orient="records")]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_small_parquet_files(orders_df: pd.DataFrame, target_dir: Path, count: int) -> int:
    target_dir.mkdir(parents=True, exist_ok=True)
    n_rows = len(orders_df)
    for idx in range(count):
        slice_df = orders_df.iloc[[idx % n_rows]]
        table = pa.Table.from_pandas(slice_df, preserve_index=False)
        pq.write_table(table, target_dir / f"part-{idx:05d}.parquet", compression="snappy")
    return count


def generate_all_fixtures(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    *,
    seed: int = 42,
    rows: int = 200,
    small_files: int = 0,
) -> dict[str, Any]:
    """Deterministically materialize all synthetic Lakehouse fixtures under `output_dir`."""
    if rows < 1:
        raise ValueError("`rows` must be >= 1.")
    if small_files < 0:
        raise ValueError("`small_files` must be >= 0.")

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)

    customer_count = max(20, rows // 2)
    customers = _make_customers(rng, customer_count)
    orders = _make_orders(rng, rows, customer_count)
    shipments = _make_shipments(rng, rows)
    iot = _make_iot_telemetry(rng, rows)
    finance = _make_finance_ledger(rng, rows)
    scd2 = _make_customer_scd2(customer_count)

    files: dict[str, int] = {}
    for name, frame in (
        ("customers", customers),
        ("orders", orders),
        ("shipments", shipments),
        ("iot_telemetry", iot),
        ("finance_ledger", finance),
        ("customer_scd2", scd2),
    ):
        pq_path = out / f"{name}.parquet"
        pq.write_table(pa.Table.from_pandas(frame, preserve_index=False), pq_path, compression="zstd")
        files[pq_path.name] = len(frame)

    csv_path = out / "customers.csv"
    customers.to_csv(csv_path, index=False)
    files[csv_path.name] = len(customers)

    for name, frame in (("orders", orders), ("iot_telemetry", iot)):
        jl_path = out / f"{name}.jsonl"
        _write_jsonl(frame, jl_path)
        files[jl_path.name] = len(frame)

    small_written = 0
    if small_files > 0:
        small_written = _write_small_parquet_files(orders, out / "small_files", small_files)

    manifest = {
        "seed": seed,
        "rows_per_fact_table": rows,
        "synthetic_only": True,
        "output_dir": str(out),
        "files": files,
        "small_files_written": small_written,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for deterministic synthetic Lakehouse fixture generation."""
    parser = argparse.ArgumentParser(
        description="Generate deterministic zero-PII synthetic multi-industry Lakehouse fixtures."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Target directory for generated fixtures (default: data/generated, gitignored).",
    )
    parser.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed (default: 42).")
    parser.add_argument(
        "--rows",
        type=int,
        default=200,
        help="Row count for each primary fact table (default: 200).",
    )
    parser.add_argument(
        "--write-small-files",
        type=int,
        default=0,
        help="Optional count of tiny Parquet files to emit for Iceberg compaction demos (e.g. 64).",
    )
    parser.add_argument("--json", action="store_true", help="Emit manifest as JSON.")
    args = parser.parse_args(argv)

    manifest = generate_all_fixtures(
        args.output_dir,
        seed=args.seed,
        rows=args.rows,
        small_files=args.write_small_files,
    )
    if args.json:
        print(json.dumps(manifest, indent=2))
    else:
        print(
            f"Generated {len(manifest['files'])} synthetic fixture files "
            f"(seed={manifest['seed']}, small_files={manifest['small_files_written']}) "
            f"in {manifest['output_dir']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
