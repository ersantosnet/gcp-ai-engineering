# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for l05_3_parallel_tool_calling."""

from __future__ import annotations

import argparse
import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Any

from adk_lab.config import AdkLabConfig


async def run_parallel_brief_calls(
    callables: list[Callable[[], Awaitable[dict[str, Any]]]],
) -> tuple[list[dict[str, Any]], float]:
    """Run all async tool callables concurrently with `asyncio.gather` and return elapsed time."""
    t0 = time.monotonic()
    results = list(await asyncio.gather(*(fn() for fn in callables)))
    return results, round(time.monotonic() - t0, 4)


async def _verify_solution(offline: bool = True) -> None:
    _ = offline
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()

    async def _sim_io(name: str, delay: float) -> dict[str, Any]:
        await asyncio.sleep(delay)
        return {"source": name, "ok": True}

    results, elapsed = await run_parallel_brief_calls(
        [
            lambda: _sim_io("bigquery", 0.08),
            lambda: _sim_io("gcs", 0.08),
            lambda: _sim_io("monitoring", 0.08),
        ]
    )
    assert len(results) == 3
    assert elapsed < 0.20, f"Expected parallel < 0.20s (serial 0.24s), got {elapsed}s"
    print(f"[offline] l05_3 solution checks passed (3 async calls completed in {elapsed:.3f}s < 0.24s serial).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l05_3 solution.")
    parser.add_argument("--offline", action="store_true")
    parser.parse_known_args()
    asyncio.run(_verify_solution())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
