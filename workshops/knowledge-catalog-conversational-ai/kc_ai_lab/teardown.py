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
"""Deterministic reverse-dependency owner-scoped cloud resource teardown."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from kc_ai_lab.config import KcAiConfig
from kc_ai_lab.ledger import active_resources, mark_resource_status

TEARDOWN_ORDER: tuple[str, ...] = (
    "conversation",
    "data_agent",
    "metadata_feed",
    "data_product",
    "data_domain",
    "data_scan",
    "entry_link",
    "glossary_term",
    "glossary_category",
    "glossary",
    "entry",
    "entry_group",
    "aspect_type",
    "model_armor_template",
    "bq_view",
    "bq_table",
    "gcs_object",
    "pubsub_subscription",
)


@dataclass
class TeardownReport:
    """Summary returned by `teardown_owner`."""

    owner_tag: str
    dry_run: bool
    deleted: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    failed: list[dict[str, str]] = field(default_factory=list)
    remaining_active: int = 0


def _order_key(item: dict[str, Any]) -> tuple[int, str]:
    kind = str(item.get("kind", ""))
    rank = TEARDOWN_ORDER.index(kind) if kind in TEARDOWN_ORDER else len(TEARDOWN_ORDER)
    return rank, str(item.get("resource_id", ""))


def _is_not_found(exc: Exception) -> bool:
    name = type(exc).__name__.lower()
    return "notfound" in name or "404" in str(exc)


def _delete_live_resource(kind: str, resource_id: str, cfg: KcAiConfig) -> None:
    """Delete a single tracked GCP resource, treating 404 NotFound as already deleted."""
    from google.api_core.client_options import ClientOptions

    opts = ClientOptions(quota_project_id=cfg.project_id) if cfg.is_valid_project else None

    if kind in {"bq_table", "bq_view"}:
        from google.cloud import bigquery

        client = bigquery.Client(project=cfg.project_id, location=cfg.bq_location)
        client.delete_table(resource_id, not_found_ok=True)
        return

    if kind == "gcs_object":
        from google.cloud import storage

        if not resource_id.startswith("gs://"):
            raise ValueError(f"Expected gs:// URI for gcs_object, got {resource_id!r}")
        bucket_name, _, blob_name = resource_id.removeprefix("gs://").partition("/")
        client = storage.Client(project=cfg.project_id)
        blob = client.bucket(bucket_name).blob(blob_name)
        try:
            blob.delete()
        except Exception as exc:
            if not _is_not_found(exc):
                raise
        return

    if kind == "model_armor_template":
        from google.cloud import modelarmor_v1

        endpoint = f"modelarmor.{cfg.resource_region}.rep.googleapis.com"
        ma_opts = ClientOptions(
            api_endpoint=endpoint,
            quota_project_id=cfg.project_id if cfg.is_valid_project else None,
        )
        client = modelarmor_v1.ModelArmorClient(client_options=ma_opts)
        try:
            client.delete_template(request={"name": resource_id})
        except Exception as exc:
            if not _is_not_found(exc):
                raise
        return

    if kind == "data_agent":
        from google.cloud import geminidataanalytics

        client = geminidataanalytics.DataAgentServiceClient(client_options=opts)
        try:
            op = client.delete_data_agent(name=resource_id)
            if hasattr(op, "result"):
                op.result(timeout=120)
        except Exception as exc:
            if not _is_not_found(exc):
                raise
        return

    if kind == "conversation":
        from google.cloud import geminidataanalytics

        client = geminidataanalytics.DataChatServiceClient(client_options=opts)
        try:
            client.delete_conversation(name=resource_id)
        except Exception as exc:
            if not _is_not_found(exc):
                raise
        return

    if kind in {"entry_link", "entry", "entry_group", "aspect_type", "metadata_feed"}:
        from google.cloud import dataplex_v1

        client = dataplex_v1.CatalogServiceClient(client_options=opts)
        try:
            if kind == "entry_link":
                client.delete_entry_link(name=resource_id)
            elif kind == "entry":
                client.delete_entry(name=resource_id)
            elif kind == "entry_group":
                client.delete_entry_group(name=resource_id).result(timeout=120)
            elif kind == "aspect_type":
                client.delete_aspect_type(name=resource_id).result(timeout=120)
            elif kind == "metadata_feed":
                client.delete_metadata_feed(name=resource_id).result(timeout=120)
        except Exception as exc:
            if not _is_not_found(exc):
                raise
        return

    if kind in {"glossary", "glossary_category", "glossary_term"}:
        from google.cloud import dataplex_v1

        client = dataplex_v1.BusinessGlossaryServiceClient(client_options=opts)
        try:
            if kind == "glossary_term":
                client.delete_glossary_term(name=resource_id)
            elif kind == "glossary_category":
                client.delete_glossary_category(name=resource_id)
            else:
                client.delete_glossary(name=resource_id).result(timeout=120)
        except Exception as exc:
            if not _is_not_found(exc):
                raise
        return

    if kind == "data_scan":
        from google.cloud import dataplex_v1

        client = dataplex_v1.DataScanServiceClient(client_options=opts)
        try:
            client.delete_data_scan(name=resource_id, force=True).result(timeout=120)
        except Exception as exc:
            if not _is_not_found(exc):
                raise
        return

    if kind == "data_product":
        from google.cloud import dataplex_v1

        client = dataplex_v1.DataProductServiceClient(client_options=opts)
        try:
            client.delete_data_product(name=resource_id).result(timeout=120)
        except Exception as exc:
            if not _is_not_found(exc):
                raise
        return

    if kind == "pubsub_subscription":
        from google.cloud import pubsub_v1

        client = pubsub_v1.SubscriberClient(client_options=opts)
        try:
            client.delete_subscription(request={"subscription": resource_id})
        except Exception as exc:
            if not _is_not_found(exc):
                raise
        return

    raise ValueError(f"Unsupported teardown resource kind: {kind!r}")


def teardown_owner(
    owner_tag: str,
    cfg: KcAiConfig,
    *,
    dry_run: bool = False,
    all_owners: bool = False,
    ledger_path: Path | None = None,
    deleter: Callable[[str, str, KcAiConfig], None] | None = None,
) -> TeardownReport:
    """Clean up active ledger items scoped to `owner_tag` (or all owners if `all_owners=True`)."""
    scope_owner = None if all_owners else owner_tag
    items = sorted(active_resources(owner_tag=scope_owner, ledger_path=ledger_path), key=_order_key)
    report = TeardownReport(owner_tag="*" if all_owners else owner_tag, dry_run=dry_run)
    delete_fn = deleter or _delete_live_resource

    for item in items:
        kind = str(item["kind"])
        res_id = str(item["resource_id"])
        item_owner = str(item.get("owner_tag", "default"))
        label = f"{kind}:{res_id}"
        if dry_run:
            report.skipped.append(label)
            continue
        try:
            delete_fn(kind, res_id, cfg)
            mark_resource_status(
                kind,
                res_id,
                "DELETED",
                expected_owner_tag=item_owner,
                ledger_path=ledger_path,
            )
            report.deleted.append(label)
        except Exception as exc:
            mark_resource_status(
                kind,
                res_id,
                "FAILED",
                expected_owner_tag=item_owner,
                error=str(exc),
                ledger_path=ledger_path,
            )
            report.failed.append({"resource": label, "error": str(exc)})

    report.remaining_active = len(active_resources(owner_tag=scope_owner, ledger_path=ledger_path))
    return report
