#!/usr/bin/env python3
"""Lesson 06.3 — Data Residency, Compliance Boundaries, & Least-Privilege IAM Architecture — Student Exercise Stub (`exercise.py`).

Goal:
  Implement `audit_residency_and_iam_compliance()` to verify cross-region template/endpoint rejection and enforce least-privilege IAM role bindings.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def audit_residency_and_iam_compliance() -> Dict[str, object]:
    """TODO: Implement `audit_residency_and_iam_compliance` following the lesson README instructions.

    Compare your implementation against `solution.py` when finished.
    """
    raise NotImplementedError("TODO: Implement audit_residency_and_iam_compliance() in 06_03_data_residency_compliance_and_least_privilege/exercise.py")


if __name__ == "__main__":
    print(audit_residency_and_iam_compliance())
