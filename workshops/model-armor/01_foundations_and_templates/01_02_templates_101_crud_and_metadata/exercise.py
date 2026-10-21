#!/usr/bin/env python3
"""Lesson 01.2 — Templates 101: Full Lifecycle CRUD & `TemplateMetadata` — Student Exercise Stub (`exercise.py`).

Goal:
  Implement `lifecycle_crud_template_demo()` to create a custom template, update its `EnforcementType` from `INSPECT_ONLY` to `INSPECT_AND_BLOCK` with `custom_prompt_safety_error_code=4099`, verify the metadata, and delete it.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def lifecycle_crud_template_demo() -> Dict[str, object]:
    """TODO: Implement `lifecycle_crud_template_demo` following the lesson README instructions.

    Compare your implementation against `solution.py` when finished.
    """
    raise NotImplementedError("TODO: Implement lifecycle_crud_template_demo() in 01_02_templates_101_crud_and_metadata/exercise.py")


if __name__ == "__main__":
    print(lifecycle_crud_template_demo())
