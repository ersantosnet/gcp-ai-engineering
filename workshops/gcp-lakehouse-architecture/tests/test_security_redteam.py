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
"""Offline security red-team regression tests for `lakehouse_lab` and Studio (:8092)."""

from __future__ import annotations

import time
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from google.api_core.exceptions import NotFound
from google.cloud import dlp_v2
from lakehouse_lab.catalog_ops import validate_table_rule_path
from lakehouse_lab.config import LakehouseConfig
from lakehouse_lab.safety import screen_text_dlp_then_model_armor, serialize_for_screening
from lakehouse_lab.sanitizer import sanitize_dict, sanitize_text
from lakehouse_lab.schemas import validate_allowed_gcs_uri, validate_safe_table_fqn_syntax
from lakehouse_lab.sql_guard import (
    detect_cross_location_join,
    has_cte_shadowing,
    is_readonly_sql,
    validate_sql_guardrails,
)
from lakehouse_lab.sql_runner import execute_query_guarded
from studio.app import create_app
from studio.data_provider import StudioDataProvider


class RecordingArmorSpy:
    """Spy recording Model Armor prompt calls and returning a clean verdict."""

    def __init__(self, response: Any | None = None) -> None:
        self.calls: list[Any] = []
        self._response = response

    def sanitize_user_prompt(self, request: Any) -> Any:
        self.calls.append(request)
        if self._response is not None:
            return self._response
        return SimpleNamespace(
            sanitization_result=SimpleNamespace(
                invocation_result="SUCCESS",
                filter_match_state="NO_MATCH_FOUND",
            )
        )


class ScriptedDlpSpy:
    """Spy invoking a deterministic handler for Cloud DLP v2 `deidentify_content`."""

    def __init__(self, handler: Any) -> None:
        self._handler = handler
        self.calls = 0

    def deidentify_content(self, request: Any) -> Any:
        self.calls += 1
        return self._handler(request, self.calls)


class RecordingCatalogSpy:
    """Spy recording Knowledge Catalog `get_entry` calls."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def get_entry(self, name: str) -> dict[str, str]:
        self.calls.append(name)
        return {"name": name, "entry_type": "bigquery-table"}


class EncodedSecretHttpSpy:
    """Spy returning URL-encoded project ID and token strings in Iceberg `/v1/config` JSON."""

    def __init__(self, project_id: str, encoded_token: str) -> None:
        self._project_id = project_id
        self._encoded_token = encoded_token

    def get(self, *_args: Any, **_kwargs: Any) -> Any:
        enc_proj = self._project_id.replace("-", "%2D")
        return SimpleNamespace(
            status_code=200,
            json=lambda: {
                "defaults": {
                    "enc_proj": f"projects%2F{enc_proj}",
                    "enc_tok": self._encoded_token,
                },
                "overrides": {},
            },
        )


# ---------------------------------------------------------------------------
# BLOCKER-1: sql_guard `_SQL_TOKEN_RE` O(2^N) ReDoS & backslash-newline desync
# ---------------------------------------------------------------------------


def test_sql_guard_backslash_newline_and_eof_linear_time() -> None:
    """Regression: `_SQL_TOKEN_RE` must not exponentially backtrack on `\\` + `\\n` or EOF."""
    for label, small_sql, large_sql in (
        ("sq_bs_nl", "SELECT '" + "a" * 20 + "\\\n'", "SELECT '" + "a" * 100_000 + "\\\n'"),
        ("sq_bs_eof", "SELECT '" + "a" * 20 + "\\", "SELECT '" + "a" * 100_000 + "\\"),
        ("tsq_bs_nl", "SELECT '''" + "a" * 20 + "\\\n'''", "SELECT '''" + "a" * 100_000 + "\\\n'''"),
        ("bq_bs_nl", "SELECT `" + "a" * 20 + "\\\n`", "SELECT `" + "a" * 100_000 + "\\\n`"),
    ):
        t0 = time.perf_counter()
        validate_sql_guardrails(small_sql, readonly=True)
        small_ms = (time.perf_counter() - t0) * 1000.0
        assert small_ms < 25.0, f"{label} small payload took {small_ms:.1f}ms (exponential ReDoS)"

        t1 = time.perf_counter()
        validate_sql_guardrails(large_sql, readonly=True)
        large_ms = (time.perf_counter() - t1) * 1000.0
        assert large_ms < 150.0, f"{label} 100KB payload took {large_ms:.1f}ms"


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 'a\\\n'; DROP TABLE x; --'",
        'SELECT "a\\\n"; DROP TABLE x; --"',
        "SELECT '''a\\\n'''; DROP TABLE x; --'''",
        'SELECT """a\\\n"""; DROP TABLE x; --"""',
        "SELECT r'a\\\n'; DROP TABLE x; --'",
        "SELECT r'''a\\\n'''; DROP TABLE x; --'''",
        "SELECT rb'a\\\n'; DROP TABLE x; --'",
        "SELECT 'abc\\",
    ],
)
def test_sql_guard_backslash_newline_quote_desync_cannot_bypass_readonly(sql: str) -> None:
    """Regression: backslash-newline and trailing backslash must not desync literal masking."""
    res = validate_sql_guardrails(sql, readonly=True)
    assert res.ok is False
    assert is_readonly_sql(sql) is False


# ---------------------------------------------------------------------------
# BLOCKER-2: safety.py DLP empty/malformed/error responses fail open
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "handler",
    [
        lambda _r, _c: {},
        lambda _r, _c: None,
        lambda _r, _c: SimpleNamespace(),
        lambda _r, _c: SimpleNamespace(item=None),
        lambda _r, _c: SimpleNamespace(item=SimpleNamespace(value=None)),
        lambda _r, _c: dlp_v2.DeidentifyContentResponse(),
        lambda _r, c: (_ for _ in ()).throw(NotFound("missing")) if c == 1 else {},
        lambda r, _c: SimpleNamespace(
            item=SimpleNamespace(value=r.item.value),
            overview=SimpleNamespace(
                transformation_summaries=[
                    SimpleNamespace(results=[SimpleNamespace(count=1, code="ERROR")])
                ]
            ),
        ),
        lambda r, _c: SimpleNamespace(
            item=SimpleNamespace(value=r.item.value),
            overview=SimpleNamespace(
                transformation_summaries=[
                    SimpleNamespace(results=[SimpleNamespace(count=1, code=2)])
                ]
            ),
        ),
    ],
)
def test_safety_dlp_empty_malformed_or_error_response_fails_closed(handler: Any) -> None:
    """Regression: anomalous Cloud DLP responses must fail closed before calling Model Armor."""
    cfg = LakehouseConfig(project_id="acme-lakehouse-prod")
    pii = "Customer alice@acme.example.com SSN 123-45-6789"
    armor = RecordingArmorSpy()
    verdict = screen_text_dlp_then_model_armor(
        pii,
        cfg,
        dlp_client=ScriptedDlpSpy(handler),
        armor_client=armor,
        direction="prompt",
    )
    assert armor.calls == []
    assert verdict.allowed is False
    assert verdict.stage == "error"
    assert verdict.model_armor_verdict == "UNAVAILABLE"
    assert verdict.sanitized_payload is None
    assert "123-45-6789" not in verdict.redacted_text
    assert "alice@acme.example.com" not in verdict.redacted_text


def test_studio_live_tab4_and_tab5_do_not_leak_pii_on_empty_dlp() -> None:
    """Regression: Studio LIVE Tab 4 and Tab 5 must not echo raw PII when DLP returns `{}`."""
    cfg = LakehouseConfig(project_id="acme-lakehouse-prod")
    armor = RecordingArmorSpy()
    provider = StudioDataProvider(
        offline=False,
        config=cfg,
        dataplex_client=RecordingCatalogSpy(),
        dlp_client=ScriptedDlpSpy(lambda _r, _c: {}),
        armor_client=armor,
    )
    client = TestClient(create_app(offline=False, provider=provider), raise_server_exceptions=False)

    r4 = client.post(
        "/api/tab4/governance-inspector",
        json={
            "domain": "retail-sales",
            "table_fqn": "acme-lakehouse-prod.lakehouse_workshop.gold_orders",
            "sample_pii_text": "SSN is 123-45-6789",
        },
    )
    assert "123-45-6789" not in r4.text

    r5 = client.post(
        "/api/tab5/ai-safety-ops",
        json={"question": "Lookup SSN 123-45-6789"},
    )
    assert armor.calls == []
    assert "123-45-6789" not in r5.text


def test_safety_dlp_invalid_summary_counts_rejected() -> None:
    """Regression: negative, bool, and 5,000-digit DLP summary counts must fail safely."""
    cfg = LakehouseConfig(project_id="acme-lakehouse-prod")
    for bad_count in (-5, True, "9" * 5000):
        armor = RecordingArmorSpy()
        resp = SimpleNamespace(
            item=SimpleNamespace(value="[REDACTED]"),
            overview=SimpleNamespace(
                transformation_summaries=[
                    SimpleNamespace(results=[SimpleNamespace(count=bad_count)])
                ]
            ),
        )
        verdict = screen_text_dlp_then_model_armor(
            "secret",
            cfg,
            dlp_client=ScriptedDlpSpy(lambda _r, _c, r=resp: r),
            armor_client=armor,
        )
        assert verdict.allowed is False
        assert verdict.stage == "error"
        assert armor.calls == []


# ---------------------------------------------------------------------------
# MAJOR-4: Model Armor nested `filter_results` ignored when top-level clean
# ---------------------------------------------------------------------------


def test_safety_model_armor_nested_filter_results_fail_closed() -> None:
    """Regression: nested Model Armor filter match or skipped execution must not allow traffic."""
    cfg = LakehouseConfig(project_id="acme-lakehouse-prod")
    clean_dlp = ScriptedDlpSpy(
        lambda r, _c: SimpleNamespace(
            item=SimpleNamespace(value=r.item.value),
            overview=SimpleNamespace(transformation_summaries=[]),
        )
    )

    nested_match = SimpleNamespace(
        sanitization_result=SimpleNamespace(
            invocation_result="SUCCESS",
            filter_match_state="NO_MATCH_FOUND",
            filter_results={
                "pi_and_jailbreak": SimpleNamespace(
                    pi_and_jailbreak_filter_result=SimpleNamespace(
                        execution_state="EXECUTION_SUCCESS",
                        match_state="MATCH_FOUND",
                    )
                )
            },
        )
    )
    v_match = screen_text_dlp_then_model_armor(
        "hello",
        cfg,
        dlp_client=clean_dlp,
        armor_client=RecordingArmorSpy(nested_match),
    )
    assert v_match.allowed is False
    assert v_match.model_armor_verdict == "MATCH_FOUND"

    nested_skipped = SimpleNamespace(
        sanitization_result=SimpleNamespace(
            invocation_result="SUCCESS",
            filter_match_state="NO_MATCH_FOUND",
            filter_results={
                "pi_and_jailbreak": SimpleNamespace(
                    pi_and_jailbreak_filter_result=SimpleNamespace(
                        execution_state="EXECUTION_SKIPPED",
                        match_state="NO_MATCH_FOUND",
                    )
                )
            },
        )
    )
    v_skip = screen_text_dlp_then_model_armor(
        "hello",
        cfg,
        dlp_client=clean_dlp,
        armor_client=RecordingArmorSpy(nested_skipped),
    )
    assert v_skip.allowed is False
    assert v_skip.model_armor_verdict == "UNAVAILABLE"


# ---------------------------------------------------------------------------
# MAJOR-1: GCS URI & FQN Unicode dots, leading/trailing CRLF, nested encoding
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "uri",
    [
        "gs://lakehouse-public-data/\u2024\u2024/secret",
        "gs://lakehouse-public-data/\uff0e\uff0e/secret",
        "gs://lakehouse-public-data/\u3002\u3002/secret",
        "gs://lakehouse-public-data/\uff61\uff61/secret",
        "gs://lakehouse-public-data/%ef%bc%8e%ef%bc%8e/secret",
        "gs://lakehouse-public-data/%e2%80%a4%e2%80%a4/secret",
        "gs://lakehouse-public-data/a\uff3cb",
        "gs://lakehouse-public-data/a/%c0%ae%c0%ae/b",
        "gs://lakehouse-public-data/a\r\n",
        "\r\ngs://lakehouse-public-data/a",
        "gs://lakehouse-public-data/a%0d%0aX-Injected:1",
        "gs://lakehouse-public-data/a b",
        "gs://lakehouse-public-data/%25252e%25252e/secret",
        "gs://lakehouse-public-data/%25252525252e%25252525252e/secret",
        "gs://lakehouse-public-data/" + "%" + "25" * 9 + "2e" + "%" + "25" * 9 + "2e/secret",
    ],
)
def test_gcs_uri_rejects_unicode_homoglyphs_crlf_and_nested_encoding(uri: str) -> None:
    """Regression: both `schemas.validate_allowed_gcs_uri` and Studio HTTP must return 422."""
    with pytest.raises(ValueError):
        validate_allowed_gcs_uri(uri)

    client = TestClient(create_app(offline=True))
    resp = client.post(
        "/api/tab2/storage-benchmarker",
        json={
            "formats": ["iceberg_rest"],
            "table_size_tb": 1.0,
            "update_pct": 5.0,
            "file_count": 100,
            "gcs_uri": uri,
        },
    )
    assert resp.status_code == 422


def test_fqn_and_table_rule_reject_trailing_crlf_and_deep_encoding() -> None:
    """Regression: CRLF must be checked before `.strip()`, and table rules must decode >2 passes."""
    with pytest.raises(ValueError):
        validate_safe_table_fqn_syntax("acme_prod.ds.tbl\r\n")

    cat_spy = RecordingCatalogSpy()
    provider = StudioDataProvider(
        offline=False,
        config=LakehouseConfig(project_id="acme-lakehouse-prod"),
        dataplex_client=cat_spy,
    )
    client = TestClient(create_app(offline=False, provider=provider))
    resp = client.post(
        "/api/tab4/governance-inspector",
        json={"domain": "retail-sales", "table_fqn": "acme_prod.ds.tbl\r\n"},
    )
    assert resp.status_code == 422
    assert cat_spy.calls == []

    for bad_loc in (
        "gs://bkt/ns/%25252e%25252e/other/tbl",
        "gs://bkt/ns/\uff0e\uff0e/other/tbl",
        "gs://bkt/ns/tbl\r\n",
    ):
        ok, _ = validate_table_rule_path("bkt/ns", bad_loc)
        assert ok is False


# ---------------------------------------------------------------------------
# MAJOR-2: sanitizer.py cycles, PEM O(N^2) ReDoS, and URL-encoded secrets
# ---------------------------------------------------------------------------


def test_sanitizer_handles_cycles_and_pem_headers_in_linear_time() -> None:
    """Regression: `sanitize_dict` must survive cycles and `sanitize_text` must avoid PEM O(N^2)."""
    tok = "ya" + "29.CyclicSecretToken1234567890"
    cyclic_dict: dict[str, Any] = {"tok": tok}
    cyclic_dict["self"] = cyclic_dict
    cleaned_dict = sanitize_dict(cyclic_dict, project_id="acme-secret-prod")
    assert "CyclicSecretToken" not in repr(cleaned_dict)

    cyclic_list: list[Any] = [tok]
    cyclic_list.append(cyclic_list)
    cleaned_list = sanitize_dict(cyclic_list, project_id="acme-secret-prod")
    assert "CyclicSecretToken" not in repr(cleaned_list)

    pem_1k = "-----BEGIN PRIVATE KEY-----" * 1000
    t0 = time.perf_counter()
    sanitize_text(pem_1k)
    dt_1k_ms = (time.perf_counter() - t0) * 1000.0
    assert dt_1k_ms < 50.0, f"1k unclosed PEM headers took {dt_1k_ms:.1f}ms (quadratic ReDoS)"

    pem_5k = "-----BEGIN PRIVATE KEY-----" * 5000
    t1 = time.perf_counter()
    sanitize_text(pem_5k)
    dt_5k_ms = (time.perf_counter() - t1) * 1000.0
    assert dt_5k_ms < 150.0, f"5k unclosed PEM headers took {dt_5k_ms:.1f}ms"


def test_sanitizer_and_studio_redact_url_encoded_secrets_and_projects() -> None:
    """Regression: URL-encoded tokens, API keys, Bearer headers, emails, and project IDs redact."""
    pid = "secret-corp-proj-9999"
    enc_oauth = "ya" + "29%2ESuperSecretOAuthToken9876543210"
    enc_key = "AI" + "za%5FSuperSecretApiKey9876543210"
    cases = [
        ("projects%2Fsecret%2Dcorp%2Dproj%2D9999/datasets/d", pid, "corp%2Dproj%2D9999"),
        ("projects%252Fsecret-corp-proj-9999/datasets/d", None, "secret-corp-proj-9999"),
        ("projects%252F123456789012/locations/us-central1", None, "123456789012"),
        (f"tok={enc_oauth}", None, "SuperSecretOAuthToken"),
        (f"key={enc_key}", None, "SuperSecretApiKey"),
        ("auth=Bearer%20eyJhbGciOiJSUzI1NiJ9.SuperSecretJwtPayload", None, "SuperSecretJwtPayload"),
        ("auth=Bearer+eyJhbGciOiJSUzI1NiJ9.SuperSecretJwtPayload", None, "SuperSecretJwtPayload"),
        ("email=alice.smith%40acme.example.com", None, "alice.smith"),
    ]
    for raw, project_arg, needle in cases:
        out = sanitize_text(raw, project_id=project_arg)
        assert needle not in out, f"Leaked {needle!r} in {out!r}"

    provider = StudioDataProvider(
        offline=False,
        config=LakehouseConfig(project_id=pid),
        http_session=EncodedSecretHttpSpy(pid, enc_oauth),
    )
    client = TestClient(create_app(offline=False, provider=provider))
    resp = client.post(
        "/api/tab2/storage-benchmarker",
        json={
            "formats": ["iceberg_rest"],
            "table_size_tb": 1.0,
            "update_pct": 5.0,
            "file_count": 10,
            "probe_public_catalog": True,
        },
    )
    assert resp.status_code == 200
    assert "SuperSecretOAuthToken" not in resp.text
    assert "corp%2Dproj%2D9999" not in resp.text


# ---------------------------------------------------------------------------
# MAJOR-3: 4,300-digit int formatting, JSON ints, @param, retired WS, DDL, backticks
# ---------------------------------------------------------------------------


def test_oversized_4300_digit_ints_never_raise_cpython_str_limit_error() -> None:
    """Regression: oversized ints must not trigger CPython 4,300-digit string-conversion crash."""
    huge_neg = -(10**4300)
    huge_pos = 10**4300

    res = validate_sql_guardrails("SELECT 1", max_bytes_billed=huge_neg)
    assert res.ok is False

    for fn in (
        lambda: LakehouseConfig(max_bytes_billed=huge_neg),
        lambda: LakehouseConfig(studio_port=huge_pos),
        lambda: execute_query_guarded("SELECT 1", LakehouseConfig(), max_bytes_billed=huge_neg),
    ):
        with pytest.raises(ValueError) as exc_info:
            fn()
        assert "4300" not in str(exc_info.value)

    serialized = serialize_for_screening({"n": huge_pos})
    assert isinstance(serialized, str)


def test_sql_guard_json_ints_param_targets_retired_ws_ddl_and_backtick_spoof() -> None:
    """Regression: cover JSON 4,300-digit ints, @param targets, retired WS, DDL, backtick spoof."""
    big = "9" * 4300
    for sql in (
        f"SELECT PARSE_JSON('[{big}]')",
        f"SELECT PARSE_JSON('{big}')",
        f"""SELECT PARSE_JSON('{{"x-1": {big}}}')""",
    ):
        r = validate_sql_guardrails(sql, readonly=True)
        assert any(v.code == "EXCESSIVE_INT_LITERAL" for v in r.violations), sql[:40]

    for sql in (
        "SELECT * FROM `p.d.@t`",
        "SELECT * FROM p.d.@t",
        "SELECT * FROM p.d.t, @tbl",
    ):
        r = validate_sql_guardrails(sql, readonly=True)
        assert any(v.code == "PARAM_IDENTIFIER_INJECTION" for v in r.violations), sql

    for needle in (
        "Gemini  " + "2.5",
        "Gemini\t" + "2.5",
        "Gemini\n" + "2.5",
        "Gemini /* c */ " + "2.5",
    ):
        r = validate_sql_guardrails(f"SELECT '{needle}'" if "/*" not in needle else f"SELECT {needle}", readonly=True)
        assert any(v.code == "RETIRED_MODEL" for v in r.violations), repr(needle)

    for sql in ("EXECUTE IMMEDIATE 'DROP TABLE p.d.t'", "CALL p.d.drop_table()"):
        r = validate_sql_guardrails(sql, readonly=False, allow_ddl=False)
        assert r.ok is False, sql

    for sql in (
        "GRANT `ON TO` `p.d.t`",
        "REVOKE `ON FROM` `p.d.t`",
        "CREATE ROW ACCESS POLICY `ON` `FILTER USING (`",
    ):
        r = validate_sql_guardrails(sql, readonly=False, allow_ddl=True)
        assert r.ok is False, sql


# ---------------------------------------------------------------------------
# Wave-2 Regressions: single-pass nested FROM, PROJECT_NUMBER, encoded PAT, trailing `/`
# ---------------------------------------------------------------------------


def test_sql_guard_nested_from_linear_time_and_semantics() -> None:
    """Regression: `_extract_from_join_idents` stays O(N) on 2,000 nested `FROM`s and accurate."""
    nested_xloc = "SELECT * FROM " + "(SELECT 1 FROM " * 2000 + "t" + ")" * 2000
    t0 = time.perf_counter()
    res_xloc = validate_sql_guardrails(nested_xloc, readonly=True, expected_location="us-central1")
    dt_xloc_ms = (time.perf_counter() - t0) * 1000.0
    assert res_xloc.ok is True
    assert dt_xloc_ms < 200.0, f"n=2000 nested FROM took {dt_xloc_ms:.1f}ms (expected O(N))"

    nested_param = "SELECT * FROM " + "(SELECT 1 FROM " * 2000 + "@t" + ")" * 2000
    t1 = time.perf_counter()
    res_param = validate_sql_guardrails(nested_param, readonly=True)
    dt_param_ms = (time.perf_counter() - t1) * 1000.0
    assert any(v.code == "PARAM_IDENTIFIER_INJECTION" for v in res_param.violations)
    assert dt_param_ms < 200.0, f"n=2000 nested FROM @t took {dt_param_ms:.1f}ms (expected O(N))"

    # Semantic corner cases for per-depth FROM/JOIN state stacks
    cross_nested = (
        "SELECT * FROM ("
        "SELECT id FROM `lakehouse-public-data.tpc_ds_1g.store_sales` WHERE id > 0"
        ") AS pub, `my-proj.custom_cat.ns.orders` AS reg"
    )
    assert detect_cross_location_join(cross_nested, writable_location="us-central1")

    join_nested = (
        "SELECT * FROM `lakehouse-public-data.tpc_ds_1g.store_sales` a "
        "JOIN (SELECT id FROM `my-proj.custom_cat.ns.orders` WHERE id > 0) b ON a.id = b.id"
    )
    assert detect_cross_location_join(join_nested, writable_location="us-central1")

    assert has_cte_shadowing(
        "WITH b AS (SELECT 1) SELECT * FROM (SELECT * FROM p.d.a WHERE x = 1) AS s, p.d.b"
    ) == ["b"]

    unnest_ok = validate_sql_guardrails(
        "SELECT EXTRACT(DAY FROM ts), @keep FROM UNNEST(@arr) AS x",
        readonly=True,
    )
    assert unnest_ok.ok is True

    unnest_comma_param = validate_sql_guardrails(
        "SELECT * FROM UNNEST(@arr) AS x, @tbl",
        readonly=True,
    )
    assert any(v.code == "PARAM_IDENTIFIER_INJECTION" for v in unnest_comma_param.violations)


def test_sanitizer_preserves_project_number_placeholder_and_redacts_slugs() -> None:
    """Regression: `PROJECT_NUMBER` placeholder must not be rewritten to `my-project-id_NUMBER`."""
    digits = "123456" + "789012"
    plain_path = "projects" + "/" + digits + "/locations/us-central1"
    upper_path = "PROJECTS" + "/" + digits + "/locations/us-central1"
    enc_path = "projects%2F" + digits + "/locations/us-central1"

    assert sanitize_text(plain_path) == "projects/PROJECT_NUMBER/locations/us-central1"
    assert sanitize_text(upper_path) == "projects/PROJECT_NUMBER/locations/us-central1"
    assert sanitize_text(enc_path) == "projects%2FPROJECT_NUMBER/locations/us-central1"
    assert (
        sanitize_text("projects/PROJECT_NUMBER/locations/us-central1")
        == "projects/PROJECT_NUMBER/locations/us-central1"
    )
    assert (
        sanitize_text("projects%2FPROJECT_NUMBER/locations/us-central1")
        == "projects%2FPROJECT_NUMBER/locations/us-central1"
    )

    assert (
        sanitize_text("projects/acme-real-prod/locations/us-central1")
        == "projects/my-project-id/locations/us-central1"
    )
    assert (
        sanitize_text("projects%2Facme%2Dreal%2Dprod/locations/us-central1")
        == "projects%2Fmy-project-id/locations/us-central1"
    )


def test_sanitizer_redacts_url_encoded_github_pats() -> None:
    """Regression: percent-encoded underscores in GitHub PATs are redacted cleanly in O(N)."""
    suffix = "A1B2C3D4E5" * 3
    for token in (
        "gh" + "p%5F" + suffix,
        "gh" + "p%255F" + suffix,
        "gh" + "o%5f" + suffix,
        "github" + "%5Fpat%5F" + suffix,
    ):
        out = sanitize_text(f"token={token}")
        assert suffix not in out, f"Leaked encoded GitHub PAT in {out!r}"
        assert "[REDACTED_TOKEN]" in out


def test_studio_tabs_accept_single_trailing_slash_and_reject_double_or_traversal() -> None:
    """Regression: Studio Tabs 2/4/5 allow `.../tpc_ds_1g/` (200) and reject `//` or `/../` (422)."""
    client = TestClient(create_app(offline=True))
    valid_uri = "gs://lakehouse-public-data/tpc_ds_1g/"
    bad_uris = (
        "gs://lakehouse-public-data/tpc_ds_1g//",
        "gs://lakehouse-public-data/tpc_ds_1g/../",
        "gs://lakehouse-public-data/tpc_ds_1g/%2e/",
    )
    endpoints: tuple[tuple[str, dict[str, Any]], ...] = (
        (
            "/api/tab2/storage-benchmarker",
            {
                "formats": ["iceberg_rest"],
                "table_size_tb": 1.0,
                "update_pct": 5.0,
                "file_count": 100,
            },
        ),
        (
            "/api/tab4/governance-inspector",
            {
                "domain": "retail-sales",
                "table_fqn": "acme-lakehouse-prod.lakehouse_workshop.gold_orders",
            },
        ),
        (
            "/api/tab5/ai-safety-ops",
            {
                "question": "Show top 5 gold orders by region",
            },
        ),
    )

    for path, base_body in endpoints:
        ok_resp = client.post(path, json={**base_body, "gcs_uri": valid_uri})
        assert ok_resp.status_code == 200, f"{path} rejected valid trailing slash: {ok_resp.text}"
        for bad_uri in bad_uris:
            bad_resp = client.post(path, json={**base_body, "gcs_uri": bad_uri})
            assert bad_resp.status_code == 422, f"{path} accepted {bad_uri!r}"
