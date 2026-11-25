# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for l04_1_agent_lifecycle_callbacks."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


def build_audit_callbacks(
    sink: Callable[[dict[str, Any]], None],
) -> tuple[Callable[..., Any], Callable[..., Any]]:
    """Build `(before_cb, after_cb)` enforcing `read_only_lock` and recording run duration.

    Requirements:
      1. `before_cb(callback_context)` stores `turn_start_time` in `callback_context.state`.
      2. If `callback_context.state.get("read_only_lock")` is truthy, emit a WARNING dict
         with `event="read_only_short_circuit"` to `sink` and return a `types.Content`
         explaining the read-only lock.
      3. Otherwise emit an INFO dict with `event="agent_start"` and return `None`.
      4. `after_cb(callback_context)` computes `last_run_duration_sec`, stores it in state,
         emits an INFO dict with `event="agent_end"`, and returns `None`.
    """
    raise NotImplementedError(
        "TODO: Implement build_audit_callbacks(sink) returning (before_cb, after_cb)."
    )


def run_checks() -> None:
    """Verify learner callbacks."""
    records: list[dict[str, Any]] = []
    build_audit_callbacks(records.append)


if __name__ == "__main__":
    run_checks()
