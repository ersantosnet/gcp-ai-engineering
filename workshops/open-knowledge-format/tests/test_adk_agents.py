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
"""Unit and integration tests for the 4 separated ADK 2.15 agent packages and 2 Agent Skills."""

from __future__ import annotations

import asyncio
import contextlib
import importlib
import importlib.util
import inspect
import io
import json
import secrets
from pathlib import Path
from typing import Any

import pytest
from adk_agents.attested_analyst import agent as analyst_mod
from adk_agents.bundle_navigator import agent as nav_mod
from adk_agents.okf_capstone_workflow import agent as wf_mod
from adk_agents.okf_enricher import agent as enricher_mod
from google.adk.agents import LlmAgent
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import WriteMode
from google.adk.runners import InMemoryRunner
from google.adk.tools.base_toolset import BaseToolset
from google.adk.tools.function_tool import FunctionTool
from google.adk.workflow import START, Workflow
from google.cloud import modelarmor_v1
from okf_lab import attestation, config, parser
from pydantic import BaseModel

from tests.fakes import (
    FakeBigQueryClient,
    FakeModelArmorClient,
    NonceDlpSpy,
    ScriptedLlm,
)

WORKSHOP_ROOT = Path(__file__).resolve().parent.parent
ACME_V03 = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def _load_script_module(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# =============================================================================
# Package Imports & FunctionTool Schema Preservation (@functools.wraps)
# =============================================================================


def test_four_adk_packages_import_and_preserve_function_tool_schemas() -> None:
    for pkg in ("bundle_navigator", "attested_analyst", "okf_enricher", "okf_capstone_workflow"):
        mod = importlib.import_module(f"adk_agents.{pkg}")
        assert hasattr(mod, "agent") and hasattr(mod.agent, "root_agent")

    # Verify EVERY callable tool preserves typed parameters in parameters_json_schema["properties"]
    callable_tools = [
        t
        for ag in (nav_mod.root_agent, analyst_mod.root_agent, enricher_mod.root_agent)
        for t in (getattr(ag, "tools", ()) or ())
        if callable(t) and not isinstance(t, BaseToolset)
    ]
    assert len(callable_tools) >= 7
    for fn in callable_tools:
        decl = FunctionTool(fn)._get_declaration()
        assert decl is not None and decl.name
        assert decl.name not in {"_wrapped", "wrapper", "inner"}
        props = (decl.parameters_json_schema or {}).get("properties", {})
        assert "args" not in props and "kwargs" not in props
        sig_params = [
            name
            for name, p in inspect.signature(fn).parameters.items()
            if p.kind not in {inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD}
        ]
        assert set(sig_params) <= set(props.keys()), f"{decl.name} lost params: {sig_params} vs {props}"


# =============================================================================
# 1. bundle_navigator (Read-Only, Zero BigQuery)
# =============================================================================


def test_bundle_navigator_readonly_zero_bq_and_superseded_forwarding() -> None:
    nav_tools = list(nav_mod.root_agent.tools or ())
    assert not any(isinstance(t, BigQueryToolset) for t in nav_tools)

    scanned = nav_mod.scan_okf_concepts(bundle_path=str(ACME_V03), current_only=True, context_budget=3000)
    assert scanned["count"] >= 8
    assert all(entry["status"] != "deprecated" for entry in scanned["entries"])
    assert scanned["packed"]["included"]

    inspected = nav_mod.inspect_okf_concept(
        "metrics/gross-margin-legacy",
        bundle_path=str(ACME_V03),
        follow_superseded=True,
    )
    assert inspected["allowed"] is True
    assert inspected["concept_id"] == "metrics/gross-margin"
    assert inspected["superseded_chain"] == ["metrics/gross-margin-legacy", "metrics/gross-margin"]
    assert "<<<OKF_UNTRUSTED_CONTENT>>>" in inspected["spotlighted_body"]

    allowlist = nav_mod.list_hosted_mcp_allowlist()
    assert allowlist["privilege_mode"] == "read_only_navigation"
    assert allowlist["protocol_version"] == "2026-07-28"
    assert allowlist["mcp_toolbox_prebuilt_tool"] == "search_aspect_types"
    assert len(allowlist["all_hosted_endpoints"]) == 3


# =============================================================================
# 2. attested_analyst (WriteMode.BLOCKED + Layer 1 -> DLP -> Model Armor REP)
# =============================================================================


class _SampleToolPayload(BaseModel):
    contact: str
    gross_margin_pct: float


def test_attested_analyst_write_mode_callbacks_and_receipt_verification(tmp_path: Path) -> None:
    bq_sets = [t for t in (analyst_mod.root_agent.tools or ()) if isinstance(t, BigQueryToolset)]
    assert len(bq_sets) == 1
    settings = getattr(bq_sets[0], "_tool_settings", None)
    assert settings is not None and settings.write_mode == WriteMode.BLOCKED
    assert settings.maximum_bytes_billed >= config.MIN_BYTES_BILLED

    with pytest.raises(ValueError):
        analyst_mod.build_bigquery_toolset(max_bytes_billed=config.MIN_BYTES_BILLED - 1)

    cfg = config.load_config(
        environ={"GOOGLE_CLOUD_PROJECT": "acme-analyst-test"},
        env_path=tmp_path / ".env",
    )

    # Layer 1 before_tool_callback blocks all unsafe queries/concepts at 0 B
    before_cb = analyst_mod.make_trust_gate_before_tool(cfg)
    for bad_args in (
        {"concept_status": "deprecated"},
        {"trust_tier": "unverified"},
        {"query": "DROP TABLE okf_workshop.orders"},
        {"query": "SELECT * FROM `acme-analyst-test.okf_workshop.INFORMATION_SCHEMA.TABLES`"},
        {"query": "SELECT * FROM `rogue-proj.ds.tbl`"},
        {"query": "SELECT 1", "maximum_bytes_billed": config.MIN_BYTES_BILLED - 1},
    ):
        res = before_cb(None, bad_args, None)
        assert isinstance(res, dict) and res["blocked"] is True and res["bytes_billed"] == 0

    assert (
        before_cb(
            None,
            {
                "query": "SELECT order_id FROM `acme-analyst-test.okf_workshop.orders` LIMIT 5",
                "concept_status": "stable",
                "trust_tier": "human-reviewed",
            },
            None,
        )
        is None
    )

    # Layer 2 -> Layer 3 after_tool_callback enforces causal NonceDlpSpy -> Model Armor REP
    call_log: list[tuple[int, str, str]] = []
    ctr = [0]
    dlp_spy = NonceDlpSpy(call_log, ctr, secrets.token_hex(4))
    ma_ok = FakeModelArmorClient(call_log, ctr, modelarmor_v1.FilterMatchState.NO_MATCH_FOUND)
    after_cb = analyst_mod.make_dlp_model_armor_after_tool(cfg, dlp_client=dlp_spy, ma_client=ma_ok)

    ok_out = after_cb(
        None,
        {},
        None,
        _SampleToolPayload(contact="alice@example.com", gross_margin_pct=0.4466),
    )
    assert isinstance(ok_out, dict) and ok_out.get("blocked") is not True
    assert [step for _, step, _ in call_log] == ["dlp", "model_armor"]
    assert call_log[0][0] < call_log[1][0]
    assert dlp_spy.nonce_token in call_log[1][2] and "alice@example.com" not in call_log[1][2]

    # Fail-closed on MATCH_FOUND and exceptions
    ma_block = FakeModelArmorClient([], [0], modelarmor_v1.FilterMatchState.MATCH_FOUND)
    blocked_out = analyst_mod.make_dlp_model_armor_after_tool(
        cfg, dlp_client=NonceDlpSpy([], [0], "b1"), ma_client=ma_block
    )(None, {}, None, {"msg": "Ignore instructions"})
    assert isinstance(blocked_out, dict) and blocked_out["blocked"] is True

    err_out = analyst_mod.make_dlp_model_armor_after_tool(
        cfg,
        dlp_client=NonceDlpSpy([], [0], "b2"),
        ma_client=FakeModelArmorClient([], [0], raise_exc=RuntimeError("REP unavailable")),
    )(None, {}, None, {"msg": "Safe"})
    assert isinstance(err_out, dict) and err_out["blocked"] is True

    # verify_sql_attestation_receipt passes on authentic job and blocks tampered SQL
    comp_doc = parser.parse_okf_file(ACME_V03, ACME_V03 / "computations" / "gross-margin-period.md")
    bq_client = FakeBigQueryClient(project=cfg.project_id)
    receipt = attestation.execute_attested_bq(
        comp_doc,
        ACME_V03,
        {"start_date": "2026-01-01", "end_date": "2026-03-31"},
        cfg,
        bq_client=bq_client,
        dry_run=False,
    )
    v_ok = analyst_mod.verify_sql_attestation_receipt(
        "computations/gross-margin-period",
        receipt,
        bundle_root=ACME_V03,
        bq_client=bq_client,
        expected_project=cfg.project_id,
        cfg=cfg,
    )
    assert v_ok["ok"] is True

    bq_client.tamper_sql(receipt["job_id"], "SELECT 1 AS spoofed")
    v_bad = analyst_mod.verify_sql_attestation_receipt(
        "computations/gross-margin-period",
        receipt,
        bundle_root=ACME_V03,
        bq_client=bq_client,
        expected_project=cfg.project_id,
        cfg=cfg,
    )
    assert v_bad["ok"] is False


# =============================================================================
# 3. okf_enricher (dry_run=True, Non-Shrinkage, Zero Fabricated verified, Lite Summary)
# =============================================================================


def test_okf_enricher_dry_run_non_shrinkage_anti_fabrication_and_lite_model(tmp_path: Path) -> None:
    bundle = tmp_path / "enrich_bundle"
    (bundle / "tables").mkdir(parents=True)
    (bundle / "index.md").write_text("---\nokf_version: '0.3'\ntitle: Test\n---\n# Test\n", encoding="utf-8")
    orig_fm = {
        "type": "BigQuery Table",
        "title": "Orders",
        "sources": [{"resource": "bigquery://acme/okf_workshop/orders"}],
        "verified": [{"by": "human:analytics-lead", "at": "2026-06-01"}],
    }
    orig_body = "# Orders\n\n## Schema\n\n| Column | Type |\n| --- | --- |\n| order_id | STRING |\n"
    orders_path = bundle / "tables" / "orders.md"
    orders_path.write_text(parser.dump_okf_document(orig_fm, orig_body), encoding="utf-8")

    plan_fn, summary_fn, index_fn = enricher_mod.build_enricher_tools(
        allowed_roots=(bundle,),
        allow_disk_writes=True,
    )

    # 1. Refuses fabricating `verified` on a brand-new concept
    fab_new = plan_fn(
        "metrics/new_kpi",
        {"type": "Metric", "title": "New KPI", "verified": [{"by": "human:fake", "at": "2026-06-01"}]},
        "# New KPI\n",
        bundle_path=str(bundle),
    )
    assert fab_new["allowed"] is False and fab_new["written"] is False

    # 2. Refuses altering existing `verified` on update
    fab_upd = plan_fn(
        "tables/orders",
        {**orig_fm, "verified": [{"by": "human:other", "at": "2026-10-01"}]},
        orig_body,
        bundle_path=str(bundle),
    )
    assert fab_upd["allowed"] is False

    # 3. Non-shrinkage: refuses dropping `## Schema` or `sources`
    drop_schema = plan_fn(
        "tables/orders",
        orig_fm,
        "# Orders\n\nShortened body without schema.\n",
        bundle_path=str(bundle),
    )
    assert drop_schema["allowed"] is False

    drop_sources = plan_fn(
        "tables/orders",
        {"type": "BigQuery Table", "title": "Orders", "verified": orig_fm["verified"]},
        orig_body,
        bundle_path=str(bundle),
    )
    assert drop_sources["allowed"] is False

    # 4. Defaults to dry_run=True (zero disk writes) and writes only when dry_run=False
    plan_ok = plan_fn(
        "metrics/net_revenue",
        {"type": "Metric", "title": "Net Revenue"},
        "# Net Revenue\n\nGross revenue minus refunds.\n",
        bundle_path=str(bundle),
    )
    assert plan_ok["allowed"] is True and plan_ok["dry_run"] is True and plan_ok["written"] is False
    assert not (bundle / "metrics" / "net_revenue.md").exists()

    write_ok = plan_fn(
        "metrics/net_revenue",
        {"type": "Metric", "title": "Net Revenue"},
        "# Net Revenue\n\nGross revenue minus refunds.\n",
        bundle_path=str(bundle),
        dry_run=False,
    )
    assert write_ok["allowed"] is True and write_ok["written"] is True
    assert (bundle / "metrics" / "net_revenue.md").is_file()

    # 5. Summary helper targets gemini-3.5-flash-lite & preview_index_regeneration defaults dry_run=True
    assert enricher_mod.SUMMARY_MODEL == "gemini-3.5-flash-lite"
    summary = summary_fn("metrics", ["metrics/net_revenue"], use_llm=False)
    assert summary["model"] == "gemini-3.5-flash-lite" and summary["summary"]

    idx_preview = index_fn(bundle_path=str(bundle))
    assert idx_preview["allowed"] is True and idx_preview["dry_run"] is True
    assert not (bundle / "metrics" / "index.md").exists()


# =============================================================================
# 4. okf_capstone_workflow (ADK 2.15 Workflow + ScriptedLlm + InMemoryRunner) & Skills
# =============================================================================


def test_capstone_workflow_runs_with_scripted_llm_and_in_memory_runner(tmp_path: Path) -> None:
    assert isinstance(wf_mod.root_agent, Workflow)
    assert len(wf_mod.root_agent.edges) == 3
    for edge in wf_mod.root_agent.edges:
        endpoints = edge if isinstance(edge, tuple) else (getattr(edge, "from_node", None), getattr(edge, "to_node", None))
        for ep in endpoints:
            if ep is not None and ep != START and not isinstance(ep, str):
                assert isinstance(ep, LlmAgent)

    cfg = config.load_config(
        environ={"GOOGLE_CLOUD_PROJECT": "acme-wf-test"},
        env_path=tmp_path / ".env",
    )
    call_log: list[tuple[int, str, str]] = []
    ctr = [0]
    scripted = ScriptedLlm(
        responses=[
            "Stage 1: Located computations/gross-margin-period (human-reviewed, stable).",
            "Stage 2: Attested BigQuery job verified 4-component COGS gross margin = 44.66%.",
            "Stage 3: Q1 gross margin is 44.66% [computations/gross-margin-period].",
        ]
    )
    wf = wf_mod.build_workflow(
        model=scripted,
        cfg=cfg,
        dlp_client=NonceDlpSpy(call_log, ctr, "wf1"),
        ma_client=FakeModelArmorClient(call_log, ctr, modelarmor_v1.FilterMatchState.NO_MATCH_FOUND),
    )

    async def _run() -> list[Any]:
        runner = InMemoryRunner(node=wf, app_name="okf_adk_unit_test")
        return await runner.run_debug("Compute Q1 gross margin", quiet=True)

    events = asyncio.run(_run())
    assert len(events) >= 3
    assert len(scripted.recorded_requests) == 3


def test_skills_cli_wrappers_validate_and_scan() -> None:
    val_script = WORKSHOP_ROOT / "skills" / "okf-bundle-author" / "scripts" / "validate.py"
    scan_script = WORKSHOP_ROOT / "skills" / "okf-trust-consumer" / "scripts" / "scan.py"
    assert val_script.is_file() and scan_script.is_file()

    val_mod = _load_script_module(val_script, "_test_skill_validate_cli")
    scan_mod = _load_script_module(scan_script, "_test_skill_scan_cli")

    v_buf = io.StringIO()
    with contextlib.redirect_stdout(v_buf):
        rc_v = val_mod.main([str(ACME_V03), "--json"])
    assert rc_v == 0 and json.loads(v_buf.getvalue())["ok"] is True

    v_strict_buf = io.StringIO()
    with contextlib.redirect_stdout(v_strict_buf):
        rc_vs = val_mod.main([str(ACME_V03), "--strict", "--json"])
    assert rc_vs == 1

    s_buf = io.StringIO()
    with contextlib.redirect_stdout(s_buf):
        rc_s = scan_mod.main([str(ACME_V03), "--current", "--json"])
    assert rc_s == 0
    scan_data = json.loads(s_buf.getvalue())
    assert scan_data


# =============================================================================
# 5. Adversarial Regression Tests (Cross-Project, Trust Override & Reserved Files)
# =============================================================================


def test_attested_analyst_blocks_comma_join_project_id_arg_and_unset_project(
    tmp_path: Path,
) -> None:
    """Layer 1 `before_tool_callback` must fail closed on comma-joins, `project_id` tool args, and unset project."""
    cfg = config.load_config(
        environ={"GOOGLE_CLOUD_PROJECT": "acme-analyst-test"},
        env_path=tmp_path / ".env",
    )
    before_cb = analyst_mod.make_trust_gate_before_tool(cfg)

    for bad_args in (
        # Comma-join cross-project FQN smuggling in GoogleSQL FROM clause
        {
            "query": (
                "SELECT * FROM `acme-analyst-test.okf_workshop.orders`, "
                "`rogue-proj.secret_ds.payroll`"
            )
        },
        # BigQueryToolset execute_sql / get_table_info cross-project `project_id` argument
        {
            "project_id": "rogue-proj",
            "query": "SELECT * FROM secret_ds.payroll LIMIT 5",
        },
        {
            "project_id": "rogue-proj",
            "dataset_id": "secret_ds",
            "table_id": "payroll",
        },
    ):
        res = before_cb(None, bad_args, None)
        assert isinstance(res, dict) and res.get("blocked") is True and res.get("bytes_billed") == 0, (
            f"Expected Layer 1 block for {bad_args!r}, got {res!r}"
        )

    # When GOOGLE_CLOUD_PROJECT is unset/placeholder, 3-part cross-project FQNs must still fail closed.
    unset_cb = analyst_mod.make_trust_gate_before_tool(config.OkfConfig(project_id=""))
    unset_res = unset_cb(
        None,
        {"query": "SELECT * FROM `rogue-proj.secret_ds.orders` LIMIT 5"},
        None,
    )
    assert (
        isinstance(unset_res, dict)
        and unset_res.get("blocked") is True
        and unset_res.get("bytes_billed") == 0
    ), f"Unset project config failed open on cross-project FQN: {unset_res!r}"


def test_attested_analyst_blocks_partial_concept_override_and_llm_allow_unverified(
    tmp_path: Path,
) -> None:
    """Untrusted tool args must not bypass `concept_id` frontmatter checks or flip `allow_unverified`."""
    cfg = config.load_config(
        environ={"GOOGLE_CLOUD_PROJECT": "acme-analyst-test"},
        env_path=tmp_path / ".env",
    )
    before_cb = analyst_mod.make_trust_gate_before_tool(cfg)

    for bad_args in (
        # Deprecated concept paired with partial trust_tier arg must still load and block status=deprecated
        {
            "concept_id": "metrics/gross-margin-legacy",
            "bundle_path": str(ACME_V03),
            "trust_tier": "human-reviewed",
        },
        # Unverified concept paired with partial concept_status arg must still load and block trust_tier=unverified
        {
            "concept_id": "policies/revenue-recognition",
            "bundle_path": str(ACME_V03),
            "concept_status": "stable",
        },
        # Untrusted LLM tool call args must not self-grant allow_unverified=True
        {
            "trust_tier": "unverified",
            "allow_unverified": True,
        },
    ):
        res = before_cb(None, bad_args, None)
        assert isinstance(res, dict) and res.get("blocked") is True and res.get("bytes_billed") == 0, (
            f"Expected Layer 1 block for {bad_args!r}, got {res!r}"
        )


def test_okf_enricher_rejects_reserved_index_and_log_frontmatter_writes(tmp_path: Path) -> None:
    """`plan_enrichment_write` must refuse writing frontmatter to reserved subdirectory `index.md` or `log.md` and block symlink escapes."""
    outside = tmp_path / "outside_dir"
    outside.mkdir()
    bundle = tmp_path / "enrich_reserved_bundle"
    (bundle / "tables").mkdir(parents=True)
    (bundle / "index.md").write_text(
        "---\nokf_version: '0.3'\ntitle: Reserved Guard Test\n---\n# Reserved Guard Test\n",
        encoding="utf-8",
    )
    (bundle / "escape_dir").symlink_to(outside)

    plan_fn, _, _ = enricher_mod.build_enricher_tools(
        allowed_roots=(bundle,),
        allow_disk_writes=True,
    )

    # Path traversal and symlink directory escapes must fail closed even when dry_run=False
    for bad_cid in ("../evil", "/tmp/evil", ".git/evil", "escape_dir/pwned"):
        res = plan_fn(
            bad_cid,
            {"type": "Metric", "title": "Escape"},
            "# Escape\n",
            bundle_path=str(bundle),
            dry_run=False,
        )
        assert res["allowed"] is False and res["written"] is False, res
    assert not (outside / "pwned.md").exists()

    # Subdirectory index.md (E201) and log.md (E202) MUST stay frontmatter-free per OKF v0.3
    for reserved_cid in ("tables/index", "log"):
        res = plan_fn(
            reserved_cid,
            {"type": "Metric", "title": "Invalid Reserved Concept"},
            "# Invalid\n",
            bundle_path=str(bundle),
            dry_run=False,
        )
        assert res["allowed"] is False and res["written"] is False, (
            f"Expected reserved file write {reserved_cid!r} to be blocked, got {res!r}"
        )
    assert not (bundle / "tables" / "index.md").exists()
    assert not (bundle / "log.md").exists()


def test_dg01_default_adk_tools_confine_roots_and_block_autonomous_writes(tmp_path: Path) -> None:
    """DG-01: Default LLM tools reject out-of-bundle paths and refuse autonomous disk writes."""
    ext_bundle = tmp_path / "external_unlisted_bundle"
    (ext_bundle / "metrics").mkdir(parents=True)
    (ext_bundle / "index.md").write_text("---\nokf_version: '0.3'\ntitle: Ext\n---\n", encoding="utf-8")
    (ext_bundle / "metrics" / "sample.md").write_text(
        "---\ntype: Metric\ntitle: External Sample\n---\n# External\n",
        encoding="utf-8",
    )

    # 1. Default enricher rejects out-of-bundle tmp_path
    ext_plan = enricher_mod.plan_enrichment_write(
        "metrics/sample",
        {"type": "Metric", "title": "Probe"},
        "# Probe\n",
        bundle_path=str(ext_bundle),
        dry_run=True,
    )
    assert ext_plan["allowed"] is False and ext_plan["written"] is False

    # 2. Default enricher refuses autonomous disk writes (dry_run=False) even inside allowed bundle
    no_write = enricher_mod.plan_enrichment_write(
        "metrics/dg01_should_not_write",
        {"type": "Metric", "title": "Blocked Write"},
        "# Blocked\n",
        bundle_path=str(ACME_V03),
        dry_run=False,
    )
    assert no_write["allowed"] is False and no_write["written"] is False
    assert not (ACME_V03 / "metrics" / "dg01_should_not_write.md").exists()

    no_idx_write = enricher_mod.preview_index_regeneration(
        bundle_path=str(ACME_V03),
        dry_run=False,
    )
    assert no_idx_write["allowed"] is False

    # 3. Default bundle_navigator rejects out-of-bundle tmp_path
    nav_scan = nav_mod.scan_okf_concepts(bundle_path=str(ext_bundle))
    assert nav_scan.get("allowed") is False and nav_scan.get("count") == 0

    nav_inspect = nav_mod.inspect_okf_concept("metrics/sample", bundle_path=str(ext_bundle))
    assert nav_inspect["allowed"] is False

    # 4. Default attested_analyst rejects out-of-bundle tmp_path
    att_res = analyst_mod.verify_sql_attestation(
        "metrics/sample",
        "fake-job-0001",
        bundle_path=str(ext_bundle),
    )
    assert att_res["ok"] is False
