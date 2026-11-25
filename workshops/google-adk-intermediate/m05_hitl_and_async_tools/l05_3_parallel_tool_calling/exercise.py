# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for l05_3_parallel_tool_calling."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any


async def run_parallel_brief_calls(
    callables: list[Callable[[], Awaitable[dict[str, Any]]]],
) -> tuple[list[dict[str, Any]], float]:
    """Execute all async tool callables concurrently and return `(results, elapsed_sec)`.

    Use `asyncio.gather` so total wall-clock latency tracks `max(t_i)` rather than `sum(t_i)`.
    """
    raise NotImplementedError("TODO: Implement run_parallel_brief_calls(callables).")


def run_checks() -> None:
    """Verify learner concurrent async helper."""
    import asyncio

    asyncio.run(run_parallel_brief_calls([]))


if __name__ == "__main__":
    run_checks()
