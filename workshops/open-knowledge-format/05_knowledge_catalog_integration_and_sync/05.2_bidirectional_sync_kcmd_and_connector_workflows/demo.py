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
"""Lesson 05.2 demo: Idempotent Path A push/pull/diff, orphan detection, kcmd preview, and Knowledge Studio caps."""

from __future__ import annotations

import argparse
import copy
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.catalog_bridge import (  # noqa: E402
    DATAPLEX_READ_QUOTA_RPM,
    DATAPLEX_WRITE_QUOTA_RPM,
    command_builder,
    diff_bundle_vs_catalog,
    pull_bundle_from_catalog,
    push_bundle_to_catalog,
)
from okf_lab.config import load_config  # noqa: E402
from okf_lab.migration import (  # noqa: E402
    detect_bundle_layout,
    export_v03_to_v02_context_set,
    migrate_v02_to_v03,
)

BUNDLE_V03_DIR = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
CONTEXT_SET_V02_DIR = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v02_context_set"

KNOWLEDGE_STUDIO_LIMITS: dict[str, Any] = {
    "max_target_resources_per_task": 500,
    "max_enrichment_tasks_per_context_set": 1,
    "max_agent_tasks_per_project_region": 100,
    "default_min_confidence": 0.85,
    "default_max_eval_drop_pp": 5.0,
    "default_max_invalid_proposals": 0,
}


class InMemoryCatalogStore:
    """Minimal pure-Python catalog store implementing `list_entries`, `create_entry`, and `update_entry`."""

    def __init__(self) -> None:
        self.entries: dict[str, dict[str, Any]] = {}

    def list_entries(self, *, request: Mapping[str, Any]) -> list[dict[str, Any]]:
        parent = str(request.get("parent", ""))
        prefix = f"{parent}/entries/" if parent else ""
        return [
            copy.deepcopy(entry)
            for name, entry in sorted(self.entries.items())
            if not prefix or name.startswith(prefix)
        ]

    def create_entry(self, *, request: Mapping[str, Any]) -> dict[str, Any]:
        entry = copy.deepcopy(dict(request["entry"]))
        self.entries[str(entry["name"])] = entry
        return entry

    def update_entry(self, *, request: Mapping[str, Any]) -> dict[str, Any]:
        entry = copy.deepcopy(dict(request["entry"]))
        self.entries[str(entry["name"])] = entry
        return entry


def run_demo(*, dry_run: bool = True) -> dict[str, Any]:
    """Demonstrate idempotent Path A sync, orphan diff, v0.2<->v0.3 bridge, and docs-only kcmd preview."""
    cfg = load_config(environ={"GOOGLE_CLOUD_PROJECT": "acme-retail-demo"})
    store = InMemoryCatalogStore()

    # 1. Dry-run preview against empty catalog
    dry_preview = push_bundle_to_catalog(BUNDLE_V03_DIR, cfg, catalog_client=store, dry_run=True)

    # 2. First sync pass into in-memory store, then idempotent second pass
    pass1 = push_bundle_to_catalog(BUNDLE_V03_DIR, cfg, catalog_client=store, dry_run=False)
    pass2 = push_bundle_to_catalog(BUNDLE_V03_DIR, cfg, catalog_client=store, dry_run=False)

    # 3. Introduce remote drift (one modified description + one orphaned deleted entry)
    first_name = sorted(store.entries.keys())[0]
    store.entries[first_name]["entry_source"]["description"] = "Drifted manual UI edit"
    orphan_name = f"{cfg.entry_group_name}/entries/metrics--retired-kpi"
    store.entries[orphan_name] = {
        "name": orphan_name,
        "entry_source": {"display_name": "Retired KPI", "description": "Orphaned entry", "labels": {}},
        "aspects": {},
    }
    drift_diff = diff_bundle_vs_catalog(BUNDLE_V03_DIR, store.entries, cfg)

    # 4. Pull preview back into OkfDocument metadata (strictly read-only; no disk writes)
    pulled = pull_bundle_from_catalog(cfg, catalog_client=store, target_dir=None, dry_run=True)

    # 5. Bidirectional v0.2 <-> v0.3 dry-run migration previews (zero source mutation)
    v02_layout = detect_bundle_layout(CONTEXT_SET_V02_DIR)
    upgrade_report = migrate_v02_to_v03(
        CONTEXT_SET_V02_DIR, WORKSHOP_ROOT / ".staging" / "v03_preview", dry_run=True
    )
    export_report = export_v03_to_v02_context_set(
        BUNDLE_V03_DIR, WORKSHOP_ROOT / ".staging" / "v02_preview", dry_run=True
    )

    # 6. Docs-only `@google-cloud/kcmd` CLI previews (never executes subprocesses)
    kcmd_previews = {
        action: command_builder(action, bundle_path="data/bundles/acme_retail_v02_context_set", dry_run=True)
        for action in ("init", "status", "pull", "push", "mcp")
    }

    return {
        "lesson": "05.2_bidirectional_sync_kcmd_and_connector_workflows",
        "dry_run": dry_run,
        "quotas": {
            "write_req_per_min": DATAPLEX_WRITE_QUOTA_RPM,
            "read_req_per_min": DATAPLEX_READ_QUOTA_RPM,
            "upstream_demo_note": "Scale is untested beyond the 14-file demo",
        },
        "sync_idempotency": {
            "initial_dry_run_to_create": len(dry_preview["diff"]["to_create"]),
            "pass1_created": len(pass1["created"]),
            "pass2_created": len(pass2["created"]),
            "pass2_updated": len(pass2["updated"]),
            "pass2_unchanged": len(pass2["diff"]["unchanged"]),
        },
        "drift_and_orphan_detection": {
            "to_update": drift_diff["to_update"],
            "orphaned_remote": drift_diff["orphaned_remote"],
            "unchanged_count": len(drift_diff["unchanged"]),
        },
        "pull_preview_concepts_count": len(pulled["concepts"]),
        "v02_v03_bridge_preview": {
            "context_set_detected_layout": v02_layout,
            "upgrade_files_processed": upgrade_report.files_processed,
            "upgrade_links_rewritten": upgrade_report.links_rewritten,
            "export_files_processed": export_report.files_processed,
            "source_catalog_yaml_untouched": (CONTEXT_SET_V02_DIR / "catalog.yaml").is_file(),
        },
        "kcmd_docs_only_previews": {
            act: {"argv": data["argv"], "package": data["package"], "executed": data["executed"]}
            for act, data in kcmd_previews.items()
        },
        "kcmd_supply_chain_warning": kcmd_previews["push"]["warning"],
        "knowledge_studio_limits": KNOWLEDGE_STUDIO_LIMITS,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 05.2: Bidirectional Sync, @google-cloud/kcmd & Connector Workflows"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Run offline idempotent diff/push/pull, v0.2<->v0.3 preview, and kcmd preview (default).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    print(json.dumps(run_demo(dry_run=args.dry_run), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
