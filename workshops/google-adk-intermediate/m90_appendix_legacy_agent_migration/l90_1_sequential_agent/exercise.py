# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for l90_1_sequential_agent."""

from __future__ import annotations

from typing import Any


def migrate_sequential_to_workflow(name: str, steps: list[Any]) -> Any:
    """Migrate a linear list of legacy `SequentialAgent.sub_agents` into an ADK 2.15 `Workflow`.

    Requirements:
      - Return a `google.adk.workflow.Workflow(name=name, edges=[("START", *steps)])`.
      - Emit zero `DeprecationWarning`s.
    """
    raise NotImplementedError("TODO: Implement migrate_sequential_to_workflow(name, steps).")


def run_checks() -> None:
    """Verify learner sequential migration helper."""
    migrate_sequential_to_workflow("migrated_demo", [])


if __name__ == "__main__":
    run_checks()
