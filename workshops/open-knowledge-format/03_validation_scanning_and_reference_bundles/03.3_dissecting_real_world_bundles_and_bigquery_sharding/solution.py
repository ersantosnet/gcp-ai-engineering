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
"""Lesson 03.3 reference solution: BigQuery shard collapsing and 4-bundle invariant verification."""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.attestation import canonicalize_googlesql  # noqa: E402
from okf_lab.validator import validate_bundle  # noqa: E402

_SHARD_SUFFIX_RE: re.Pattern[str] = re.compile(r"^(?P<prefix>.+?)(?P<suffix>\d{6,8})$")
BUNDLES_ROOT = WORKSHOP_ROOT / "data" / "bundles"
DEMO_SQL_PATH = Path(__file__).resolve().parent / "demo.sql"
REFERENCE_AS_OF = datetime.datetime(2026, 12, 11, 0, 0, tzinfo=datetime.UTC)


def collapse_sharded_tables(table_names: Sequence[str]) -> dict[str, list[str]]:
    """Group `YYYYMM` / `YYYYMMDD` BigQuery table names into wildcard families."""
    grouped: dict[str, list[str]] = defaultdict(list)
    for name in sorted(table_names):
        m = _SHARD_SUFFIX_RE.match(name)
        key = f"{m.group('prefix')}*" if m else name
        grouped[key].append(name)
    return dict(sorted(grouped.items()))


def audit_snapshot_bundle_invariants(bundles_root: Path = BUNDLES_ROOT) -> dict[str, bool]:
    """Validate all 4 reference bundles and verify key domain quirk documentation markers."""
    specs = {
        "acme_retail_v03": (
            bundles_root / "acme_retail_v03",
            "computations/gross-margin-period.md",
            ("LEFT JOIN", "fulfillment_cost", "shipping_cost", "payment_fee"),
        ),
        "ga4": (
            bundles_root / "snapshots" / "ga4",
            "tables/events_.md",
            ("_TABLE_SUFFIX", "UNNEST(event_params)", "_SHARD_SUFFIX_RE"),
        ),
        "crypto_bitcoin": (
            bundles_root / "snapshots" / "crypto_bitcoin",
            "tables/outputs.md",
            ("100000000.0", "BIP-0030"),
        ),
        "stackoverflow": (
            bundles_root / "snapshots" / "stackoverflow",
            "tables/posts_questions.md",
            ("2022-11-25", "SPLIT(tags, '|')", "<python><sql>"),
        ),
    }

    verdicts: dict[str, bool] = {}
    for label, (bdir, rel_doc, required_markers) in specs.items():
        report = validate_bundle(bdir, strict=False, as_of=REFERENCE_AS_OF)
        text = (bdir / rel_doc).read_text(encoding="utf-8")
        verdicts[label] = report.ok and all(marker in text for marker in required_markers)
    return verdicts


def verify_demo_sql_statements(sql_path: Path = DEMO_SQL_PATH) -> list[int]:
    """Canonicalize every statement in `demo.sql` and return canonical token lengths."""
    lines = [
        ln for ln in sql_path.read_text(encoding="utf-8").splitlines() if not ln.lstrip().startswith("--")
    ]
    stmts = [s.strip() for s in "\n".join(lines).split(";") if s.strip()]
    return [len(canonicalize_googlesql(stmt)) for stmt in stmts]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 03.3 Reference Solution")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run offline verification.")
    _ = parser.parse_args(list(argv) if argv is not None else None)

    families = collapse_sharded_tables(
        ["events_20210101", "events_20210102", "events_20210103", "orders", "ledger_202601"]
    )
    invariants = audit_snapshot_bundle_invariants(BUNDLES_ROOT)
    token_counts = verify_demo_sql_statements(DEMO_SQL_PATH)

    assert len(families["events_*"]) == 3
    assert families["orders"] == ["orders"]
    assert all(invariants.values()), f"Invariant audit failed: {invariants}"
    assert len(token_counts) == 4 and all(c > 10 for c in token_counts)

    print(
        json.dumps(
            {
                "lesson": "03.3_dissecting_real_world_bundles_and_bigquery_sharding",
                "families": families,
                "invariants": invariants,
                "sql_statement_token_counts": token_counts,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
