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
"""Adversarial and contract tests for bq_ai_lab.sql_guard and seed_bigquery_tables.sql."""

from __future__ import annotations

import dataclasses
import importlib.util
import sys
import time

import pytest
from _bq_ai_test_helpers import REPO_ROOT, WORKSHOP_ROOT
from bq_ai_lab.config import BqAiConfig
from bq_ai_lab.sql_guard import (
    SqlGuardResult,
    SqlGuardViolation,
    is_readonly_sql,
    validate_sql_guardrails,
)
from bq_ai_lab.sql_runner import render_sql_template


def _codes(res: SqlGuardResult) -> set[str]:
    return {v.code for v in res.violations}


def test_sql_guard_violation_is_frozen_dataclass_not_exception() -> None:
    assert dataclasses.is_dataclass(SqlGuardViolation)
    assert not issubclass(SqlGuardViolation, BaseException)
    v = SqlGuardViolation(code="TEST_CODE", message="test detail", severity="error")
    with pytest.raises((dataclasses.FrozenInstanceError, AttributeError)):
        v.code = "MUTATED"  # type: ignore[misc]


def test_sql_guard_bans_default_connection_and_retired_models() -> None:
    bad_conn = validate_sql_guardrails(
        "SELECT AI.GENERATE('Summarize', connection_id => 'DEFAULT')"
    )
    assert not bad_conn.ok
    assert bad_conn.errors

    # Mention inside SQL comments must NOT falsely trigger
    commented = validate_sql_guardrails(
        "-- Never pass connection_id => 'DEFAULT'\nSELECT AI.GENERATE('Summarize')"
    )
    assert commented.ok

    # Retired Gemini model prefixes constructed dynamically
    retired_sql = (
        "CREATE OR REPLACE MODEL bq_ai_workshop.m "
        "OPTIONS(endpoint='" + "gemini-2.5" + "-flash')"
    )
    r_retired = validate_sql_guardrails(retired_sql)
    assert not r_retired.ok

    active_sql = (
        "SELECT AI.GENERATE('Summarize', endpoint => 'gemini-3.8-flash'), "
        "AI.EMBED('hello', endpoint => 'gemini-embedding-2')"
    )
    assert validate_sql_guardrails(active_sql).ok


def test_sql_guard_ai_if_and_ai_score_single_struct_contract() -> None:
    assert not validate_sql_guardrails("SELECT AI.IF('Is positive?', review_text) FROM t").ok
    assert not validate_sql_guardrails("SELECT AI.SCORE('Rate 1-5', review_text) FROM t").ok

    assert validate_sql_guardrails(
        "SELECT AI.IF(('Is positive?', review_text)) FROM bq_ai_workshop.reviews"
    ).ok
    assert validate_sql_guardrails(
        "SELECT AI.SCORE(('Rate 1-5', review_text), endpoint => 'gemini-3.8-flash') "
        "FROM bq_ai_workshop.reviews"
    ).ok


def test_sql_guard_create_ai_index_mutual_exclusion() -> None:
    # 1. Same script creates VECTOR INDEX and AI INDEX on same table
    r_vec = validate_sql_guardrails(
        "CREATE VECTOR INDEX idx_v ON bq_ai_workshop.sec_chunks(embedding) "
        "OPTIONS(index_type='IVF');\n"
        "CREATE AI INDEX idx_ai ON bq_ai_workshop.sec_chunks(content);"
    )
    assert not r_vec.ok

    # 2. Same script defines GENERATED ALWAYS AS (AI.EMBED(...)) and CREATE AI INDEX on same table
    r_gen = validate_sql_guardrails(
        "CREATE TABLE bq_ai_workshop.auto_docs (\n"
        "  doc_id STRING,\n"
        "  body STRING,\n"
        "  emb ARRAY<FLOAT64> GENERATED ALWAYS AS (AI.EMBED(body, endpoint => 'text-embedding-005')) STORED\n"
        ");\n"
        "CREATE AI INDEX idx_ai ON bq_ai_workshop.auto_docs(body);"
    )
    assert not r_gen.ok

    # 3. Pre-existing metadata conflict passed via existing_table_indexes
    r_meta = validate_sql_guardrails(
        "CREATE AI INDEX idx_ai ON bq_ai_workshop.sec_chunks(content);",
        existing_table_indexes={"bq_ai_workshop.sec_chunks": {"VECTOR_INDEX"}},
    )
    assert not r_meta.ok

    # 4. Separate tables do NOT conflict
    r_clean = validate_sql_guardrails(
        "CREATE VECTOR INDEX idx_v ON bq_ai_workshop.tbl_a(embedding) OPTIONS(index_type='IVF');\n"
        "CREATE AI INDEX idx_ai ON bq_ai_workshop.tbl_b(body);"
    )
    assert r_clean.ok


def test_sql_guard_parse_document_regions_pages_and_raw_docai_chunking() -> None:
    parse_raw = (
        "SELECT AI.PARSE_DOCUMENT("
        "'gs://cloud-samples-data/documentai/SampleDocuments/BANK_STATEMENT_PROCESSOR/lending_bankstatement.pdf', "
        "options => JSON '{\"schema\": \"raw-docai\"}')"
    )
    assert validate_sql_guardrails(parse_raw, location="US").ok
    assert validate_sql_guardrails(parse_raw, location="EU").ok
    assert validate_sql_guardrails(parse_raw, location="us-central1").ok
    assert not validate_sql_guardrails(parse_raw, location="europe-west2").ok
    assert not validate_sql_guardrails(parse_raw, location="europe-west6").ok

    # > 130 pages & page range warning
    r_pages = validate_sql_guardrails(
        "SELECT AI.PARSE_DOCUMENT('gs://bucket/huge.pdf', "
        "options => JSON '{\"schema\": \"raw-docai\", \"page_range\": \"1-150\", \"pages\": 150}')",
        location="US",
    )
    assert (len(r_pages.warnings) + len(r_pages.errors)) > 0

    # AI.CHUNK_DOCUMENT over layout-v1 flagged vs raw-docai clean
    r_bad_chain = validate_sql_guardrails(
        "SELECT * FROM AI.CHUNK_DOCUMENT((\n"
        "  SELECT uri, AI.PARSE_DOCUMENT(ref, options => JSON '{\"schema\": \"layout-v1\"}') AS parsed_document\n"
        "  FROM OBJ.LIST('gs://cloud-samples-data/documentai/SampleDocuments/*.pdf')\n"
        "))",
        location="US",
    )
    assert (len(r_bad_chain.errors) + len(r_bad_chain.warnings)) > 0

    r_good_chain = validate_sql_guardrails(
        "SELECT * FROM AI.CHUNK_DOCUMENT((\n"
        "  SELECT uri, AI.PARSE_DOCUMENT(ref, options => JSON '{\"schema\": \"raw-docai\"}') AS parsed_document\n"
        "  FROM OBJ.LIST('gs://cloud-samples-data/documentai/SampleDocuments/*.pdf')\n"
        "))",
        location="US",
    )
    assert r_good_chain.ok


def test_sql_guard_minimize_cost_ai_rank_tabfm_objectref_and_ai_agg() -> None:
    # MINIMIZE_COST strictly restricted to AI.IF / AI.CLASSIFY with embeddings =>
    assert not validate_sql_guardrails(
        "SELECT AI.GENERATE('Summarize', optimization_mode => 'MINIMIZE_COST')"
    ).ok
    assert not validate_sql_guardrails(
        "SELECT AI.IF(('Urgent?', body), optimization_mode => 'MINIMIZE_COST') FROM t"
    ).ok
    assert validate_sql_guardrails(
        "SELECT AI.CLASSIFY(body, ['billing', 'shipping'], embeddings => emb, "
        "optimization_mode => 'MINIMIZE_COST') FROM t"
    ).ok
    assert validate_sql_guardrails(
        "SELECT AI.IF(('Urgent?', body), embeddings => emb, "
        "optimization_mode => 'MINIMIZE_COST') FROM t"
    ).ok

    # AI.RANK unbounded vs bounded candidate pool
    r_rank_unbounded = validate_sql_guardrails(
        "SELECT * FROM AI.RANK(TABLE bq_ai_workshop.sec_chunks, 'content', 'gross margin')"
    )
    assert "AI_RANK_UNBOUNDED_CANDIDATES" in _codes(r_rank_unbounded)

    r_rank_bounded = validate_sql_guardrails(
        "WITH cand AS (SELECT content FROM bq_ai_workshop.sec_chunks LIMIT 50) "
        "SELECT * FROM AI.RANK(TABLE cand, 'content', 'gross margin', top_n => 5)"
    )
    assert "AI_RANK_UNBOUNDED_CANDIDATES" not in _codes(r_rank_bounded)
    assert r_rank_bounded.ok

    # TabFM 1.1 caps (<=128 cols, <=80,000 rows, <=10 classes, 1 <= ensembling <= 32)
    assert not validate_sql_guardrails(
        "SELECT * FROM AI.PREDICT(TABLE test_t, training_data => TABLE train_t, "
        "label_col => 'y', ensembling => 64)"
    ).ok
    assert not validate_sql_guardrails(
        "SELECT * FROM AI.PREDICT(TABLE test_t, training_data => TABLE train_t, "
        "label_col => 'y', ensembling => 0)"
    ).ok
    assert not validate_sql_guardrails(
        "SELECT * FROM AI.PREDICT((SELECT * FROM test_t LIMIT 90000), "
        "training_data => TABLE train_t, label_col => 'y')"
    ).ok
    assert not validate_sql_guardrails(
        "SELECT * FROM AI.PREDICT(TABLE test_t, training_data => TABLE train_t, "
        "label_col => 'y', num_classes => 12)"
    ).ok
    many_cols = ", ".join(f"c{i}" for i in range(130))
    assert not validate_sql_guardrails(
        f"SELECT * FROM AI.PREDICT((SELECT {many_cols} FROM test_t), "
        "training_data => TABLE train_t, label_col => 'y')"
    ).ok
    assert validate_sql_guardrails(
        "SELECT * FROM AI.PREDICT((SELECT f1, f2 FROM test_t LIMIT 1000), "
        "training_data => TABLE train_t, label_col => 'y', ensembling => 8)"
    ).ok

    # ObjectRef caps: > 20 connections & > 5 external projects
    conns_21 = ", ".join(
        f"OBJ.MAKE_REF('gs://b/f{i}.png', 'acme-prod-01.us.conn_{i}')" for i in range(21)
    )
    r_obj_conns = validate_sql_guardrails(f"SELECT {conns_21}")
    assert not r_obj_conns.ok
    assert "OBJECTREF_CONNECTION_CAP_EXCEEDED" in _codes(r_obj_conns)

    projs_6 = ", ".join(
        f"OBJ.MAKE_REF('gs://b/f{i}.png', 'external-proj-0{i}.us.conn_{i}')" for i in range(6)
    )
    r_obj_projs = validate_sql_guardrails(f"SELECT {projs_6}")
    assert not r_obj_projs.ok
    assert "OBJECTREF_PROJECT_CAP_EXCEEDED" in _codes(r_obj_projs)

    # AI.AGG output token / group cardinality budget warning
    r_agg = validate_sql_guardrails(
        "SELECT dept, AI.AGG(body, 'Summarize themes') "
        "FROM bq_ai_workshop.reviews GROUP BY dept"
    )
    assert "AI_AGG_BUDGET_WARNING" in _codes(r_agg)


def test_sql_guard_python_udf_temp_vs_persistent() -> None:
    temp_udf = (
        "CREATE TEMP FUNCTION parse_sku(x STRING) RETURNS STRING LANGUAGE python "
        "OPTIONS(runtime_version='python-3.11', entry_point='run') AS r\"\"\"\n"
        "def run(x):\n    return x.upper()\n\"\"\";"
    )
    r_temp = validate_sql_guardrails(temp_udf)
    assert not r_temp.ok
    assert "PYTHON_UDF_TEMP_UNSUPPORTED" in _codes(r_temp)

    persistent_udf = (
        "CREATE OR REPLACE FUNCTION `acme-prod.bq_ai_workshop.parse_sku`(x STRING) "
        "RETURNS STRING LANGUAGE python "
        "OPTIONS(runtime_version='python-3.11', entry_point='run') AS r\"\"\"\n"
        "def run(x):\n    return x.upper()\n\"\"\";"
    )
    r_pers = validate_sql_guardrails(persistent_udf)
    assert r_pers.ok
    assert "PERSISTENT_PYTHON_UDF_LIFECYCLE" in _codes(r_pers)


def test_sql_guard_readonly_adversarial_bypasses_and_pipe_syntax() -> None:
    allowed = ("bq_ai_workshop.retail_multilingual_reviews", "bq_ai_workshop.support_tickets")

    assert is_readonly_sql(
        "SELECT review_id, star_rating FROM bq_ai_workshop.retail_multilingual_reviews LIMIT 10",
        allowed_tables=allowed,
    )
    assert is_readonly_sql(
        "FROM bq_ai_workshop.retail_multilingual_reviews |> WHERE star_rating >= 4 |> LIMIT 5",
        allowed_tables=allowed,
    )

    # DML / DDL / Multi-statement
    for bad_sql in (
        "DELETE FROM bq_ai_workshop.retail_multilingual_reviews WHERE TRUE",
        "DROP TABLE bq_ai_workshop.retail_multilingual_reviews",
        "UPDATE bq_ai_workshop.retail_multilingual_reviews SET star_rating = 1 WHERE TRUE",
        "INSERT INTO bq_ai_workshop.retail_multilingual_reviews VALUES ('a')",
        "MERGE INTO bq_ai_workshop.retail_multilingual_reviews t USING s ON TRUE WHEN MATCHED THEN DELETE",
        "TRUNCATE TABLE bq_ai_workshop.retail_multilingual_reviews",
        "CREATE TABLE bq_ai_workshop.pwn (x INT64)",
        "ALTER TABLE bq_ai_workshop.retail_multilingual_reviews DROP COLUMN star_rating",
        "EXPORT DATA OPTIONS(uri='gs://evil/*', format='CSV') AS SELECT 1",
        "CALL bq_ai_workshop.proc()",
        "EXECUTE IMMEDIATE 'DROP TABLE x'",
        "SELECT 1; SELECT 2;",
        "SELECT 1 /* harmless */; DROP TABLE bq_ai_workshop.retail_multilingual_reviews;",
    ):
        assert not is_readonly_sql(bad_sql, allowed_tables=allowed), f"Failed to block: {bad_sql}"
    assert not is_readonly_sql("SELECT 1 /* c */; DROP TABLE bq_ai_workshop.reviews;")

    # Comma-join bypass
    r_comma = validate_sql_guardrails(
        "SELECT a.review_id FROM bq_ai_workshop.retail_multilingual_reviews a, "
        "bq_ai_workshop.secret_table b",
        readonly_only=True,
        allowed_tables=allowed,
    )
    assert not r_comma.ok
    assert "READONLY_COMMA_JOIN_FORBIDDEN" in _codes(r_comma)

    # CTE shadowing base table name
    r_cte = validate_sql_guardrails(
        "WITH retail_multilingual_reviews AS (SELECT 1 AS review_id) "
        "SELECT * FROM retail_multilingual_reviews",
        readonly_only=True,
        allowed_tables=allowed,
    )
    assert not r_cte.ok
    assert "READONLY_CTE_SHADOWING" in _codes(r_cte)

    # @param table identifier bypass (both with and without allowed_tables)
    for param_sql in (
        "SELECT * FROM @target_table",
        "SELECT * FROM `@target_table`",
        "SELECT * FROM bq_ai_workshop.support_tickets JOIN @other_table ON TRUE",
    ):
        r_param = validate_sql_guardrails(param_sql, readonly_only=True)
        assert not r_param.ok
        assert "READONLY_PARAM_BYPASS" in _codes(r_param)

    # Unauthorized table outside allowlist
    r_unauth = validate_sql_guardrails(
        "SELECT * FROM bq_ai_workshop.banking_customer_narratives_pii LIMIT 5",
        readonly_only=True,
        allowed_tables=allowed,
    )
    assert not r_unauth.ok
    assert "READONLY_UNAUTHORIZED_TABLE" in _codes(r_unauth)


def test_sql_guard_redos_100kb_under_50ms_and_4500_digit_integer() -> None:
    validate_sql_guardrails("SELECT 1 AS warmup")

    huge_int = "8" * 4500
    block = (
        "/* " + ("z" * 80) + " */ SELECT 'val' AS c, "
        + ("(" * 6)
        + "1"
        + (")" * 6)
        + " FROM bq_ai_workshop.reviews WHERE x = 'y' -- tail\n"
    )
    payload = (block * 900) + f" LIMIT {huge_int}"
    assert len(payload) >= 100_000

    t0 = time.perf_counter()
    res = validate_sql_guardrails(payload)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    assert isinstance(res, SqlGuardResult)
    assert not res.ok
    assert "EXCESSIVE_INTEGER_LITERAL" in _codes(res)
    assert elapsed_ms < 50.0, f"ReDoS latency budget exceeded: {elapsed_ms:.2f} ms"


def test_sql_guard_linear_time_from_and_nested_ai_if_under_50ms() -> None:
    validate_sql_guardrails("SELECT 1 AS warmup", readonly_only=True)

    from_storm = "SELECT 1 " + ("FROM " * 5000) + "bq_ai_workshop.support_tickets"
    t0 = time.perf_counter()
    res_from = validate_sql_guardrails(
        from_storm,
        readonly_only=True,
        allowed_tables=("bq_ai_workshop.support_tickets",),
    )
    from_ms = (time.perf_counter() - t0) * 1000.0
    assert isinstance(res_from, SqlGuardResult)
    assert from_ms < 50.0, f"FROM*5000 latency exceeded 50ms: {from_ms:.2f} ms"

    nested_ai_if = "SELECT " + ("AI.IF(" * 1000) + "('urgent?', body)" + (")" * 1000)
    t1 = time.perf_counter()
    res_nested = validate_sql_guardrails(nested_ai_if)
    nested_ms = (time.perf_counter() - t1) * 1000.0
    assert isinstance(res_nested, SqlGuardResult)
    assert res_nested.ok
    assert nested_ms < 50.0, f"Nested AI.IF*1000 latency exceeded 50ms: {nested_ms:.2f} ms"


def test_sql_guard_readonly_time_travel_cte_tvf_and_cross_dataset_regressions() -> None:
    allowed = ("bq_ai_workshop.support_tickets", "bq_ai_workshop.sec_chunks")

    # 1. FOR SYSTEM_TIME AS OF followed by comma-join secret table must be blocked
    r_time_travel = validate_sql_guardrails(
        "SELECT * FROM bq_ai_workshop.support_tickets "
        "FOR SYSTEM_TIME AS OF CURRENT_TIMESTAMP(), secret_table",
        readonly_only=True,
        allowed_tables=allowed,
    )
    assert not r_time_travel.ok
    assert "READONLY_COMMA_JOIN_FORBIDDEN" in _codes(r_time_travel)
    assert "READONLY_UNAUTHORIZED_TABLE" in _codes(r_time_travel)

    # 2. Backticked CTE shadowing & multi-CTE shadowing blocked; clean multi-CTE allowed
    r_bt_cte = validate_sql_guardrails(
        "WITH `support_tickets` AS (SELECT 1) SELECT * FROM `support_tickets`",
        readonly_only=True,
        allowed_tables=allowed,
    )
    assert not r_bt_cte.ok
    assert "READONLY_CTE_SHADOWING" in _codes(r_bt_cte)

    r_multi_cte_shadow = validate_sql_guardrails(
        "WITH safe_cte AS (SELECT 1), `support_tickets` AS (SELECT 2) "
        "SELECT * FROM `support_tickets`",
        readonly_only=True,
        allowed_tables=allowed,
    )
    assert not r_multi_cte_shadow.ok
    assert "READONLY_CTE_SHADOWING" in _codes(r_multi_cte_shadow)

    r_multi_cte_ok = validate_sql_guardrails(
        "WITH cte1 AS (SELECT ticket_id FROM bq_ai_workshop.support_tickets LIMIT 5), "
        "cte2 AS (SELECT ticket_id FROM cte1) "
        "SELECT * FROM cte2",
        readonly_only=True,
        allowed_tables=allowed,
    )
    assert r_multi_cte_ok.ok

    # 3. TVF TABLE allowlist and @param bypass enforcement
    r_ai_search_unauth = validate_sql_guardrails(
        "SELECT * FROM AI.SEARCH(TABLE secret_table, 'gross margin')",
        readonly_only=True,
        allowed_tables=allowed,
    )
    assert not r_ai_search_unauth.ok
    assert "READONLY_UNAUTHORIZED_TABLE" in _codes(r_ai_search_unauth)

    r_vec_param = validate_sql_guardrails(
        "SELECT * FROM VECTOR_SEARCH(TABLE @target_table, 'embedding', (SELECT [0.1] AS q), top_k => 5)",
        readonly_only=True,
        allowed_tables=allowed,
    )
    assert not r_vec_param.ok
    assert "READONLY_PARAM_BYPASS" in _codes(r_vec_param)

    # 4. Cross-dataset suffix collision rejection (evil_ds.support_tickets != bq_ai_workshop.support_tickets)
    r_cross_ds = validate_sql_guardrails(
        "SELECT * FROM other_dataset.support_tickets LIMIT 5",
        readonly_only=True,
        allowed_tables=allowed,
    )
    assert not r_cross_ds.ok
    assert "READONLY_UNAUTHORIZED_TABLE" in _codes(r_cross_ds)

    r_same_ds_qualified = validate_sql_guardrails(
        "SELECT * FROM `acme-analytics-prod.bq_ai_workshop.support_tickets` LIMIT 5",
        readonly_only=True,
        allowed_tables=allowed,
    )
    assert r_same_ds_qualified.ok


def test_sql_guard_n_ensembles_and_json_4500_digit_integer() -> None:
    r_over = validate_sql_guardrails(
        "SELECT * FROM AI.PREDICT((SELECT * FROM train_t), (SELECT * FROM eval_t), "
        "label_col => 'y', n_ensembles => 64)"
    )
    assert not r_over.ok
    assert "TABFM_ENSEMBLING_OUT_OF_RANGE" in _codes(r_over)

    r_zero = validate_sql_guardrails(
        "SELECT * FROM AI.PREDICT((SELECT * FROM train_t), (SELECT * FROM eval_t), "
        "label_col => 'y', n_ensembles => 0)"
    )
    assert not r_zero.ok
    assert "TABFM_ENSEMBLING_OUT_OF_RANGE" in _codes(r_zero)

    r_ok = validate_sql_guardrails(
        "SELECT * FROM AI.PREDICT((SELECT * FROM train_t), (SELECT * FROM eval_t), "
        "label_col => 'y', n_ensembles => 16)"
    )
    assert r_ok.ok

    huge_json_int = "9" * 4500
    r_json_dos = validate_sql_guardrails(
        "SELECT AI.PARSE_DOCUMENT('gs://cloud-samples-data/doc.pdf', "
        f'options => JSON \'{{"schema": "raw-docai", "max_pages": {huge_json_int}}}\')',
        location="US",
    )
    assert not r_json_dos.ok
    assert "EXCESSIVE_INTEGER_LITERAL" in _codes(r_json_dos)


def test_sql_guard_followon_parse_mincost_perf_subquery_and_model_column() -> None:
    validate_sql_guardrails("SELECT 1 AS warmup", readonly_only=True)

    # 1. Linear-time performance on AI.PARSE_DOCUMENT(*5000) & MINIMIZE_COST*2600 (< 50ms each)
    parse_storm = "SELECT " + ("AI.PARSE_DOCUMENT(" * 5000) + "'gs://b/a.pdf'" + (")" * 5000)
    t0 = time.perf_counter()
    res_parse = validate_sql_guardrails(parse_storm, location="US")
    parse_ms = (time.perf_counter() - t0) * 1000.0
    assert isinstance(res_parse, SqlGuardResult)
    assert parse_ms < 50.0, f"AI.PARSE_DOCUMENT(*5000) latency exceeded 50ms: {parse_ms:.2f} ms"

    mincost_storm = (
        "SELECT AI.IF(('ok?', body), "
        + ("optimization_mode=>'MINIMIZE_COST'," * 2600)
        + "embeddings=>emb) FROM bq_ai_workshop.support_tickets"
    )
    assert len(mincost_storm) >= 90_000
    t1 = time.perf_counter()
    res_mincost = validate_sql_guardrails(mincost_storm)
    mincost_ms = (time.perf_counter() - t1) * 1000.0
    assert isinstance(res_mincost, SqlGuardResult)
    assert res_mincost.ok
    assert mincost_ms < 50.0, f"MINIMIZE_COST*2600 latency exceeded 50ms: {mincost_ms:.2f} ms"

    # 2. Comma-join subquery & parenthesized FROM table rejected in read-only mode
    allowed = ("bq_ai_workshop.support_tickets",)
    r_comma_sub = validate_sql_guardrails(
        "SELECT * FROM bq_ai_workshop.support_tickets, (SELECT 1)",
        readonly_only=True,
        allowed_tables=allowed,
    )
    assert not r_comma_sub.ok
    assert "READONLY_COMMA_JOIN_FORBIDDEN" in _codes(r_comma_sub)

    r_paren_secret = validate_sql_guardrails(
        "SELECT * FROM (bq_ai_workshop.secret_table)",
        readonly_only=True,
        allowed_tables=allowed,
    )
    assert not r_paren_secret.ok
    assert "READONLY_UNAUTHORIZED_TABLE" in _codes(r_paren_secret)

    # 3. Valid column/alias usage of `model` (`WHERE model = @model_name`, `SELECT model m`) allowed
    r_model_where = validate_sql_guardrails(
        "SELECT model m FROM bq_ai_workshop.support_tickets WHERE model = @model_name LIMIT 5",
        readonly_only=True,
        allowed_tables=allowed,
    )
    assert r_model_where.ok, f"Unexpected violation on valid `model` column: {r_model_where.errors}"


def test_seed_bigquery_tables_sql_passes_bq_dry_run_and_sql_guard() -> None:
    seed_sql_path = WORKSHOP_ROOT / "data" / "seed_bigquery_tables.sql"
    assert seed_sql_path.is_file()
    raw_sql = seed_sql_path.read_text(encoding="utf-8")
    assert ("Notebook" + "LM").lower() not in raw_sql.lower()

    spec = importlib.util.spec_from_file_location("_bq_dry_run_mod", REPO_ROOT / "tools" / "bq_dry_run.py")
    assert spec is not None and spec.loader is not None
    bq_dry_run = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = bq_dry_run
    spec.loader.exec_module(bq_dry_run)

    stmt_count, errs = bq_dry_run.validate_sql_file(seed_sql_path)
    assert stmt_count >= 10
    assert errs == [], f"seed_bigquery_tables.sql errors: {errs}"

    cfg = BqAiConfig(project_id="acme-analytics-prod")
    rendered = render_sql_template(raw_sql, cfg)
    assert "${" not in rendered
    guard_res = validate_sql_guardrails(rendered, location="US", readonly_only=False)
    assert guard_res.ok, f"seed_bigquery_tables.sql failed sql_guard: {guard_res.errors}"
