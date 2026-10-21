#!/usr/bin/env python3
"""Lesson 02.3 — Sensitive Data Protection (`SdpBasicConfig` vs. `SdpAdvancedConfig` De-Identification) — Student Exercise Stub (`exercise.py`).

Goal:
  Implement `redact_pii_with_sdp_advanced()` on `SDP-001` and `SDP-003` and return the de-identified text and list of transformed InfoTypes.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def redact_pii_with_sdp_advanced() -> Dict[str, object]:
    """TODO: Implement `redact_pii_with_sdp_advanced` following the lesson README instructions.

    Compare your implementation against `solution.py` when finished.
    """
    raise NotImplementedError("TODO: Implement redact_pii_with_sdp_advanced() in 02_03_sdp_basic_vs_advanced_deidentify/exercise.py")


if __name__ == "__main__":
    print(redact_pii_with_sdp_advanced())
