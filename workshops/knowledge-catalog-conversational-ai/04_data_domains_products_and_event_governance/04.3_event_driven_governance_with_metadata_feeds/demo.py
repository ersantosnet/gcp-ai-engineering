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
"""Lesson 04.3 demo: Metadata Change Feeds (Pub/Sub signature-only payloads & cache invalidation)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from google.cloud import dataplex_v1  # noqa: E402
from kc_ai_lab.catalog_ops import build_bigquery_entry_name, get_catalog_client  # noqa: E402
from kc_ai_lab.config import KcAiConfig, load_config, mask_identifier  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from kc_ai_lab.sanitizer import sanitize_text  # noqa: E402

DEMO_PLACEHOLDER_PROJECT = "your-gcp-project-id"
REQUIRED_APIS: tuple[str, ...] = ("dataplex.googleapis.com", "pubsub.googleapis.com")
FEED_ACTIVATION_LAG_MINUTES = 10

HIGH_SIGNAL_ASPECT_TYPES: tuple[str, ...] = (
    "projects/dataplex-types/locations/global/aspectTypes/schema",
    "projects/dataplex-types/locations/global/aspectTypes/overview",
    "projects/dataplex-types/locations/global/aspectTypes/data-quality-scorecard",
)


@dataclass(frozen=True, slots=True)
class MetadataSignatureEvent:
    """Signature-only `metadataFeeds` notification (never contains full aspect body)."""

    entry_name: str
    change_type: str  # CREATE | UPDATE | DELETE
    event_time_iso: str
    updated_aspect_keys: tuple[str, ...] = ()

    @property
    def idempotency_key(self) -> str:
        raw = json.dumps(
            {
                "entry": self.entry_name,
                "change_type": self.change_type.upper(),
                "event_time": self.event_time_iso,
                "aspects": sorted(self.updated_aspect_keys),
            },
            sort_keys=True,
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]

    @property
    def event_epoch(self) -> float:
        return datetime.fromisoformat(self.event_time_iso.replace("Z", "+00:00")).timestamp()


@dataclass
class ContextCacheInvalidator:
    """Idempotent subscriber state tracking deduplication, ordering, cache evictions & drift."""

    context_cache: dict[str, str] = field(default_factory=dict)
    seen_keys: set[str] = field(default_factory=set)
    last_event_epoch: dict[str, float] = field(default_factory=dict)
    drift_alerts: list[dict[str, Any]] = field(default_factory=list)

    def handle_event(
        self,
        event: MetadataSignatureEvent,
        *,
        hydrator: Callable[[str], dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Process one signature-only notification safely under at-least-once delivery."""
        key = event.idempotency_key
        if key in self.seen_keys:
            return {"status": "duplicate_skipped", "idempotency_key": key}

        prev_ts = self.last_event_epoch.get(event.entry_name)
        if prev_ts is not None and event.event_epoch < prev_ts:
            self.seen_keys.add(key)
            return {"status": "stale_reordered_skipped", "idempotency_key": key}

        self.seen_keys.add(key)
        self.last_event_epoch[event.entry_name] = event.event_epoch
        evicted = self.context_cache.pop(event.entry_name, None) is not None
        change = event.change_type.upper()

        if change == "DELETE":
            return {
                "status": "evicted_deleted",
                "evicted": evicted,
                "hydrated": False,
                "idempotency_key": key,
            }

        drift_kinds = [
            aspect.rsplit(".", 1)[-1]
            for aspect in event.updated_aspect_keys
            if any(tok in aspect for tok in ("schema", "data-quality-scorecard"))
        ]
        if drift_kinds:
            self.drift_alerts.append(
                {
                    "entry_name": event.entry_name,
                    "change_type": change,
                    "event_time": event.event_time_iso,
                    "drift_aspects": sorted(set(drift_kinds)),
                }
            )

        hydrated_payload = hydrator(event.entry_name) if hydrator is not None else None
        return {
            "status": "evicted_and_queued_hydration" if hydrated_payload is None else "hydrated",
            "evicted": evicted,
            "hydrated": hydrated_payload is not None,
            "drift_aspects": sorted(set(drift_kinds)),
            "idempotency_key": key,
        }


def build_metadata_feed(
    *,
    project_id: str,
    pubsub_topic_id: str = "kc-ai-metadata-feeds",
    entry_groups: Sequence[str] = (),
) -> dataplex_v1.MetadataFeed:
    """Build a filtered `dataplex_v1.MetadataFeed` targeting `kc-ai-metadata-feeds`."""
    if entry_groups:
        scope = dataplex_v1.MetadataFeed.Scope(entry_groups=list(entry_groups))
    else:
        scope = dataplex_v1.MetadataFeed.Scope(projects=[f"projects/{project_id}"])
    return dataplex_v1.MetadataFeed(
        scope=scope,
        filters=dataplex_v1.MetadataFeed.Filters(
            entry_types=["projects/dataplex-types/locations/global/entryTypes/bigquery-table"],
            aspect_types=list(HIGH_SIGNAL_ASPECT_TYPES),
            change_types=[
                dataplex_v1.MetadataFeed.Filters.ChangeType.CREATE,
                dataplex_v1.MetadataFeed.Filters.ChangeType.UPDATE,
                dataplex_v1.MetadataFeed.Filters.ChangeType.DELETE,
            ],
        ),
        pubsub_topic=f"projects/{project_id}/topics/{pubsub_topic_id}",
        labels={"workshop": "kc-ai", "lesson": "04-3"},
    )


def hydrate_entry_live(client: Any, entry_name: str) -> dict[str, Any]:
    """Hydrate authoritative entry metadata from Knowledge Catalog via `lookup_entry`."""
    parent = "/".join(entry_name.split("/")[:4])
    entry = client.lookup_entry(
        request=dataplex_v1.LookupEntryRequest(name=parent, entry=entry_name)
    )
    return {
        "name": entry.name,
        "entry_type": entry.entry_type,
        "aspect_keys": sorted(entry.aspects.keys()),
    }


def build_plan(cfg: KcAiConfig) -> list[str]:
    """Return deterministic Lesson 04.3 execution steps."""
    proj = cfg.masked_project_id if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT
    return [
        f"1. Construct filtered `MetadataFeed` targeting `projects/{proj}/topics/{cfg.pubsub_topic}` (~10-min activation lag)",
        "2. Exercise idempotent signature-only event handler (initial UPDATE, duplicate delivery, out-of-order replay, DELETE)",
        "3. Verify incremental cache invalidation evicts only affected entry key (untouched entries remain warm)",
        "4. Emit drift alert on `schema` and `data-quality-scorecard` signature changes",
        "5. In live mode, list existing feeds and run `create_metadata_feed(validate_only=True)` plus `lookup_entry` hydration",
    ]


def run_dry_run(cfg: KcAiConfig) -> dict[str, Any]:
    """Validate `MetadataFeed` protobuf and idempotent cache-invalidation state machine offline."""
    project_id = cfg.project_id if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT
    feed = build_metadata_feed(project_id=project_id, pubsub_topic_id=cfg.pubsub_topic)
    claims_entry = build_bigquery_entry_name(
        project_id, cfg.bq_location, cfg.bq_dataset, "ins_claims_txn"
    )
    retail_entry = build_bigquery_entry_name(
        project_id, cfg.bq_location, cfg.bq_dataset, "retail_fct_orders_certified"
    )

    invalidator = ContextCacheInvalidator(
        context_cache={
            claims_entry: "cached_yaml_claims_v1",
            retail_entry: "cached_yaml_retail_v1",
        }
    )
    ev_update = MetadataSignatureEvent(
        entry_name=claims_entry,
        change_type="UPDATE",
        event_time_iso="2026-12-06T14:05:00Z",
        updated_aspect_keys=("dataplex-types.global.data-quality-scorecard",),
    )
    ev_stale = MetadataSignatureEvent(
        entry_name=claims_entry,
        change_type="UPDATE",
        event_time_iso="2026-12-06T13:50:00Z",
        updated_aspect_keys=("dataplex-types.global.overview",),
    )
    r1 = invalidator.handle_event(ev_update)
    r2 = invalidator.handle_event(ev_update)  # duplicate at-least-once delivery
    r3 = invalidator.handle_event(ev_stale)  # out-of-order replay

    return {
        "project": mask_identifier(project_id) if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT,
        "pubsub_topic": cfg.pubsub_topic,
        "activation_lag_minutes": FEED_ACTIVATION_LAG_MINUTES,
        "filtered_aspect_types": len(feed.filters.aspect_types),
        "change_types": [c.name for c in feed.filters.change_types],
        "event_outcomes": {
            "first_update": r1["status"],
            "duplicate_update": r2["status"],
            "reordered_stale_update": r3["status"],
        },
        "claims_evicted": claims_entry not in invalidator.context_cache,
        "retail_still_cached": retail_entry in invalidator.context_cache,
        "drift_alerts_emitted": len(invalidator.drift_alerts),
    }


def run_live(cfg: KcAiConfig) -> int:
    """List live metadata feeds, validate feed creation, and hydrate one live entry."""
    from google.api_core.exceptions import GoogleAPICallError

    client = get_catalog_client(cfg)
    parent = f"projects/{cfg.project_id}/locations/global"
    try:
        feeds = list(client.list_metadata_feeds(parent=parent))
        print(f"[04.3][live] Found {len(feeds)} existing metadataFeed(s) in global.")
    except GoogleAPICallError as exc:
        print(
            "[04.3][live] list_metadata_feeds notice: "
            f"{sanitize_text(str(exc), project_id=cfg.project_id)}"
        )

    feed = build_metadata_feed(project_id=cfg.project_id, pubsub_topic_id=cfg.pubsub_topic)
    feed_id = f"kc-ai-l043-feed-{uuid.uuid4().hex[:8]}"
    try:
        client.create_metadata_feed(
            request=dataplex_v1.CreateMetadataFeedRequest(
                parent=parent,
                metadata_feed_id=feed_id,
                metadata_feed=feed,
                validate_only=True,
            )
        )
        print(f"[04.3][live] create_metadata_feed(validate_only=True) passed for {feed_id}")
    except GoogleAPICallError as exc:
        print(
            "[04.3][live] create_metadata_feed validate_only notice: "
            f"{sanitize_text(str(exc), project_id=cfg.project_id)}"
        )

    entry_name = build_bigquery_entry_name(
        cfg.project_id, cfg.bq_location, cfg.bq_dataset, "retail_fct_orders_certified"
    )
    try:
        hydrated = hydrate_entry_live(client, entry_name)
        print(
            "[04.3][live] Hydrated retail_fct_orders_certified with "
            f"{len(hydrated['aspect_keys'])} aspect key(s)."
        )
    except GoogleAPICallError as exc:
        print(
            "[04.3][live] lookup_entry hydration notice: "
            f"{sanitize_text(str(exc), project_id=cfg.project_id)}"
        )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 04.3: Event-Driven Governance with Metadata Change Feeds."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print execution plan and exit.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate MetadataFeed proto and idempotent cache invalidation offline.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        if args.print_plan:
            print("[04.3][plan]")
            for step in build_plan(cfg):
                print(f"  {step}")
        if args.dry_run:
            print(json.dumps(run_dry_run(cfg), indent=2))
        return 0

    cfg = verify_gcp_preflight(check_live_apis=True, required_apis=REQUIRED_APIS)
    return run_live(cfg)


if __name__ == "__main__":
    raise SystemExit(main())
