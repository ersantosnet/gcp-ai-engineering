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
"""Offline contract tests strictly scoped to Module 06 orchestration artifacts (`06.1`-`06.4`).

Validates Dataform Core 3.0 YAML/SQLX (`06.1`), Cloud Composer 3 Python DAG via AST
without requiring `apache-airflow` installed (`06.2`), Orchestration Pipelines YAML (`06.3`),
and Eventarc/Cloud Workflows + keyless Cloud Build SLSA Level 3 YAML (`06.4`).
"""

from __future__ import annotations

import ast
import importlib.util
import re
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

WORKSHOP_ROOT: Path = Path(__file__).resolve().parent.parent
MOD06_DIR: Path = WORKSHOP_ROOT / "06_orchestration_composer_pipelines_and_cicd"
L06_1: Path = MOD06_DIR / "06.1_dataform_iceberg_bq_pipelines_and_data_eng_agent"
L06_2: Path = MOD06_DIR / "06.2_cloud_composer_3_airflow3_and_remote_mcp"
L06_3: Path = MOD06_DIR / "06.3_orchestration_pipelines_yaml_dbt_and_hybrid_handoff"
L06_4: Path = MOD06_DIR / "06.4_eventarc_workflows_cloud_run_and_keyless_cicd"

# Dynamically concatenated negative-guard needles (zero static scanner self-triggers).
RESERVED_HEALTH_RE: re.Pattern[str] = re.compile(r"/" + "health" + r"z\b", re.IGNORECASE)
STATIC_KEY_NEEDLES: tuple[str, ...] = (
    "private_" + "key_id",
    "BEGIN " + "PRIVATE KEY",
    "iam service-accounts keys create",
)
EXCLUDED_PRODUCT_NEEDLES: tuple[re.Pattern[str], ...] = (
    re.compile(re.escape("BigQuery " + "Omni"), re.IGNORECASE),
    re.compile(re.escape("Cloud Data " + "Fusion"), re.IGNORECASE),
    re.compile(r"\b" + "CD" + "AP" + r"\b", re.IGNORECASE),
)
NON_PERSONAL_COPYRIGHT_RE: re.Pattern[str] = re.compile(
    r"Copyright\s+20\d{2}\s+" + "Google" + r"\s+" + "LLC",
    re.IGNORECASE,
)


def _load_module(module_name: str, file_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Lesson 06.1 — Dataform Core 3.0 (`workflow_settings.yaml` + `.sqlx`)
# ---------------------------------------------------------------------------


def test_06_1_dataform_workflow_settings_and_default_iceberg_config() -> None:
    """Confirm Dataform Core 3.0 schema, us-central1 co-location, and defaultIcebergConfig."""
    settings_path = L06_1 / "dataform" / "workflow_settings.yaml"
    assert settings_path.is_file()
    data = yaml.safe_load(settings_path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    assert str(data["dataformCoreVersion"]).startswith("3.")
    assert data["defaultLocation"] == "us-central1"
    assert data["defaultDataset"] == "lakehouse_silver"
    assert data["defaultAssertionDataset"] == "lakehouse_assertions"
    assert data["preserveGovernanceControls"] is True

    iceberg = data["defaultIcebergConfig"]
    assert isinstance(iceberg, dict)
    assert iceberg["bucketName"]
    assert iceberg["tableFolderRoot"] == "silver"
    assert iceberg["tableFolderSubpath"]


def test_06_1_dataform_sqlx_incremental_and_blocking_assertions() -> None:
    """Verify SQLX incremental guards and Break-It #10 `dependOnDependencyAssertions` fix."""
    defs = L06_1 / "dataform" / "definitions"
    bronze = (defs / "bronze_events.sqlx").read_text(encoding="utf-8")
    silver = (defs / "silver_orders.sqlx").read_text(encoding="utf-8")
    assertion = (defs / "assert_orders_valid.sqlx").read_text(encoding="utf-8")
    gold = (defs / "gold_daily_revenue.sqlx").read_text(encoding="utf-8")

    assert 'type: "declaration"' in bronze
    assert 'name: "orders_raw"' in bronze

    for token in (
        'type: "incremental"',
        "uniqueKey:",
        "updatePartitionFilter:",
        "onSchemaChange:",
        "iceberg:",
        "defaultIcebergConfig",
        "assertions:",
        "rowConditions:",
        'ref("orders_raw")',
        "${when(",
        "incremental()",
    ):
        assert token in silver, f"silver_orders.sqlx missing {token!r}"

    assert 'type: "assertion"' in assertion
    assert 'ref("silver_orders")' in assertion
    assert "dependOnDependencyAssertions: true" in assertion
    # R4 N3: BigQuery-managed Iceberg aligns with clusterBy-only convention (no native partitionBy).
    assert "partitionBy:" not in silver
    assert 'clusterBy: ["order_date", "region", "status"]' in silver

    assert 'type: "table"' in gold
    assert "dependOnDependencyAssertions: true" in gold
    assert '"assert_orders_valid"' in gold
    assert 'ref("silver_orders")' in gold

    sol = _load_module("mod06_l06_1_solution", L06_1 / "solution.py")
    audit = sol.audit_dataform_quality_gates(L06_1 / "dataform")
    assert audit["ok"] is True
    assert audit["errors"] == []
    assert audit["gold_models_checked"] >= 1

    demo = _load_module("mod06_l06_1_demo", L06_1 / "demo.py")
    unblocked = demo.evaluate_break_it_10(
        assertion_failed_rows=2,
        depend_on_dependency_assertions=False,
        explicit_assertion_dependency=False,
    )
    blocked = demo.evaluate_break_it_10(
        assertion_failed_rows=2,
        depend_on_dependency_assertions=True,
        explicit_assertion_dependency=True,
    )
    assert unblocked["gold_executed"] is True
    assert blocked["gold_executed"] is False
    assert blocked["outcome"] == "BLOCKED_FAIL_CLOSED"


def test_06_1_dry_run_sql_script_skips_same_script_404_only(
    sample_cfg: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """R4 M7: multi-statement dry-run skips same-script created-table 404s and re-raises others."""
    from lakehouse_lab.sql_runner import QueryEstimate

    def _make_dry_run_spy(missing_fqn: str) -> Any:
        def _run(sql: str, cfg: Any, *, client: Any = None, **_kw: Any) -> QueryEstimate:
            is_self_create = f"CREATE TABLE IF NOT EXISTS `{missing_fqn}`" in sql
            if not is_self_create and missing_fqn in sql:
                raise RuntimeError(f"404 Not found: Table {missing_fqn}")
            return QueryEstimate(1024, 10_485_760, 0.0, cfg.bq_location, "2026-11-26")

        return _run

    demo_mod = _load_module("mod06_l06_1_demo_dr", L06_1 / "demo.py")
    sol_mod = _load_module("mod06_l06_1_sol_dr", L06_1 / "solution.py")
    silver_fqn = f"{sample_cfg.project_id}.{sample_cfg.bq_dataset}.df_silver_orders_iceberg"

    monkeypatch.setattr(demo_mod, "dry_run_query", _make_dry_run_spy(silver_fqn))
    demo_res = demo_mod.dry_run_sql_script(
        (L06_1 / "demo.sql").read_text(encoding="utf-8"),
        sample_cfg,
    )
    assert demo_res["validated"] == 1
    assert demo_res["skipped_same_script"] == 3

    monkeypatch.setattr(sol_mod, "dry_run_query", _make_dry_run_spy(silver_fqn))
    sol_res = sol_mod.dry_run_sql_script(
        (L06_1 / "solution.sql").read_text(encoding="utf-8"),
        sample_cfg,
    )
    assert sol_res["validated"] == 2
    assert sol_res["skipped_same_script"] == 3

    monkeypatch.setattr(
        demo_mod,
        "dry_run_query",
        _make_dry_run_spy("acme-lakehouse-prod.lakehouse_bronze.orders_raw"),
    )
    with pytest.raises(RuntimeError, match="404 Not found"):
        demo_mod.dry_run_sql_script(
            "SELECT * FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`;",
            sample_cfg,
        )


# ---------------------------------------------------------------------------
# Lesson 06.2 — Cloud Composer 3 Python DAG (AST-only, no airflow import)
# ---------------------------------------------------------------------------


def test_06_2_composer3_dag_ast_deferrable_and_airflow3_hygiene() -> None:
    """Parse `06.2/dag.py` via AST and enforce Airflow 2.11/3.x and deferrable invariants."""
    dag_path = L06_2 / "dag.py"
    assert dag_path.is_file()
    source = dag_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(dag_path))
    assert isinstance(tree, ast.Module)

    demo = _load_module("mod06_l06_2_demo", L06_2 / "demo.py")
    info = demo.inspect_composer_dag_ast(dag_path)
    assert info["dag_id"] == "lakehouse_medallion_composer3_v1"
    assert info["has_schedule"] is True
    assert info["has_legacy_schedule_interval"] is False
    assert info["banned_airflow3_hits"] == []
    assert info["has_biglake_configuration"] is True
    assert info["has_vended_credentials"] is True
    assert info["has_lightning_engine"] is True

    ops = info["operators"]
    for defer_op in (
        "DataprocCreateBatchOperator",
        "BigQueryInsertJobOperator",
        "DataformWorkflowInvocationStateSensor",
    ):
        assert defer_op in ops, f"Missing operator {defer_op}"
        assert ops[defer_op]["deferrable"] is True, f"{defer_op} must set deferrable=True"
    for sync_op in (
        "BigQueryCreateTableOperator",
        "DataformCreateCompilationResultOperator",
        "DataformCreateWorkflowInvocationOperator",
    ):
        assert sync_op in ops, f"Missing operator {sync_op}"

    sol = _load_module("mod06_l06_2_solution", L06_2 / "solution.py")
    audit = sol.audit_airflow3_readiness(dag_path)
    assert audit["ok"] is True
    assert audit["findings"] == []

    savings = sol.compute_deferrable_slot_savings(concurrent_jobs=10, avg_job_minutes=15.0)
    assert savings["worker_slot_reduction_pct"] > 95.0

    # Ensure no non-cloud Spark master leaks into the DAG.
    assert ("local" + "[*]") not in source
    assert ("spark" + "://") not in source


def test_06_2_composer_remote_mcp_descriptor(sample_cfg: Any) -> None:
    """Confirm Composer 3 Remote MCP descriptor uses regional rep.googleapis.com endpoint."""
    demo = _load_module("mod06_l06_2_demo_mcp", L06_2 / "demo.py")
    desc = demo.build_composer_mcp_descriptor(sample_cfg)
    assert desc["endpoint"] == "https://composer.us-central1.rep.googleapis.com/mcp"
    assert desc["headers"]["x-goog-user-project"] == sample_cfg.project_id


# ---------------------------------------------------------------------------
# Lesson 06.3 — Google Cloud Orchestration Pipelines (`pipeline.yaml`)
# ---------------------------------------------------------------------------


def test_06_3_orchestration_pipeline_yaml_dag_and_multi_env_bundles() -> None:
    """Validate declarative YAML runner, engines, acyclic DAG, and dev/qa/prod isolation."""
    pipeline_path = L06_3 / "pipeline.yaml"
    assert pipeline_path.is_file()
    spec = yaml.safe_load(pipeline_path.read_text(encoding="utf-8"))
    assert spec["runner"]["type"] == "managedAirflow"
    assert set(spec["runner"]["supportedAirflowMajors"]) == {2, 3}
    assert spec["runner"]["autogenerateDag"] is True
    assert set(spec["environments"].keys()) == {"dev", "qa", "prod"}
    assert spec["resources"]["dataform"]["releaseConfig"]["releaseCompilationResult"] == "auto"

    engines = {a["engine"] for a in spec["actions"]}
    assert engines == {"dataprocServerless", "bigquery", "dbt", "dataform"}

    dbt_action = next(a for a in spec["actions"] if a["engine"] == "dbt")
    df_action = next(a for a in spec["actions"] if a["engine"] == "dataform")
    assert dbt_action["executionMode"] == "airflowWorker"
    assert df_action["executionMode"] == "dataformService"
    assert df_action["config"]["dependOnDependencyAssertions"] is True

    demo = _load_module("mod06_l06_3_demo", L06_3 / "demo.py")
    order = demo.topological_sort_actions(spec["actions"])
    assert order == [
        "spark_bronze_to_silver_wap",
        "bq_zero_copy_clone_snapshot",
        "bq_audit_silver_wap_gate",
        "dbt_semantic_staging",
        "dataform_gold_promotion",
    ]

    with pytest.raises(ValueError, match="Cycle"):
        demo.topological_sort_actions(
            [
                {"name": "a", "dependsOn": ["b"]},
                {"name": "b", "dependsOn": ["a"]},
            ]
        )

    sol = _load_module("mod06_l06_3_solution", L06_3 / "solution.py")
    bundles = {env: sol.render_environment_bundle(pipeline_path, env) for env in ("dev", "qa", "prod")}
    assert bundles["dev"]["schema_suffix"] == "_dev"
    assert bundles["qa"]["schema_suffix"] == "_qa"
    assert bundles["prod"]["schema_suffix"] == ""
    assert len({b["wap_branch"] for b in bundles.values()}) == 3
    assert len({b["clone_dataset"] for b in bundles.values()}) == 3
    for bundle in bundles.values():
        assert "${env." not in str(bundle["actions"])


# ---------------------------------------------------------------------------
# Lesson 06.4 — Eventarc/Cloud Workflows (`workflow.yaml`) & Cloud Build (`cloudbuild.yaml`)
# ---------------------------------------------------------------------------


def test_06_4_workflow_yaml_recursion_guard_idempotency_and_mcf_hydration() -> None:
    """Confirm Break-It #11 prefix guard, idempotency ledger ordering, and MCF `entries.get`."""
    wf_path = L06_4 / "workflow.yaml"
    cb_path = L06_4 / "cloudbuild.yaml"
    assert wf_path.is_file() and cb_path.is_file()

    wf_raw = wf_path.read_text(encoding="utf-8")
    wf = yaml.safe_load(wf_raw)
    steps = [next(iter(s.keys())) for s in wf["main"]["steps"]]
    assert steps.index("enforce_prefix_recursion_guard") < steps.index("check_idempotency_ledger")
    assert steps.index("check_idempotency_ledger") < steps.index("record_idempotency_claim")
    assert steps.index("record_idempotency_claim") < steps.index("launch_cloud_run_micro_etl")
    assert "handle_metadata_change_feed" in steps
    assert "bronze/incoming/" in wf_raw
    assert "silver/curated/" in wf_raw
    assert "dataplex.googleapis.com/v1/" in wf_raw
    assert "x-goog-user-project" in wf_raw

    # R4 M4: Cloud Workflows evaluates `${...}` only when the entire YAML scalar is wrapped.
    def _walk_scalars(node: Any, key: str = "") -> list[tuple[str, str]]:
        found: list[tuple[str, str]] = []
        if isinstance(node, dict):
            for k, v in node.items():
                found.extend(_walk_scalars(v, str(k)))
        elif isinstance(node, list):
            for item in node:
                found.extend(_walk_scalars(item, key))
        elif isinstance(node, str):
            found.append((key, node))
        return found

    wf_scalars = _walk_scalars(wf)
    project_queries = [val for k, val in wf_scalars if k == "query" and "project_id" in val]
    assert len(project_queries) == 2
    for q in project_queries:
        stripped = q.strip()
        assert stripped.startswith("${") and stripped.endswith("}"), (
            f"BigQuery query scalar must be a full Cloud Workflows expression: {q!r}"
        )
    for k, val in wf_scalars:
        if "${" in val:
            stripped = val.strip()
            assert stripped.startswith("${") and stripped.endswith("}"), (
                f"Embedded expression in workflow.yaml key {k!r}: {val!r}"
            )

    demo = _load_module("mod06_l06_4_demo", L06_4 / "demo.py")
    with pytest.raises(demo.EventarcRecursionLoopError):
        demo.trace_eventarc_dispatch(
            bucket="acme-lakehouse-prod-lakehouse-ws",
            initial_object="bronze/incoming/orders.parquet",
            generation=1,
            prefix_filter=None,
            output_prefix="bronze/incoming/",
            seen_ledger=set(),
            max_hops=3,
        )

    ledger: set[str] = set()
    ok_trace = demo.trace_eventarc_dispatch(
        bucket="acme-lakehouse-prod-lakehouse-ws",
        initial_object="bronze/incoming/orders.parquet",
        generation=1,
        prefix_filter="bronze/incoming/",
        output_prefix="silver/curated/",
        seen_ledger=ledger,
    )
    assert [row["action"] for row in ok_trace] == ["DISPATCHED", "SKIPPED_PREFIX_GUARD"]

    retry_trace = demo.trace_eventarc_dispatch(
        bucket="acme-lakehouse-prod-lakehouse-ws",
        initial_object="bronze/incoming/orders.parquet",
        generation=1,
        prefix_filter="bronze/incoming/",
        output_prefix="silver/curated/",
        seen_ledger=ledger,
    )
    assert [row["action"] for row in retry_trace] == ["SKIPPED_DUPLICATE"]


def test_06_4_cloudbuild_keyless_wif_slsa_l3_and_binary_auth_scope() -> None:
    """Confirm keyless WIF, zero static SA keys, SLSA L3 VERIFIED, and container-only BinAuthz."""
    cb_path = L06_4 / "cloudbuild.yaml"
    cb_raw = cb_path.read_text(encoding="utf-8")
    cb = yaml.safe_load(cb_raw)

    assert cb["options"]["requestedVerifyOption"] == "VERIFIED"
    assert cb["options"]["logging"] == "CLOUD_LOGGING_ONLY"
    assert cb["options"]["pool"]["name"]
    assert cb["substitutions"]["_AUTH_MODE"] == "workload-identity-federation"
    assert "workloadIdentityPools" in cb["substitutions"]["_WIF_PROVIDER"]
    assert "serviceAccount" in cb

    # R4 M5: Every cloud-sdk:slim step must declare an explicit entrypoint (no default gcloud entrypoint).
    sdk_steps = [s for s in cb["steps"] if "cloud-sdk:slim" in str(s.get("name", ""))]
    assert len(sdk_steps) >= 1
    for step in sdk_steps:
        ep = step.get("entrypoint")
        assert isinstance(ep, str) and ep.strip(), (
            f"cloudbuild.yaml step {step.get('id')!r} using cloud-sdk:slim lacks explicit entrypoint"
        )
    deploy_wf = next(s for s in cb["steps"] if s.get("id") == "deploy-eventarc-workflow")
    assert deploy_wf["entrypoint"] == "gcloud"

    for needle in STATIC_KEY_NEEDLES:
        assert needle not in cb_raw, f"Prohibited static key pattern in cloudbuild.yaml: {needle}"

    targets = {
        t.strip()
        for t in cb["substitutions"]["_BINARY_AUTH_ELIGIBLE_TARGETS"].split(",")
        if t.strip()
    }
    assert targets == {"cloud-run-jobs", "gke-workers", "studio-containers"}

    sol = _load_module("mod06_l06_4_solution", L06_4 / "solution.py")
    audit = sol.evaluate_event_and_supply_chain(L06_4 / "workflow.yaml", cb_path)
    assert audit["ok"] is True
    assert audit["findings"] == []

    # Verify router rejects overlapping output prefix fail-closed.
    with pytest.raises(ValueError, match="disjoint"):
        sol.route_gcs_object_event(
            bucket="acme-bucket",
            object_name="bronze/incoming/a.parquet",
            generation=1,
            processed_keys=set(),
            allowed_prefix="bronze/incoming/",
            output_prefix="bronze/incoming/sub/",
        )


# ---------------------------------------------------------------------------
# Cross-Artifact Hygiene & Exercise Stubs (`06.1`-`06.4` only)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "lesson_dir",
    [L06_1, L06_2, L06_3, L06_4],
    ids=["06.1", "06.2", "06.3", "06.4"],
)
def test_module06_cli_print_plan_and_exercise_stubs(lesson_dir: Path) -> None:
    """Verify `--print-plan` exits 0 for demo/solution/exercise and bare exercise raises."""
    tag = lesson_dir.name[:4].replace(".", "_")
    demo_mod = _load_module(f"m06_cli_demo_{tag}", lesson_dir / "demo.py")
    sol_mod = _load_module(f"m06_cli_sol_{tag}", lesson_dir / "solution.py")
    ex_mod = _load_module(f"m06_cli_ex_{tag}", lesson_dir / "exercise.py")

    assert demo_mod.main(["--print-plan"]) == 0
    assert sol_mod.main(["--print-plan"]) == 0
    assert ex_mod.main(["--print-plan"]) == 0
    with pytest.raises(NotImplementedError):
        ex_mod.main([])


def test_module06_artifacts_personal_copyright_and_zero_banned_needles() -> None:
    """Ensure every Module 06 YAML/SQLX/DAG artifact carries personal copyright and zero leaks."""
    artifact_paths = (
        L06_1 / "dataform" / "workflow_settings.yaml",
        L06_1 / "dataform" / "definitions" / "bronze_events.sqlx",
        L06_1 / "dataform" / "definitions" / "silver_orders.sqlx",
        L06_1 / "dataform" / "definitions" / "assert_orders_valid.sqlx",
        L06_1 / "dataform" / "definitions" / "gold_daily_revenue.sqlx",
        L06_2 / "dag.py",
        L06_3 / "pipeline.yaml",
        L06_4 / "workflow.yaml",
        L06_4 / "cloudbuild.yaml",
    )
    for path in artifact_paths:
        text = path.read_text(encoding="utf-8")
        assert "Copyright 2026 Eri Santos" in text, f"{path.name}: missing personal copyright"
        assert not NON_PERSONAL_COPYRIGHT_RE.search(text), f"{path.name}: invalid copyright"
        assert not RESERVED_HEALTH_RE.search(text), f"{path.name}: reserved health path literal"
        for pat in EXCLUDED_PRODUCT_NEEDLES:
            assert not pat.search(text), f"{path.name}: matched excluded product pattern"
