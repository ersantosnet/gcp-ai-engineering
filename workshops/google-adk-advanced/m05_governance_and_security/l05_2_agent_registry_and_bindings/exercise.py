# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for Lesson l05_2: Agent Registry URN validation and GKE MCP annotations."""

from __future__ import annotations


def validate_registry_urn(urn: str) -> str:
    """Validate an Agent Registry URN (`urn:{agent,mcp,endpoint,skill}:...`).

    TODO:
      1. Strip `urn` and verify it matches `^urn:(agent|mcp|endpoint|skill):[a-z0-9][a-z0-9._:-]+$`.
      2. Raise `ValueError` on malformed or unsupported URN namespaces.
      3. Return the validated URN string.
    """
    raise NotImplementedError("TODO: Implement validate_registry_urn in l05_2/exercise.py")


def build_gke_mcp_annotations(service_name: str) -> dict[str, str]:
    """Return Kubernetes Service annotations for GKE Agent Registry MCP auto-registration.

    TODO:
      1. Validate `service_name` is non-empty (raise `ValueError`).
      2. Return `{"registry.gke.io/functional-type": "MCP_SERVER", "app.kubernetes.io/name": service_name.strip()}`.
    """
    raise NotImplementedError("TODO: Implement build_gke_mcp_annotations in l05_2/exercise.py")


def run_checks() -> None:
    assert validate_registry_urn("urn:mcp:my-project-id:us-central1:thelook-kpi-mcp").startswith("urn:mcp:")
    ann = build_gke_mcp_annotations("thelook-kpi-mcp")
    assert ann["registry.gke.io/functional-type"] == "MCP_SERVER"


if __name__ == "__main__":
    run_checks()
