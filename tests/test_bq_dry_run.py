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
"""Unit tests for `tools/bq_dry_run.py` (offline parser, guardrails, placeholders, and live dry-run)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys
import types
from typing import Any

import pytest

from tests.conftest import make_unittest_loader
from tools import bq_dry_run


class FakeNotFound(Exception):
    code = 404


class FakeBadRequest(Exception):
    code = 400


class FakeForbidden(Exception):
    code = 403


class NamedNotFound(Exception):
    """Exception without `.code`, identified via class name."""


NamedNotFound.__name__ = "NotFound"


class RecordingBQClient:
    """Mock BigQuery client recording calls and returning canned outcomes per statement."""

    def __init__(self, handler: Any | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self._handler = handler

    def query(self, query: str, job_config: Any = None, location: str | None = None) -> Any:
        call = {"query": query, "job_config": job_config, "location": location}
        self.calls.append(call)
        if self._handler is not None:
            return self._handler(query, job_config, location)
        return types.SimpleNamespace(total_bytes_processed=1024)


def _install_fake_bigquery_module(
    monkeypatch: pytest.MonkeyPatch,
    client_factory: Any,
) -> dict[str, Any]:
    """Inject a mock `google.cloud.bigquery` module into `sys.modules`."""
    captured: dict[str, Any] = {"clients": [], "job_configs": []}

    @dataclass
    class FakeQueryJobConfig:
        dry_run: bool = False
        use_query_cache: bool = True

        def __post_init__(self) -> None:
            captured["job_configs"].append(
                {"dry_run": self.dry_run, "use_query_cache": self.use_query_cache}
            )

    def _client_ctor(project: str | None = None) -> Any:
        captured["clients"].append(project)
        return client_factory(project)

    google_mod = types.ModuleType("google")
    cloud_mod = types.ModuleType("google.cloud")
    bq_mod = types.ModuleType("google.cloud.bigquery")
    bq_mod.Client = _client_ctor  # type: ignore[attr-defined]
    bq_mod.QueryJobConfig = FakeQueryJobConfig  # type: ignore[attr-defined]
    cloud_mod.bigquery = bq_mod  # type: ignore[attr-defined]
    google_mod.cloud = cloud_mod  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "google", google_mod)
    monkeypatch.setitem(sys.modules, "google.cloud", cloud_mod)
    monkeypatch.setitem(sys.modules, "google.cloud.bigquery", bq_mod)
    return captured


# ---------------------------------------------------------------------------
# 1. Triple-quoted Python UDFs & `#` / `--` / `/* */` comment stripping
# ---------------------------------------------------------------------------


def test_triple_double_quoted_python_udf_preserves_hash_semicolons_and_parens() -> None:
    sql = '''
    # Top-level GoogleSQL comment that must be stripped
    CREATE OR REPLACE FUNCTION `my_proj.bq_ai_workshop.normalize_note`(raw STRING)
    RETURNS STRING
    LANGUAGE python
    OPTIONS (runtime_version='python-3.11')
    AS r"""
    # Python comment with ; semicolon and ( unmatched paren
    import re

    def normalize_note(raw: str) -> str:
        # Another comment: 'single quote' and "double quote";
        if not raw:
            return ""
        return re.sub(r"[;()]", " ", raw).strip()
    """;

    SELECT `my_proj.bq_ai_workshop.normalize_note`('hello; (world)');
    '''
    stmts = bq_dry_run.split_sql_statements(sql)
    assert len(stmts) == 2
    assert "# Top-level GoogleSQL comment" not in stmts[0]
    assert "# Python comment with ; semicolon and ( unmatched paren" in stmts[0]
    assert stmts[1].startswith("SELECT ")
    assert bq_dry_run.validate_sql_text(sql, "python_udf_double.sql") == []


def test_triple_single_quoted_python_udf_with_docstrings_and_quotes() -> None:
    sql = """
    CREATE OR REPLACE PROCEDURE `my_proj.bq_ai_workshop.sp_score`(tbl STRING)
    WITH CONNECTION `my_proj.us.bq_ai_conn`
    OPTIONS (engine='SPARK', runtime_version='2.2')
    LANGUAGE PYTHON AS R'''
    \"\"\"Spark job docstring with ; and ( unmatched paren.\"\"\"
    # Comment inside triple-single-quoted raw string;
    def run():
        text = "keep # hash; and 'single'"
        return text
    ''';
    """
    stmts = bq_dry_run.split_sql_statements(sql)
    assert len(stmts) == 1
    assert "# Comment inside triple-single-quoted raw string;" in stmts[0]
    assert bq_dry_run.validate_sql_text(sql, "python_udf_single.sql") == []


def test_unclosed_triple_quoted_string_is_rejected() -> None:
    sql = '''
    CREATE OR REPLACE FUNCTION `ds.broken`(x STRING)
    RETURNS STRING
    LANGUAGE python
    AS r"""
    def broken(x):
        return x
    ;
    '''
    errors = bq_dry_run.validate_sql_text(sql, "unclosed_triple.sql")
    assert any("Unclosed string or identifier quote" in e for e in errors)


def test_escaped_triple_quote_inside_triple_quoted_literal() -> None:
    sql = r'''
    SELECT """escaped \""" inside; # keep (paren""" AS body;
    SELECT 'done' AS status;
    '''
    stmts = bq_dry_run.split_sql_statements(sql)
    assert len(stmts) == 2
    assert "# keep (paren" in stmts[0]
    assert bq_dry_run.validate_sql_text(sql, "escaped_triple.sql") == []


def test_hash_comments_stripped_outside_strings_preserved_inside_strings() -> None:
    sql = """
    # standardSQL
    SELECT
      '#keep single hash' AS a,
      "#keep double hash" AS b,
      `ds.tbl` # trailing hash comment
    FROM `ds.tbl`;
    """
    stripped = bq_dry_run.strip_sql_comments(sql)
    assert "standardSQL" not in stripped
    assert "trailing hash comment" not in stripped
    assert "'#keep single hash'" in stripped
    assert '"#keep double hash"' in stripped
    assert bq_dry_run.validate_sql_text(sql, "hash_comments.sql") == []


# ---------------------------------------------------------------------------
# 2. `\r` and `\r\n` line endings & block-comment token separation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("sql", "expected"),
    [
        ("-- CR dash comment\rSELECT 1;", ["SELECT 1"]),
        ("# CR hash comment\rSELECT 1;", ["SELECT 1"]),
        ("-- CRLF dash comment\r\nSELECT 1;", ["SELECT 1"]),
        ("# CRLF hash comment\r\nSELECT 1;", ["SELECT 1"]),
        ("SELECT 1--inline\rFROM t;", ["SELECT 1\rFROM t"]),
        ("SELECT 1#inline\rFROM t;", ["SELECT 1\rFROM t"]),
        ("SELECT/*block*/1;", ["SELECT 1"]),
    ],
)
def test_cr_crlf_and_block_comments_do_not_swallow_or_merge_tokens(
    sql: str,
    expected: list[str],
) -> None:
    stmts = bq_dry_run.split_sql_statements(sql)
    assert stmts == expected
    assert bq_dry_run.validate_sql_text(sql, "line_endings.sql") == []


# ---------------------------------------------------------------------------
# 3. Compound `BEGIN ... END` blocks & GoogleSQL pipe syntax (`|>`)
# ---------------------------------------------------------------------------


def test_compound_begin_end_procedure_stays_single_statement() -> None:
    sql = """
    CREATE OR REPLACE PROCEDURE `my_proj.bq_ai_workshop.sp_retrain`(IN thresh FLOAT64)
    BEGIN
      DECLARE cnt INT64 DEFAULT 0;
      SET cnt = (SELECT CASE WHEN thresh > 0 THEN 1 ELSE 0 END);
      IF cnt > 0 THEN
        SET cnt = cnt + 1;
      END IF;
    END;

    CALL `my_proj.bq_ai_workshop.sp_retrain`(0.5);
    """
    stmts = bq_dry_run.split_sql_statements(sql)
    assert len(stmts) == 2
    assert stmts[0].startswith("CREATE OR REPLACE PROCEDURE")
    assert stmts[0].endswith("END")
    assert stmts[1].startswith("CALL ")
    assert bq_dry_run.validate_sql_text(sql, "compound_proc.sql") == []


def test_begin_transaction_splits_normally() -> None:
    sql = """
    BEGIN TRANSACTION;
    INSERT INTO `ds.t` VALUES (1);
    COMMIT TRANSACTION;
    """
    stmts = bq_dry_run.split_sql_statements(sql)
    assert len(stmts) == 3
    assert bq_dry_run.validate_sql_text(sql, "txn.sql") == []


def test_googlesql_pipe_syntax_passes_cleanly() -> None:
    sql = """
    FROM `my_proj.bq_ai_workshop.orders`
    # Filter positive revenue\r
    |> WHERE amount > 0 -- positive only\r
    |> EXTEND amount * 1.1 AS gross_amount
    |> AGGREGATE COUNT(*) AS order_cnt, SUM(gross_amount) AS total_rev GROUP BY region
    |> ORDER BY total_rev DESC
    |> LIMIT 10;
    """
    stmts = bq_dry_run.split_sql_statements(sql)
    assert len(stmts) == 1
    assert stmts[0].startswith("FROM ")
    assert "|> AGGREGATE" in stmts[0]
    assert bq_dry_run.validate_sql_text(sql, "pipe_query.sql") == []


# ---------------------------------------------------------------------------
# 4. Dynamic `RETIRED_SQL_MODELS` & static guardrails
# ---------------------------------------------------------------------------


def test_retired_sql_models_loaded_dynamically_from_retired_models_txt(tmp_path: Path) -> None:
    expected_prefixes = (
        "gemini-" + "1.0-",
        "gemini-" + "1.5-",
        "gemini-" + "2.0-",
        "gemini-" + "2.5-",
        "gemini-" + "3.6-",
        "gemini-live-" + "2.5-",
    )
    for prefix in expected_prefixes:
        assert prefix in bq_dry_run.RETIRED_SQL_MODELS
    assert all(not item.lower().startswith("display:") for item in bq_dry_run.RETIRED_SQL_MODELS)

    custom_file = tmp_path / "retired_models.txt"
    custom_file.write_text(
        "# comment\n\ncustom-legacy-\ndisplay:Custom Legacy\ncustom-legacy-\n",
        encoding="utf-8",
    )
    assert bq_dry_run._load_retired_sql_models(custom_file) == ("custom-legacy-",)


@pytest.mark.parametrize("prefix", bq_dry_run.RETIRED_SQL_MODELS)
def test_every_retired_model_prefix_is_rejected_case_insensitively(prefix: str) -> None:
    model_upper = (prefix + "flash").upper()
    sql = f"SELECT AI.GENERATE('Summarize', endpoint => '{model_upper}');"
    errors = bq_dry_run.validate_sql_text(sql, "retired.sql")
    assert any(f"Retired model `{prefix}`" in e for e in errors)


@pytest.mark.parametrize(
    "active_model",
    [
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
        "gemini-4-argon",
        "gemini-3.8-live",
        "gemini-embedding-2",
        "text-embedding-005",
        "multimodalembedding@001",
    ],
)
def test_canonical_active_models_pass(active_model: str) -> None:
    sql = f"""
    CREATE OR REPLACE MODEL `my_proj.bq_ai_workshop.m`
    REMOTE WITH CONNECTION DEFAULT
    OPTIONS (endpoint = '{active_model}');
    """
    assert bq_dry_run.validate_sql_text(sql, "active_model.sql") == []


def test_rejects_default_connection_two_arg_ai_functions_and_gql_where_exists() -> None:
    bad_default = "SELECT AI.GENERATE('hi', connection_id => 'DEFAULT');"
    errs_default = bq_dry_run.validate_sql_text(bad_default, "default_conn.sql")
    assert any("connection_id => 'DEFAULT'" in e for e in errs_default)

    bad_ai_if = "SELECT AI.IF('Is urgent?', ticket_text) FROM `ds.t`;"
    errs_ai_if = bq_dry_run.validate_sql_text(bad_ai_if, "ai_if.sql")
    assert any("2-argument AI.IF/AI.SCORE" in e for e in errs_ai_if)

    bad_ai_score = 'SELECT ai.score("Rate 1-5", t.review_body) FROM `ds.t` AS t;'
    errs_ai_score = bq_dry_run.validate_sql_text(bad_ai_score, "ai_score.sql")
    assert any("2-argument AI.IF/AI.SCORE" in e for e in errs_ai_score)

    bad_gql = "GRAPH `ds.G` MATCH (a:Account) WHERE EXISTS { MATCH (a)-[:OWNS]->(b) } RETURN a.id;"
    errs_gql = bq_dry_run.validate_sql_text(bad_gql, "bad_gql.sql")
    assert any("WHERE EXISTS {" in e for e in errs_gql)

    good_ai = """
    SELECT
      AI.IF(('Is urgent? ', ticket_text), connection_id => 'us.bq_ai_conn') AS urgent,
      AI.SCORE(('Rate severity 1-5: ', ticket_text)) AS score
    FROM `ds.t`;
    """
    assert bq_dry_run.validate_sql_text(good_ai, "good_ai.sql") == []


# ---------------------------------------------------------------------------
# 5. Placeholder rendering (`render_sql_placeholders`)
# ---------------------------------------------------------------------------


def test_render_sql_placeholders_defaults_and_overrides() -> None:
    template = """
    CREATE OR REPLACE EXTERNAL TABLE `${PROJECT_ID}.${BQ_DATASET}.docs`
    WITH CONNECTION `<PROJECT_ID>.${BQ_LOCATION}.${BQ_CONNECTION}`
    OPTIONS (
      object_metadata = 'SIMPLE',
      uris = ['gs://${GCS_BUCKET}/pdfs/*.pdf']
    );
    SELECT CAST(ARRAY<STRING>['a', 'b'] AS ARRAY<STRING>) AS tags
    FROM `<PROJECT_ID>.<BQ_DATASET>.docs`;
    """
    rendered_default = bq_dry_run.render_sql_placeholders(template, project="acme-ai-dev")
    assert "`acme-ai-dev.bq_ai_workshop.docs`" in rendered_default
    assert "`acme-ai-dev.US.bq_ai_conn`" in rendered_default
    assert "'gs://acme-ai-dev-bq-ai-workshop/pdfs/*.pdf'" in rendered_default
    assert "ARRAY<STRING>" in rendered_default
    assert "${" not in rendered_default
    assert "<PROJECT_ID>" not in rendered_default
    assert "<BQ_DATASET>" not in rendered_default

    rendered_custom = bq_dry_run.render_sql_placeholders(
        template,
        project="acme-ai-prod",
        location="EU",
        dataset="prod_ai",
        connection="eu_conn",
        bucket="acme-prod-assets",
    )
    assert "`acme-ai-prod.prod_ai.docs`" in rendered_custom
    assert "`acme-ai-prod.EU.eu_conn`" in rendered_custom
    assert "'gs://acme-prod-assets/pdfs/*.pdf'" in rendered_custom


# ---------------------------------------------------------------------------
# 6. Live BigQuery dry-run & script-scoped DDL dependency tracking
# ---------------------------------------------------------------------------


def test_dry_run_renders_placeholders_and_passes_dry_run_job_config() -> None:
    client = RecordingBQClient()
    stmts = [
        "SELECT * FROM `${PROJECT_ID}.${BQ_DATASET}.orders` WHERE uri LIKE 'gs://${GCS_BUCKET}/%'",
    ]
    errors = bq_dry_run.dry_run_sql_statements(
        stmts,
        project="demo-proj",
        location="US",
        dataset="custom_ds",
        connection="custom_conn",
        bucket="custom-bkt",
        client=client,
        label="query.sql",
    )
    assert errors == []
    assert len(client.calls) == 1
    call = client.calls[0]
    assert "`demo-proj.custom_ds.orders`" in call["query"]
    assert "gs://custom-bkt/%" in call["query"]
    assert call["location"] == "US"
    assert call["job_config"].dry_run is True
    assert call["job_config"].use_query_cache is False


def test_dry_run_skips_404_for_same_script_ddl_and_chained_ddl(
    capsys: pytest.CaptureFixture[str],
) -> None:
    def _handler(query: str, _cfg: Any, _loc: str | None) -> Any:
        if "SELECT * FROM `demo-proj.bq_ai_workshop.stage_a`" in query:
            raise FakeNotFound(
                "404 Not found: Table demo-proj:bq_ai_workshop.stage_a was not found in location US"
            )
        if "SELECT * FROM `demo-proj.bq_ai_workshop.stage_b`" in query:
            raise NamedNotFound(
                "Table `demo-proj.bq_ai_workshop.stage_b` was not found in location US"
            )
        if "ML.EVALUATE(MODEL `demo-proj.bq_ai_workshop.churn_m`)" in query:
            raise FakeNotFound(
                "404 Not found: Model demo-proj:bq_ai_workshop.churn_m was not found in location US"
            )
        if "SELECT `demo-proj.bq_ai_workshop.clean_fn`('x')" in query:
            raise FakeNotFound(
                "404 Not found: Routine demo-proj:bq_ai_workshop.clean_fn was not found"
            )
        return types.SimpleNamespace(total_bytes_processed=0)

    client = RecordingBQClient(handler=_handler)
    stmts = [
        "CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.stage_a` AS SELECT 1 AS id",
        "CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.stage_b` AS SELECT * FROM `${PROJECT_ID}.${BQ_DATASET}.stage_a`",
        "SELECT * FROM `${PROJECT_ID}.${BQ_DATASET}.stage_b`",
        "CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.churn_m` OPTIONS(model_type='LOGISTIC_REG') AS SELECT 1 AS label",
        "SELECT * FROM ML.EVALUATE(MODEL `${PROJECT_ID}.${BQ_DATASET}.churn_m`)",
        "CREATE OR REPLACE FUNCTION `${PROJECT_ID}.${BQ_DATASET}.clean_fn`(x STRING) RETURNS STRING LANGUAGE python AS r'''def f(x): return x'''",
        "SELECT `${PROJECT_ID}.${BQ_DATASET}.clean_fn`('x')",
    ]
    errors = bq_dry_run.dry_run_sql_statements(stmts, project="demo-proj", client=client, label="pipeline.sql")
    assert errors == []
    stdout = capsys.readouterr().out
    assert stdout.count("SKIP (DDL dependency):") == 4


def test_dry_run_fails_hard_on_unrelated_404_400_and_403() -> None:
    def _handler(query: str, _cfg: Any, _loc: str | None) -> Any:
        if "stage_a_extra" in query:
            raise FakeNotFound(
                "404 Not found: Table demo-proj:bq_ai_workshop.stage_a_extra was not found"
            )
        if "other-proj" in query:
            raise FakeNotFound(
                "404 Not found: Table other-proj:bq_ai_workshop.stage_a was not found"
            )
        if "SYNTAX_ERROR" in query:
            raise FakeBadRequest(
                "400 Syntax error: Unexpected identifier near stage_a"
            )
        if "FORBIDDEN_TBL" in query:
            raise FakeForbidden(
                "403 Access Denied: User does not have bigquery.jobs.create permission"
            )
        return types.SimpleNamespace(total_bytes_processed=0)

    client = RecordingBQClient(handler=_handler)
    stmts = [
        "CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.stage_a` AS SELECT 1 AS id",
        "SELECT * FROM `${PROJECT_ID}.${BQ_DATASET}.stage_a_extra`",
        "SELECT * FROM `other-proj.${BQ_DATASET}.stage_a`",
        "SELECT SYNTAX_ERROR FROM `${PROJECT_ID}.${BQ_DATASET}.stage_a`",
        "SELECT * FROM `${PROJECT_ID}.${BQ_DATASET}.FORBIDDEN_TBL`",
    ]
    errors = bq_dry_run.dry_run_sql_statements(stmts, project="demo-proj", client=client, label="failures.sql")
    assert len(errors) == 4
    assert "HTTP 404" in errors[0]
    assert "HTTP 404" in errors[1]
    assert "HTTP 400" in errors[2]
    assert "HTTP 403" in errors[3]


def test_dry_run_schema_404_does_not_mask_missing_table_in_same_schema() -> None:
    def _handler(query: str, _cfg: Any, _loc: str | None) -> Any:
        if "missing_tbl" in query:
            raise FakeNotFound(
                "404 Not found: Table demo-proj:bq_ai_workshop.missing_tbl was not found"
            )
        return types.SimpleNamespace(total_bytes_processed=0)

    client = RecordingBQClient(handler=_handler)
    stmts = [
        "CREATE SCHEMA IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}`",
        "SELECT * FROM `${PROJECT_ID}.${BQ_DATASET}.missing_tbl`",
    ]
    errors = bq_dry_run.dry_run_sql_statements(stmts, project="demo-proj", client=client, label="schema.sql")
    assert len(errors) == 1
    assert "missing_tbl" in errors[0]


def test_main_cli_live_project_dry_run_success_and_script_scope_isolation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sql_a = tmp_path / "a.sql"
    sql_a.write_text(
        """
        CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.temp_results` AS
        SELECT 1 AS id;

        FROM `${PROJECT_ID}.${BQ_DATASET}.temp_results`
        |> WHERE id > 0
        |> LIMIT 5;
        """,
        encoding="utf-8",
    )
    sql_b = tmp_path / "b.sql"
    sql_b.write_text(
        "SELECT * FROM `${PROJECT_ID}.${BQ_DATASET}.temp_results`;\n",
        encoding="utf-8",
    )

    def _handler(query: str, _cfg: Any, _loc: str | None) -> Any:
        if "FROM `demo-proj.ds1.temp_results`" in query:
            raise FakeNotFound("404 Not found: Table demo-proj:ds1.temp_results was not found")
        return types.SimpleNamespace(total_bytes_processed=0)

    recorded_clients: list[RecordingBQClient] = []

    def _make_client(_project: str | None) -> RecordingBQClient:
        c = RecordingBQClient(handler=_handler)
        recorded_clients.append(c)
        return c

    captured = _install_fake_bigquery_module(monkeypatch, _make_client)

    # Single file `a.sql`: second statement's 404 references same-script CREATE TABLE -> exit 0
    rc_ok = bq_dry_run.main(
        [
            "--project",
            "demo-proj",
            "--location",
            "EU",
            "--dataset",
            "ds1",
            "--connection",
            "conn1",
            "--bucket",
            "bkt1",
            str(sql_a),
        ]
    )
    assert rc_ok == 0
    assert captured["clients"] == ["demo-proj"]
    assert captured["job_configs"] == [{"dry_run": True, "use_query_cache": False}]
    assert recorded_clients[0].calls[0]["location"] == "EU"

    # Both `a.sql` and `b.sql`: DDL created in `a.sql` MUST NOT leak into `b.sql` -> exit 1
    rc_isolated = bq_dry_run.main(
        [
            "--project",
            "demo-proj",
            "--dataset",
            "ds1",
            str(sql_a),
            str(sql_b),
        ]
    )
    assert rc_isolated == 1


def test_main_cli_fails_hard_on_400_403_and_static_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sql_ok_static = tmp_path / "q.sql"
    sql_ok_static.write_text("SELECT 1 AS ok;\n", encoding="utf-8")

    # 400 BadRequest -> exit 1
    _install_fake_bigquery_module(
        monkeypatch,
        lambda _p: RecordingBQClient(
            handler=lambda *_args: (_ for _ in ()).throw(FakeBadRequest("400 Invalid function"))
        ),
    )
    assert bq_dry_run.main(["--project", "demo-proj", str(sql_ok_static)]) == 1

    # 403 Forbidden -> exit 1
    _install_fake_bigquery_module(
        monkeypatch,
        lambda _p: RecordingBQClient(
            handler=lambda *_args: (_ for _ in ()).throw(FakeForbidden("403 Permission denied"))
        ),
    )
    assert bq_dry_run.main(["--project", "demo-proj", str(sql_ok_static)]) == 1

    # Static error stops before calling BigQuery client
    called = False

    def _never_called(_p: str | None) -> RecordingBQClient:
        nonlocal called
        called = True
        return RecordingBQClient()

    _install_fake_bigquery_module(monkeypatch, _never_called)
    sql_bad_static = tmp_path / "bad.sql"
    sql_bad_static.write_text(
        "SELECT AI.GENERATE('hi', connection_id => 'DEFAULT');\n",
        encoding="utf-8",
    )
    assert bq_dry_run.main(["--project", "demo-proj", str(sql_bad_static)]) == 1
    assert called is False


def test_extract_created_object_identifiers_covers_all_ddl_kinds() -> None:
    cases = [
        (
            "CREATE OR REPLACE EXTERNAL TABLE `demo-proj.bq_ai_workshop.obj_docs` WITH CONNECTION `demo-proj.us.conn`",
            "demo-proj:bq_ai_workshop.obj_docs",
        ),
        (
            "CREATE TEMP TABLE scratch_scores AS SELECT 1",
            "scratch_scores",
        ),
        (
            "CREATE OR REPLACE MATERIALIZED VIEW `bq_ai_workshop.mv_sales` AS SELECT 1",
            "demo-proj:bq_ai_workshop.mv_sales",
        ),
        (
            "CREATE OR REPLACE TABLE FUNCTION `demo-proj.bq_ai_workshop.tf_top`(k INT64) AS SELECT 1",
            "demo-proj:bq_ai_workshop.tf_top",
        ),
        (
            "CREATE OR REPLACE PROCEDURE `demo-proj.bq_ai_workshop.sp_run`() BEGIN SELECT 1; END",
            "demo-proj:bq_ai_workshop.sp_run",
        ),
        (
            "CREATE VECTOR INDEX IF NOT EXISTS vec_idx ON `demo-proj.bq_ai_workshop.docs`(emb)",
            "vec_idx",
        ),
        (
            "CREATE AI INDEX IF NOT EXISTS ai_idx ON `demo-proj.bq_ai_workshop.docs`(content)",
            "ai_idx",
        ),
        (
            "CREATE SEARCH INDEX search_idx ON `demo-proj.bq_ai_workshop.docs`(ALL COLUMNS)",
            "search_idx",
        ),
    ]
    for stmt, expected_ident in cases:
        ids = bq_dry_run._extract_created_object_identifiers(
            stmt,
            project="demo-proj",
            dataset="bq_ai_workshop",
        )
        assert expected_ident in ids, f"Expected {expected_ident!r} in {ids!r} for: {stmt}"


def test_dry_run_without_client_and_without_bigquery_raises_import_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "google.cloud.bigquery", None)
    with pytest.raises(ImportError, match="google-cloud-bigquery"):
        bq_dry_run.dry_run_sql_statements(["SELECT 1"], project="demo-proj")


def test_main_cli_reports_missing_bigquery_package_cleanly(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    sql_file = tmp_path / "simple.sql"
    sql_file.write_text("SELECT 1;\n", encoding="utf-8")

    monkeypatch.setitem(sys.modules, "google.cloud.bigquery", None)
    rc = bq_dry_run.main(["--project", "demo-proj", str(sql_file)])
    assert rc == 1
    assert "google-cloud-bigquery" in capsys.readouterr().err


def test_dynamic_spec_from_file_location_import_without_sys_modules_registration() -> None:
    import importlib.util

    mod_name = "_bq_dry_run_dynamic_loader_regression"
    assert mod_name not in sys.modules
    spec = importlib.util.spec_from_file_location(mod_name, bq_dry_run.REPO_ROOT / "tools" / "bq_dry_run.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    # Intentionally do NOT register `sys.modules[mod_name]` before `exec_module`.
    spec.loader.exec_module(mod)
    cfg = mod._FallbackQueryJobConfig()
    assert cfg.dry_run is True
    assert cfg.use_query_cache is False
    assert mod.validate_sql_text("SELECT 1;", "dynamic.sql") == []


# ---------------------------------------------------------------------------
# 7. Gate 2 C1 adversarial regressions (compound blocks, 404 scoping, guardrails)
# ---------------------------------------------------------------------------


def test_compound_repeat_and_nested_begin_inside_procedural_case_split_cleanly() -> None:
    repeat_sql = """
    CREATE OR REPLACE PROCEDURE p.d.sp_repeat()
    BEGIN
      DECLARE i INT64 DEFAULT 0;
      REPEAT
        SET i = i + 1;
      UNTIL i >= 3
      END REPEAT;
      SELECT i;
    END;
    CALL p.d.sp_repeat();
    """
    repeat_stmts = bq_dry_run.split_sql_statements(repeat_sql)
    assert len(repeat_stmts) == 2
    assert repeat_stmts[0].startswith("CREATE OR REPLACE PROCEDURE")
    assert repeat_stmts[0].endswith("END")
    assert repeat_stmts[1] == "CALL p.d.sp_repeat()"
    assert bq_dry_run.validate_sql_text(repeat_sql, "repeat_proc.sql") == []

    nested_sql = """
    CREATE OR REPLACE PROCEDURE p.d.sp_nested(x INT64)
    BEGIN
      CASE x
        WHEN 1 THEN
          BEGIN
            SELECT CASE WHEN x = 1 THEN 'one' ELSE 'other' END;
          END;
      END CASE;
      SELECT 2;
    END;
    CALL p.d.sp_nested(1);
    """
    nested_stmts = bq_dry_run.split_sql_statements(nested_sql)
    assert len(nested_stmts) == 2
    assert nested_stmts[0].startswith("CREATE OR REPLACE PROCEDURE")
    assert nested_stmts[0].endswith("END")
    assert nested_stmts[1] == "CALL p.d.sp_nested(1)"
    assert bq_dry_run.validate_sql_text(nested_sql, "nested_case_begin.sql") == []


def test_dry_run_404_scoping_blocks_split_backtick_cross_project_and_keyword_temp_masking() -> None:
    # 1. Split-backtick cross-project 404 must NOT be masked by local CREATE TABLE p.d.t
    client_split = RecordingBQClient(
        handler=lambda q, _c, _l: (
            (_ for _ in ()).throw(
                FakeNotFound("404 Not found: Table `other_p`.`d.t` was not found in location US")
            )
            if "other_p" in q
            else types.SimpleNamespace(total_bytes_processed=0)
        )
    )
    errs_split = bq_dry_run.dry_run_sql_statements(
        ["CREATE TABLE p.d.t AS SELECT 1", "SELECT * FROM `other_p`.`d.t`"],
        project="p",
        client=client_split,
        label="split_backtick.sql",
    )
    assert len(errs_split) == 1
    assert "HTTP 404" in errs_split[0]

    # 2. Cross-project CREATE TABLE other_p.d.t must NOT mask local 2-part d.t
    client_cross = RecordingBQClient(
        handler=lambda q, _c, _l: (
            (_ for _ in ()).throw(
                FakeNotFound("404 Not found: Table `d.t` was not found in location US")
            )
            if q.startswith("SELECT")
            else types.SimpleNamespace(total_bytes_processed=0)
        )
    )
    errs_cross = bq_dry_run.dry_run_sql_statements(
        ["CREATE TABLE other_p.d.t AS SELECT 1", "SELECT * FROM `d.t`"],
        project="p",
        client=client_cross,
        label="cross_project.sql",
    )
    assert len(errs_cross) == 1
    assert "HTTP 404" in errs_cross[0]

    # 3. TEMP tables named `model`, `us`, `dataset` must NOT mask unrelated 404 messages
    for temp_name, err_msg in (
        ("model", "404 Not found: Model p:d.nonexistent_m was not found in location US"),
        ("us", "404 Not found: Table p:d.completely_missing was not found in location US"),
        ("dataset", "404 Not found: Dataset p:missing_ds was not found in location US"),
    ):
        client_kw = RecordingBQClient(
            handler=lambda q, _c, _l, msg=err_msg: (
                (_ for _ in ()).throw(FakeNotFound(msg))
                if q.startswith("SELECT")
                else types.SimpleNamespace(total_bytes_processed=0)
            )
        )
        errs_kw = bq_dry_run.dry_run_sql_statements(
            [f"CREATE TEMP TABLE {temp_name} AS SELECT 1", "SELECT * FROM p.d.missing"],
            project="p",
            client=client_kw,
            label=f"temp_{temp_name}.sql",
        )
        assert len(errs_kw) == 1, f"TEMP TABLE {temp_name!r} erroneously masked: {err_msg}"

    # Genuine 404 strictly referencing the TEMP table itself still skips cleanly
    client_genuine_temp = RecordingBQClient(
        handler=lambda q, _c, _l: (
            (_ for _ in ()).throw(FakeNotFound("404 Not found: Table model was not found"))
            if q.startswith("SELECT")
            else types.SimpleNamespace(total_bytes_processed=0)
        )
    )
    assert (
        bq_dry_run.dry_run_sql_statements(
            ["CREATE TEMP TABLE model AS SELECT 1", "SELECT * FROM model"],
            project="p",
            client=client_genuine_temp,
            label="genuine_temp.sql",
        )
        == []
    )

    # 4. Direct API call with leading comment before CREATE TABLE still tracks DDL dependency
    client_leading_comment = RecordingBQClient(
        handler=lambda q, _c, _l: (
            (_ for _ in ()).throw(
                FakeNotFound("404 Not found: Table p:d.t was not found in location US")
            )
            if q.startswith("SELECT")
            else types.SimpleNamespace(total_bytes_processed=0)
        )
    )
    assert (
        bq_dry_run.dry_run_sql_statements(
            ["-- leading comment\nCREATE TABLE p.d.t AS SELECT 1", "SELECT * FROM p.d.t"],
            project="p",
            client=client_leading_comment,
            label="leading_comment_ddl.sql",
        )
        == []
    )


def test_parenthesized_union_and_comment_stripped_guardrails() -> None:
    # Parenthesized set-operation and pipe queries pass cleanly
    assert bq_dry_run.validate_sql_text("(SELECT 1 AS a) UNION ALL (SELECT 2 AS a);", "union.sql") == []
    assert (
        bq_dry_run.validate_sql_text(
            "(FROM p.d.t1 |> SELECT a) UNION ALL (FROM p.d.t2 |> SELECT a);",
            "pipe_union.sql",
        )
        == []
    )
    assert bq_dry_run.validate_sql_text("((SELECT 1)) UNION ALL (SELECT 2);", "nested_union.sql") == []
    assert any(
        "Unexpected leading keyword `BOGUS`" in e
        for e in bq_dry_run.validate_sql_text("(BOGUS 1);", "bad_paren.sql")
    )

    # Comments mentioning forbidden patterns do NOT trigger false positives
    assert (
        bq_dry_run.validate_sql_text(
            "-- Never use connection_id => 'DEFAULT' in production\nSELECT AI.GENERATE('hi');",
            "comment_default.sql",
        )
        == []
    )
    assert (
        bq_dry_run.validate_sql_text(
            "-- Do not write WHERE EXISTS { in GQL\nGRAPH ds.G MATCH (a) RETURN a;",
            "comment_gql.sql",
        )
        == []
    )
    assert (
        bq_dry_run.validate_sql_text(
            "-- Avoid old 2-arg AI.IF('prompt', col)\nSELECT 1;",
            "comment_ai_if.sql",
        )
        == []
    )


@pytest.mark.parametrize(
    ("sql", "expected_substr"),
    [
        (
            "SELECT AI.GENERATE('hi', connection_id /* comment */ => 'DEFAULT');",
            "connection_id => 'DEFAULT'",
        ),
        (
            "SELECT AI.GENERATE('hi', connection_id => '''DEFAULT''');",
            "connection_id => 'DEFAULT'",
        ),
        (
            'SELECT AI.GENERATE(\'hi\', connection_id => r"""DEFAULT""");',
            "connection_id => 'DEFAULT'",
        ),
        (
            "SELECT AI.IF('Is urgent?', `ticket_text`) FROM `ds.t`;",
            "2-argument AI.IF/AI.SCORE",
        ),
        (
            "SELECT AI.IF('Is urgent?', TRIM(ticket_text)) FROM ds.t;",
            "2-argument AI.IF/AI.SCORE",
        ),
        (
            "SELECT AI.SCORE('''Rate 1-5''', review_body) FROM ds.t;",
            "2-argument AI.IF/AI.SCORE",
        ),
        (
            "SELECT AI . IF('Is urgent?', ticket_text) FROM ds.t;",
            "2-argument AI.IF/AI.SCORE",
        ),
        (
            "SELECT AI/*c*/.SCORE('Rate', review_body) FROM ds.t;",
            "2-argument AI.IF/AI.SCORE",
        ),
        (
            "GRAPH ds.G MATCH (a) WHERE   EXISTS  { MATCH (a)-[]->(b) } RETURN a;",
            "WHERE EXISTS {",
        ),
    ],
)
def test_guardrail_bypass_variants_are_rejected(sql: str, expected_substr: str) -> None:
    errors = bq_dry_run.validate_sql_text(sql, "bypass.sql")
    assert any(expected_substr in e for e in errors), f"Expected {expected_substr!r} in {errors!r}"


def test_nested_ai_if_calls_validate_in_linear_time() -> None:
    import time

    nested = "SELECT " + "AI.IF(" * 2000 + "1" + ")" * 2000 + ";"
    t0 = time.perf_counter()
    errors = bq_dry_run.validate_sql_text(nested, "nested_ai_if.sql")
    elapsed = time.perf_counter() - t0
    assert errors == []
    assert elapsed < 0.5


def test_ai_if_bracket_array_named_arg_passes_and_positional_array_fails() -> None:
    valid_sql = (
        "SELECT AI.IF(('Is urgent?', body), embeddings => [0.1, 0.2], "
        "optimization_mode => 'MINIMIZE_COST') FROM ds.t;"
    )
    assert bq_dry_run.validate_sql_text(valid_sql, "valid_array_arg.sql") == []

    bad_positional_array = "SELECT AI.IF('Is urgent?', [0.1, 0.2]) FROM ds.t;"
    errs_pos = bq_dry_run.validate_sql_text(bad_positional_array, "bad_pos_array.sql")
    assert any("2-argument AI.IF/AI.SCORE" in e for e in errs_pos)

    bad_trailing_pos = (
        "SELECT AI.IF(('Is urgent?', body), embeddings => [0.1, 0.2], extra_col) FROM ds.t;"
    )
    errs_trail = bq_dry_run.validate_sql_text(bad_trailing_pos, "bad_trail_pos.sql")
    assert any("2-argument AI.IF/AI.SCORE" in e for e in errs_trail)


def test_default_connection_with_inner_whitespace_rejected() -> None:
    for sql in (
        "SELECT AI.GENERATE('hi', connection_id => ' DEFAULT ');",
        "SELECT AI.GENERATE('hi', connection_id => '''  default  ''');",
    ):
        errors = bq_dry_run.validate_sql_text(sql, "default_ws.sql")
        assert any("connection_id => 'DEFAULT'" in e for e in errors), f"Missed: {sql}"


def test_matches_created_object_fallback_normalizes_mixed_backticks() -> None:
    created = bq_dry_run._extract_created_object_identifiers(
        "CREATE TABLE p.d.t AS SELECT 1",
        project="p",
        dataset="d",
    )
    # Non-standard 404 messages without a resource noun must NOT mask cross-project mixed-backtick refs
    assert bq_dry_run._matches_created_object("404 missing: other_p.`d.t`", created) is False
    assert bq_dry_run._matches_created_object("404 missing: `other_p`.d.t", created) is False
    assert bq_dry_run._matches_created_object("404 missing: other_p:`d.t`", created) is False
    # Matching project mixed-backtick ref still matches cleanly
    assert bq_dry_run._matches_created_object("404 missing: p.`d.t`", created) is True


def test_dry_run_skips_400_function_not_found_for_same_script_function_ddl(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    sql_file = tmp_path / "udf_solution.sql"
    sql_file.write_text(
        '''
        CREATE OR REPLACE FUNCTION `${PROJECT_ID}.${BQ_DATASET}.solution_normalize_claim`(
          policy_id STRING,
          claim_id STRING
        )
        RETURNS STRING
        LANGUAGE python
        OPTIONS (runtime_version = 'python-3.11', entry_point = 'normalize_claim')
        AS r"""
        def normalize_claim(policy_id: str, claim_id: str) -> str:
            return f"{policy_id}::{claim_id}"
        """;

        SELECT `${PROJECT_ID}.${BQ_DATASET}.solution_normalize_claim`('P1', 'C1') AS key_id;

        CREATE OR REPLACE TABLE FUNCTION `${PROJECT_ID}.${BQ_DATASET}.top_claims`(lim INT64) AS (
          SELECT 1 AS claim_id LIMIT 1
        );

        SELECT * FROM `${PROJECT_ID}.${BQ_DATASET}.top_claims`(5);
        ''',
        encoding="utf-8",
    )

    def _handler(query: str, _cfg: Any, _loc: str | None) -> Any:
        if query.startswith("SELECT `demo-proj.bq_ai_workshop.solution_normalize_claim`"):
            raise FakeBadRequest(
                "400 POST https://bigquery.mtls.googleapis.com/bigquery/v2/projects/demo-proj/jobs?prettyPrint=false: "
                "Function not found: `demo-proj.bq_ai_workshop.solution_normalize_claim` at [6:3]"
            )
        if query.startswith("SELECT * FROM `demo-proj.bq_ai_workshop.top_claims`"):
            raise FakeBadRequest(
                "400 Table-valued function not found: `demo-proj.bq_ai_workshop.top_claims` at [1:15]"
            )
        return types.SimpleNamespace(total_bytes_processed=0)

    _install_fake_bigquery_module(monkeypatch, lambda _p: RecordingBQClient(handler=_handler))
    rc = bq_dry_run.main(["--project", "demo-proj", str(sql_file)])
    assert rc == 0
    stdout = capsys.readouterr().out
    assert stdout.count("SKIP (DDL dependency):") == 2

    # Also verify colon and 2-part normalization for same-script CREATE FUNCTION
    for err_msg in (
        "400 Function not found: demo-proj:bq_ai_workshop.my_fn at [2:5]",
        "400 Function not found: bq_ai_workshop.my_fn at [2:5]",
    ):
        client = RecordingBQClient(
            handler=lambda q, _c, _l, msg=err_msg: (
                (_ for _ in ()).throw(FakeBadRequest(msg))
                if q.startswith("SELECT")
                else types.SimpleNamespace(total_bytes_processed=0)
            )
        )
        errs = bq_dry_run.dry_run_sql_statements(
            [
                "CREATE OR REPLACE FUNCTION `${PROJECT_ID}.${BQ_DATASET}.my_fn`(x STRING) RETURNS STRING AS (x)",
                "SELECT `${PROJECT_ID}.${BQ_DATASET}.my_fn`('ok')",
            ],
            project="demo-proj",
            client=client,
            label="fn_norm.sql",
        )
        assert errs == []


def test_dry_run_fails_hard_on_400_undeclared_function_table_mismatch_and_signature_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # (a) Undeclared typo function fails CLI with exit 1
    typo_file = tmp_path / "typo_fn.sql"
    typo_file.write_text(
        "SELECT `${PROJECT_ID}.${BQ_DATASET}.typo_fn`('x');\n",
        encoding="utf-8",
    )
    _install_fake_bigquery_module(
        monkeypatch,
        lambda _p: RecordingBQClient(
            handler=lambda *_a: (_ for _ in ()).throw(
                FakeBadRequest(
                    "400 POST https://bigquery.googleapis.com/bigquery/v2/projects/demo-proj/jobs: "
                    "Function not found: `demo-proj.bq_ai_workshop.typo_fn` at [1:8]"
                )
            )
        ),
    )
    assert bq_dry_run.main(["--project", "demo-proj", str(typo_file)]) == 1

    # (b) CREATE TABLE does NOT allow 400 Function not found on same name
    client_tbl = RecordingBQClient(
        handler=lambda q, _c, _l: (
            (_ for _ in ()).throw(
                FakeBadRequest("400 Function not found: `demo-proj.bq_ai_workshop.not_a_fn` at [1:8]")
            )
            if q.startswith("SELECT")
            else types.SimpleNamespace(total_bytes_processed=0)
        )
    )
    errs_tbl = bq_dry_run.dry_run_sql_statements(
        [
            "CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.not_a_fn` AS SELECT 1 AS id",
            "SELECT `${PROJECT_ID}.${BQ_DATASET}.not_a_fn`()",
        ],
        project="demo-proj",
        client=client_tbl,
        label="tbl_not_fn.sql",
    )
    assert len(errs_tbl) == 1
    assert "HTTP 400" in errs_tbl[0]

    # (c) Non-`Function not found:` 400 error (signature mismatch) on declared function STILL fails hard
    client_sig = RecordingBQClient(
        handler=lambda q, _c, _l: (
            (_ for _ in ()).throw(
                FakeBadRequest(
                    "400 No matching signature for function `demo-proj.bq_ai_workshop.my_fn` at [1:8]"
                )
            )
            if q.startswith("SELECT")
            else types.SimpleNamespace(total_bytes_processed=0)
        )
    )
    errs_sig = bq_dry_run.dry_run_sql_statements(
        [
            "CREATE OR REPLACE FUNCTION `${PROJECT_ID}.${BQ_DATASET}.my_fn`(x STRING) RETURNS STRING AS (x)",
            "SELECT `${PROJECT_ID}.${BQ_DATASET}.my_fn`(1, 2, 3)",
        ],
        project="demo-proj",
        client=client_sig,
        label="bad_sig.sql",
    )
    assert len(errs_sig) == 1
    assert "HTTP 400" in errs_sig[0]


# ---------------------------------------------------------------------------
# 8. Lakehouse 4-part P.C.N.T, ROW ACCESS POLICY, GRANT/REVOKE & catalog/region
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("stmt", "expected_ids"),
    [
        (
            "CREATE TABLE my_proj.cat.ns.tbl (id INT64)",
            {"my_proj.cat.ns.tbl", "my_proj:cat.ns.tbl", "cat.ns.tbl"},
        ),
        (
            "CREATE OR REPLACE TABLE `my-proj.cat.ns.tbl` AS SELECT 1 AS id",
            {"my-proj.cat.ns.tbl", "my-proj:cat.ns.tbl", "cat.ns.tbl"},
        ),
        (
            "CREATE TABLE IF NOT EXISTS `my-proj`.`cat`.`ns`.`tbl` (id INT64)",
            {"my-proj.cat.ns.tbl", "my-proj:cat.ns.tbl", "cat.ns.tbl"},
        ),
        (
            "CREATE TABLE `my-proj`.cat.ns.tbl AS SELECT 1 AS id",
            {"my-proj.cat.ns.tbl", "my-proj:cat.ns.tbl", "cat.ns.tbl"},
        ),
        (
            "CREATE EXTERNAL TABLE `other-proj.cat.ns.tbl` OPTIONS (format = 'ICEBERG')",
            {"other-proj.cat.ns.tbl", "other-proj:cat.ns.tbl"},
        ),
    ],
)
def test_extract_four_part_pcnt_identifiers(stmt: str, expected_ids: set[str]) -> None:
    proj = "my_proj" if "my_proj" in stmt else "my-proj"
    kind, ids = bq_dry_run._extract_created_object_kind_and_identifiers(
        stmt,
        project=proj,
        dataset="lakehouse_workshop",
    )
    assert kind == "TABLE"
    assert ids == expected_ids


@pytest.mark.parametrize(
    "stmt",
    [
        "CREATE TABLE a.b.c.d.e AS SELECT 1",
        "CREATE TABLE ab.cd.ef.gh.ij AS SELECT 1",
        "CREATE TABLE `a`.`b`.`c`.`d`.`e` AS SELECT 1",
        "CREATE TABLE `a.b.c.d.e` AS SELECT 1",
    ],
)
def test_extract_five_part_identifier_returns_empty(stmt: str) -> None:
    assert bq_dry_run._extract_created_object_kind_and_identifiers(
        stmt,
        project="a",
        dataset="b",
    ) == (None, set())


def test_dry_run_skips_404_for_four_part_table_namespace_catalog_and_rls_policy(
    capsys: pytest.CaptureFixture[str],
) -> None:
    def _handler(query: str, _cfg: Any, _loc: str | None) -> Any:
        if query.startswith("CREATE TABLE `my-proj.cat.ns.orders`"):
            raise FakeNotFound("404 Not found: Namespace my-proj.cat.ns was not found in us-central1")
        if query.startswith("SELECT * FROM `my-proj.cat.ns.orders`"):
            raise FakeNotFound("404 Not found: Table my-proj:cat.ns.orders was not found in us-central1")
        if query.startswith("DROP ROW ACCESS POLICY region_us"):
            raise FakeNotFound("404 Not found: Row access policy region_us was not found")
        return types.SimpleNamespace(total_bytes_processed=0)

    client = RecordingBQClient(handler=_handler)
    stmts = [
        "CREATE SCHEMA IF NOT EXISTS `my-proj.cat.ns`",
        "CREATE TABLE `my-proj.cat.ns.orders` (id INT64, region STRING)",
        "SELECT * FROM `my-proj.cat.ns.orders`",
        "CREATE OR REPLACE ROW ACCESS POLICY region_us ON `my-proj.cat.ns.orders` GRANT TO ('group:us@example.com') FILTER USING (region = 'US')",
        "DROP ROW ACCESS POLICY region_us ON `my-proj.cat.ns.orders`",
    ]
    errors = bq_dry_run.dry_run_sql_statements(
        stmts,
        project="my-proj",
        location="us-central1",
        dataset="lakehouse_workshop",
        client=client,
        label="pcnt.sql",
    )
    assert errors == []
    assert capsys.readouterr().out.count("SKIP (DDL dependency):") == 3

    # Verify unrelated 4-part table and cross-project 4-part table still fail hard
    def _unrelated_handler(query: str, _cfg: Any, _loc: str | None) -> Any:
        if "other_tbl" in query:
            raise FakeNotFound("404 Not found: Table my-proj:cat.ns.other_tbl was not found")
        if "other-proj" in query:
            raise FakeNotFound("404 Not found: Table other-proj:cat.ns.orders was not found")
        return types.SimpleNamespace(total_bytes_processed=0)

    errs_unrelated = bq_dry_run.dry_run_sql_statements(
        [
            "CREATE TABLE `my-proj.cat.ns.orders` (id INT64)",
            "SELECT * FROM `my-proj.cat.ns.other_tbl`",
            "SELECT * FROM `other-proj.cat.ns.orders`",
        ],
        project="my-proj",
        location="us-central1",
        client=RecordingBQClient(handler=_unrelated_handler),
        label="pcnt_fail.sql",
    )
    assert len(errs_unrelated) == 2
    assert all("HTTP 404" in e for e in errs_unrelated)

    # Verify Catalog resource noun matches in _BQ_404_RESOURCE_RE
    assert bq_dry_run._matches_created_object(
        "404 Not found: Catalog my-proj.cat was not found",
        {"my-proj.cat"},
    )


def test_row_access_policy_extraction_and_validation() -> None:
    valid_policies = [
        (
            "CREATE ROW ACCESS POLICY p_us ON `my-proj.cat.ns.orders` "
            "GRANT TO ('group:us@example.com') FILTER USING (region = 'US');",
            "p_us",
        ),
        (
            "CREATE OR REPLACE ROW ACCESS POLICY IF NOT EXISTS `p_emea` ON `my-proj.ds.orders` "
            "FILTER USING (region = 'EMEA');",
            "p_emea",
        ),
    ]
    for sql, expected_name in valid_policies:
        assert bq_dry_run.validate_sql_text(sql, "rls.sql") == []
        kind, ids = bq_dry_run._extract_created_object_kind_and_identifiers(
            sql,
            project="my-proj",
            dataset="ds",
        )
        assert kind == "ROW ACCESS POLICY"
        assert ids == {expected_name}

    invalid_policies = [
        "CREATE ROW ACCESS POLICY p_no_on FILTER USING (region = 'US');",
        "CREATE OR REPLACE ROW ACCESS POLICY p_no_filter ON `my-proj.ds.orders` GRANT TO ('user:a@example.com');",
        "CREATE ROW ACCESS POLICY p_spoof 'ON my_tbl FILTER USING (TRUE)';",
        "CREATE ROW ACCESS POLICY p_reversed FILTER USING (TRUE) ON `my-proj.ds.orders`;",
    ]
    for sql in invalid_policies:
        errs = bq_dry_run.validate_sql_text(sql, "bad_rls.sql")
        assert any("Invalid CREATE ROW ACCESS POLICY statement" in e for e in errs), (
            f"Expected RLS error for: {sql}, got {errs!r}"
        )


def test_grant_and_revoke_validation_positive_and_negative() -> None:
    valid_dcl = """
    GRANT `roles/bigquery.dataViewer`
      ON TABLE `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.medallion.gold_orders`
      TO "group:analysts@example.com";
    GRANT `roles/bigquery.dataViewer`, `roles/bigquery.metadataViewer`
      ON SCHEMA `${PROJECT_ID}.${BQ_DATASET}`
      TO "user:alice@example.com";
    REVOKE `roles/bigquery.dataViewer`
      ON TABLE `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.medallion.gold_orders`
      FROM "group:contractors@example.com";
    REVOKE ALL PRIVILEGES
      ON EXTERNAL TABLE `${PROJECT_ID}.${BQ_DATASET}.ext_events`
      FROM "user:bob@example.com";
    """
    assert bq_dry_run.validate_sql_text(valid_dcl, "dcl.sql") == []

    bad_grants = [
        "GRANT `roles/bigquery.dataViewer` TO 'user:a@example.com';",
        "GRANT `roles/bigquery.dataViewer` ON TABLE `p.d.t`;",
        "GRANT 'roles/bigquery.dataViewer ON TABLE t TO user:a@example.com';",
        "GRANT `roles/bigquery.dataViewer` TO 'user:a@example.com' ON TABLE `p.d.t`;",
    ]
    for sql in bad_grants:
        errs = bq_dry_run.validate_sql_text(sql, "bad_grant.sql")
        assert any("Invalid GRANT statement" in e for e in errs), f"Missed: {sql}"

    bad_revokes = [
        "REVOKE `roles/bigquery.dataViewer` FROM 'user:a@example.com';",
        "REVOKE `roles/bigquery.dataViewer` ON SCHEMA `p.d`;",
        "REVOKE 'roles/bigquery.dataViewer ON SCHEMA p.d FROM user:a@example.com';",
        "REVOKE `roles/bigquery.dataViewer` FROM 'user:a@example.com' ON SCHEMA `p.d`;",
    ]
    for sql in bad_revokes:
        errs = bq_dry_run.validate_sql_text(sql, "bad_revoke.sql")
        assert any("Invalid REVOKE statement" in e for e in errs), f"Missed: {sql}"


def test_render_sql_placeholders_and_cli_catalog_and_region(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tmpl = (
        "SELECT * FROM `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.medallion.orders` "
        "WHERE reg = '${BQ_REGION}' AND alt_cat = '<LAKEHOUSE_CATALOG>' AND alt_reg = '<BQ_REGION>';"
    )
    rendered_fallback = bq_dry_run.render_sql_placeholders(tmpl, project="acme-dev", location="EU")
    assert "`acme-dev.lakehouse_catalog.medallion.orders`" in rendered_fallback
    assert "reg = 'EU'" in rendered_fallback
    assert "alt_cat = 'lakehouse_catalog'" in rendered_fallback
    assert "alt_reg = 'EU'" in rendered_fallback

    rendered_explicit = bq_dry_run.render_sql_placeholders(
        tmpl,
        project="acme-prod",
        location="US",
        catalog="prod_iceberg_cat",
        region="us-central1",
    )
    assert "`acme-prod.prod_iceberg_cat.medallion.orders`" in rendered_explicit
    assert "reg = 'us-central1'" in rendered_explicit
    assert "alt_cat = 'prod_iceberg_cat'" in rendered_explicit
    assert "alt_reg = 'us-central1'" in rendered_explicit

    # Verify CLI --catalog and --region thread into dry_run_sql_statements
    sql_file = tmp_path / "lakehouse.sql"
    sql_file.write_text(tmpl + "\n", encoding="utf-8")
    clients: list[RecordingBQClient] = []

    def _factory(_proj: str | None) -> RecordingBQClient:
        c = RecordingBQClient()
        clients.append(c)
        return c

    _install_fake_bigquery_module(monkeypatch, _factory)
    rc = bq_dry_run.main(
        [
            "--project",
            "acme-prod",
            "--location",
            "us-central1",
            "--catalog",
            "cli_catalog",
            "--region",
            "us-central1",
            str(sql_file),
        ]
    )
    assert rc == 0
    assert len(clients) == 1
    assert "`acme-prod.cli_catalog.medallion.orders`" in clients[0].calls[0]["query"]
    assert "reg = 'us-central1'" in clients[0].calls[0]["query"]


def test_render_sql_placeholders_and_cli_iceberg_namespace(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tmpl = (
        "SELECT * FROM `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.orders` "
        "WHERE ns = '<ICEBERG_NAMESPACE>';"
    )
    rendered_default = bq_dry_run.render_sql_placeholders(tmpl, project="acme-dev")
    assert "`acme-dev.lakehouse_catalog.medallion.orders`" in rendered_default
    assert "ns = 'medallion'" in rendered_default
    assert "${ICEBERG_NAMESPACE}" not in rendered_default
    assert "<ICEBERG_NAMESPACE>" not in rendered_default

    rendered_custom = bq_dry_run.render_sql_placeholders(
        tmpl,
        project="acme-prod",
        catalog="prod_cat",
        iceberg_namespace="gold_ns",
    )
    assert "`acme-prod.prod_cat.gold_ns.orders`" in rendered_custom
    assert "ns = 'gold_ns'" in rendered_custom

    sql_file = tmp_path / "iceberg_ns.sql"
    sql_file.write_text(tmpl + "\n", encoding="utf-8")
    clients: list[RecordingBQClient] = []

    def _factory(_proj: str | None) -> RecordingBQClient:
        c = RecordingBQClient()
        clients.append(c)
        return c

    _install_fake_bigquery_module(monkeypatch, _factory)
    rc = bq_dry_run.main(
        [
            "--project",
            "acme-prod",
            "--location",
            "us-central1",
            "--catalog",
            "cli_cat",
            "--iceberg-namespace",
            "silver_ns",
            str(sql_file),
        ]
    )
    assert rc == 0
    assert len(clients) == 1
    assert "`acme-prod.cli_cat.silver_ns.orders`" in clients[0].calls[0]["query"]
    assert "ns = 'silver_ns'" in clients[0].calls[0]["query"]


def test_ddl_identifier_edge_cases_and_parenthesized_rls() -> None:
    for invalid_stmt in (
        "CREATE TABLE a.b.c.d.1tbl AS SELECT 1",
        "CREATE TABLE `a..b.c` AS SELECT 1",
        "CREATE TABLE `a.b.c.d.` AS SELECT 1",
        "CREATE TABLE `.a.b` AS SELECT 1",
        "CREATE TABLE my-proj.cat.ns.tbl AS SELECT 1",
        "CREATE TABLE `my-proj:cat:ns.tbl` AS SELECT 1",
        "CREATE TABLE `my-proj.cat:ns.tbl` AS SELECT 1",
        "CREATE TABLE `my-proj:a.b.c.d` AS SELECT 1",
    ):
        assert bq_dry_run._extract_created_object_kind_and_identifiers(
            invalid_stmt,
            project="my-proj",
            dataset="ds",
        ) == (None, set()), f"Should reject malformed identifier: {invalid_stmt}"

    # Legacy single project colon normalizes cleanly without fabricating double-colon identifiers
    kind, ids = bq_dry_run._extract_created_object_kind_and_identifiers(
        "CREATE TABLE `my-proj:cat.ns.tbl` AS SELECT 1",
        project="my-proj",
        dataset="ds",
    )
    assert kind == "TABLE"
    assert ids == {"my-proj.cat.ns.tbl", "my-proj:cat.ns.tbl", "cat.ns.tbl"}

    # Parenthesized invalid CREATE ROW ACCESS POLICY is caught by structural guard
    errs = bq_dry_run.validate_sql_text("(CREATE ROW ACCESS POLICY p);", "paren_rls.sql")
    assert any("Invalid CREATE ROW ACCESS POLICY statement" in e for e in errs)


load_tests = make_unittest_loader(__file__)
