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
"""Lesson 04.2 exercise: Parameterized BigQuery job configs, FQN boundaries, and ephemeral receipts."""

from __future__ import annotations

import sys
from collections.abc import Collection, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.attestation import (  # noqa: E402, F401
    SqlGuardError,
    build_bq_query_job_config,
    check_fqn_allowed,
    execute_attested_bq,
)
from okf_lab.config import DEFAULT_MAX_BYTES_BILLED, MIN_BYTES_BILLED, OkfConfig, load_config  # noqa: E402, F401
from okf_lab.parser import parse_okf_file  # noqa: E402, F401

ACME_BUNDLE = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def prepare_guarded_margin_job(
    start_date: str,
    end_date: str,
    *,
    max_bytes_billed: int = DEFAULT_MAX_BYTES_BILLED,
) -> dict[str, Any]:
    """Build a named-parameter BigQuery job config for `computations/gross-margin-period.md`.

    Requirements:
    - Parse `computations/gross-margin-period.md` and pass its `parameters` schema to
      `build_bq_query_job_config()`.
    - Enforce `use_legacy_sql is False` and `maximum_bytes_billed >= MIN_BYTES_BILLED`.
    """
    raise NotImplementedError("TODO(04.2): Implement prepare_guarded_margin_job.")


def audit_fqn_boundaries(
    candidate_fqns: Sequence[str],
    allowed_projects: Collection[str],
) -> dict[str, list[str]]:
    """Classify each candidate FQN into `allowed` or `blocked` via `check_fqn_allowed()`."""
    raise NotImplementedError("TODO(04.2): Implement audit_fqn_boundaries.")


def execute_and_archive_ephemeral_receipt(
    start_date: str,
    end_date: str,
    cfg: OkfConfig | None = None,
) -> dict[str, Any]:
    """Execute dry-run attested query and round-trip its receipt strictly inside `TemporaryDirectory`."""
    raise NotImplementedError("TODO(04.2): Implement execute_and_archive_ephemeral_receipt.")


if __name__ == "__main__":
    prepare_guarded_margin_job("2026-01-01", "2026-03-31")
