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
"""Lesson 03.3 demo: Dissecting real-world OKF bundles, BigQuery date-sharding, and demo.sql validation."""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.attestation import canonicalize_googlesql, extract_sql_table_fqns  # noqa: E402
from okf_lab.scanner import scan_bundle  # noqa: E402
from okf_lab.validator import validate_bundle  # noqa: E402

LESSON_DIR = Path(__file__).resolve().parent
DEMO_SQL_PATH = LESSON_DIR / "demo.sql"
BUNDLES_ROOT = WORKSHOP_ROOT / "data" / "bundles"
REFERENCE_AS_OF = datetime.datetime(2026, 12, 11, 0, 0, tzinfo=datetime.UTC)

# Upstream BigQuerySource sharding regex (`src/reference_agent/sources/bigquery.py`)
_SHARD_SUFFIX_RE: re.Pattern[str] = re.compile(r"^(?P<prefix>.+?)(?P<suffix>\d{6,8})$")

SAMPLE_SHARDED_TABLES: tuple[str, ...] = (
    "events_20210101",
    "events_20210102",
    "events_20210103",
    "events_20210104",
    "events_20210105",
    "revenue_202601",
    "revenue_202602",
    "revenue_202603",
    "orders",
)


def collapse_sharded_tables(table_names: Sequence[str]) -> dict[str, list[str]]:
    """Collapse YYYYMM/YYYYMMDD date-sharded tables into wildcard families via `_SHARD_SUFFIX_RE`."""
    grouped: dict[str, list[str]] = defaultdict(list)
    for name in sorted(table_names):
        match = _SHARD_SUFFIX_RE.match(name)
        if match:
            grouped[f"{match.group('prefix')}*"].append(name)
        else:
            grouped[name].append(name)
    return dict(sorted(grouped.items()))


def split_demo_sql(sql_path: Path = DEMO_SQL_PATH) -> list[str]:
    """Split `demo.sql` into non-empty statements after removing full-line `--` comments."""
    lines = [
        line for line in sql_path.read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith("--")
    ]
    return [stmt.strip() for stmt in "\n".join(lines).split(";") if stmt.strip()]


def run_demo(*, dry_run: bool = True) -> dict[str, Any]:
    """Inspect all 4 reference bundles, collapse BigQuery shards, and canonicalize `demo.sql`."""
    bundle_dirs = {
        "acme_retail_v03": BUNDLES_ROOT / "acme_retail_v03",
        "ga4": BUNDLES_ROOT / "snapshots" / "ga4",
        "crypto_bitcoin": BUNDLES_ROOT / "snapshots" / "crypto_bitcoin",
        "stackoverflow": BUNDLES_ROOT / "snapshots" / "stackoverflow",
    }

    bundle_summaries: dict[str, dict[str, Any]] = {}
    for name, bdir in bundle_dirs.items():
        report = validate_bundle(bdir, strict=False, as_of=REFERENCE_AS_OF)
        entries = scan_bundle(bdir, as_of=REFERENCE_AS_OF)
        if not report.ok:
            raise RuntimeError(f"Snapshot bundle {name!r} failed validation: {report.findings}")
        bundle_summaries[name] = {
            "ok": report.ok,
            "concept_count": report.concept_count,
            "concept_ids": [e.concept_id for e in entries],
        }

    families = collapse_sharded_tables(SAMPLE_SHARDED_TABLES)

    statements = split_demo_sql(DEMO_SQL_PATH)
    sql_audit: list[dict[str, Any]] = []
    for idx, stmt in enumerate(statements, start=1):
        canonical = canonicalize_googlesql(stmt)
        fqns = extract_sql_table_fqns(stmt)
        sql_audit.append(
            {
                "statement_index": idx,
                "leading_token": canonical[0],
                "token_count": len(canonical),
                "table_fqns": fqns,
            }
        )

    return {
        "lesson": "03.3_dissecting_real_world_bundles_and_bigquery_sharding",
        "dry_run": dry_run,
        "bundles_validated": bundle_summaries,
        "sharding_collapse": {
            "regex": _SHARD_SUFFIX_RE.pattern,
            "raw_table_count": len(SAMPLE_SHARDED_TABLES),
            "collapsed_family_count": len(families),
            "family_sizes": {k: len(v) for k, v in families.items()},
        },
        "demo_sql_audit": sql_audit,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 03.3: Real-World OKF Reference Bundles & BigQuery Sharding"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Inspect bundled snapshots and validate demo.sql offline (default).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    print(json.dumps(run_demo(dry_run=args.dry_run), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
