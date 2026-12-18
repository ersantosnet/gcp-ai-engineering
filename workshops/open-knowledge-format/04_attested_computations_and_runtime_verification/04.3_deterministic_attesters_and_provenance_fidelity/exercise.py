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
"""Lesson 04.3 exercise: Deterministic GoogleSQL canonicalization and authoritative job attestation."""

from __future__ import annotations

import datetime
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.attestation import (  # noqa: E402, F401
    SqlGuardError,
    attest_sql_equality,
    canonicalize_googlesql,
)
from okf_lab.parser import OkfDocument  # noqa: E402, F401


def compare_sql_canonically(sql_a: str, sql_b: str) -> dict[str, Any]:
    """Canonicalize `sql_a` and `sql_b` with `canonicalize_googlesql` and compare token tuples."""
    raise NotImplementedError("TODO(04.3): Implement compare_sql_canonically.")


def verify_job_provenance_and_fidelity(
    doc: OkfDocument,
    bundle_root: Path,
    receipt: Mapping[str, Any],
    job_client: Any,
    *,
    expected_project: str,
    as_of: datetime.datetime | None = None,
) -> dict[str, Any]:
    """Run `attest_sql_equality` and return `ok`, `reason`, `stale_warning`, and `display_permitted`."""
    raise NotImplementedError("TODO(04.3): Implement verify_job_provenance_and_fidelity.")


def audit_metadata_and_dml_blocks(sql_probes: Sequence[str]) -> dict[str, bool]:
    """Verify every DML/DDL, multi-statement, or `INFORMATION_SCHEMA` probe raises `SqlGuardError`."""
    raise NotImplementedError("TODO(04.3): Implement audit_metadata_and_dml_blocks.")


if __name__ == "__main__":
    compare_sql_canonically("SELECT 1", "select /* c */ 1;")
