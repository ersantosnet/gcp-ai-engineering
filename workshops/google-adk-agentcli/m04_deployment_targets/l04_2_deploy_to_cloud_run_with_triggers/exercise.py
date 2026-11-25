# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise 4.2: Harden a Cloud Run FastAPI ASGI bundle and build `agents-cli 1.15.0` deploy args."""

from __future__ import annotations


def audit_cloud_run_bundle(
    dockerfile_text: str,
    dockerignore_text: str,
    health_path: str,
    *,
    iap_enabled: bool,
    oidc_audience: str,
) -> list[str]:
    """Audit a Cloud Run ADK bundle and return a list of security/hygiene violations (empty = compliant).

    Checks to enforce:
      1. Dockerfile MUST NOT copy `.env` secrets (`COPY .env` / `ADD .env`, excluding `.env.example`).
      2. Dockerfile MUST set `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.
      3. `.dockerignore` MUST ignore `.env` files.
      4. `health_path` MUST be `"/health"` (NEVER the Cloud Run-reserved healthz suffix).
      5. When `iap_enabled` is False and `oidc_audience` is empty, flag missing authentication boundary.
    """
    raise NotImplementedError(
        "Implement audit_cloud_run_bundle() in exercise.py (see solution.py for reference)."
    )


def build_cloud_run_deploy_command(
    project_id: str,
    region: str,
    service_name: str,
    *,
    session_secret: str,
    iap: bool = True,
    ingress: str = "internal-and-cloud-load-balancing",
    use_agent_identity: bool = True,
    dry_run: bool = False,
) -> list[str]:
    """Build a verified `agents-cli 1.15.0` Cloud Run deploy command list.

    Requirements:
      - Use `--deployment-target cloud_run` (never positional `cloud-run`).
      - Set `--service-name`, `--project`, `--region`, `--memory 4Gi`, `--cpu 1`,
        `--min-instances 0`, `--max-instances 5`, `--concurrency 8`, `--ingress`,
        `--secrets SESSION_SERVICE_URI=<session_secret>`, and `--update-env-vars`
        with `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and `GEMINI_MODEL_LOCATION=global`.
      - Include `--iap` when `iap=True`, `--agent-identity` when `use_agent_identity=True`,
        and `--dry-run` when `dry_run=True`.
    """
    raise NotImplementedError(
        "Implement build_cloud_run_deploy_command() in exercise.py (see solution.py for reference)."
    )


def run_checks() -> None:
    """Verify Cloud Run hardening audit and command builder contracts."""
    violations = audit_cloud_run_bundle(
        dockerfile_text="FROM python:3.12-slim\nENV ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false\n",
        dockerignore_text=".env\n.venv/\n",
        health_path="/health",
        iap_enabled=True,
        oidc_audience="https://thelook-analyst.us-central1.run.app",
    )
    assert violations == []
    cmd = build_cloud_run_deploy_command(
        project_id="thelook-prod-demo",
        region="us-central1",
        service_name="thelook-analyst",
        session_secret="thelook-cloudsql-uri:latest",
        iap=True,
        dry_run=True,
    )
    assert "--deployment-target" in cmd and "cloud_run" in cmd


if __name__ == "__main__":
    run_checks()
