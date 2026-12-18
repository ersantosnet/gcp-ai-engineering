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
"""Lesson 03.3 exercise: Collapse BigQuery date-sharded tables and audit 4 reference bundle invariants."""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.attestation import canonicalize_googlesql  # noqa: E402, F401
from okf_lab.validator import validate_bundle  # noqa: E402, F401

_SHARD_SUFFIX_RE = re.compile(r"^(?P<prefix>.+?)(?P<suffix>\d{6,8})$")
BUNDLES_ROOT = WORKSHOP_ROOT / "data" / "bundles"
DEMO_SQL_PATH = Path(__file__).resolve().parent / "demo.sql"


def collapse_sharded_tables(table_names: Sequence[str]) -> dict[str, list[str]]:
    """Group `YYYYMM` / `YYYYMMDD` BigQuery table names into wildcard families using `_SHARD_SUFFIX_RE`.

    Requirements:
    - Tables matching `_SHARD_SUFFIX_RE` map to `f"{prefix}*"`.
    - Non-sharded tables map to their exact name.
    - Return sorted family keys with sorted member lists.
    """
    raise NotImplementedError("TODO(03.3): Implement collapse_sharded_tables using _SHARD_SUFFIX_RE.")


def audit_snapshot_bundle_invariants(bundles_root: Path = BUNDLES_ROOT) -> dict[str, bool]:
    """Validate `acme_retail_v03`, `ga4`, `crypto_bitcoin`, and `stackoverflow` snapshots and quirks."""
    raise NotImplementedError("TODO(03.3): Implement audit_snapshot_bundle_invariants.")


def verify_demo_sql_statements(sql_path: Path = DEMO_SQL_PATH) -> list[int]:
    """Canonicalize every statement in `demo.sql` via `canonicalize_googlesql` and return token counts."""
    raise NotImplementedError("TODO(03.3): Implement verify_demo_sql_statements.")


if __name__ == "__main__":
    collapse_sharded_tables(["events_20210101", "events_20210102", "orders"])
