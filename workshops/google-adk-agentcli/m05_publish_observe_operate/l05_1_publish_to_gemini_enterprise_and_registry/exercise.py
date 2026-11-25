# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise 5.1: Build verified `agents-cli 1.15.0 publish gemini` commands for ADK and A2A modes."""

from __future__ import annotations


def build_publish_command(
    *,
    app_id: str,
    project_id: str,
    registration_type: str,
    display_name: str,
    agent_runtime_id: str = "",
    agent_card_url: str = "",
    metadata_file: str = "deployment_metadata.json",
    deployment_target: str = "agent_runtime",
    use_legacy_alias: bool = False,
) -> list[str]:
    """Build a verified `agents-cli 1.15.0` publish command list.

    Requirements:
      1. Primary subcommand is `agents-cli publish gemini` with `--gemini-app-id <app_id>`
         (when `use_legacy_alias=True`, use hidden backwards-compatible alias `publish gemini-enterprise`
         and `--gemini-enterprise-app-id <app_id>`).
      2. Enforce `registration_type in {"adk", "a2a"}` and pass `--registration-type`.
      3. For `"a2a"`, require non-empty `https://` `agent_card_url` ending with `agent-card.json`
         and emit `--agent-card-url`.
      4. For `"adk"`, require either `agent_runtime_id` (`--agent-runtime-id`) or non-empty
         `metadata_file` (`--metadata-file`).
      5. Validate `deployment_target in {"agent_runtime", "cloud_run", "gke"}`, non-empty `app_id`,
         non-empty `project_id`, and non-empty `display_name`.
    """
    raise NotImplementedError(
        "Implement build_publish_command() in exercise.py (see solution.py for reference)."
    )


def run_checks() -> None:
    """Verify primary `agents-cli 1.15.0 publish gemini` command contracts."""
    cmd = build_publish_command(
        app_id="thelook-gemini-app",
        project_id="thelook-prod-demo",
        registration_type="adk",
        display_name="TheLook Production Analyst",
        agent_runtime_id="projects/thelook-prod-demo/locations/us-central1/reasoningEngines/re-01",
    )
    assert cmd[:3] == ["agents-cli", "publish", "gemini"]
    assert "--gemini-app-id" in cmd
    assert "--registration-type" in cmd


if __name__ == "__main__":
    run_checks()
