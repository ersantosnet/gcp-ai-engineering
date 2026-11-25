# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for l05_4_event_tools_pubsub_and_eventarc."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.fakes import FakeEventarcClient, FakePubSubClient
from adk_lab.offline import is_offline_mode, offline_mode_context


def triage_and_publish_alerts(
    pubsub_client: Any,
    eventarc_client: Any,
    *,
    subscription: str,
    bus: str,
) -> list[dict[str, Any]]:
    """Pull alerts from Pub/Sub, publish typed triage CloudEvents to Eventarc, and acknowledge."""
    messages = pubsub_client.pull(subscription, max_messages=10)
    published: list[dict[str, Any]] = []
    ack_ids: list[str] = []
    for msg in messages:
        payload = json.loads(msg["data"])
        drop_pct = float(payload.get("drop_pct", 0.0))
        severity = "CRITICAL" if drop_pct >= 25.0 else "WARNING"
        decision = {
            "alert_id": str(payload.get("alert_id", "ALT-000")),
            "severity": severity,
            "action": "page_oncall" if severity == "CRITICAL" else "log_digest",
            "summary": f"Drop of {drop_pct:.1f}% detected on {payload.get('table', 'unknown')}.",
        }
        published.append(
            eventarc_client.publish_event(
                bus,
                event_type="com.thelook.alert.triaged",
                source="//thelook-analyst/triage-agent",
                data=decision,
            )
        )
        ack_ids.append(msg["ack_id"])
    if ack_ids:
        pubsub_client.acknowledge(subscription, ack_ids)
    return published


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l05_4 solution.")
    parser.add_argument("--offline", action="store_true")
    args, _ = parser.parse_known_args()
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()

    with offline_mode_context(True):
        ps = FakePubSubClient(project=cfg.project_id)
        ea = FakeEventarcClient(project=cfg.project_id, location=cfg.resource_region)
        ps.publish(
            "adk-thelook-pipeline-alerts",
            json.dumps({"alert_id": "ALT-402", "table": "thelook_orders_copy", "drop_pct": 28.5}),
            subscription="adk-thelook-pipeline-alerts-sub",
        )
        events = triage_and_publish_alerts(
            ps,
            ea,
            subscription="adk-thelook-pipeline-alerts-sub",
            bus="projects/my-project-id/locations/us-central1/messageBuses/adk-thelook-triage-bus",
        )
        assert len(events) == 1
        assert events[0]["data"]["severity"] == "CRITICAL"
        assert len(ps.acked_ids) == 1
        assert ps.pull("adk-thelook-pipeline-alerts-sub") == []
    print("[offline] l05_4 solution checks passed (pulled=1, acked=1, eventarc_published=1).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
