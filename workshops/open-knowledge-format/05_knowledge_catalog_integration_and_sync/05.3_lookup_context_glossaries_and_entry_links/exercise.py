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
"""Lesson 05.3 exercise: schema-join precedence, IAM Break-It auditing, and SQL FQN allowlist guard."""

from __future__ import annotations

import sys
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.attestation import (  # noqa: E402, F401
    canonicalize_googlesql,
    check_fqn_allowed,
    extract_sql_table_fqns,
)
from okf_lab.catalog_bridge import SCHEMA_JOIN_PRECEDENCE  # noqa: E402, F401

DEMO_SQL_PATH = Path(__file__).resolve().parent / "demo.sql"


def resolve_schema_join_winner(candidates: Sequence[Mapping[str, str]]) -> dict[str, str]:
    """Select the highest-precedence `schema-join` EntryLink (`USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`).

    Requirements:
    - Reject empty candidate lists, self-links (`source == target`), and unknown `origin` values with `ValueError`.
    - Return the winning candidate dict according to `SCHEMA_JOIN_PRECEDENCE`.
    """
    raise NotImplementedError("TODO(05.3): Implement resolve_schema_join_winner.")


def audit_agent_iam_roles(
    granted_roles: Collection[str],
    *,
    access_target: Literal["path_a_restricted", "context_set_readonly"],
) -> dict[str, Any]:
    """Audit IAM role sets for `roles/viewer` export exposure and missing `catalogViewer` on Context Sets."""
    raise NotImplementedError("TODO(05.3): Implement audit_agent_iam_roles.")


def guard_sql_against_allowed_projects(
    sql: str,
    allowed_projects: Collection[str],
) -> list[str]:
    """Canonicalize SQL, extract all table FQNs, and validate each FQN against `allowed_projects`."""
    raise NotImplementedError("TODO(05.3): Implement guard_sql_against_allowed_projects.")


if __name__ == "__main__":
    resolve_schema_join_winner([])
