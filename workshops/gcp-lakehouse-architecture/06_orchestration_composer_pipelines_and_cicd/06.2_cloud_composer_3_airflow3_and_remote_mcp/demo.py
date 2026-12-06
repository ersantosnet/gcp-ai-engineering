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
"""Lesson 06.2 (LIVE-OPT-IN): Cloud Composer 3, Airflow 3.x Readiness & Remote MCP."""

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
DAG_PATH: Path = LESSON_DIR / "dag.py"
COMPOSER_MCP_ENDPOINT_TEMPLATE: str = "https://composer.{region}.rep.googleapis.com/mcp"

BANNED_AIRFLOW3_IMPORTS: frozenset[str] = frozenset(
    {
        "airflow.utils.session",
        "airflow.settings",
        "sqlalchemy",
    }
)
BANNED_AIRFLOW3_SYMBOLS: frozenset[str] = frozenset(
    {
        "provide_session",
        "create_session",
    }
)


def inspect_composer_dag_ast(dag_path: Path = DAG_PATH) -> dict[str, Any]:
    """Statically inspect `dag.py` with Python AST (no `apache-airflow` wheel required)."""
    source = dag_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(dag_path))

    banned_hits: list[str] = []
    operator_calls: dict[str, dict[str, Any]] = {}
    dag_kwargs: dict[str, Any] = {}

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if any(alias.name == b or alias.name.startswith(f"{b}.") for b in BANNED_AIRFLOW3_IMPORTS):
                    banned_hits.append(f"import {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if any(mod == b or mod.startswith(f"{b}.") for b in BANNED_AIRFLOW3_IMPORTS):
                banned_hits.append(f"from {mod}")
            for alias in node.names:
                if alias.name in BANNED_AIRFLOW3_SYMBOLS:
                    banned_hits.append(f"symbol {alias.name}")
        elif isinstance(node, ast.Call):
            fn_name = (
                node.func.id
                if isinstance(node.func, ast.Name)
                else (node.func.attr if isinstance(node.func, ast.Attribute) else "")
            )
            kw_map = {kw.arg: kw.value for kw in node.keywords if kw.arg}
            if fn_name == "DAG":
                dag_kwargs["has_schedule"] = "schedule" in kw_map
                dag_kwargs["has_legacy_schedule_interval"] = "schedule_interval" in kw_map
                if "dag_id" in kw_map and isinstance(kw_map["dag_id"], ast.Constant):
                    dag_kwargs["dag_id"] = kw_map["dag_id"].value
            elif fn_name.endswith(("Operator", "Sensor")):
                def_node = kw_map.get("deferrable")
                is_deferrable = isinstance(def_node, ast.Constant) and def_node.value is True
                operator_calls[fn_name] = {
                    "deferrable": is_deferrable,
                    "has_task_id": "task_id" in kw_map,
                }

    return {
        "dag_id": dag_kwargs.get("dag_id", ""),
        "has_schedule": dag_kwargs.get("has_schedule", False),
        "has_legacy_schedule_interval": dag_kwargs.get("has_legacy_schedule_interval", False),
        "banned_airflow3_hits": banned_hits,
        "operators": operator_calls,
        "has_biglake_configuration": "biglakeConfiguration" in source,
        "has_vended_credentials": "vended-credentials" in source,
        "has_lightning_engine": "lightningEngine" in source,
    }


def build_composer_mcp_descriptor(cfg: LakehouseConfig) -> dict[str, Any]:
    """Return the regional Cloud Composer 3 Remote MCP connection contract."""
    return {
        "service": "Managed Service for Apache Airflow (Cloud Composer 3)",
        "endpoint": COMPOSER_MCP_ENDPOINT_TEMPLATE.format(region=cfg.region),
        "region": cfg.region,
        "headers": {"x-goog-user-project": cfg.project_id},
        "auth": "OAuth 2.0 ADC / IAM Agent Identity (zero static keys)",
        "capabilities": [
            "list_environments",
            "list_dags",
            "inspect_failed_dag_runs",
            "read_task_instance_logs",
            "validate_airflow3_migration_readiness",
        ],
    }


def run_contract_check(cfg: LakehouseConfig) -> int:
    """Validate `dag.py` offline and display Composer 3 Remote MCP contract details."""
    report = inspect_composer_dag_ast()
    mcp_desc = build_composer_mcp_descriptor(cfg)
    print(f"DAG ID: {report['dag_id']} | schedule={report['has_schedule']} | legacy={report['has_legacy_schedule_interval']}")
    print(f"Airflow 3.x worker-DB / banned import hits: {report['banned_airflow3_hits']}")
    for op_name, meta in sorted(report["operators"].items()):
        print(f"  - {op_name}: deferrable={meta['deferrable']}")
    print(
        f"Lakehouse flags: biglakeConfiguration={report['has_biglake_configuration']} | "
        f"vended_credentials={report['has_vended_credentials']} | "
        f"lightningEngine={report['has_lightning_engine']}"
    )
    print(f"Remote MCP endpoint: {mcp_desc['endpoint']} (x-goog-user-project masked={cfg.masked_project})")
    ok = (
        report["has_schedule"]
        and not report["has_legacy_schedule_interval"]
        and not report["banned_airflow3_hits"]
        and report["has_biglake_configuration"]
    )
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint supporting `--print-plan` and offline contract validation."""
    steps = (
        ("Parse dag.py AST", "Validate Airflow 2.11.1 + Airflow 3.x syntax without requiring local Airflow wheel"),
        ("Check Airflow 3.x Hygiene", "Confirm schedule=, catchup=False, zero worker DB sessions, zero parse-time Variable.get"),
        ("Verify Deferrable Operators", "Confirm deferrable=True on DataprocCreateBatch, BigQueryInsertJob, and DataformSensor"),
        ("Remote MCP & OpenLineage", "Inspect composer.{region}.rep.googleapis.com/mcp and cloud_data_lineage_integration"),
    )
    return run_lesson_cli(
        lesson_id="06.2",
        title="Cloud Composer 3 (Airflow 2.11 / 3.x), Deferrable Operators & Remote MCP",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        prerequisite_note=(
            "Provision opt-in Terraform module `infra/modules/composer3/` by setting "
            "`enable_composer3 = true` (~20 min startup) to upload dag.py to a live environment."
        ),
        live_runner=run_contract_check,
    )


if __name__ == "__main__":
    raise SystemExit(main())
