# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for Lesson l06_3: Deterministic idempotency keys from ADK trigger_delivery state."""

from __future__ import annotations

from typing import Any


def build_delivery_idempotency_key(trigger_delivery: dict[str, Any]) -> str:
    """Build a deterministic idempotency key from ADK's `session.state['trigger_delivery']`.

    TODO:
      1. Read `source = str(trigger_delivery.get("source", "")).strip().lower()` and
         `delivery_id = str(trigger_delivery.get("id", "")).strip()`.
      2. If `source == "pubsub"`, require non-empty `subscription` and `id`, returning
         `f"pubsub:{subscription}:{delivery_id}"`.
      3. If `source == "eventarc"`, require non-empty `event_source` and `id`, returning
         `f"eventarc:{event_source}:{delivery_id}"`.
      4. Raise `ValueError` for unknown sources or missing required fields.
    """
    raise NotImplementedError("TODO: Implement build_delivery_idempotency_key in l06_3/exercise.py")


def run_checks() -> None:
    k1 = build_delivery_idempotency_key({"source": "pubsub", "subscription": "projects/p/subscriptions/s", "id": "m1"})
    assert k1 == "pubsub:projects/p/subscriptions/s:m1"
    k2 = build_delivery_idempotency_key({"source": "eventarc", "event_source": "//storage.googleapis.com/b", "id": "e1"})
    assert k2 == "eventarc://storage.googleapis.com/b:e1"


if __name__ == "__main__":
    run_checks()
