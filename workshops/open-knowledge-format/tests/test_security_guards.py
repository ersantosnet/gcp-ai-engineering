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
"""Adversarial security guardrail tests covering PLAN_GATE controls F-01 through F-08."""

from __future__ import annotations

import json
import re
import secrets
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from google.cloud import modelarmor_v1
from okf_lab import (
    attestation,
    catalog_bridge,
    config,
    migration,
    parser,
    paths,
    safety,
    sanitizer,
    validator,
    viewer,
    web_fetcher,
)
from pydantic import BaseModel

from tests.fakes import (
    FakeBigQueryClient,
    FakeDnsResolver,
    FakeHttpxTransport,
    FakeModelArmorClient,
    NonceDlpSpy,
)

WORKSHOP_ROOT = Path(__file__).resolve().parent.parent
ACME_V03 = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
OSSIE_DIR = WORKSHOP_ROOT / "data" / "ossie_model_sample"

NATIVE_DIALOG_RE = re.compile(
    r"(?<![A-Za-z0-9_$.])(?:(?:window|globalThis|top|self)\.)?(?:alert|confirm|prompt)\s*\("
)
UNSAFE_DOM_RE = re.compile(
    r"(?:\.(?:innerHTML|outerHTML)\b|\b(?:document\.write|insertAdjacentHTML|eval)\s*\()"
)


# =============================================================================
# F-03: YAML 1.2 Parser Caps, Path Traversal & Superseded Cycle Guards
# =============================================================================


def test_f03_yaml_caps_bombs_tags_and_100kb_redos_speed(tmp_path: Path) -> None:
    bundle = tmp_path / "b"
    bundle.mkdir()

    # > 1 MiB file rejected BEFORE full read
    oversize_file = bundle / "huge.md"
    oversize_file.write_bytes(b"x" * (parser.MAX_FILE_BYTES + 1))
    with pytest.raises(parser.OkfParseError) as exc_file:
        parser.parse_okf_file(bundle, oversize_file)
    assert exc_file.value.code == "FILE_TOO_LARGE"

    # > 64 KB frontmatter & 100 KB adversarial YAML rejected in < 0.5s
    t0 = time.perf_counter()
    huge_fm = "---\ntype: Metric\npad: '" + ("a" * 105_000) + "'\n---\n# Huge\n"
    with pytest.raises(parser.OkfParseError) as exc_fm:
        parser.parse_okf_text(huge_fm, path=bundle / "fm.md", bundle_root=bundle)
    assert (time.perf_counter() - t0) < 0.5
    assert exc_fm.value.code == "FRONTMATTER_TOO_LARGE"

    # Duplicate key, custom tag, alias bomb, depth > 16, node cap > 2000, 4500-digit int
    with pytest.raises(parser.OkfParseError) as exc_dup:
        parser.parse_okf_text(
            "---\ntype: Metric\ntitle: First\ntitle: Second\n---\n# Dup\n",
            path=bundle / "dup.md",
            bundle_root=bundle,
        )
    assert exc_dup.value.code == "DUPLICATE_KEY"

    with pytest.raises(parser.OkfParseError) as exc_tag:
        parser.parse_okf_text(
            "---\ntype: !!python/object/apply:os.system ['id']\n---\n# Tag\n",
            path=bundle / "tag.md",
            bundle_root=bundle,
        )
    assert exc_tag.value.code == "YAML_TAG_FORBIDDEN"

    with pytest.raises(parser.OkfParseError) as exc_alias:
        parser.parse_okf_text(
            "---\na: &a ['lol', 'lol']\nb: [*a, *a, *a]\n---\n# Alias\n",
            path=bundle / "alias.md",
            bundle_root=bundle,
        )
    assert exc_alias.value.code == "YAML_ALIAS_FORBIDDEN"

    deep_yaml = (
        "---\na:\n"
        + "".join("  " * i + f"k{i}:\n" for i in range(1, 19))
        + "  " * 19
        + "v: 1\n---\n# Deep\n"
    )
    with pytest.raises(parser.OkfParseError) as exc_depth:
        parser.parse_okf_text(deep_yaml, path=bundle / "deep.md", bundle_root=bundle)
    assert exc_depth.value.code == "YAML_DEPTH_EXCEEDED"

    many_nodes = "---\ntype: Metric\nitems:\n" + "".join(f"  - i{i}\n" for i in range(2100)) + "---\n# Many\n"
    with pytest.raises(parser.OkfParseError):
        parser.parse_okf_text(many_nodes, path=bundle / "nodes.md", bundle_root=bundle)

    int_dos = f"---\ntype: Metric\nval: {'9' * 4500}\n---\n# IntDoS\n"
    with pytest.raises(parser.OkfParseError):
        parser.parse_okf_text(int_dos, path=bundle / "intdos.md", bundle_root=bundle)


def test_f03_path_confinement_symlinks_dot_segments_and_superseded_cycles(tmp_path: Path) -> None:
    bundle = tmp_path / "bundle"
    evil = tmp_path / "bundle-evil"
    (bundle / "metrics").mkdir(parents=True)
    evil.mkdir()
    src = bundle / "metrics" / "gm.md"
    src.write_text("---\ntype: Metric\n---\n# GM\n", encoding="utf-8")
    secret = evil / "secret.md"
    secret.write_text("secret", encoding="utf-8")

    # Sibling prefix bypass, .. traversal, escaping symlink, hidden dot-segments
    with pytest.raises(paths.PathSecurityError):
        paths.ensure_within_bundle(bundle, secret)
    with pytest.raises(paths.PathSecurityError):
        paths.ensure_within_bundle(bundle, bundle / ".." / "bundle-evil" / "secret.md")
    with pytest.raises(paths.PathSecurityError):
        paths.ensure_within_bundle(bundle, bundle / ".env")
    with pytest.raises(paths.PathSecurityError):
        paths.ensure_within_bundle(bundle, bundle / ".git" / "HEAD")
    with pytest.raises(paths.PathSecurityError):
        paths.ensure_within_bundle(bundle, bundle / "metrics" / ".hidden.md")

    sym = bundle / "metrics" / "escape_sym.md"
    sym.symlink_to(secret)
    with pytest.raises(paths.PathSecurityError):
        paths.ensure_within_bundle(bundle, sym)

    for bad_link in (
        "https://example.com/doc",
        "http://example.com/doc",
        "javascript:void(0)",
        "data:text/html,abc",
        "file:///etc/passwd",
        "vbscript:x",
        "../../bundle-evil/secret.md",
        "../.git/config",
    ):
        with pytest.raises(paths.PathSecurityError):
            paths.resolve_okf_link(bundle, src, bad_link)

    # Superseded chain cycle, max_hops overflow, and .. escape
    with pytest.raises(paths.SupersededCycleError):
        paths.resolve_superseded_chain(
            {
                "metrics/a": {"status": "deprecated", "superseded_by": "b.md"},
                "metrics/b": {"status": "deprecated", "superseded_by": "a.md"},
            },
            "metrics/a",
        )
    long_chain = {
        f"metrics/n{i}": {"status": "deprecated", "superseded_by": f"n{i + 1}.md"}
        for i in range(6)
    }
    long_chain["metrics/n6"] = {"status": "stable"}
    with pytest.raises(paths.SupersededCycleError):
        paths.resolve_superseded_chain(long_chain, "metrics/n0", max_hops=3)

    with pytest.raises(paths.PathSecurityError):
        paths.resolve_superseded_chain(
            {"metrics/a": {"status": "deprecated", "superseded_by": "../../etc/passwd"}},
            "metrics/a",
        )


# =============================================================================
# F-06: O(n) SQL Smuggling, ReDoS, FQN, Runtime & Ossie Guards
# =============================================================================


def test_f06_sql_smuggling_redos_backticked_info_schema_and_fqns() -> None:
    valid_sql = (
        "WITH base AS (SELECT order_id, '''ok;not_stmt''' AS note, \"\"\"triple\"\"\" AS lbl "
        "FROM `acme-prod.okf_workshop.orders` # hash comment\n"
        "WHERE dt = @start_date -- dash comment\n) "
        "/* block comment */ SELECT order_id FROM base;"
    )
    canon = attestation.canonicalize_googlesql(valid_sql)
    assert canon[0] == "WITH" and "@start_date" in canon

    fqns = attestation.extract_sql_table_fqns(valid_sql)
    assert "acme-prod.okf_workshop.orders" in fqns

    blocked_queries = (
        "INSERT INTO okf_workshop.orders VALUES (1)",
        "UPDATE okf_workshop.orders SET x = 1 WHERE TRUE",
        "DELETE FROM okf_workshop.orders WHERE TRUE",
        "DROP TABLE okf_workshop.orders",
        "TRUNCATE TABLE okf_workshop.orders",
        "MERGE okf_workshop.orders t USING s ON t.id = s.id WHEN MATCHED THEN DELETE",
        "CREATE TABLE okf_workshop.x (a INT64)",
        "ALTER TABLE okf_workshop.orders ADD COLUMN x INT64",
        "GRANT `roles/bigquery.dataViewer` ON TABLE okf_workshop.orders TO 'user:a@example.com'",
        "CALL okf_workshop.my_proc()",
        "EXECUTE IMMEDIATE 'SELECT 1'",
        "EXPORT DATA OPTIONS(uri='gs://b/*.csv') AS SELECT 1",
        "SELECT 1; DROP TABLE okf_workshop.orders",
        "SELECT 1 -- comment\rDROP TABLE okf_workshop.orders",
        "SELECT 1 # comment\n; DELETE FROM okf_workshop.orders",
        "SELECT 1 /* c */; DELETE FROM okf_workshop.orders",
        "SELECT * FROM okf_workshop.INFORMATION_SCHEMA.TABLES",
        "SELECT * FROM `acme-prod.okf_workshop.INFORMATION_SCHEMA.TABLES`",
        "SELECT * FROM `acme-prod`.`okf_workshop`.`INFORMATION_SCHEMA`.`COLUMNS`",
        "SELECT '''unclosed",
        'SELECT """unclosed',
        "SELECT /* unclosed comment",
    )
    for bad in blocked_queries:
        with pytest.raises(attestation.SqlGuardError):
            attestation.canonicalize_googlesql(bad)

    # 100 KB adversarial SQL ReDoS check (< 0.5s)
    adv_sql = ("/* " + ("z" * 90) + " */ SELECT 'a' FROM t -- c\n") * 1100
    assert len(adv_sql.encode("utf-8")) > 100_000
    t0 = time.perf_counter()
    with pytest.raises(attestation.SqlGuardError):
        attestation.tokenize_googlesql(adv_sql)
    assert (time.perf_counter() - t0) < 0.5

    assert attestation.validate_bq_identifier("acme-prod-01", kind="project") == "acme-prod-01"
    assert attestation.validate_bq_identifier("orders_v1", kind="table") == "orders_v1"
    with pytest.raises(attestation.SqlGuardError):
        attestation.validate_bq_identifier("bad-table-hyphen", kind="table")
    with pytest.raises(attestation.SqlGuardError):
        attestation.check_fqn_allowed("other-proj.ds.tbl", ("acme-prod",))
    with pytest.raises(attestation.SqlGuardError):
        attestation.check_fqn_allowed("acme-prod.ds.INFORMATION_SCHEMA.JOBS", ("acme-prod",))


def test_f06_inspect_only_runtime_and_ossie_constant_time_hash(tmp_path: Path) -> None:
    cfg = config.load_config(
        environ={"GOOGLE_CLOUD_PROJECT": "acme-prod"},
        env_path=tmp_path / ".env",
    )
    bq = FakeBigQueryClient(project=cfg.project_id)

    for inspect_runtime in ("python", "postgres"):
        doc = parser.parse_okf_text(
            f"---\ntype: Attested Computation\nruntime: {inspect_runtime}\nattester: local\n---\n"
            f"## Computation\n\n```{inspect_runtime}\nSELECT 1\n```\n",
            path=tmp_path / f"comp_{inspect_runtime}.md",
            bundle_root=tmp_path,
        )
        with pytest.raises(attestation.AttestationError):
            attestation.execute_attested_bq(doc, tmp_path, {}, cfg, bq_client=bq, dry_run=False)

    # Client error in get_job fails closed
    comp_doc = parser.parse_okf_file(ACME_V03, ACME_V03 / "computations" / "gross-margin-period.md")
    failing_bq = FakeBigQueryClient(project=cfg.project_id, raise_on_get_job=RuntimeError("BQ outage"))
    verdict = attestation.attest_sql_equality(
        comp_doc,
        ACME_V03,
        {"job_id": "fake-job-1", "parameters": {}, "result": []},
        bq_client=failing_bq,
        expected_project=cfg.project_id,
    )
    assert verdict.ok is False

    # Ossie constant-time SHA-256 hash verification
    model_path = OSSIE_DIR / "acme_retail.ossie.yaml"
    ossie_doc = parser.parse_okf_file(OSSIE_DIR, OSSIE_DIR / "gross-margin-ossie.md")
    expected_digest = str(ossie_doc.frontmatter["semantic_model_version"])
    ok_match, computed = attestation.verify_ossie_model_hash(model_path, expected_digest)
    assert ok_match is True and computed == expected_digest
    bad_match, _ = attestation.verify_ossie_model_hash(model_path, "sha256:" + ("f" * 64))
    assert bad_match is False
    assert "compare_digest" in (WORKSHOP_ROOT / "okf_lab" / "attestation.py").read_text(encoding="utf-8")


# =============================================================================
# F-02: SSRF, CGNAT, IPv6 Unwrapping, IP Pinning, Redirect & Stream Caps
# =============================================================================


def test_f02_ssrf_cgnat_ipv6_pinning_redirects_and_stream_truncation() -> None:
    for blocked in (
        "169.254.169.254",
        "127.0.0.1",
        "10.1.2.3",
        "172.16.5.5",
        "192.168.0.1",
        "100.64.0.1",
        "100.127.255.254",
        "::1",
        "::ffff:169.254.169.254",
        "::ffff:100.64.0.1",
        "2002:a9fe:a9fe::1",
        "2001:0000:4136:e378:8000:63bf:5601:5601",
    ):
        with pytest.raises(web_fetcher.SsrfBlockedError):
            web_fetcher.validate_ip_is_global(blocked)

    dns = FakeDnsResolver(
        {
            "docs.example.com": ["93.184.216.34"],
            "meta.internal.example": ["169.254.169.254"],
            "cgnat.internal.example": ["100.64.0.1"],
        }
    )
    transport = FakeHttpxTransport(
        routes={
            "https://docs.example.com/okf/spec": "<html><body><a href='/okf/faq'>FAQ</a></body></html>",
            "https://docs.example.com/r0": {"status_code": 302, "location": "https://docs.example.com/r1"},
            "https://docs.example.com/r1": {"status_code": 302, "location": "https://docs.example.com/r2"},
            "https://docs.example.com/r2": {"status_code": 302, "location": "https://docs.example.com/r3"},
            "https://docs.example.com/r3": {"status_code": 302, "location": "https://docs.example.com/r4"},
            "https://docs.example.com/r4": "too deep",
            "https://docs.example.com/redir-cgnat": {
                "status_code": 302,
                "location": "https://cgnat.internal.example/secret",
            },
            "https://docs.example.com/big": {"chunks": [b"B" * 1024 for _ in range(70)]},
        }
    )

    page = web_fetcher.fetch_url_safe(
        "https://docs.example.com/okf/spec",
        allowed_hosts=("docs.example.com",),
        allowed_path_prefixes=("/okf/",),
        denied_path_substrings=("admin",),
        resolver=dns,
        transport=transport,
    )
    assert page.resolved_ip == "93.184.216.34" and page.truncated is False
    assert transport.requests[-1][0] == "93.184.216.34"
    assert transport.requests[-1][1] == "docs.example.com"
    assert transport.requests[-1][2] in ("docs.example.com", b"docs.example.com")

    # Denied path substring, wrong path prefix, CGNAT redirect
    with pytest.raises(web_fetcher.SsrfBlockedError):
        web_fetcher.fetch_url_safe(
            "https://docs.example.com/okf/admin-panel",
            allowed_hosts=("docs.example.com",),
            denied_path_substrings=("admin",),
            resolver=dns,
            transport=transport,
        )
    with pytest.raises(web_fetcher.SsrfBlockedError):
        web_fetcher.fetch_url_safe(
            "https://docs.example.com/redir-cgnat",
            allowed_hosts=("docs.example.com", "cgnat.internal.example"),
            resolver=dns,
            transport=transport,
        )

    # > 3 redirects raises FetchLimitError
    with pytest.raises(web_fetcher.FetchLimitError):
        web_fetcher.fetch_url_safe(
            "https://docs.example.com/r0",
            allowed_hosts=("docs.example.com",),
            resolver=dns,
            transport=transport,
        )

    # > 40 KB streaming truncation vs strict_size=True
    trunc = web_fetcher.fetch_url_safe(
        "https://docs.example.com/big",
        allowed_hosts=("docs.example.com",),
        strict_size=False,
        resolver=dns,
        transport=transport,
    )
    assert trunc.truncated is True and trunc.bytes_read == web_fetcher.MAX_RESPONSE_BYTES
    assert transport.streams[-1].bytes_yielded < 70 * 1024

    with pytest.raises(web_fetcher.FetchLimitError):
        web_fetcher.fetch_url_safe(
            "https://docs.example.com/big",
            allowed_hosts=("docs.example.com",),
            strict_size=True,
            resolver=dns,
            transport=transport,
        )


# =============================================================================
# F-05: Viewer XSS Breakout, URI Allowlist & Safe DOM
# =============================================================================


def test_f05_viewer_xss_breakout_uri_allowlist_and_zero_unsafe_dom(tmp_path: Path) -> None:
    for unsafe_uri in (
        "javascript:void(0)",
        "data:text/html,<svg>",
        "vbscript:x",
        "file:///etc/passwd",
        "http://example.com/x",
        "//evil.example/x",
        "../outside.md",
    ):
        assert viewer.is_safe_viewer_href(unsafe_uri) is False
    assert viewer.is_safe_viewer_href("https://okf.md/spec") is True
    assert viewer.is_safe_viewer_href("metrics/gross-margin.md") is True

    esc = viewer.escape_json_for_html_script(
        {"t": "</script><img src=x onerror=xssProbe()>&\u2028\u2029"}
    )
    assert "</script>" not in esc and "<" not in esc and ">" not in esc and "&" not in esc
    assert "\u2028" not in esc and "\u2029" not in esc

    # Real bundle HTML has zero unsafe DOM, zero native dialogs, zero CDN
    clean_html = viewer.render_viz_html(ACME_V03)
    assert "default-src 'none'" in clean_html
    assert UNSAFE_DOM_RE.search(clean_html) is None
    assert NATIVE_DIALOG_RE.search(clean_html) is None
    assert not re.search(r"""<(?:script|link)\b[^>]+(?:src|href)\s*=\s*["']https?://""", clean_html, re.IGNORECASE)

    # Synthetic XSS bundle neutralizes breakout & strips javascript: links
    bdir = tmp_path / "xss"
    bdir.mkdir()
    (bdir / "index.md").write_text("---\nokf_version: '0.3'\ntitle: Root\n---\n", encoding="utf-8")
    (bdir / "bad.md").write_text(
        "---\ntype: Metric\ntitle: '</script><svg onload=xssProbe()>'\n---\n[x](javascript:void(0))\n",
        encoding="utf-8",
    )
    xss_html = viewer.render_viz_html(bdir)
    assert "</script><svg" not in xss_html
    assert "javascript:void(0)" not in xss_html


# =============================================================================
# F-08: Bulk Import Empty-File & Unconfirmed FULL Wipe Guard
# =============================================================================


def test_f08_metadata_import_wipe_and_size_guards() -> None:
    with pytest.raises(ValueError):
        catalog_bridge.build_metadata_import_job_spec(
            [], entry_group_id="okf-retail-v03", allowed_entry_groups=("okf-retail-v03",)
        )
    with pytest.raises(ValueError):
        catalog_bridge.build_metadata_import_job_spec(
            ["https://not-gcs/file.jsonl"],
            entry_group_id="okf-retail-v03",
            allowed_entry_groups=("okf-retail-v03",),
        )
    with pytest.raises(ValueError):
        catalog_bridge.build_metadata_import_job_spec(
            ["gs://b/empty.jsonl"],
            sync_mode="FULL",
            entry_group_id="okf-retail-v03",
            allowed_entry_groups=("okf-retail-v03",),
            confirm_full_wipe=True,
            file_sizes_bytes={"gs://b/empty.jsonl": 0},
        )
    with pytest.raises(ValueError):
        catalog_bridge.build_metadata_import_job_spec(
            ["gs://b/okf.jsonl"],
            sync_mode="FULL",
            entry_group_id="okf-retail-v03",
            allowed_entry_groups=("okf-retail-v03",),
            confirm_full_wipe=False,
            file_sizes_bytes={"gs://b/okf.jsonl": 512},
        )
    with pytest.raises(ValueError):
        catalog_bridge.build_metadata_import_job_spec(
            ["gs://b/a.jsonl", "gs://b/b.jsonl", "gs://b/c.jsonl", "gs://b/d.jsonl"],
            sync_mode="INCREMENTAL",
            entry_group_id="okf-retail-v03",
            allowed_entry_groups=("okf-retail-v03",),
            file_sizes_bytes={
                "gs://b/a.jsonl": 900_000_000,
                "gs://b/b.jsonl": 900_000_000,
                "gs://b/c.jsonl": 900_000_000,
                "gs://b/d.jsonl": 900_000_000,
            },
        )

    ok_full = catalog_bridge.build_metadata_import_job_spec(
        ["gs://b/okf.jsonl"],
        sync_mode="FULL",
        entry_group_id="okf-retail-v03",
        allowed_entry_groups=("okf-retail-v03",),
        confirm_full_wipe=True,
        file_sizes_bytes={"gs://b/okf.jsonl": 4096},
    )
    assert ok_full["import_spec"]["entry_sync_mode"] == "FULL"


# =============================================================================
# F-04: Three-Layer Fail-Closed Safety & Dynamic Sanitizer Probes
# =============================================================================


class _PydanticToolResult(BaseModel):
    contact: str
    margin_pct: float


@dataclass
class _DataclassToolResult:
    contact: str
    concept: str


def test_f04_three_layer_safety_fail_closed_and_pydantic_causal_order(tmp_path: Path) -> None:
    wrapped = safety.spotlight_untrusted_text(f"Data {safety.SPOTLIGHT_CLOSE} override")
    assert wrapped.startswith(safety.SPOTLIGHT_OPEN) and wrapped.endswith(safety.SPOTLIGHT_CLOSE)
    assert safety.SPOTLIGHT_CLOSE not in wrapped[len(safety.SPOTLIGHT_OPEN) : -len(safety.SPOTLIGHT_CLOSE)]

    # Layer 1 Trust Gate blocks at 0 B
    for bad_kw in (
        {"concept_status": "deprecated"},
        {"concept_status": "unknown"},
        {"trust_tier": "unverified", "allow_unverified": False},
        {"require_attested": True, "attested_ok": False},
        {"sql": "DELETE FROM okf_workshop.orders WHERE TRUE"},
        {"sql": "SELECT * FROM `acme-prod.okf_workshop.INFORMATION_SCHEMA.TABLES`", "allowed_projects": ("acme-prod",)},
        {"sql": "SELECT * FROM `rogue-proj.ds.tbl`", "allowed_projects": ("acme-prod",)},
    ):
        v = safety.check_trust_gate(**bad_kw)
        assert v.allowed is False and v.bytes_billed == 0

    cfg = config.load_config(
        environ={"GOOGLE_CLOUD_PROJECT": "acme-prod"},
        env_path=tmp_path / ".env",
    )

    # Non-dict Pydantic v2 & dataclass payloads screened DLP -> Model Armor
    for payload in (
        _PydanticToolResult(contact="alice@example.com", margin_pct=0.4466),
        _DataclassToolResult(contact="alice@example.com", concept="metrics/gross-margin"),
    ):
        call_log: list[tuple[int, str, str]] = []
        ctr = [0]
        dlp_spy = NonceDlpSpy(call_log, ctr, secrets.token_hex(4))
        ma_spy = FakeModelArmorClient(call_log, ctr, modelarmor_v1.FilterMatchState.NO_MATCH_FOUND)
        verdict = safety.screen_text_dlp_then_model_armor(
            payload, cfg, direction="response", dlp_client=dlp_spy, ma_client=ma_spy
        )
        assert verdict.allowed is True
        assert [step for _, step, _ in call_log] == ["dlp", "model_armor"]
        assert call_log[0][0] < call_log[1][0]
        assert dlp_spy.nonce_token in call_log[1][2] and "alice@example.com" not in call_log[1][2]

    # Fail-closed on MATCH_FOUND, FAILURE, PARTIAL, missing sanitization_result, TimeoutError, DLP error
    for ma_bad, dlp_bad in (
        (
            FakeModelArmorClient([], [0], modelarmor_v1.FilterMatchState.MATCH_FOUND),
            NonceDlpSpy([], [0], "n1"),
        ),
        (
            FakeModelArmorClient(
                [], [0], modelarmor_v1.FilterMatchState.NO_MATCH_FOUND, modelarmor_v1.InvocationResult.FAILURE
            ),
            NonceDlpSpy([], [0], "n2"),
        ),
        (
            FakeModelArmorClient(
                [], [0], modelarmor_v1.FilterMatchState.NO_MATCH_FOUND, modelarmor_v1.InvocationResult.PARTIAL
            ),
            NonceDlpSpy([], [0], "n3"),
        ),
        (
            FakeModelArmorClient([], [0], omit_sanitization_result=True),
            NonceDlpSpy([], [0], "n4"),
        ),
        (
            FakeModelArmorClient([], [0], raise_exc=TimeoutError("REP timeout")),
            NonceDlpSpy([], [0], "n5"),
        ),
        (
            FakeModelArmorClient([], [0]),
            NonceDlpSpy([], [0], "n6", raise_exc=RuntimeError("DLP error")),
        ),
    ):
        res = safety.screen_text_dlp_then_model_armor(
            "Prompt with alice@example.com", cfg, direction="prompt", dlp_client=dlp_bad, ma_client=ma_bad
        )
        assert res.allowed is False


def test_sanitizer_dynamic_secret_and_workstation_redaction(tmp_path: Path) -> None:
    synth_proj = "acme-" + "okf-" + "sec01"
    synth_oauth = "ya29" + ".synthetic_test_token_1234567890"
    synth_api = "AIza" + "SySyntheticApiKey123456789012345"
    synth_corp = "user@" + "goo" + "gle.com"
    synth_overlay = "battle" + "-" + "overlays"
    synth_ws = "/" + "usr/" + "local/" + "google/home/dev/repo"
    synth_pnum = "projects/" + "123456789012"

    raw = (
        f"{synth_proj} Bearer {synth_oauth} {synth_api} {synth_corp} "
        f"/var/{synth_overlay}/x {synth_ws} {synth_pnum}/locations/us"
    )
    cleaned = sanitizer.sanitize_text(raw, project_id=synth_proj)
    for secret_str in (synth_proj, synth_oauth, synth_api, synth_corp, synth_overlay, synth_ws, synth_pnum):
        assert secret_str not in cleaned

    nb_file = tmp_path / "sample.ipynb"
    nb_file.write_text(
        json.dumps(
            {
                "nbformat": 4,
                "nbformat_minor": 5,
                "metadata": {},
                "cells": [
                    {
                        "id": "c1",
                        "cell_type": "code",
                        "execution_count": 1,
                        "metadata": {},
                        "source": ["print(1)\n"],
                        "outputs": [
                            {"output_type": "stream", "name": "stdout", "text": [f"{synth_oauth} {synth_corp}\n"]}
                        ],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    assert sanitizer.sanitize_notebook_file(nb_file, project_id=synth_proj) >= 1
    disk = nb_file.read_text(encoding="utf-8")
    assert synth_oauth not in disk and synth_corp not in disk


# =============================================================================
# Adversarial Security & Boundary Regression Tests (Gate 2)
# =============================================================================


@dataclass
class _CyclicDataclassPayload:
    contact: str
    child: Any = None


class _CyclicPydanticPayload(BaseModel):
    contact: str
    child: _CyclicPydanticPayload | None = None


class _DeepPydanticNode(BaseModel):
    label: str
    child: _DeepPydanticNode | None = None


def test_f06_raw_string_escaped_quote_sql_smuggling_blocked() -> None:
    """GoogleSQL raw strings treat \\' and \\\" as escaped closing delimiters (prevent lexer differential)."""
    # Even trailing backslashes terminate a raw string validly.
    valid_canon = attestation.canonicalize_googlesql("SELECT r'ok\\\\'")
    assert valid_canon[0] == "SELECT"

    smuggling_payloads = (
        "SELECT r'x\\'",
        "SELECT r'x\\' , ' ; DROP TABLE okf_workshop.orders -- '",
        'SELECT r"x\\" , " ; DROP TABLE okf_workshop.orders -- "',
        "SELECT r'''x\\''' , ''' ; DROP TABLE okf_workshop.orders -- '''",
        'SELECT R"""x\\""" , """ ; DROP TABLE okf_workshop.orders -- """',
        "SELECT rb'x\\' , ' ; DROP TABLE okf_workshop.orders -- '",
        "SELECT R'x\\' , ' UNION ALL SELECT table_name FROM `proj.ds.INFORMATION_SCHEMA.TABLES` -- '",
    )
    for bad_sql in smuggling_payloads:
        with pytest.raises(attestation.SqlGuardError):
            attestation.canonicalize_googlesql(bad_sql)
        verdict = safety.check_trust_gate(sql=bad_sql, allowed_projects=("acme-prod",))
        assert verdict.allowed is False and verdict.bytes_billed == 0


def test_f06_backticked_escape_sequence_information_schema_blocked() -> None:
    """Backticked GoogleSQL identifiers decode string escapes; block obfuscated INFORMATION_SCHEMA."""
    obfuscated_queries = (
        r"SELECT * FROM `proj.dataset.\x49NFORMATION_SCHEMA.TABLES`",
        r"SELECT * FROM `proj.dataset.\u0049NFORMATION_SCHEMA.TABLES`",
        r"SELECT * FROM `proj.dataset.\U00000049NFORMATION_SCHEMA.TABLES`",
        r"SELECT * FROM `proj.dataset.\111NFORMATION_SCHEMA.TABLES`",
    )
    for bad_sql in obfuscated_queries:
        with pytest.raises(attestation.SqlGuardError):
            attestation.canonicalize_googlesql(bad_sql)
        verdict = safety.check_trust_gate(sql=bad_sql)
        assert verdict.allowed is False and verdict.bytes_billed == 0


def test_f06_comma_join_and_tvf_cross_project_fqn_blocked() -> None:
    """Comma cross-joins, subquery comma-joins, and TVF TABLE/MODEL args must enforce allowed_projects."""
    cross_project_queries = (
        "SELECT * FROM okf_workshop.orders, rogueproj1.secret_ds.secret_table",
        "SELECT * FROM okf_workshop.orders AS o, `rogue-proj.secret_ds.secret_table` AS s",
        "SELECT * FROM (SELECT 1) AS a, `rogue-proj.secret_ds.secret_table` AS b",
        "SELECT * FROM ML.PREDICT(MODEL `rogue-proj.ds.m`, TABLE `rogue-proj.ds.t`)",
    )
    for bad_sql in cross_project_queries:
        verdict = safety.check_trust_gate(sql=bad_sql, allowed_projects=("acme-prod",))
        assert verdict.allowed is False and verdict.bytes_billed == 0


def test_f02_web_fetcher_path_policy_normalization_and_encoding_guards() -> None:
    """Dot-segment traversal, percent-encoding, and case variations must not bypass URL path policy."""
    dns = FakeDnsResolver({"docs.example.com": ["93.184.216.34"]})
    transport = FakeHttpxTransport(
        routes={
            "https://docs.example.com/secret": "LEAKED_SECRET",
            "https://docs.example.com/okf/%61dmin": "LEAKED_ADMIN_ENCODED",
            "https://docs.example.com/okf/ADMIN": "LEAKED_ADMIN_UPPER",
        }
    )
    for blocked_url in (
        "https://docs.example.com/okf/../secret",
        "https://docs.example.com/okf/%61dmin",
        "https://docs.example.com/okf/ADMIN",
    ):
        with pytest.raises(web_fetcher.SsrfBlockedError):
            web_fetcher.fetch_url_safe(
                blocked_url,
                allowed_hosts=("docs.example.com",),
                allowed_path_prefixes=("/okf/",),
                denied_path_substrings=("admin",),
                resolver=dns,
                transport=transport,
            )
    assert transport.raw_requests == []


def test_f04_model_armor_fail_closed_on_unspecified_and_integer_invocation_results(
    tmp_path: Path,
) -> None:
    """Model Armor must require explicit SUCCESS and fail closed on UNSPECIFIED or integer PARTIAL/FAILURE."""
    cfg = config.load_config(
        environ={"GOOGLE_CLOUD_PROJECT": "acme-prod"},
        env_path=tmp_path / ".env",
    )

    class _StaticModelArmorClient:
        def __init__(self, resp: Any) -> None:
            self._resp = resp

        def sanitize_user_prompt(self, request: Any = None, **kwargs: Any) -> Any:
            _ = (request, kwargs)
            return self._resp

    non_success_responses = (
        modelarmor_v1.SanitizeUserPromptResponse(
            sanitization_result=modelarmor_v1.SanitizationResult(
                filter_match_state=modelarmor_v1.FilterMatchState.NO_MATCH_FOUND,
                invocation_result=modelarmor_v1.InvocationResult.INVOCATION_RESULT_UNSPECIFIED,
            )
        ),
        {"sanitization_result": {"invocation_result": 2, "filter_match_state": 1}},
        {"sanitization_result": {"invocation_result": 3, "filter_match_state": 1}},
    )
    for resp in non_success_responses:
        verdict = safety.screen_text_dlp_then_model_armor(
            "Check revenue margin",
            cfg,
            direction="prompt",
            dlp_client=NonceDlpSpy([], [0], "n-ma"),
            ma_client=_StaticModelArmorClient(resp),
        )
        assert verdict.allowed is False
        assert verdict.stage == "error"
        assert verdict.model_armor_verdict == "UNAVAILABLE"


def test_f04_cyclic_dataclass_and_cyclic_or_deep_pydantic_fail_safe(tmp_path: Path) -> None:
    """Cyclic dataclasses, cyclic Pydantic v2 models, and deep Pydantic trees must never raise uncaught."""
    cfg = config.load_config(
        environ={"GOOGLE_CLOUD_PROJECT": "acme-prod"},
        env_path=tmp_path / ".env",
    )

    cyclic_dc = _CyclicDataclassPayload(contact="alice@example.com")
    cyclic_dc.child = cyclic_dc

    cyclic_model = _CyclicPydanticPayload(contact="alice@example.com")
    cyclic_model.child = cyclic_model

    deep_model = _DeepPydanticNode(label="alice@example.com")
    for idx in range(500):
        deep_model = _DeepPydanticNode(label=f"lvl-{idx}", child=deep_model)

    for payload in (cyclic_dc, cyclic_model, deep_model):
        dlp_spy = NonceDlpSpy([], [0], secrets.token_hex(4))
        ma_spy = FakeModelArmorClient([], [0], modelarmor_v1.FilterMatchState.NO_MATCH_FOUND)
        verdict = safety.screen_text_dlp_then_model_armor(
            payload,
            cfg,
            direction="response",
            dlp_client=dlp_spy,
            ma_client=ma_spy,
        )
        assert isinstance(verdict, safety.SafetyVerdict)
        if verdict.allowed:
            assert "alice@example.com" not in verdict.redacted_text
        else:
            assert verdict.stage == "error"


def test_f03_migration_blocks_escaping_non_md_symlink_and_nested_target_dir(
    tmp_path: Path,
) -> None:
    """Migration must enforce symlink containment on non-.md assets and keep source_dir strictly read-only."""
    outside_secret = tmp_path / "outside_secret.txt"
    outside_secret.write_text("SYNTHETIC_OUTSIDE_SECRET", encoding="utf-8")

    src_sym = tmp_path / "src_sym"
    (src_sym / "assets").mkdir(parents=True)
    (src_sym / "index.md").write_text("---\nokf_version: '0.2'\ntitle: Sym\n---\n# Sym\n", encoding="utf-8")
    (src_sym / "assets" / "leak.txt").symlink_to(outside_secret)

    out_sym = tmp_path / "out_sym"
    with pytest.raises(paths.PathSecurityError):
        migration.migrate_v02_to_v03(src_sym, out_sym, dry_run=False)
    assert not (out_sym / "assets" / "leak.txt").exists()

    # Nested target_dir inside source_dir must be rejected when dry_run=False so source_dir is never mutated.
    src_nested = tmp_path / "src_nested"
    src_nested.mkdir()
    (src_nested / "index.md").write_text("---\nokf_version: '0.2'\ntitle: Src\n---\n# Src\n", encoding="utf-8")
    nested_target = src_nested / "migrated_out"
    with pytest.raises(ValueError):
        migration.migrate_v02_to_v03(src_nested, nested_target, dry_run=False)
    assert not nested_target.exists()

    with pytest.raises(ValueError):
        migration.export_v03_to_v02_context_set(src_nested, nested_target, dry_run=False)
    assert not nested_target.exists()


def test_f03_yaml_bom_frontmatter_and_rfc3339_ascii_digits(tmp_path: Path) -> None:
    """UTF-8 BOM must not silently hide frontmatter (including E201/E202), and RFC 3339 requires ASCII digits."""
    bundle = tmp_path / "bom_bundle"
    (bundle / "metrics").mkdir(parents=True)
    (bundle / "sub").mkdir(parents=True)

    bom_doc = parser.parse_okf_text(
        "\ufeff---\ntype: Metric\ntitle: BOM Metric\n---\n# BOM\n",
        path=bundle / "metrics" / "bom.md",
        bundle_root=bundle,
    )
    assert bom_doc.has_frontmatter is True
    assert bom_doc.kind == "concept"
    assert bom_doc.frontmatter.get("type") == "Metric"

    (bundle / "sub" / "index.md").write_bytes(b"\xef\xbb\xbf---\ntype: Metric\n---\n# Sub\n")
    (bundle / "log.md").write_bytes(b"\xef\xbb\xbf---\ntype: Log\n---\n# Log\n\n## 2026-01-01\n")
    report = validator.validate_bundle(bundle)
    codes = {f.code for f in report.findings}
    assert report.ok is False
    assert {"E201", "E202"} <= codes

    for non_ascii_ts in (
        "\u0662\u0660\u0662\u0666-\u0660\u0661-\u0660\u0661",
        "\u0662\u0660\u0662\u0666-\u0660\u0661-\u0660\u0661T\u0660\u0660:\u0660\u0660:\u0660\u0660Z",
    ):
        with pytest.raises(parser.OkfParseError) as exc_ts:
            parser.parse_rfc3339(non_ascii_ts)
        assert exc_ts.value.code == "INVALID_TIMESTAMP"


def test_f06_f02_post_join_comma_external_query_tvf_and_non_443_port_blocked() -> None:
    """S1-02 / DG-09: Block post-JOIN/UNNEST/SYSTEM_TIME/CTE comma-joins, EXTERNAL_QUERY, 3-part TVFs, and non-443 HTTPS."""
    cross_project_bypass_queries = (
        "SELECT * FROM okf_workshop.orders o JOIN okf_workshop.products p ON o.id = p.id, "
        "`rogue-proj`.secret_ds.users",
        "SELECT * FROM UNNEST([1, 2]) WITH OFFSET AS pos, `rogue-proj`.secret_ds.users",
        "SELECT * FROM okf_workshop.orders FOR SYSTEM_TIME AS OF TIMESTAMP('2026-01-01'), "
        "rogueproj1.secret_ds.users",
        "WITH c AS (SELECT 1 AS id) "
        "SELECT * FROM c INNER JOIN okf_workshop.orders USING (id), rogueproj1.secret_ds.users",
        "SELECT * FROM rogueproj1.ds.my_tvf()",
        "SELECT * FROM `rogue-proj`.`ds`.`my_tvf`()",
    )
    for bad_sql in cross_project_bypass_queries:
        fqns = attestation.extract_sql_table_fqns(bad_sql)
        assert any(f.startswith(("rogue-proj.", "rogueproj1.")) for f in fqns), (
            f"Expected cross-project FQN extraction for {bad_sql!r}, got {fqns!r}"
        )
        verdict = safety.check_trust_gate(sql=bad_sql, allowed_projects=("acme-prod",))
        assert verdict.allowed is False and verdict.bytes_billed == 0, (
            f"Layer 1 trust gate failed to block cross-project vector: {bad_sql!r}"
        )

    external_query_sql = (
        'SELECT * FROM EXTERNAL_QUERY('
        '"projects/rogueproj/locations/us/connections/c", '
        '"DELETE FROM billing_ledger; SELECT 1")'
    )
    with pytest.raises(attestation.SqlGuardError):
        attestation.canonicalize_googlesql(external_query_sql)
    ext_verdict = safety.check_trust_gate(sql=external_query_sql, allowed_projects=("acme-prod",))
    assert ext_verdict.allowed is False and ext_verdict.bytes_billed == 0

    dns = FakeDnsResolver({"okf.md": ["93.184.216.34"]})
    transport = FakeHttpxTransport(routes={"https://okf.md:8443/spec": "NON_443_BODY"})
    with pytest.raises(web_fetcher.SsrfBlockedError):
        web_fetcher.fetch_url_safe(
            "https://okf.md:8443/spec",
            allowed_hosts=("okf.md",),
            resolver=dns,
            transport=transport,
        )
    assert transport.raw_requests == []
