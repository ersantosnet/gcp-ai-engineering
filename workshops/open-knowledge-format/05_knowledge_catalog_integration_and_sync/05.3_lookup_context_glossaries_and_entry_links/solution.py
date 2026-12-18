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
"""Lesson 05.3 reference solution: schema-join precedence, IAM Break-It auditing, and SQL FQN allowlist guard."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.attestation import (  # noqa: E402
    SqlGuardError,
    canonicalize_googlesql,
    check_fqn_allowed,
    extract_sql_table_fqns,
)
from okf_lab.catalog_bridge import SCHEMA_JOIN_PRECEDENCE  # noqa: E402

DEMO_SQL_PATH = Path(__file__).resolve().parent / "demo.sql"


def resolve_schema_join_winner(candidates: Sequence[Mapping[str, str]]) -> dict[str, str]:
    """Select the highest-precedence `schema-join` EntryLink (`USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`)."""
    if not candidates:
        raise ValueError("`candidates` must contain at least one schema-join EntryLink.")
    rank_map = {origin: idx for idx, origin in enumerate(SCHEMA_JOIN_PRECEDENCE)}
    normalized: list[dict[str, str]] = []
    for item in candidates:
        source = str(item.get("source", "")).strip()
        target = str(item.get("target", "")).strip()
        origin = str(item.get("origin", "")).strip().upper()
        if not source or not target:
            raise ValueError("EntryLink candidate must declare non-empty `source` and `target`.")
        if source == target:
            raise ValueError(f"Self-links are forbidden in Knowledge Catalog EntryLinks: {source!r}.")
        if origin not in rank_map:
            raise ValueError(
                f"Unknown schema-join origin {origin!r}; expected one of {SCHEMA_JOIN_PRECEDENCE}."
            )
        normalized.append({**{str(k): str(v) for k, v in item.items()}, "origin": origin})
    normalized.sort(key=lambda c: rank_map[c["origin"]])
    return normalized[0]


def audit_agent_iam_roles(
    granted_roles: Collection[str],
    *,
    access_target: Literal["path_a_restricted", "context_set_readonly"],
) -> dict[str, Any]:
    """Audit IAM role sets for `roles/viewer` export exposure and missing `catalogViewer` on Context Sets."""
    role_set = {r.strip() for r in granted_roles if r.strip()}
    issues: list[str] = []

    if access_target == "path_a_restricted":
        if "roles/viewer" in role_set:
            issues.append(
                "Project `roles/viewer` includes `dataplex.entryGroups.export`; "
                "segregate sensitive concepts into a dedicated EntryGroup with scoped roles."
            )
    elif access_target == "context_set_readonly":
        if "roles/dataplex.contentUser" not in role_set:
            issues.append("Missing `roles/dataplex.contentUser` for reading Context Set entries.")
        if "roles/dataplex.catalogViewer" not in role_set:
            issues.append(
                "Missing `roles/dataplex.catalogViewer` (required alongside `contentUser` for `dataplex.entryLinks.get`)."
            )
    else:
        raise ValueError(f"Unsupported `access_target`: {access_target!r}")

    return {"compliant": len(issues) == 0, "access_target": access_target, "issues": issues}


def guard_sql_against_allowed_projects(
    sql: str,
    allowed_projects: Collection[str],
) -> list[str]:
    """Canonicalize SQL, extract all table FQNs, and validate each FQN against `allowed_projects`."""
    canonicalize_googlesql(sql)
    fqns = extract_sql_table_fqns(sql)
    return [check_fqn_allowed(fqn, allowed_projects) for fqn in fqns]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 05.3 reference solution")
    parser.add_argument("--dry-run", action="store_true", default=True)
    args = parser.parse_args(list(argv) if argv is not None else None)

    winner = resolve_schema_join_winner(
        [
            {"source": "orders", "target": "order_lines", "origin": "AGENT"},
            {"source": "orders", "target": "order_lines", "origin": "TABLE_CONSTRAINTS"},
            {"source": "orders", "target": "order_lines", "origin": "USER"},
        ]
    )
    viewer_audit = audit_agent_iam_roles(["roles/viewer"], access_target="path_a_restricted")
    cs_missing = audit_agent_iam_roles(["roles/dataplex.contentUser"], access_target="context_set_readonly")
    cs_ok = audit_agent_iam_roles(
        ["roles/dataplex.contentUser", "roles/dataplex.catalogViewer"],
        access_target="context_set_readonly",
    )

    raw_lines = [
        line for line in DEMO_SQL_PATH.read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith("--")
    ]
    stmts = [s.strip() for s in "\n".join(raw_lines).split(";") if s.strip()]
    fqns_per_stmt = [guard_sql_against_allowed_projects(s, {"my-project-id"}) for s in stmts]

    blocked_cross_proj = False
    try:
        guard_sql_against_allowed_projects(
            "SELECT * FROM `other-project-99.okf_workshop.orders`",
            {"my-project-id"},
        )
    except SqlGuardError:
        blocked_cross_proj = True

    assert winner["origin"] == "USER"
    assert viewer_audit["compliant"] is False
    assert cs_missing["compliant"] is False
    assert cs_ok["compliant"] is True
    assert len(fqns_per_stmt) == 2
    assert blocked_cross_proj is True

    print(
        json.dumps(
            {
                "dry_run": args.dry_run,
                "schema_join_winner": winner,
                "iam_audits": {
                    "path_a_viewer": viewer_audit,
                    "context_set_missing_catalog_viewer": cs_missing,
                    "context_set_paired": cs_ok,
                },
                "demo_sql_validated_fqns": fqns_per_stmt,
                "cross_project_blocked": blocked_cross_proj,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
