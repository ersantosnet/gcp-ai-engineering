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
"""Lesson 04.3 reference solution: Idempotent signature-only Pub/Sub batch processor."""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, MutableMapping, Sequence
from datetime import datetime
from typing import Any


def _to_epoch(iso_ts: str) -> float:
    return datetime.fromisoformat(iso_ts.replace("Z", "+00:00")).timestamp()


def process_signature_batch(
    messages: Sequence[Mapping[str, Any]],
    *,
    context_cache: MutableMapping[str, str],
) -> dict[str, Any]:
    """Process signature-only Pub/Sub dicts idempotently and return hydration targets."""
    seen: set[tuple[str, str, str, tuple[str, ...]]] = set()
    latest_epoch: dict[str, float] = {}
    to_hydrate: set[str] = set()
    evicted: list[str] = []
    skipped = 0

    for msg in messages:
        entry = str(msg["entry_name"]).strip()
        change = str(msg["change_type"]).strip().upper()
        ts_str = str(msg["event_time"]).strip()
        aspects = tuple(sorted(str(a) for a in msg.get("updated_aspect_keys", ())))
        dedup_key = (entry, change, ts_str, aspects)
        if dedup_key in seen:
            skipped += 1
            continue
        ts_epoch = _to_epoch(ts_str)
        if entry in latest_epoch and ts_epoch < latest_epoch[entry]:
            seen.add(dedup_key)
            skipped += 1
            continue

        seen.add(dedup_key)
        latest_epoch[entry] = ts_epoch
        if context_cache.pop(entry, None) is not None:
            evicted.append(entry)
        if change == "DELETE":
            to_hydrate.discard(entry)
        else:
            to_hydrate.add(entry)

    return {
        "to_hydrate": sorted(to_hydrate),
        "evicted": evicted,
        "skipped": skipped,
    }


def compute_polling_vs_feed_savings(
    *,
    catalog_entries: int,
    poll_interval_hours: float,
    filtered_events_per_hour: int,
) -> float:
    """Return fractional RPC reduction (`0.0` to `1.0`) achieved by `metadataFeeds` vs polling."""
    if catalog_entries <= 0 or poll_interval_hours <= 0 or filtered_events_per_hour < 0:
        raise ValueError("Entries and poll interval must be positive; events must be non-negative.")
    polling_rate = catalog_entries / poll_interval_hours
    return max(0.0, 1.0 - (filtered_events_per_hour / polling_rate))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 04.3 reference solution.")
    parser.add_argument("--print-plan", action="store_true", help="Print solution plan and exit.")
    parser.add_argument("--dry-run", action="store_true", help="Verify solution offline and exit.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan:
        print("[04.3][solution][plan]")
        print("  1. Replay UPDATE, duplicate UPDATE, older UPDATE, and DELETE on 3-entry cache")
        print("  2. Assert deleted entry is evicted without queuing hydration")
        print("  3. Compute RPC reduction for 10,000 entries polled every 15 min vs 120 events/hr")
        if not args.dry_run:
            return 0

    cache = {"e_claims": "yaml1", "e_temp": "yaml2", "e_retail": "yaml3"}
    batch = [
        {
            "entry_name": "e_claims",
            "change_type": "UPDATE",
            "event_time": "2026-12-06T12:10:00Z",
            "updated_aspect_keys": ["data-quality-scorecard"],
        },
        {
            "entry_name": "e_claims",
            "change_type": "UPDATE",
            "event_time": "2026-12-06T12:10:00Z",
            "updated_aspect_keys": ["data-quality-scorecard"],
        },
        {
            "entry_name": "e_claims",
            "change_type": "UPDATE",
            "event_time": "2026-12-06T12:00:00Z",
            "updated_aspect_keys": ["overview"],
        },
        {
            "entry_name": "e_temp",
            "change_type": "DELETE",
            "event_time": "2026-12-06T12:12:00Z",
            "updated_aspect_keys": [],
        },
    ]
    res = process_signature_batch(batch, context_cache=cache)
    assert res["to_hydrate"] == ["e_claims"]
    assert res["evicted"] == ["e_claims", "e_temp"]
    assert res["skipped"] == 2
    assert list(cache.keys()) == ["e_retail"]

    savings = compute_polling_vs_feed_savings(
        catalog_entries=10_000,
        poll_interval_hours=0.25,
        filtered_events_per_hour=120,
    )
    assert round(savings, 4) == 0.997
    print(
        json.dumps(
            {
                "status": "ok",
                "batch_result": res,
                "remaining_warm_cache": list(cache.keys()),
                "rpc_savings_pct": round(savings * 100.0, 2),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
