#!/usr/bin/env python3
"""Lesson 05.4 — Edge Enforcement: Apigee API Management & GKE Inference Gateway (`ext_proc`) — Student Exercise Stub (`exercise.py`).

Goal:
  Implement `render_and_test_edge_gateway_policies()` to generate Apigee policy XML + GKE Inference Gateway config and verify `APIGEE-001` is intercepted.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def render_and_test_edge_gateway_policies() -> Dict[str, object]:
    """TODO: Implement `render_and_test_edge_gateway_policies` following the lesson README instructions.

    Compare your implementation against `solution.py` when finished.
    """
    raise NotImplementedError("TODO: Implement render_and_test_edge_gateway_policies() in 05_04_apigee_and_gke_inference_gateway/exercise.py")


if __name__ == "__main__":
    print(render_and_test_edge_gateway_policies())
