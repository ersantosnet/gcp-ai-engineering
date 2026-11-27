# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson 4.2: Cloud Run FastAPI ASGI hardening, triggers, and IAP."""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence

from adk_lab.config import is_placeholder_project
from adk_lab.offline import activate_offline_mode, is_offline_mode

_COPY_ENV_RE = re.compile(
    r"""^[ \t]*(?:ONBUILD[ \t]+)?(?:COPY|ADD)\b[^\n]*(?:^|[ \t"'/])\.env(?:\s|$|["'/*?\[]|\.(?!example(?:\s|$|["'])))""",
    re.IGNORECASE | re.MULTILINE,
)
_RESERVED_HEALTH_SUFFIX = "/" + "healthz"
_ALLOWED_INGRESS = frozenset({"all", "internal", "internal-and-cloud-load-balancing"})


def audit_cloud_run_bundle(
    dockerfile_text: str,
    dockerignore_text: str,
    health_path: str,
    *,
    iap_enabled: bool,
    oidc_audience: str,
) -> list[str]:
    """Return a list of Cloud Run container/auth violations (empty list indicates compliance)."""
    violations: list[str] = []

    if _COPY_ENV_RE.search(dockerfile_text):
        violations.append("Dockerfile copies a secret .env file into the container image.")
    if _RESERVED_HEALTH_SUFFIX in dockerfile_text:
        violations.append("Dockerfile references Cloud Run's reserved health path; use '/health'.")
    if "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false" not in dockerfile_text:
        violations.append("Dockerfile must set ENV ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false.")

    ignore_lines = {ln.strip() for ln in dockerignore_text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")}
    if ".env" not in ignore_lines and ".env*" not in ignore_lines:
        violations.append(".dockerignore must exclude .env files from build context.")

    clean_health = health_path.strip()
    if clean_health != "/health":
        violations.append(f"Health endpoint must be '/health' (got {clean_health!r}).")

    if not iap_enabled and not oidc_audience.strip():
        violations.append("Cloud Run service requires IAP (--iap) or a Pub/Sub OIDC audience.")

    return violations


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
    """Build a verified `agents-cli 1.15.0` Cloud Run deployment command."""
    clean_project = project_id.strip()
    clean_region = region.strip().lower()
    clean_service = service_name.strip()
    clean_secret = session_secret.strip()
    clean_ingress = ingress.strip().lower()

    if not clean_project or is_placeholder_project(clean_project):
        raise ValueError(f"Invalid or placeholder project_id: {project_id!r}")
    if not clean_region or clean_region == "global":
        raise ValueError("Cloud Run requires a concrete region (e.g., 'us-central1'), not 'global'.")
    if not clean_service:
        raise ValueError("service_name must be non-empty.")
    if not clean_secret:
        raise ValueError("session_secret must reference a Secret Manager secret version.")
    if clean_ingress not in _ALLOWED_INGRESS:
        raise ValueError(f"ingress must be one of {sorted(_ALLOWED_INGRESS)}, got {ingress!r}")

    env_csv = (
        "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false,"
        "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT,"
        "GOOGLE_GENAI_USE_ENTERPRISE=TRUE,"
        "GOOGLE_GENAI_USE_VERTEXAI=TRUE,"
        "GEMINI_MODEL_LOCATION=global,"
        "OTEL_TO_CLOUD=true"
    )
    cmd: list[str] = [
        "agents-cli",
        "deploy",
        "--deployment-target",
        "cloud_run",
        "--project",
        clean_project,
        "--region",
        clean_region,
        "--service-name",
        clean_service,
        "--memory",
        "4Gi",
        "--cpu",
        "1",
        "--min-instances",
        "0",
        "--max-instances",
        "5",
        "--concurrency",
        "8",
        "--ingress",
        clean_ingress,
        "--secrets",
        f"SESSION_SERVICE_URI={clean_secret}",
        "--update-env-vars",
        env_csv,
    ]
    if use_agent_identity:
        cmd.append("--agent-identity")
    if iap:
        cmd.append("--iap")
    if dry_run:
        cmd.append("--dry-run")
    return cmd


def run_checks(*, offline: bool = True) -> None:
    """Verify positive and negative Cloud Run hardening and deploy flag contracts."""
    if offline:
        activate_offline_mode(True)

    good_df = (
        "FROM python:3.12-slim\n"
        "ENV ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false\n"
        "CMD [\"uv\", \"run\", \"uvicorn\", \"app.fast_api_app:app\", \"--port\", \"8080\"]\n"
    )
    assert (
        audit_cloud_run_bundle(
            good_df,
            ".env\n.venv/\n",
            "/health",
            iap_enabled=True,
            oidc_audience="https://thelook-analyst.us-central1.run.app",
        )
        == []
    )

    bad_df = "FROM python:3.12-slim\n" + "COPY " + ".env ./.env\n"
    bad_findings = audit_cloud_run_bundle(
        bad_df,
        ".venv/\n",
        _RESERVED_HEALTH_SUFFIX,
        iap_enabled=False,
        oidc_audience="",
    )
    assert len(bad_findings) >= 4, f"Expected >=4 violations on insecure bundle, got {bad_findings}"

    cmd = build_cloud_run_deploy_command(
        project_id="thelook-prod-demo",
        region="us-central1",
        service_name="thelook-analyst",
        session_secret="thelook-cloudsql-uri:latest",
        iap=True,
        dry_run=True,
    )
    assert cmd[:4] == ["agents-cli", "deploy", "--deployment-target", "cloud_run"]
    assert "--iap" in cmd
    assert "--agent-identity" in cmd
    assert "--secrets" in cmd
    assert "--ingress" in cmd
    assert "--dry-run" in cmd

    print("[PASS] l04_2_deploy_to_cloud_run_with_triggers solution checks verified.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify lesson reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
