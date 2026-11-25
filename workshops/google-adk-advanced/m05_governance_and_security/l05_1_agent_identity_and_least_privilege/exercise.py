# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for Lesson l05_1: SPIFFE Agent Identity principals and config validation."""

from __future__ import annotations

from typing import Any


def format_spiffe_agent_principal(
    org_id: str,
    project_number: str,
    location: str,
    engine_id: str,
) -> str:
    """Format an org-scoped Vertex AI Agent Identity SPIFFE principal string.

    TODO:
      1. Validate all four inputs are non-empty and `location.lower() != "global"`.
      2. Return:
         `principal://agents.global.org-{org_id}.system.id.goog/resources/aiplatform/projects/{project_number}/locations/{location}/reasoningEngines/{engine_id}`
    """
    raise NotImplementedError("TODO: Implement format_spiffe_agent_principal in l05_1/exercise.py")


def validate_engine_identity_config(config_dict: dict[str, Any]) -> bool:
    """Validate `.agent_engine_config.json` enforces `AGENT_IDENTITY` and zero static keys.

    TODO:
      1. Require `config_dict.get("identity_type") == "AGENT_IDENTITY"`.
      2. Reject any key containing `"service_account_key"` or `"private_key"` (raise `ValueError`).
      3. Return `True` if valid, raising `ValueError` on violations.
    """
    raise NotImplementedError("TODO: Implement validate_engine_identity_config in l05_1/exercise.py")


def run_checks() -> None:
    spiffe = format_spiffe_agent_principal("ORG123", "111222333", "us-central1", "ENG99")
    assert spiffe.startswith("principal://agents.global.org-ORG123.system.id.goog/")
    assert validate_engine_identity_config({"identity_type": "AGENT_IDENTITY"}) is True


if __name__ == "__main__":
    run_checks()
