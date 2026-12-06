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
"""Lesson 06.2 (LIVE-OPT-IN): Cloud Composer 3 Lakehouse Medallion DAG (Airflow 2.11 & 3.x).

Deploy this file to a Cloud Composer 3 environment provisioned with
`infra/modules/composer3/` (`composer-3-airflow-2.11.1` default or `composer-3-airflow-3.x`).

Airflow 3.x compatibility invariants enforced in this DAG:
1. Uses `schedule=` (never removed `schedule_interval=`) and `catchup=False`.
2. Zero direct worker access to the Airflow metadata DB (no `provide_session` or SQLAlchemy
   sessions — prohibited on Airflow 3.1.7+ workers).
3. Zero parse-time metadata calls (`Variable.get`, `BaseHook.get_connection`, or network RPCs)
   at module scope; reads environment variables injected by Terraform `software_config`.
4. Uses `deferrable=True` on long-running Managed Spark, BigQuery, and Dataform operators so
   Airflow Triggerer handles async polling while freeing worker slots.
5. Relies on Composer 3 `cloud_data_lineage_integration` (`enabled = true`) to emit automatic
   OpenLineage run events to Knowledge Catalog.
"""

from __future__ import annotations

import os
import re
from datetime import UTC, datetime, timedelta
from typing import Any

# Compatible across Airflow 2.11.1 (default Composer 3) and Airflow 3.x Task SDK.
try:
    from airflow.sdk import DAG, TaskGroup
except ImportError:  # pragma: no cover - Airflow 2.11.1 runtime import path
    from airflow.models.dag import DAG  # type: ignore[no-redef]
    from airflow.utils.task_group import TaskGroup  # type: ignore[no-redef]

from airflow.providers.google.cloud.operators.bigquery import (
    BigQueryCreateTableOperator,
    BigQueryInsertJobOperator,
)
from airflow.providers.google.cloud.operators.dataform import (
    DataformCreateCompilationResultOperator,
    DataformCreateWorkflowInvocationOperator,
)
from airflow.providers.google.cloud.operators.dataproc import DataprocCreateBatchOperator
from airflow.providers.google.cloud.sensors.dataform import (
    DataformWorkflowInvocationStateSensor,
)

# Read static runtime configuration exclusively from Composer 3 env_variables (zero DB calls).
PROJECT_ID: str = os.environ.get("GOOGLE_CLOUD_PROJECT", "my-project-id")
REGION: str = os.environ.get("GOOGLE_CLOUD_REGION", "us-central1")
BQ_LOCATION: str = os.environ.get("BQ_LOCATION", "us-central1")
BQ_DATASET: str = os.environ.get("BQ_DATASET", "lakehouse_workshop")
LAKEHOUSE_CATALOG: str = os.environ.get("LAKEHOUSE_CATALOG", "lakehouse_catalog")
GCS_BUCKET: str = os.environ.get("GCS_BUCKET", f"{PROJECT_ID}-lakehouse-ws")
DATAFORM_REPOSITORY: str = os.environ.get("DATAFORM_REPOSITORY", "lakehouse-medallion-repo")
DATAFORM_GIT_COMMITISH: str = os.environ.get("DATAFORM_GIT_COMMITISH", "main")
SPARK_RUNTIME_VERSION: str = os.environ.get("SPARK_RUNTIME_VERSION", "2.3")
BQ_CONNECTION_ID: str = os.environ.get("BQ_CONNECTION", "lakehouse_conn")

REGIONAL_ICEBERG_REST_URI: str = (
    f"https://biglake.{REGION}.rep.googleapis.com/iceberg/v1/restcatalog"
)
DEFAULT_MAX_BYTES_BILLED: str = "104857600"  # 100 MiB safety cap (>= 50 MiB floor)

DEFAULT_ARGS: dict[str, Any] = {
    "owner": "lakehouse-platform",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(minutes=45),
}

SPARK_BRONZE_TO_SILVER_BATCH: dict[str, Any] = {
    "pyspark_batch": {
        "main_python_file_uri": f"gs://{GCS_BUCKET}/jobs/spark_bronze_to_silver_iceberg.py",
        "args": [
            f"--project={PROJECT_ID}",
            f"--region={REGION}",
            f"--catalog={LAKEHOUSE_CATALOG}",
            f"--warehouse=gs://{GCS_BUCKET}",
            "--run-date={{ ds }}",
        ],
    },
    "runtime_config": {
        "version": SPARK_RUNTIME_VERSION,
        "properties": {
            "spark.dataproc.engine": "lightningEngine",
            f"spark.sql.catalog.{LAKEHOUSE_CATALOG}": "org.apache.iceberg.spark.SparkCatalog",
            f"spark.sql.catalog.{LAKEHOUSE_CATALOG}.type": "rest",
            f"spark.sql.catalog.{LAKEHOUSE_CATALOG}.uri": REGIONAL_ICEBERG_REST_URI,
            f"spark.sql.catalog.{LAKEHOUSE_CATALOG}.warehouse": f"gs://{GCS_BUCKET}",
            f"spark.sql.catalog.{LAKEHOUSE_CATALOG}.header.x-goog-user-project": PROJECT_ID,
            f"spark.sql.catalog.{LAKEHOUSE_CATALOG}.header.X-Iceberg-Access-Delegation": (
                "vended-credentials"
            ),
            f"spark.sql.catalog.{LAKEHOUSE_CATALOG}.rest.auth.type": (
                "org.apache.iceberg.gcp.auth.GoogleAuthManager"
            ),
        },
    },
    "environment_config": {
        "execution_config": {
            "service_account": f"lakehouse-composer3-sa@{PROJECT_ID}.iam.gserviceaccount.com",
        }
    },
    "labels": {
        "medallion_tier": "silver",
        "orchestrator": "composer3",
        "workshop": "gcp-lakehouse-architecture",
    },
}

ICEBERG_TABLE_RESOURCE: dict[str, Any] = {
    "tableReference": {
        "projectId": PROJECT_ID,
        "datasetId": BQ_DATASET,
        "tableId": "composer_silver_orders_iceberg",
    },
    "schema": {
        "fields": [
            {"name": "order_id", "type": "STRING", "mode": "NULLABLE"},
            {"name": "customer_id", "type": "STRING", "mode": "NULLABLE"},
            {"name": "region", "type": "STRING", "mode": "NULLABLE"},
            {"name": "status", "type": "STRING", "mode": "NULLABLE"},
            {"name": "total_usd", "type": "FLOAT64", "mode": "NULLABLE"},
            {"name": "order_date", "type": "DATE", "mode": "NULLABLE"},
        ]
    },
    "clustering": {"fields": ["order_date", "region", "status"]},
    "biglakeConfiguration": {
        "connectionId": f"{PROJECT_ID}.{REGION}.{BQ_CONNECTION_ID}",
        "storageUri": f"gs://{GCS_BUCKET}/silver/composer_silver_orders_iceberg",
        "fileFormat": "PARQUET",
        "tableFormat": "ICEBERG",
    },
}

_SAFE_BQ_IDENT_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def _safe_identifier(value: str, label: str) -> str:
    if not _SAFE_BQ_IDENT_RE.fullmatch(value):
        raise ValueError(f"Invalid BigQuery {label} identifier: {value!r}")
    return value


PARITY_TABLE_FQN: str = (
    f"{_safe_identifier(PROJECT_ID, 'project')}."
    f"{_safe_identifier(BQ_DATASET, 'dataset')}.composer_silver_orders_iceberg"
)
PARITY_CHECK_QUERY: str = (
    "SELECT\n"
    "  IF(\n"
    "    COUNT(*) = 0,\n"
    "    ERROR('Zero Silver Iceberg rows observed for run window'),\n"
    "    CONCAT('PASS: ', CAST(COUNT(*) AS STRING), ' rows verified')\n"
    "  ) AS check_result\n"
    "FROM `" + PARITY_TABLE_FQN + "`\n"  # noqa: S608 - regex-validated table identifier; date is bound via @run_date
    "WHERE order_date >= DATE_SUB(@run_date, INTERVAL 3 DAY)\n"
)

with DAG(
    dag_id="lakehouse_medallion_composer3_v1",
    description=(
        "Hybrid Medallion DAG: BigLake Iceberg setup -> deferrable Managed Spark "
        "Bronze-to-Silver -> BigQuery parity check -> Dataform Core 3.0 Gold promotion."
    ),
    schedule="0 6 * * *",
    start_date=datetime(2026, 1, 1, tzinfo=UTC),
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    tags=["lakehouse", "composer3", "airflow3-ready", "iceberg", "dataform", "openlineage"],
) as dag:
    with TaskGroup(group_id="bronze_to_silver_iceberg") as silver_group:
        ensure_iceberg_table = BigQueryCreateTableOperator(
            task_id="ensure_silver_iceberg_table",
            project_id=PROJECT_ID,
            dataset_id=BQ_DATASET,
            table_id="composer_silver_orders_iceberg",
            table_resource=ICEBERG_TABLE_RESOURCE,
            location=BQ_LOCATION,
            if_exists="ignore",
        )

        run_spark_silver = DataprocCreateBatchOperator(
            task_id="run_managed_spark_silver_batch",
            project_id=PROJECT_ID,
            region=REGION,
            batch=SPARK_BRONZE_TO_SILVER_BATCH,
            batch_id="lh-silver-{{ ds_nodash }}-{{ ti.try_number }}",
            deferrable=True,
            polling_interval_seconds=20,
        )

        verify_silver_parity = BigQueryInsertJobOperator(
            task_id="verify_silver_iceberg_parity",
            project_id=PROJECT_ID,
            location=BQ_LOCATION,
            configuration={
                "query": {
                    "query": PARITY_CHECK_QUERY,
                    "useLegacySql": False,
                    "parameterMode": "NAMED",
                    "queryParameters": [
                        {
                            "name": "run_date",
                            "parameterType": {"type": "DATE"},
                            "parameterValue": {"value": "{{ ds }}"},
                        }
                    ],
                    "maximumBytesBilled": DEFAULT_MAX_BYTES_BILLED,
                }
            },
            deferrable=True,
        )

        ensure_iceberg_table >> run_spark_silver >> verify_silver_parity

    with TaskGroup(group_id="silver_to_gold_dataform") as gold_group:
        compile_dataform = DataformCreateCompilationResultOperator(
            task_id="compile_dataform_release",
            project_id=PROJECT_ID,
            region=REGION,
            repository_id=DATAFORM_REPOSITORY,
            compilation_result={
                "git_commitish": DATAFORM_GIT_COMMITISH,
                "code_compilation_config": {
                    "default_database": PROJECT_ID,
                    "default_location": BQ_LOCATION,
                    "vars": {"env": "prod"},
                },
            },
        )

        invoke_dataform = DataformCreateWorkflowInvocationOperator(
            task_id="invoke_dataform_gold_workflow",
            project_id=PROJECT_ID,
            region=REGION,
            repository_id=DATAFORM_REPOSITORY,
            asynchronous=True,
            workflow_invocation={
                "compilation_result": (
                    "{{ ti.xcom_pull(task_ids="
                    "'silver_to_gold_dataform.compile_dataform_release')['name'] }}"
                ),
                "invocation_config": {
                    "included_tags": ["silver", "quality_gate", "gold"],
                    "transitive_dependencies_included": True,
                    "transitive_dependents_included": False,
                },
            },
        )

        wait_for_dataform = DataformWorkflowInvocationStateSensor(
            task_id="wait_for_dataform_gold",
            project_id=PROJECT_ID,
            region=REGION,
            repository_id=DATAFORM_REPOSITORY,
            workflow_invocation_id=(
                "{{ ti.xcom_pull(task_ids="
                "'silver_to_gold_dataform.invoke_dataform_gold_workflow')['name']"
                ".split('/')[-1] }}"
            ),
            expected_statuses={2},  # WorkflowInvocation.State.SUCCEEDED
            failure_statuses={3, 4},  # CANCELLED, FAILED
            deferrable=True,
            poke_interval=20,
            timeout=1800,
        )

        compile_dataform >> invoke_dataform >> wait_for_dataform

    silver_group >> gold_group
