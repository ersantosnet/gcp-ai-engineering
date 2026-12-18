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
"""Unit tests for Knowledge Catalog Path A bridge, Hosted MCP/Toolbox/kcmd contracts, and static Terraform invariants."""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import pytest
from google.api_core.exceptions import NotFound
from okf_lab import catalog_bridge, config, parser

from tests.fakes import FakeDataplexCatalogClient

WORKSHOP_ROOT = Path(__file__).resolve().parent.parent
ACME_V03 = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
INFRA_DIR = WORKSHOP_ROOT / "infra"

_BANNED_TF_ROLES_AND_PRINCIPALS: tuple[str, ...] = (
    "roles/" + "owner",
    "roles/" + "editor",
    "roles/" + "compute.networkAdmin",
    "roles/" + "dataplex.entryGroupOwner",
    "roles/" + "dataplex.entryOwner",
    "all" + "Users",
    "all" + "AuthenticatedUsers",
)


def _extract_hcl_variable_block(tf_text: str, var_name: str) -> str | None:
    match = re.search(rf'\bvariable\s+"{re.escape(var_name)}"\s*\{{', tf_text)
    if match is None:
        return None
    depth = 1
    idx = match.end()
    while idx < len(tf_text) and depth > 0:
        ch = tf_text[idx]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        idx += 1
    return tf_text[match.end() : idx - 1] if depth == 0 else None


# =============================================================================
# Path A Mapping, Byte/Label Caps & Round-Trip
# =============================================================================


def test_path_a_mapping_caps_and_lossless_roundtrip(tmp_path: Path) -> None:
    cfg = config.load_config(
        environ={"GOOGLE_CLOUD_PROJECT": "acme-catalog-test"},
        env_path=tmp_path / ".env",
    )
    gm_doc = parser.parse_okf_file(ACME_V03, ACME_V03 / "metrics" / "gross-margin.md")
    entry = catalog_bridge.map_okf_doc_to_catalog_entry(gm_doc, cfg)

    assert entry["name"].startswith(f"{cfg.entry_group_name}/entries/")
    assert "/locations/us-central1/" in entry["name"]
    labels = entry["entry_source"]["labels"]
    assert all(v == "true" and len(k) <= catalog_bridge.MAX_LABEL_LEN for k, v in labels.items())

    aspect_key = f"{cfg.project_id}.{cfg.resource_region}.{cfg.aspect_type_id}"
    assert aspect_key in entry["aspects"]
    assert entry["aspects"][aspect_key]["aspect_type"] == cfg.aspect_type_name
    assert catalog_bridge.OVERVIEW_ASPECT_KEY in entry["aspects"]

    restored = catalog_bridge.map_catalog_entry_to_okf_doc(entry, bundle_root=ACME_V03)
    assert restored.concept_id == gm_doc.concept_id
    assert restored.frontmatter["type"] == gm_doc.frontmatter["type"]
    assert restored.frontmatter["title"] == gm_doc.frontmatter["title"]
    assert restored.body == gm_doc.body

    # Enforce 128-char label cap, 120 KB Aspect.data cap, and 100 KiB overview.content cap
    long_tag_doc = parser.OkfDocument(
        concept_id="metrics/long_tag",
        path=tmp_path / "metrics" / "long_tag.md",
        rel_path="metrics/long_tag.md",
        frontmatter={"type": "Metric", "tags": ["a" * 129]},
        body="Body",
        raw_frontmatter="",
        has_frontmatter=True,
        kind="concept",
    )
    with pytest.raises(ValueError):
        catalog_bridge.map_okf_doc_to_catalog_entry(long_tag_doc, cfg)

    huge_aspect_doc = parser.OkfDocument(
        concept_id="metrics/huge_aspect",
        path=tmp_path / "metrics" / "huge_aspect.md",
        rel_path="metrics/huge_aspect.md",
        frontmatter={"type": "Metric", "x-blob": "x" * (catalog_bridge.ASPECT_DATA_MAX_BYTES + 100)},
        body="Body",
        raw_frontmatter="",
        has_frontmatter=True,
        kind="concept",
    )
    with pytest.raises(ValueError):
        catalog_bridge.map_okf_doc_to_catalog_entry(huge_aspect_doc, cfg)

    huge_overview_doc = parser.OkfDocument(
        concept_id="metrics/huge_body",
        path=tmp_path / "metrics" / "huge_body.md",
        rel_path="metrics/huge_body.md",
        frontmatter={"type": "Metric"},
        body="y" * (catalog_bridge.OVERVIEW_MAX_BYTES + 100),
        raw_frontmatter="",
        has_frontmatter=True,
        kind="concept",
    )
    with pytest.raises(ValueError):
        catalog_bridge.map_okf_doc_to_catalog_entry(huge_overview_doc, cfg)


# =============================================================================
# Diff, Idempotent Push/Pull, LookupContext, Lag Retry & Batch Change Requests
# =============================================================================


def test_diff_idempotent_push_and_pull_bundle(tmp_path: Path) -> None:
    cfg = config.load_config(
        environ={"GOOGLE_CLOUD_PROJECT": "acme-catalog-test"},
        env_path=tmp_path / ".env",
    )
    client = FakeDataplexCatalogClient()

    # Dry-run push modifies nothing
    dry_push = catalog_bridge.push_bundle_to_catalog(ACME_V03, cfg, catalog_client=client, dry_run=True)
    assert dry_push["dry_run"] is True and dry_push["created"] == [] and len(client.entries) == 0

    # Live push creates all concepts
    first_push = catalog_bridge.push_bundle_to_catalog(ACME_V03, cfg, catalog_client=client, dry_run=False)
    created_count = len(first_push["created"])
    assert created_count >= 9 and len(client.entries) == created_count

    # Second push is strictly idempotent (zero creates, zero updates, all unchanged)
    second_push = catalog_bridge.push_bundle_to_catalog(ACME_V03, cfg, catalog_client=client, dry_run=False)
    assert second_push["created"] == [] and second_push["updated"] == []
    assert len(second_push["diff"]["unchanged"]) == created_count

    # Mutate one entry remotely and add an orphan to test to_update + orphaned_remote
    first_name = next(iter(client.entries.keys()))
    client.entries[first_name]["entry_source"]["description"] = "mutated remotely"
    orphan_name = f"{cfg.entry_group_name}/entries/orphan--removed"
    client.create_entry(entry={"name": orphan_name, "aspects": {}})

    diff = catalog_bridge.diff_bundle_vs_catalog(ACME_V03, client.entries, cfg)
    assert first_name in diff["to_update"]
    assert orphan_name in diff["orphaned_remote"]

    # Pull into tmp_path
    client.delete_entry(name=orphan_name)
    pull_dir = tmp_path / "pulled_bundle"
    pull_res = catalog_bridge.pull_bundle_from_catalog(
        cfg, catalog_client=client, target_dir=pull_dir, dry_run=False
    )
    assert len(pull_res["written_files"]) == created_count
    assert (pull_dir / "metrics" / "gross-margin.md").is_file()


def test_lookup_entry_context_lag_retry_and_batch_change_bounds(tmp_path: Path) -> None:
    client = FakeDataplexCatalogClient(lag_not_found_count=2)
    entry_name = "projects/acme-catalog-test/locations/us/entryGroups/@bigquery/entries/orders"

    sleeps: list[float] = []
    entry = catalog_bridge.wait_for_bigquery_entry(
        client, entry_name, max_attempts=5, base_delay_s=0.05, sleep_fn=sleeps.append
    )
    assert entry["name"] == entry_name
    assert len(sleeps) == 2 and sleeps[1] >= sleeps[0]

    # Exhausted retries raise TimeoutError (chained from NotFound)
    slow_client = FakeDataplexCatalogClient(lag_not_found_count=10)
    with pytest.raises(TimeoutError) as exc_info:
        catalog_bridge.wait_for_bigquery_entry(
            slow_client, entry_name, max_attempts=2, base_delay_s=0.01, sleep_fn=lambda _s: None
        )
    assert isinstance(exc_info.value.__cause__, NotFound)

    # lookup_entry_context formats & 1..10 bounds
    for fmt in ("yaml", "json", "xml"):
        resp = catalog_bridge.lookup_entry_context(
            client, "acme-catalog-test", "us-central1", [entry_name], output_format=fmt, context_budget=500
        )
        assert isinstance(resp.context, str) and resp.context
        if fmt == "json":
            json.loads(resp.context)

    with pytest.raises(ValueError):
        catalog_bridge.lookup_entry_context(client, "acme-catalog-test", "us-central1", [])
    with pytest.raises(ValueError):
        catalog_bridge.lookup_entry_context(
            client, "acme-catalog-test", "us-central1", [f"r/{i}" for i in range(11)]
        )
    with pytest.raises(ValueError):
        catalog_bridge.lookup_entry_context(
            client, "acme-catalog-test", "us-central1", [entry_name], output_format="toml"
        )

    # build_batch_change_request bounds (1..250) & non-transactional metadata
    with pytest.raises(ValueError):
        catalog_bridge.build_batch_change_request([])
    with pytest.raises(ValueError):
        catalog_bridge.build_batch_change_request([{"op": "upsert_entry"} for _ in range(251)])
    batch = catalog_bridge.build_batch_change_request([{"op": "upsert_entry", "id": "e1"}])
    assert batch["transactional_rollback"] is False


# =============================================================================
# Preview Compliance Gate, Hosted MCP, Toolbox, Docs-Only kcmd & Terraform
# =============================================================================


def test_preview_compliance_gate_mcp_constants_and_docs_only_kcmd() -> None:
    ok_all, blockers_none = catalog_bridge.check_preview_compliance_gate()
    assert ok_all is True and blockers_none == []

    all_blocked, blockers_all = catalog_bridge.check_preview_compliance_gate(
        requires_vpc_sc=True,
        requires_cmek=True,
        requires_drz=True,
        requires_access_transparency=True,
        requires_assured_workloads=True,
    )
    assert all_blocked is False
    assert set(blockers_all) == {
        "vpc_sc",
        "cmek",
        "drz",
        "access_transparency",
        "assured_workloads",
    }

    assert catalog_bridge.MCP_PROTOCOL_VERSION == "2026-07-28"
    assert len(catalog_bridge.HOSTED_MCP_ENDPOINTS) == 3
    unique_tools = {t for ts in catalog_bridge.HOSTED_MCP_ENDPOINTS.values() for t in ts}
    assert len(unique_tools) == 15
    for ep, tools in catalog_bridge.ANALYST_READONLY_MCP_ALLOWLIST.items():
        assert ep in catalog_bridge.HOSTED_MCP_ENDPOINTS
        assert all(not t.startswith(("create_", "update_", "delete_")) for t in tools)

    assert catalog_bridge.MCP_TOOLBOX_PREBUILT_TOOL == "search_aspect_types"
    assert catalog_bridge.SCHEMA_JOIN_PRECEDENCE == (
        "USER",
        "TABLE_CONSTRAINTS",
        "QUERY_HISTORY",
        "AGENT",
    )
    assert catalog_bridge.KCMD_MCP_TOOLS == (
        "pull",
        "push",
        "list-entries",
        "lookup-entry",
        "modify-entry",
    )

    for action in ("init", "pull", "status", "push", "mcp"):
        preview = catalog_bridge.command_builder(action, bundle_path=".")  # type: ignore[arg-type]
        assert preview["executed"] is False
        assert isinstance(preview["argv"], list) and preview["argv"]
        assert "cengler/kcmd" in preview["warning"]

    # AST proof: okf_lab/catalog_bridge.py NEVER imports subprocess
    tree = ast.parse((WORKSHOP_ROOT / "okf_lab" / "catalog_bridge.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert all(a.name != "subprocess" for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.module != "subprocess"


def test_infra_terraform_static_security_and_cidr_invariants() -> None:
    tf_bundle = "\n".join(p.read_text(encoding="utf-8") for p in sorted(INFRA_DIR.glob("*.tf")))
    vars_tf = (INFRA_DIR / "variables.tf").read_text(encoding="utf-8")

    assert "10.44.0.0/24" in tf_bundle
    assert "okf-retail-v03" in tf_bundle
    assert "okf-concept-v03" in tf_bundle
    assert "okf-workshop-dlp-deid" in tf_bundle
    assert "google_data_loss_prevention_deidentify_template" in tf_bundle
    assert "google_model_armor_template" not in tf_bundle
    assert "google_service_account_key" not in tf_bundle
    assert len(re.findall(r"\buser_project_override\s*=\s*true\b", tf_bundle)) >= 2
    assert re.search(r"\bdisable_on_destroy\s*=\s*false\b", tf_bundle) is not None
    assert re.search(r"\buniform_bucket_level_access\s*=\s*true\b", tf_bundle) is not None
    assert re.search(r'\bpublic_access_prevention\s*=\s*"enforced"', tf_bundle) is not None

    for flag in (
        "force_destroy_bucket",
        "enable_network_pga",
        "enable_vpc_flow_logs",
        "enable_budget_alert",
    ):
        block = _extract_hcl_variable_block(vars_tf, flag)
        assert block is not None and re.search(r"\bdefault\s*=\s*false\b", block) is not None

    for banned in _BANNED_TF_ROLES_AND_PRINCIPALS:
        assert banned not in tf_bundle, f"Forbidden IAM string {banned!r} in infra/*.tf"
