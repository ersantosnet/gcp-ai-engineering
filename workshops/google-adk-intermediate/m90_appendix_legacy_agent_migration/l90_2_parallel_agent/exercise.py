# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for l90_2_parallel_agent."""

from __future__ import annotations

from typing import Any


def migrate_parallel_to_workflow(name: str, branches: tuple[Any, ...], merger: Any) -> Any:
    """Migrate a legacy `ParallelAgent` + merger into an ADK 2.15 `Workflow` + `JoinNode`.

    Requirements:
      - Use tuple fan-out `("START", tuple(branches), JoinNode(name=...), merger)`.
      - Never pass a Python `list` for static fan-out.
    """
    raise NotImplementedError("TODO: Implement migrate_parallel_to_workflow(name, branches, merger).")


def run_checks() -> None:
    """Verify learner parallel migration helper."""
    migrate_parallel_to_workflow("migrated_parallel", (), None)


if __name__ == "__main__":
    run_checks()
