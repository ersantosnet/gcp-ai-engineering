# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for l05_4_event_tools_pubsub_and_eventarc."""

from __future__ import annotations

from typing import Any


def triage_and_publish_alerts(
    pubsub_client: Any,
    eventarc_client: Any,
    *,
    subscription: str,
    bus: str,
) -> list[dict[str, Any]]:
    """Pull alerts from `subscription`, acknowledge them, and publish CloudEvents to `bus`.

    Requirements:
      1. Pull messages via `pubsub_client.pull(subscription, max_messages=10)`.
      2. Parse each JSON payload (`alert_id`, `drop_pct`), classify `severity="CRITICAL"`
         when `drop_pct >= 25` else `"WARNING"`, and publish via
         `eventarc_client.publish_event(bus, event_type="com.thelook.alert.triaged", source="//thelook-analyst/triage-agent", data=...)`.
      3. Acknowledge all processed `ack_id`s via `pubsub_client.acknowledge(subscription, ack_ids)`.
      4. Return the list of published CloudEvent records.
    """
    raise NotImplementedError(
        "TODO: Implement triage_and_publish_alerts(pubsub_client, eventarc_client, subscription=..., bus=...)."
    )


def run_checks() -> None:
    """Verify learner Pub/Sub -> Eventarc triage loop."""
    triage_and_publish_alerts(None, None, subscription="sub", bus="bus")


if __name__ == "__main__":
    run_checks()
