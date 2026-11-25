# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for l05_1_tool_confirmation_with_resume."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


def build_cost_gate_predicate(
    dry_run_fn: Callable[[str], int], *, threshold_bytes: int = 50_000_000
) -> Callable[[str], bool]:
    """Return a dynamic `require_confirmation` predicate for `FunctionTool`.

    The returned predicate `needs_confirm(sql: str) -> bool` must return `True`
    strictly when `dry_run_fn(sql) > threshold_bytes`.
    """
    raise NotImplementedError(
        "TODO: Implement build_cost_gate_predicate(dry_run_fn, threshold_bytes=50_000_000)."
    )


def build_confirmation_resume_content(confirm_call_id: str, *, confirmed: bool) -> Any:
    """Build the Turn-2 `types.Content` resuming an `adk_request_confirmation` pause."""
    raise NotImplementedError(
        "TODO: Implement build_confirmation_resume_content(confirm_call_id, confirmed=...)."
    )


def run_checks() -> None:
    """Verify learner HITL helpers."""
    build_cost_gate_predicate(lambda _sql: 10_485_760)


if __name__ == "__main__":
    run_checks()
