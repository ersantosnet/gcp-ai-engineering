# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for l90_3_loop_agent."""

from __future__ import annotations

from typing import Any


def migrate_loop_to_cyclic_workflow(
    name: str, drafter: Any, critic_fn: Any, refiner: Any, finisher: Any
) -> Any:
    """Replace a legacy `LoopAgent` with an ADK 2.15 cyclic `Workflow` using `Event(route=...)`.

    Requirements:
      - Connect `"START" -> drafter -> critic_fn`.
      - Route `critic_fn` via `{"revise": refiner, "approved": finisher}`.
      - Close the refinement cycle `(refiner, critic_fn)`.
    """
    raise NotImplementedError(
        "TODO: Implement migrate_loop_to_cyclic_workflow(name, drafter, critic_fn, refiner, finisher)."
    )


def run_checks() -> None:
    """Verify learner loop migration helper."""
    migrate_loop_to_cyclic_workflow("migrated_loop", None, None, None, None)


if __name__ == "__main__":
    run_checks()
