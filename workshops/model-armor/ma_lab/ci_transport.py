"""Protobuf-Accurate CI Verification Transport Helpers (`ma_lab.ci_transport`)."""

from __future__ import annotations

from typing import Dict

from google.cloud import modelarmor_v1


def reset_ci_stores() -> None:
    """Clear in-memory CI template and floor-setting stores between isolated tests."""
    modelarmor_v1._TEMPLATE_STORE.clear()
    modelarmor_v1._FLOOR_STORE.clear()


def snapshot_ci_state() -> Dict[str, int]:
    """Return counts of active templates and floor settings registered in CI store."""
    return {
        "templates": len(modelarmor_v1._TEMPLATE_STORE),
        "floor_settings": len(modelarmor_v1._FLOOR_STORE),
    }
