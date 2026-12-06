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
"""Conversational Analytics API (`geminidataanalytics`) helpers and `Chat` vs `QueryData` guards."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from kc_ai_lab.config import KcAiConfig

# DataChatService.QueryData (v1beta/v1alpha) supports exactly 6 operational DB engines.
# BigQuery and Looker are explicitly excluded and MUST use DataChatService.Chat (v1).
ALLOWED_QUERY_DATA_ENGINES: frozenset[str] = frozenset(
    {
        "alloydb_postgresql",
        "cloud_sql_postgresql",
        "cloud_sql_mysql",
        "spanner_googlesql",
        "bigtable",
        "firestore_mongodb",
    }
)
ALLOWED_CHAT_DATASOURCES: frozenset[str] = frozenset({"bigquery", "looker", "studio"})
RECOMMENDED_MAX_SOURCES: int = 20
HARD_MAX_SOURCES: int = 100
_LABEL_VALUE_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,62}$")


def validate_query_data_engine(engine: str) -> str:
    """Validate that `engine` is one of the 6 operational DBs supported by `QueryData`.

    Explicitly rejects BigQuery, Looker, and Looker Studio (use `DataChatService.Chat` instead).
    """
    normalized = (engine or "").strip().lower().replace("-", "_").replace(" ", "_")
    if normalized in {"bigquery", "bq", "looker", "looker_studio", "studio"}:
        raise ValueError(
            f"`DataChatService.QueryData` does not support {engine!r}; BigQuery and Looker "
            "must call `DataChatService.Chat` (v1)."
        )
    if normalized not in ALLOWED_QUERY_DATA_ENGINES:
        raise ValueError(
            f"Unsupported `QueryData` engine {engine!r}. Allowed operational DB engines: "
            f"{sorted(ALLOWED_QUERY_DATA_ENGINES)}."
        )
    return normalized


def validate_chat_datasources(datasources: Sequence[str]) -> list[str]:
    """Validate non-empty `DataChatService.Chat` (v1) datasource kinds (`bigquery`, `looker`, `studio`)."""
    if isinstance(datasources, (str, bytes)) or not isinstance(datasources, Sequence):
        raise ValueError("`datasources` must be a non-empty sequence.")
    cleaned = [str(ds).strip().lower() for ds in datasources if str(ds).strip()]
    if not cleaned:
        raise ValueError("`DataChatService.Chat` requires at least one datasource reference.")
    invalid = [ds for ds in cleaned if ds not in ALLOWED_CHAT_DATASOURCES]
    if invalid:
        raise ValueError(
            f"Unsupported `Chat` datasource(s) {invalid}; expected subset of "
            f"{sorted(ALLOWED_CHAT_DATASOURCES)}."
        )
    return cleaned


def validate_agent_source_count(count: int) -> list[str]:
    """Validate Data Agent source count (`<= 20` recommended, `100` hard cap).

    Returns an empty list within the recommended budget, a warning list for `21..100`,
    and raises `ValueError` for `<= 0` or `> 100`.
    """
    if isinstance(count, bool) or not isinstance(count, int):
        raise ValueError("`count` must be an integer.")
    if count <= 0:
        raise ValueError("A Data Agent must bind at least 1 datasource.")
    if count > HARD_MAX_SOURCES:
        raise ValueError(
            f"Data Agent source count ({count}) exceeds hard limit of {HARD_MAX_SOURCES}."
        )
    if count > RECOMMENDED_MAX_SOURCES:
        return [
            f"Source count ({count}) exceeds recommended <= {RECOMMENDED_MAX_SOURCES} sources; "
            "expect higher prompt token cost and schema ambiguity."
        ]
    return []


def build_ca_job_labels(
    *,
    data_agent_id: str,
    extra: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Build standard BigQuery FinOps labels (`ca-bq-job=true` and `data-agent-id`)."""
    clean_id = (data_agent_id or "").strip().lower()
    if not clean_id or not _LABEL_VALUE_RE.match(clean_id):
        raise ValueError(
            "`data_agent_id` must be a non-empty lowercase label value "
            f"matching {_LABEL_VALUE_RE.pattern!r}, got {data_agent_id!r}."
        )
    labels: dict[str, str] = {
        "ca-bq-job": "true",
        "data-agent-id": clean_id,
    }
    if extra:
        for k, v in extra.items():
            clean_k = str(k).strip().lower()
            clean_v = str(v).strip().lower()
            if clean_k and clean_v:
                labels[clean_k] = clean_v
    return labels


def build_example_query(
    natural_language_question: str,
    sql_query: str,
    *,
    parameters: Sequence[Mapping[str, Any]] = (),
) -> Any:
    """Construct a verified `geminidataanalytics.ExampleQuery` (v1) with optional parameters."""
    from google.cloud import geminidataanalytics

    param_protos = [geminidataanalytics.QueryParameter(**dict(p)) for p in parameters]
    return geminidataanalytics.ExampleQuery(
        natural_language_question=natural_language_question,
        sql_query=sql_query,
        parameters=param_protos,
    )


def build_schema_relationship(
    left_table: str,
    left_column: str,
    right_table: str,
    right_column: str,
) -> Any:
    """Construct `geminidataanalytics.Context.SchemaRelationship` (nested under `Context`)."""
    from google.cloud import geminidataanalytics

    return geminidataanalytics.Context.SchemaRelationship(
        left_schema_paths=geminidataanalytics.Context.SchemaRelationship.SchemaPaths(
            table_fqn=left_table,
            paths=[left_column],
        ),
        right_schema_paths=geminidataanalytics.Context.SchemaRelationship.SchemaPaths(
            table_fqn=right_table,
            paths=[right_column],
        ),
    )


def build_bigquery_data_agent(
    *,
    display_name: str,
    description: str,
    system_instruction: str,
    table_refs: Sequence[tuple[str, str, str]],
    example_queries: Sequence[Any] = (),
    glossary_terms: Sequence[Mapping[str, Any]] = (),
    data_agent_id: str | None = None,
) -> Any:
    """Construct a `geminidataanalytics.DataAgent` (v1) bound to BigQuery tables."""
    from google.cloud import geminidataanalytics

    validate_agent_source_count(len(table_refs))
    bq_refs = [
        geminidataanalytics.BigQueryTableReference(
            project_id=proj,
            dataset_id=ds,
            table_id=tbl,
        )
        for proj, ds, tbl in table_refs
    ]
    ds_refs = geminidataanalytics.DatasourceReferences(
        bq=geminidataanalytics.BigQueryTableReferences(table_references=bq_refs)
    )
    terms = [geminidataanalytics.GlossaryTerm(**dict(t)) for t in glossary_terms]
    context = geminidataanalytics.Context(
        system_instruction=system_instruction,
        datasource_references=ds_refs,
        example_queries=list(example_queries),
        glossary_terms=terms,
    )
    labels = build_ca_job_labels(data_agent_id=data_agent_id) if data_agent_id else {}
    return geminidataanalytics.DataAgent(
        display_name=display_name,
        description=description,
        labels=labels,
        data_analytics_agent=geminidataanalytics.DataAnalyticsAgent(published_context=context),
    )


def get_data_agent_client(cfg: KcAiConfig) -> Any:
    """Return `geminidataanalytics.DataAgentServiceClient` (v1) with caller quota project."""
    from google.api_core.client_options import ClientOptions
    from google.cloud import geminidataanalytics

    opts = ClientOptions(quota_project_id=cfg.project_id) if cfg.is_valid_project else None
    return geminidataanalytics.DataAgentServiceClient(client_options=opts)


def get_data_chat_client(cfg: KcAiConfig, *, use_v1beta_for_query_data: bool = False) -> Any:
    """Return `DataChatServiceClient` (`v1` for Chat; `v1beta` strictly for operational-DB `QueryData`)."""
    from google.api_core.client_options import ClientOptions

    opts = ClientOptions(quota_project_id=cfg.project_id) if cfg.is_valid_project else None
    if use_v1beta_for_query_data:
        from google.cloud import geminidataanalytics_v1beta

        return geminidataanalytics_v1beta.DataChatServiceClient(client_options=opts)
    from google.cloud import geminidataanalytics

    return geminidataanalytics.DataChatServiceClient(client_options=opts)
