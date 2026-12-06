# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson 06.2 Reference Solution (LIVE-OPT-IN): Airflow 3.x Auditor & Slot Calculator."""

from __future__ import annotations

import ast
import sys
from pathlib import Path
from typing import Any

LESSON_DIR: Path = Path(__file__).resolve().parent
WORKSHOP_DIR: Path = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402

EXEC_TAG = "LIVE-OPT-IN"
REQUIRED_DEFERRABLE_OPS: tuple[str, ...] = (
    "DataprocCreateBatchOperator",
    "BigQueryInsertJobOperator",
    "DataformWorkflowInvocationStateSensor",
)
BANNED_DB_MODULES: tuple[str, ...] = (
    "airflow.utils.session",
    "airflow.settings",
    "sqlalchemy",
)


def audit_airflow3_readiness(dag_path: Path) -> dict[str, Any]:
    """Audit a Composer 3 DAG statically for Airflow 3.x and deferrable-operator compliance."""
    source = dag_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(dag_path))
    findings: list[str] = []
    seen_deferrable: dict[str, bool] = {}
    has_dag_schedule = False

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if any(alias.name == m or alias.name.startswith(f"{m}.") for m in BANNED_DB_MODULES):
                    findings.append(f"Disallowed worker-DB import: {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if any(mod == m or mod.startswith(f"{m}.") for m in BANNED_DB_MODULES):
                findings.append(f"Disallowed worker-DB import from: {mod}")
            for alias in node.names:
                if alias.name in {"provide_session", "create_session"}:
                    findings.append(f"Disallowed Airflow 3 DB symbol: {alias.name}")
        elif isinstance(node, ast.Call):
            if (
                isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "Variable"
                and node.func.attr == "get"
            ):
                findings.append("Parse-time Variable.get() detected; prefer env vars or Jinja {{ var.value.* }}")
            fn_name = (
                node.func.id
                if isinstance(node.func, ast.Name)
                else (node.func.attr if isinstance(node.func, ast.Attribute) else "")
            )
            kw_map = {kw.arg: kw.value for kw in node.keywords if kw.arg}
            if fn_name == "DAG":
                if "schedule_interval" in kw_map:
                    findings.append("Legacy schedule_interval= is removed in Airflow 3; use schedule=")
                if "schedule" in kw_map:
                    has_dag_schedule = True
                catchup_node = kw_map.get("catchup")
                if not (isinstance(catchup_node, ast.Constant) and catchup_node.value is False):
                    findings.append("DAG should set catchup=False explicitly to avoid backfill storms")
            elif fn_name in REQUIRED_DEFERRABLE_OPS:
                def_node = kw_map.get("deferrable")
                seen_deferrable[fn_name] = isinstance(def_node, ast.Constant) and def_node.value is True

    if not has_dag_schedule:
        findings.append("DAG definition missing explicit schedule= parameter")
    for op_name in REQUIRED_DEFERRABLE_OPS:
        if not seen_deferrable.get(op_name, False):
            findings.append(f"{op_name} must be present with deferrable=True")
    for token in ("biglakeConfiguration", "PARQUET", "ICEBERG", "x-goog-user-project"):
        if token not in source:
            findings.append(f"DAG missing required Lakehouse configuration token: {token}")

    return {"ok": len(findings) == 0, "findings": findings, "deferrable_ops": seen_deferrable}


def compute_deferrable_slot_savings(
    *,
    concurrent_jobs: int,
    avg_job_minutes: float,
    submit_overhead_seconds: float = 12.0,
) -> dict[str, float]:
    """Compare synchronous worker slot-minutes vs deferrable Triggerer worker slot-minutes."""
    if concurrent_jobs <= 0 or avg_job_minutes <= 0 or submit_overhead_seconds <= 0:
        raise ValueError("All timing and concurrency arguments must be positive")
    sync_slot_min = concurrent_jobs * avg_job_minutes
    defer_slot_min = concurrent_jobs * (submit_overhead_seconds / 60.0)
    freed_pct = (1.0 - (defer_slot_min / sync_slot_min)) * 100.0
    return {
        "sync_worker_slot_minutes": round(sync_slot_min, 2),
        "deferrable_worker_slot_minutes": round(defer_slot_min, 2),
        "worker_slot_reduction_pct": round(freed_pct, 2),
    }


def run_solution(cfg: LakehouseConfig) -> int:
    """Run Airflow 3.x readiness audit and worker-slot savings sizing."""
    audit = audit_airflow3_readiness(LESSON_DIR / "dag.py")
    savings = compute_deferrable_slot_savings(concurrent_jobs=24, avg_job_minutes=18.0)
    print(f"Airflow 3.x Readiness Audit: {audit}")
    print(f"Deferrable Worker Slot Savings (24 x 18m jobs): {savings}")
    print(f"Composer 3 Remote MCP: https://composer.{cfg.region}.rep.googleapis.com/mcp")
    return 0 if audit["ok"] else 1


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for Lesson 06.2 reference solution."""
    audit = audit_airflow3_readiness(LESSON_DIR / "dag.py")
    steps = (
        ("Airflow 3.x AST Audit", f"ok={audit['ok']} findings={len(audit['findings'])}"),
        ("Deferrable Triggerer Sizing", "Compare synchronous worker occupancy vs asyncio Triggerer polling"),
        ("OpenLineage & Remote MCP", "Verify composer.{region}.rep.googleapis.com/mcp contract and TF alignment"),
    )
    rc = run_lesson_cli(
        lesson_id="06.2-solution",
        title="Cloud Composer 3 & Airflow 3.x Readiness Auditor (Reference Solution)",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        prerequisite_note="Set enable_composer3 = true in infra/terraform.tfvars for live Composer 3 deployment.",
        live_runner=run_solution,
    )
    return rc if audit["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
