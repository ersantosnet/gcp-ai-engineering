#!/usr/bin/env python3
"""Lesson 06.2 Solution — Diagnose Model Armor Errors & Build Monitoring Dashboard."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from demo import build_monitoring_dashboard_spec, diagnose_exception_message


def diagnose_model_armor_error_and_build_dashboard() -> Dict[str, object]:
    fix_403 = diagnose_exception_message("403 PERMISSION_DENIED on modelarmor.googleapis.com")
    fix_69b = diagnose_exception_message("400 InvalidDocumentInputException: smaller than 69-byte minimum")
    fix_safety = diagnose_exception_message("400 safety_settings conflict with model_armor_config")
    dash = build_monitoring_dashboard_spec("demo-project")
    return {
        "fix_403": fix_403.split(":")[0],
        "fix_69b": fix_69b.split(":")[0],
        "fix_safety": fix_safety.split(":")[0],
        "widget_count": len(dash["gridLayout"]["widgets"]),
    }


def main() -> int:
    res = diagnose_model_armor_error_and_build_dashboard()
    print("Solution Output:", res)
    assert res == {
        "fix_403": "USE_REGIONAL_ENDPOINT",
        "fix_69b": "ENSURE_MIN_69_BYTES",
        "fix_safety": "REMOVE_SAFETY_SETTINGS",
        "widget_count": 3,
    }
    print("[PASS] Lesson 06.2 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
