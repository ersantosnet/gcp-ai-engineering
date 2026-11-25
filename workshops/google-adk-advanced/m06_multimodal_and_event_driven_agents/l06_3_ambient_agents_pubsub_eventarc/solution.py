# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson l06_3: Deterministic idempotency keys from ADK trigger_delivery state."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from typing import Any

from adk_lab.offline import activate_offline_mode, is_offline_mode


def build_delivery_idempotency_key(trigger_delivery: dict[str, Any]) -> str:
    """Build a collision-free idempotency key from ADK 2.15 `trigger_delivery` state."""
    source = str(trigger_delivery.get("source", "")).strip().lower()
    delivery_id = str(trigger_delivery.get("id", "")).strip()
    if not delivery_id:
        raise ValueError("trigger_delivery missing required 'id' field.")
    if source == "pubsub":
        sub = str(trigger_delivery.get("subscription", "")).strip()
        if not sub:
            raise ValueError("Pub/Sub trigger_delivery requires non-empty 'subscription'.")
        return f"pubsub:{sub}:{delivery_id}"
    if source == "eventarc":
        ev_src = str(trigger_delivery.get("event_source", "")).strip()
        if not ev_src:
            raise ValueError("Eventarc trigger_delivery requires non-empty 'event_source'.")
        return f"eventarc:{ev_src}:{delivery_id}"
    raise ValueError(f"Unsupported trigger_delivery source: {source!r}")


def run_checks(offline: bool = True) -> None:
    k1 = build_delivery_idempotency_key({"source": "pubsub", "subscription": "projects/p/subscriptions/s", "id": "m1"})
    assert k1 == "pubsub:projects/p/subscriptions/s:m1"
    k2 = build_delivery_idempotency_key({"source": "eventarc", "event_source": "//storage.googleapis.com/b", "id": "e1"})
    assert k2 == "eventarc://storage.googleapis.com/b:e1"
    for bad in [{"source": "pubsub", "id": "m1"}, {"source": "webhook", "id": "w1"}, {"source": "eventarc", "event_source": "s"}]:
        try:
            build_delivery_idempotency_key(bad)
        except ValueError:
            continue
        raise AssertionError(f"Expected ValueError for invalid trigger_delivery: {bad}")
    mode_tag = "[offline]" if offline else "[checked]"
    print(f"{mode_tag} l06_3 solution checks passed: {k1}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l06_3 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline checks.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    activate_offline_mode(True)
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
