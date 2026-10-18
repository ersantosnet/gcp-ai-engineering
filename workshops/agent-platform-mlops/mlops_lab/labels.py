"""Standard GCP Resource Attribution & FinOps Labels (`mlops_lab.labels`)."""

from __future__ import annotations

import re


def sanitize_gcp_label_value(val: str) -> str:
    """Convert an arbitrary string into a valid GCP resource label value (lowercase alphanumeric, `-`, `_`)."""
    cleaned = re.sub(r"[^a-z0-9_-]+", "-", val.lower()).strip("-")
    return cleaned[:63] or "default"


def build_resource_labels(lesson_id: str, component: str = "demo") -> dict[str, str]:
    """Return mandatory FinOps and auto-teardown labels for all workshop GCP resources."""
    return {
        "workshop": "agent-platform-mlops",
        "lesson_id": sanitize_gcp_label_value(lesson_id),
        "component": sanitize_gcp_label_value(component),
        "managed_by": "mlops-lab",
        "ttl_hours": "4",
    }
