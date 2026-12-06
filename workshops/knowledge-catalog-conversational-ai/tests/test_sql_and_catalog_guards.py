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
"""Unit tests for `sql_guard`, `catalog_ops`, `ca_client`, and 3-layer `safety`."""

from __future__ import annotations

import pytest
from kc_ai_lab.ca_client import (
    ALLOWED_QUERY_DATA_ENGINES,
    build_bigquery_data_agent,
    build_ca_job_labels,
    build_example_query,
    build_schema_relationship,
    validate_agent_source_count,
    validate_chat_datasources,
    validate_query_data_engine,
)
from kc_ai_lab.catalog_ops import (
    HOSTED_MCP_ENDPOINTS,
    SCHEMA_JOIN_ASPECT_TYPE,
    build_bigquery_entry_name,
    build_change_request_rest_request,
    build_data_domain_rest_request,
    build_unstructured_profile_rest_request,
    check_fqn_allowed,
    validate_lookup_context_resources,
    validate_regional_alignment,
    validate_schema_join_aspects,
)
from kc_ai_lab.safety import check_metadata_gate, serialize_for_screening
from kc_ai_lab.sql_guard import is_readonly_sql, validate_sql_guardrails
from pydantic import BaseModel


def test_sql_guard_cte_shadowing_and_params() -> None:
    sql = (
        "WITH retail_orders AS ("
        "  SELECT order_id, gross_margin_usd FROM `acme-prod.kc_ai_workshop.retail_fct_orders_certified`"
        "  WHERE region = @region AND status NOT IN ('Cancelled', 'Returned')"
        ") SELECT COUNT(*), SUM(gross_margin_usd) FROM retail_orders"
    )
    assert is_readonly_sql(sql)
    res = validate_sql_guardrails(sql, allowed_projects=("acme-prod",))
    assert res.ok

    # CTE shadowing must not hide an underlying blocked or cross-project table.
    bad_shadow = (
        "WITH retail_fct_orders_certified AS ("
        "  SELECT * FROM `evil-proj.secret.users`"
        ") SELECT * FROM retail_fct_orders_certified"
    )
    assert not validate_sql_guardrails(bad_shadow, allowed_projects=("acme-prod",)).ok

    # Comma-join & carriage-return comment termination.
    assert not validate_sql_guardrails("SELECT 1 -- hi\rDELETE FROM t WHERE TRUE").ok
    assert not validate_sql_guardrails(
        "SELECT * FROM kc_ai_workshop.retail_fct_orders_certified a, kc_ai_workshop.thelook_users_copy b",
        blocked_tables=("thelook_users_copy",),
    ).ok
    # Huge integer (>4,300 digits) blocked cleanly without ValueError from int().
    assert not validate_sql_guardrails("SELECT 1 LIMIT " + ("9" * 4500)).ok


def test_catalog_ops_invariants_and_rest_fallbacks() -> None:
    unique_tools = {t for tools in HOSTED_MCP_ENDPOINTS.values() for t in tools}
    assert len(unique_tools) == 15

    entry = build_bigquery_entry_name("acme-prod", "US", "kc_ai_workshop", "retail_fct_orders_certified")
    assert "/locations/us/entryGroups/@bigquery/entries/" in entry
    assert check_fqn_allowed("acme-prod.kc_ai_workshop.retail_fct_orders_certified", ("acme-prod",))
    with pytest.raises(ValueError):
        check_fqn_allowed("other-prod.ds.tbl", ("acme-prod",))
    with pytest.raises(ValueError):
        check_fqn_allowed("kc_ai_workshop.INFORMATION_SCHEMA.TABLES", ("acme-prod",))

    validate_schema_join_aspects(
        {SCHEMA_JOIN_ASPECT_TYPE: {"data": {"joins": [{"left": "a", "right": "b"}], "userManaged": True}}}
    )
    with pytest.raises(ValueError):
        validate_schema_join_aspects({})
    with pytest.raises(ValueError):
        validate_lookup_context_resources(["r"] * 11)

    validate_regional_alignment("global", "us-central1")
    with pytest.raises(ValueError):
        validate_regional_alignment("eu", "us-central1")

    dom_req = build_data_domain_rest_request("acme-prod", "us", "retail", display_name="Retail", description="Retail domain")
    assert dom_req["url"].startswith("https://dataplex.googleapis.com/v1/")
    assert "dataDomains" in dom_req["url"]
    cr_req = build_change_request_rest_request("acme-prod", "us", entry, proposed_overview="Updated", summary="Add KPI")
    assert "changeRequests" in cr_req["url"]
    up_req = build_unstructured_profile_rest_request("acme-prod", "us", "sop-scan", object_table_resource=entry)
    assert up_req["json"]["dataProfileSpec"]["mode"] == "UNSTRUCTURED"


def test_ca_client_proto_builders_and_guards() -> None:
    assert len(ALLOWED_QUERY_DATA_ENGINES) == 6
    assert validate_query_data_engine("alloydb_postgresql") == "alloydb_postgresql"
    with pytest.raises(ValueError):
        validate_query_data_engine("bigquery")
    with pytest.raises(ValueError):
        validate_query_data_engine("looker")
    assert validate_chat_datasources(["bigquery", "looker"]) == ["bigquery", "looker"]
    assert not validate_agent_source_count(20)
    assert validate_agent_source_count(25)
    labels = build_ca_job_labels(data_agent_id="retail-agent")
    assert labels == {"ca-bq-job": "true", "data-agent-id": "retail-agent"}

    eq = build_example_query(
        "What is Net Realized Margin by region?",
        "SELECT region, SUM(gross_margin_usd) FROM `acme.kc_ai_workshop.retail_fct_orders_certified` WHERE status NOT IN ('Cancelled', 'Returned') GROUP BY region",
    )
    assert eq.natural_language_question.startswith("What is")
    rel = build_schema_relationship("t1", "product_id", "t2", "product_id")
    assert rel.left_schema_paths.table_fqn == "t1"
    agent = build_bigquery_data_agent(
        display_name="Retail Analyst",
        description="Governed retail agent",
        system_instruction="Always exclude Cancelled and Returned orders.",
        table_refs=[("acme", "kc_ai_workshop", "retail_fct_orders_certified")],
        example_queries=[eq],
        data_agent_id="retail-agent",
    )
    assert agent.display_name == "Retail Analyst"


def test_metadata_gate_and_serialization() -> None:
    blocked = check_metadata_gate(
        table="kc_ai_workshop.thelook_users_copy",
        sensitivity="RESTRICTED_PII",
        tier="GOLD",
        is_certified=True,
        dq_passed=True,
    )
    assert not blocked.allowed and blocked.bytes_billed == 0

    class _Row(BaseModel):
        region: str
        margin: float

    txt = serialize_for_screening(_Row(region="EMEA", margin=123.45))
    assert "EMEA" in txt and "123.45" in txt
