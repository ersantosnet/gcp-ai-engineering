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
"""Unit tests for core `okf_lab` runtime modules (config, preflight, ledger, pricing, parser, trust, validator, scanner, migration, viewer)."""

from __future__ import annotations

import concurrent.futures
import contextlib
import datetime
import io
import json
from pathlib import Path
from typing import Any

import pytest
from okf_lab import (
    config as cfg_mod,
)
from okf_lab import (
    ledger,
    migration,
    parser,
    preflight,
    pricing,
    scanner,
    teardown,
    trust,
    validator,
    viewer,
)

WORKSHOP_ROOT = Path(__file__).resolve().parent.parent
ACME_V03 = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
LEGACY_V02 = WORKSHOP_ROOT / "data" / "bundles" / "legacy_v02_bundle"
CONTEXT_SET_V02 = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v02_context_set"
AS_OF = datetime.datetime(2026, 12, 11, tzinfo=datetime.UTC)


# =============================================================================
# config.py & preflight.py
# =============================================================================


def test_config_defaults_regions_and_dotenv_example_skip(tmp_path: Path) -> None:
    (tmp_path / ".env.example").write_text(
        "GOOGLE_CLOUD_PROJECT=should-never-load\nOKF_BQ_DATASET=wrong_ds\n",
        encoding="utf-8",
    )
    loaded = cfg_mod.load_dotenv_file(env_path=tmp_path / ".env")
    assert loaded == {}

    cfg = cfg_mod.load_config(
        environ={"GOOGLE_CLOUD_PROJECT": "acme-retail-okf"},
        env_path=tmp_path / ".env",
    )
    assert cfg.is_valid_project is True
    assert cfg.location == "global"
    assert cfg.resource_region == "us-central1"
    assert cfg.bq_location == "US"
    assert cfg.dataplex_entry_location == "us"
    assert cfg.effective_bucket == "acme-retail-okf-okf-workshop"
    assert cfg.dataset_fqn == "acme-retail-okf.okf_workshop"
    assert cfg.entry_group_name == (
        "projects/acme-retail-okf/locations/us-central1/entryGroups/okf-retail-v03"
    )
    assert cfg.aspect_type_name == (
        "projects/acme-retail-okf/locations/us-central1/aspectTypes/okf-concept-v03"
    )
    assert cfg.dlp_template_name.endswith("/locations/us-central1/deidentifyTemplates/okf-workshop-dlp-deid")
    assert cfg.model_armor_template_name.endswith("/locations/us-central1/templates/okf-workshop-ma-guard")
    assert "***" in cfg.masked_project_id and "acme-retail-okf" not in cfg.masked_project_id


def test_config_validation_rejects_below_floor_and_bad_ids(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        cfg_mod.load_config(
            environ={
                "GOOGLE_CLOUD_PROJECT": "acme-retail-okf",
                "OKF_MAX_BYTES_BILLED": str(cfg_mod.MIN_BYTES_BILLED - 1),
            },
            env_path=tmp_path / ".env",
        )
    with pytest.raises(ValueError):
        cfg_mod.load_config(
            environ={
                "GOOGLE_CLOUD_PROJECT": "acme-retail-okf",
                "OKF_DLP_TEMPLATE_ID": "invalid_underscore_id",
            },
            env_path=tmp_path / ".env",
        )
    with pytest.raises(ValueError):
        cfg_mod.load_config(
            environ={
                "GOOGLE_CLOUD_PROJECT": "acme-retail-okf",
                "OKF_MODEL_ARMOR_TEMPLATE_ID": "UPPERCASE-INVALID",
            },
            env_path=tmp_path / ".env",
        )
    with pytest.raises(ValueError):
        cfg_mod.load_config(
            environ={
                "GOOGLE_CLOUD_PROJECT": "acme-retail-okf",
                "OKF_ENTRY_GROUP_ID": "Bad/EntryGroup!",
            },
            env_path=tmp_path / ".env",
        )


def test_preflight_runtime_detection_and_rapt_markers(tmp_path: Path) -> None:
    # COLAB_ENTERPRISE takes precedence even if COLAB_RELEASE_TAG is also set
    assert (
        preflight.detect_runtime_environment(
            {"VERTEX_PRODUCT": "COLAB_ENTERPRISE", "COLAB_RELEASE_TAG": "release-1"}
        )
        == "colab_enterprise"
    )
    assert preflight.detect_runtime_environment({"COLAB_ENTERPRISE": "1"}) == "colab_enterprise"
    assert preflight.detect_runtime_environment({"BIGQUERY_STUDIO": "1"}) == "bq_studio"
    assert preflight.detect_runtime_environment({"COLAB_RELEASE_TAG": "r1"}) == "colab"
    assert preflight.detect_runtime_environment({"VERTEX_PRODUCT": "WORKBENCH_INSTANCE"}) == "workbench"
    assert preflight.detect_runtime_environment({"DL_ANACONDA_HOME": "/opt/conda"}) == "workbench"
    assert preflight.detect_runtime_environment({}) == "local"

    for marker in preflight.RAPT_ERROR_MARKERS:
        assert preflight.is_rapt_error(f"Auth failure: {marker} during token refresh") is True
    assert preflight.is_rapt_error("Normal 404 Not Found") is False

    with pytest.raises(preflight.OkfPreflightError):
        preflight.verify_gcp_preflight(
            environ={"GOOGLE_CLOUD_PROJECT": "your-gcp-project-id"},
            env_path=tmp_path / ".env",
            check_live_apis=False,
        )
    ok_cfg = preflight.verify_gcp_preflight(
        environ={"GOOGLE_CLOUD_PROJECT": "acme-retail-okf"},
        env_path=tmp_path / ".env",
        check_live_apis=False,
    )
    assert ok_cfg.project_id == "acme-retail-okf"


# =============================================================================
# ledger.py & teardown.py
# =============================================================================


def test_ledger_env_isolation_concurrency_and_teardown_shared_aspect(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ledger_file = tmp_path / "isolated_ledger.json"
    monkeypatch.setenv("OKF_LAB_LEDGER_PATH", str(ledger_file))
    assert ledger.resolve_ledger_path() == ledger_file

    cfg = cfg_mod.load_config(
        environ={"GOOGLE_CLOUD_PROJECT": "acme-retail-okf"},
        env_path=tmp_path / ".env",
    )

    # Empty dry-run yields remaining_active == 0
    empty_rep = teardown.teardown_owner("infra_bootstrap", cfg, dry_run=True)
    assert empty_rep.remaining_active == 0 and empty_rep.failed == []

    def _record(i: int) -> None:
        owner = "owner_a" if i % 2 == 0 else "owner_b"
        ledger.record_resource(
            "bq_table",
            f"acme-retail-okf.okf_workshop.t_{i}",
            owner_tag=owner,
            metadata={"idx": i},
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(_record, range(10)))

    assert len(ledger.active_resources(owner_tag="owner_a")) == 5
    assert len(ledger.active_resources(owner_tag="owner_b")) == 5

    # Wrong expected_owner_tag refuses status transition
    assert (
        ledger.mark_resource_status(
            "bq_table",
            "acme-retail-okf.okf_workshop.t_0",
            "DELETED",
            expected_owner_tag="owner_b",
        )
        is False
    )

    shared_aspect = cfg.aspect_type_name
    ledger.record_resource("aspect_type", shared_aspect, owner_tag="owner_a")

    deleted_calls: list[tuple[str, str]] = []
    rep_keep = teardown.teardown_owner(
        "owner_a",
        cfg,
        dry_run=False,
        include_shared_aspect=False,
        deleter=lambda kind, rid, _cfg: deleted_calls.append((kind, rid)),
    )
    assert shared_aspect in rep_keep.preserved_shared
    assert shared_aspect in rep_keep.skipped
    assert len(deleted_calls) == 5
    assert rep_keep.remaining_active == 1
    assert len(ledger.active_resources(owner_tag="owner_b")) == 5

    rep_drop = teardown.teardown_owner(
        "owner_a",
        cfg,
        dry_run=False,
        include_shared_aspect=True,
        deleter=lambda kind, rid, _cfg: deleted_calls.append((kind, rid)),
    )
    assert rep_drop.remaining_active == 0
    assert shared_aspect in rep_drop.deleted


# =============================================================================
# pricing.py & eval_golden_20.jsonl
# =============================================================================


def test_pricing_staleness_thoughts_billing_and_eval_bootstrap() -> None:
    data = pricing.load_pricing()
    retrieved = datetime.date.fromisoformat(str(data["retrieved_date"]))
    assert pricing.check_pricing_staleness(data, as_of=retrieved + datetime.timedelta(days=90)) is None
    stale_msg = pricing.check_pricing_staleness(data, as_of=retrieved + datetime.timedelta(days=91))
    assert isinstance(stale_msg, str) and "days" in stale_msg.lower()

    # Thoughts billed strictly at output token rate
    out_only = pricing.estimate_gemini_cost_usd(
        "gemini-3.8-flash", input_tokens=0, output_tokens=500_000, thoughts_tokens=0, pricing=data
    )
    thoughts_only = pricing.estimate_gemini_cost_usd(
        "gemini-3.8-flash", input_tokens=0, output_tokens=0, thoughts_tokens=500_000, pricing=data
    )
    assert out_only > 0.0 and abs(out_only - thoughts_only) < 1e-12

    usage = pricing.compute_billable_token_usage(
        {"promptTokenCount": 1000, "candidatesTokenCount": 400, "thoughtsTokenCount": 600},
        model="gemini-3.8-flash",
        pricing=data,
    )
    assert usage["prompt_tokens"] == 1000
    assert usage["candidates_tokens"] == 400
    assert usage["thoughts_tokens"] == 600
    assert usage["billable_output_tokens"] == 1000
    assert usage["estimated_usd"] > 0.0

    # BigQuery minimum billable floor / TiB rate
    assert pricing.estimate_bq_scan_cost_usd(0, pricing=data) == 0.0
    assert pricing.estimate_bq_scan_cost_usd(1024**4, pricing=data) == pytest.approx(6.25, rel=1e-6)

    golden = pricing.load_eval_golden()
    assert len(golden) == 20
    assert [row["id"] for row in golden] == [f"E{i:02d}" for i in range(1, 21)]

    t0 = [float(r["tier_scores"]["T0_raw_prompt"]["correct"]) for r in golden]
    t3 = [float(r["tier_scores"]["T3_attested_governed_okf"]["correct"]) for r in golden]
    ci1 = pricing.paired_bootstrap_ci(t0, t3, n_resamples=400, seed=42)
    ci2 = pricing.paired_bootstrap_ci(t0, t3, n_resamples=400, seed=42)
    assert ci1 == ci2
    assert ci1["ci_low"] > 0.0 and ci1["mean_diff"] > 0.0 and ci1["p_value_one_sided"] < 0.05

    m_t0 = pricing.compute_ablation_metrics([r["tier_scores"]["T0_raw_prompt"] for r in golden])
    m_t3 = pricing.compute_ablation_metrics(
        [r["tier_scores"]["T3_attested_governed_okf"] for r in golden]
    )
    assert m_t3["accuracy"] > m_t0["accuracy"]
    assert m_t3["unattested_claim_rate"] <= m_t0["unattested_claim_rate"]
    assert m_t3["stale_citation_rate"] <= m_t0["stale_citation_rate"]


# =============================================================================
# parser.py & trust.py
# =============================================================================


def test_parser_yaml12_rfc3339_normalization_and_roundtrip(tmp_path: Path) -> None:
    raw = (
        "---\n"
        "type: Metric\n"
        "title: Conversion Rate\n"
        "tags: marketing, funnel\n"
        "x-yes: yes\n"
        "x-no: no\n"
        "x-on: on\n"
        "x-off: off\n"
        "x-y: y\n"
        "x-n: n\n"
        "x-t: true\n"
        "x-f: false\n"
        "stale_after: 2027-01-15\n"
        "drop_none: null\n"
        "drop_empty: ''\n"
        "drop_list: []\n"
        "---\n\n"
        "# Conversion Rate\n\nOrders divided by sessions.\n"
    )
    doc = parser.parse_okf_text(raw, path=tmp_path / "metrics" / "conv.md", bundle_root=tmp_path)
    fm = doc.frontmatter
    for key, expected in (
        ("x-yes", "yes"),
        ("x-no", "no"),
        ("x-on", "on"),
        ("x-off", "off"),
        ("x-y", "y"),
        ("x-n", "n"),
    ):
        assert fm[key] == expected and isinstance(fm[key], str)
    assert fm["x-t"] is True and fm["x-f"] is False
    assert fm["tags"] == ["marketing, funnel"]
    assert "drop_none" not in fm and "drop_empty" not in fm and "drop_list" not in fm

    dumped = parser.dump_okf_document(fm, doc.body)
    reparsed = parser.parse_okf_text(dumped, path=doc.path, bundle_root=tmp_path)
    assert reparsed.frontmatter["x-yes"] == "yes"
    assert reparsed.frontmatter["stale_after"] == "2027-01-15"

    assert parser.parse_rfc3339("2026-05-01") == datetime.datetime(
        2026, 5, 1, 0, 0, 0, tzinfo=datetime.UTC
    )
    assert parser.parse_rfc3339("2026-05-01T10:20:30.250Z").tzinfo is not None
    assert parser.parse_rfc3339("2026-05-01T10:20:30-05:00").tzinfo is not None
    for bad in ("2026-05-01T10:20:30", "2026/05/01", "", None):
        with pytest.raises(parser.OkfParseError):
            parser.parse_rfc3339(bad)


def test_trust_tiers_historical_downgrade_trivial_edit_and_conflict(tmp_path: Path) -> None:
    assert trust.classify_actor("human:eri") == "human"
    assert trust.classify_actor("team:data-gov") == "team"
    assert trust.classify_actor("process:dbt-ci") == "process"
    assert trust.classify_actor("okf-enricher/0.3") == "producer"
    assert trust.classify_actor("invalid actor") == "invalid"

    assert (
        trust.derive_trust_tier(
            {
                "generated": {"by": "okf-enricher/0.3", "at": "2026-06-01T00:00:00Z"},
                "verified": [{"by": "team:finance-ops", "at": "2026-06-02T00:00:00Z"}],
            }
        )
        == "machine-confirmed"
    )
    cur, hist = trust.partition_verifications(
        {
            "generated": {"by": "okf-enricher/0.3", "at": "2026-06-10T00:00:00Z"},
            "verified": [{"by": "human:lead", "at": "2026-06-05T00:00:00Z"}],
        }
    )
    assert len(cur) == 0 and len(hist) == 1
    assert (
        trust.derive_trust_tier(
            {
                "generated": {"by": "okf-enricher/0.3", "at": "2026-06-10T00:00:00Z"},
                "verified": [{"by": "human:lead", "at": "2026-06-05T00:00:00Z"}],
            }
        )
        == "unverified"
    )

    assert trust.is_stale({"stale_after": "2025-12-31"}, as_of=AS_OF)[0] is True
    assert trust.is_stale({"stale_after": "malformed-ts"}, as_of=AS_OF)[0] is True
    assert trust.is_stale({"stale_after": "2027-12-31"}, as_of=AS_OF)[0] is False
    assert trust.effective_status({}) == "stable"
    assert trust.effective_status({"status": "archived"}) == "unknown"

    doc = parser.parse_okf_text(
        "---\ntype: Metric\ntitle: Margin\n---\nMargin = Revenue - COGS.\nSee [orders](../tables/orders.md).\n",
        path=tmp_path / "metrics" / "m.md",
        bundle_root=tmp_path,
    )
    assert (
        trust.should_bump_generated_at(
            doc, "Margin = Revenue - COGS.\n\nSee [orders](./orders.md).\n", doc.frontmatter
        )
        is False
    )
    assert (
        trust.should_bump_generated_at(
            doc, "Margin = Revenue - ProductCost.\n", doc.frontmatter
        )
        is True
    )

    older = parser.parse_okf_text(
        "---\ntype: Metric\nstatus: stable\ngenerated:\n  by: p/1\n  at: '2026-01-01T00:00:00Z'\n"
        "verified:\n  - by: human:a\n    at: '2026-02-01T00:00:00Z'\n---\nOlder\n",
        path=tmp_path / "older.md",
        bundle_root=tmp_path,
    )
    newer = parser.parse_okf_text(
        "---\ntype: Metric\nstatus: stable\ngenerated:\n  by: p/1\n  at: '2026-09-01T00:00:00Z'\n"
        "verified:\n  - by: human:a\n    at: '2026-10-01T00:00:00Z'\n---\nNewer\n",
        path=tmp_path / "newer.md",
        bundle_root=tmp_path,
    )
    ranked = trust.resolve_conflict([older, newer], as_of=AS_OF)
    assert [d.concept_id for d in ranked] == ["newer", "older"]


# =============================================================================
# validator.py & scanner.py
# =============================================================================


def test_validator_errors_warnings_info_and_cli(tmp_path: Path) -> None:
    rep_ok = validator.validate_bundle(ACME_V03, strict=False, as_of=AS_OF)
    assert rep_ok.ok is True and rep_ok.concept_count >= 9
    codes = {f.code for f in rep_ok.findings}
    assert {"W120", "I204", "I205"} <= codes

    rep_strict = validator.validate_bundle(ACME_V03, strict=True, as_of=AS_OF)
    assert rep_strict.ok is False

    # CLI --json & --strict exit codes
    buf_ok = io.StringIO()
    with contextlib.redirect_stdout(buf_ok):
        rc_ok = validator.main([str(ACME_V03), "--json"])
    assert rc_ok == 0
    assert json.loads(buf_ok.getvalue())["ok"] is True

    buf_strict = io.StringIO()
    with contextlib.redirect_stdout(buf_strict):
        rc_strict = validator.main([str(ACME_V03), "--strict", "--json"])
    assert rc_strict == 1
    assert json.loads(buf_strict.getvalue())["ok"] is False

    # Synthetic violations: E201 (subdir index.md frontmatter), E202 (log.md out-of-order + frontmatter),
    # E210 (generated missing by), E211 (verified missing at), E213 (sources missing resource), E220 (missing runtime), W140, W150
    bad_bundle = tmp_path / "bad_bundle"
    (bad_bundle / "sub").mkdir(parents=True)
    (bad_bundle / "index.md").write_text("---\nokf_version: '0.3'\ntitle: Root\n---\n", encoding="utf-8")
    (bad_bundle / "sub" / "index.md").write_text("---\ntitle: Illegal\n---\n# Sub\n", encoding="utf-8")
    (bad_bundle / "log.md").write_text(
        "---\ntitle: Illegal\n---\n## 2026-01-01\nOlder\n\n## 2026-06-01\nNewer out of order\n",
        encoding="utf-8",
    )
    (bad_bundle / "sub" / "bad_concept.md").write_text(
        "---\n"
        "type: Attested Computation\n"
        "status: stable\n"
        "superseded_by: other.md\n"
        "ttl: 30d\n"
        "generated:\n  at: '2026-06-01'\n"
        "verified:\n  - by: human:lead\n"
        "sources:\n  - author: analytics\n"
        "---\n# Broken\n",
        encoding="utf-8",
    )
    bad_rep = validator.validate_bundle(bad_bundle, strict=False, as_of=AS_OF)
    bad_codes = {f.code for f in bad_rep.findings}
    assert bad_rep.ok is False
    assert {"E201", "E202", "E210", "E211", "E213", "E220", "W140", "W150"} <= bad_codes


def test_scanner_seven_flags_budget_and_regenerate_indexes(tmp_path: Path) -> None:
    entries = scanner.scan_bundle(ACME_V03, as_of=AS_OF)
    assert len(entries) >= 9
    first_tag = next(t for e in entries for t in e.tags)

    def _run_scan_json(argv: list[str]) -> Any:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = scanner.main(argv)
        assert rc == 0, f"scanner.main({argv}) failed"
        return json.loads(buf.getvalue())

    by_type = _run_scan_json([str(ACME_V03), "--type", "Metric", "--json"])
    assert isinstance(by_type, list) and by_type and len(by_type) < len(entries)
    assert all(item["type"] == "Metric" for item in by_type)

    by_tag = _run_scan_json([str(ACME_V03), "--tag", first_tag, "--json"])
    assert isinstance(by_tag, list) and by_tag
    assert all(first_tag in item["tags"] for item in by_tag)

    by_grep = _run_scan_json([str(ACME_V03), "--grep", "COGS", "--json"])
    assert isinstance(by_grep, list) and by_grep and len(by_grep) < len(entries)
    assert any("gross-margin" in item["concept_id"] for item in by_grep)

    by_current = _run_scan_json([str(ACME_V03), "--current", "--json"])
    assert isinstance(by_current, list) and by_current
    assert all(item["status"] not in {"deprecated", "unknown"} for item in by_current)
    assert all(item["concept_id"] != "metrics/gross-margin-legacy" for item in by_current)

    by_stale = _run_scan_json([str(ACME_V03), "--stale", "--json"])
    assert isinstance(by_stale, list) and by_stale
    assert all(item["stale"] is True for item in by_stale)
    assert any(item["concept_id"] == "metrics/gross-margin-legacy" for item in by_stale)

    by_dep = _run_scan_json([str(ACME_V03), "--deprecated", "--json"])
    assert isinstance(by_dep, list) and by_dep
    assert all(item["status"] == "deprecated" for item in by_dep)
    assert any(item["concept_id"] == "metrics/gross-margin-legacy" for item in by_dep)

    by_unver = _run_scan_json([str(ACME_V03), "--unverified", "--json"])
    assert isinstance(by_unver, list) and by_unver
    assert all(item["trust_tier"] == "unverified" for item in by_unver)
    assert any(item["concept_id"] == "policies/revenue-recognition" for item in by_unver)

    cli_packed = _run_scan_json([str(ACME_V03), "--budget", "1800", "--json"])
    assert isinstance(cli_packed, dict) and cli_packed["budget_chars"] == 1800
    assert cli_packed["included"] and cli_packed["included"][0]["rel_path"] == "index.md"
    assert isinstance(cli_packed["skipped"], list)

    packed = scanner.pack_context_budget(ACME_V03, entries, context_budget=1800)
    assert packed["budget_chars"] == 1800
    assert packed["included"] and isinstance(packed["skipped"], list)

    # regenerate_indexes keeps root frontmatter and keeps subdir index.md frontmatter-free
    mini = tmp_path / "mini"
    (mini / "metrics").mkdir(parents=True)
    (mini / "index.md").write_text("---\nokf_version: '0.3'\ntitle: Mini\n---\n# Mini\n", encoding="utf-8")
    (mini / "metrics" / "rev.md").write_text("---\ntype: Metric\ntitle: Rev\n---\n# Rev\n", encoding="utf-8")
    generated = scanner.regenerate_indexes(mini, dry_run=False)
    assert "index.md" in generated and "metrics/index.md" in generated
    assert (mini / "index.md").read_text(encoding="utf-8").startswith("---")
    assert not (mini / "metrics" / "index.md").read_text(encoding="utf-8").startswith("---")


# =============================================================================
# migration.py & viewer.py
# =============================================================================


def test_migration_roundtrip_both_v02_fixtures_without_mutating_source(tmp_path: Path) -> None:
    assert migration.detect_bundle_layout(LEGACY_V02) == "legacy_v02"
    assert migration.detect_bundle_layout(CONTEXT_SET_V02) == "context_set_v02"
    assert migration.detect_bundle_layout(ACME_V03) == "okf_v03"

    cat_before = (CONTEXT_SET_V02 / "catalog.yaml").read_text(encoding="utf-8")

    # Dry-run writes nothing
    dry_target = tmp_path / "dry_out"
    dry_rep = migration.migrate_v02_to_v03(LEGACY_V02, dry_target, dry_run=True)
    assert dry_rep.dry_run is True and not dry_target.exists()

    # Live upgrade of legacy_v02_bundle
    leg_out = tmp_path / "leg_v03"
    leg_rep = migration.migrate_v02_to_v03(LEGACY_V02, leg_out, dry_run=False)
    assert leg_rep.source_layout == "legacy_v02" and leg_rep.target_version == "0.3"
    assert validator.validate_bundle(leg_out, strict=False, as_of=AS_OF).ok is True
    assert "x-legacy-owner" in leg_rep.preserved_extension_keys

    # Live upgrade of acme_retail_v02_context_set (catalog.yaml strictly read-only)
    cs_out = tmp_path / "cs_v03"
    cs_rep = migration.migrate_v02_to_v03(CONTEXT_SET_V02, cs_out, dry_run=False)
    assert cs_rep.source_layout == "context_set_v02" and cs_rep.target_version == "0.3"
    assert (CONTEXT_SET_V02 / "catalog.yaml").read_text(encoding="utf-8") == cat_before
    assert validator.validate_bundle(cs_out, strict=False, as_of=AS_OF).ok is True

    # Inverse export v0.3 -> v0.2 Context Set does NOT forge a mutable catalog.yaml
    inv_out = tmp_path / "inv_v02"
    inv_rep = migration.export_v03_to_v02_context_set(ACME_V03, inv_out, dry_run=False)
    assert inv_rep.target_version == "0.2"
    assert (inv_out / "agents.md").is_file() and (inv_out / "_links.yaml").is_file()
    assert not (inv_out / "catalog.yaml").exists()


def test_viewer_graph_orphans_blast_radius_and_offline_html(tmp_path: Path) -> None:
    graph = viewer.build_bundle_graph(ACME_V03)
    assert graph.bundle_name and len(graph.nodes) >= 9 and len(graph.edges) >= 1
    assert isinstance(graph.orphans, tuple)

    blast = viewer.compute_blast_radius(graph, "tables/orders")
    assert blast["target"] == "tables/orders"
    assert isinstance(blast["upstream_dependencies"], list)
    assert isinstance(blast["downstream_impacted"], list)
    assert blast["hop_distances"]["tables/orders"] == 0

    out_html = tmp_path / "viz.html"
    rendered = viewer.render_viz_html(ACME_V03, output_path=out_html, bundle_name="Acme Retail")
    assert out_html.is_file() and out_html.read_text(encoding="utf-8") == rendered
    assert "Content-Security-Policy" in rendered and "<svg" in rendered.lower()
