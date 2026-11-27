# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson 4.3 Demo: GKE Autopilot & Preview GKE Agent Gateway (Terraform + Dry-Run ONLY per R5)."""

from __future__ import annotations

import asyncio
import importlib.util
import re
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.agents import LlmAgent, RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
INFRA_DIR = WORKSHOP_DIR / "infra"
MANIFESTS_DIR = INFRA_DIR / "manifests"
OWNER_TAG = "l04_3_gke_dry_run"


def _load_solution_module() -> Any:
    spec = importlib.util.spec_from_file_location("l04_3_solution", LESSON_DIR / "solution.py")
    if spec is None or spec.loader is None:
        raise ImportError("Unable to load Lesson 4.3 solution.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _check_gke_toggle_disabled(infra_dir: Path) -> bool:
    vars_tf = infra_dir / "variables.tf"
    if not vars_tf.is_file():
        return False
    text = vars_tf.read_text(encoding="utf-8")
    match = re.search(
        r'variable\s+"enable_gke_autopilot"\s*\{[^{}]*default\s*=\s*(true|false)',
        text,
        re.DOTALL,
    )
    return bool(match and match.group(1) == "false")


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Build a lightweight validation summary agent (zero live GKE cluster provisioned)."""
    return LlmAgent(
        name="thelook_gke_validator",
        model=cfg.gemini_model,
        description="Validates GKE Autopilot Workload Identity and Preview GKE Agent Gateway manifests in dry-run mode.",
        instruction=(
            "Summarize the dry-run validation status of GKE Autopilot Workload Identity and "
            "Preview networking.gke.io/v1 GKE Agent Gateway manifests without provisioning live clusters."
        ),
    )


async def run_stage3(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Validate GKE YAML manifests, R5 Terraform default toggle, and rollback command."""
    sol = _load_solution_module()
    docs = sol.load_workshop_gke_manifests(MANIFESTS_DIR)
    violations = sol.validate_gke_agent_gateway_manifests(docs, region=cfg.resource_region)
    if violations:
        raise RuntimeError(f"GKE manifest validation failed: {violations}")

    gke_default_false = _check_gke_toggle_disabled(INFRA_DIR)
    if not gke_default_false:
        raise RuntimeError("R5 violation: infra/variables.tf must keep enable_gke_autopilot default = false.")

    crd_kinds = sorted({str(d.get("kind", "")) for d in docs if isinstance(d, dict) and d.get("kind")})
    prefix = "[offline] " if offline else "[preview-dry-run] "
    print(f"{prefix}Validated {len(docs)} GKE manifest documents: {crd_kinds}")
    print(f"{prefix}Confirmed infra/variables.tf enable_gke_autopilot default = false (zero live cluster created).")

    tf_bin = shutil.which("terraform")
    tf_validated = False
    if not offline and tf_bin:
        tf_res = await asyncio.to_thread(
            subprocess.run,
            [tf_bin, f"-chdir={INFRA_DIR}", "validate"],
            capture_output=True,
            text=True,
            check=False,
        )
        tf_validated = tf_res.returncode == 0
        print(f"{prefix}terraform validate rc={tf_res.returncode}")

    dry_run_cli = [
        "agents-cli",
        "deploy",
        "--deployment-target",
        "gke",
        "--cluster-name",
        "adk-agentcli-autopilot",
        "--region",
        cfg.resource_region,
        "--dry-run",
    ]
    rollback_cmd = "kubectl rollout undo deployment/thelook-analyst --namespace=default"
    print(f"{prefix}Dry-run deploy command: {' '.join(dry_run_cli)}")
    print(f"{prefix}Rollback command: {rollback_cmd}")

    runner = InMemoryRunner(agent=target, app_name="l04_3_deploy_to_gke")
    await runner.session_service.create_session(
        app_name="l04_3_deploy_to_gke", user_id="ops_learner", session_id="l04_3_session"
    )
    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="ops_learner",
            session_id="l04_3_session",
            new_message=msg,
            run_config=run_config,
        ):
            events.append(ev)

    state = {
        "enable_gke_autopilot_default_false": gke_default_false,
        "validated_crd_kinds": crd_kinds,
        "terraform_validated": tf_validated,
        "dry_run_only": True,
        "rollback_command": rollback_cmd,
    }
    return {"events": events, "state": state, "extra": {}}


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Demonstrate rejecting 2 ingress CONTENT_AUTHZ policies and a global Model Armor endpoint."""
    sol = _load_solution_module()
    docs = sol.load_workshop_gke_manifests(MANIFESTS_DIR)
    malformed = list(docs) + [
        {
            "apiVersion": "networking.gke.io/v1",
            "kind": "GCPExtensionBinding",
            "metadata": {"name": "conflicting-semantic-gov-ingress"},
            "spec": {
                "direction": "INGRESS",
                "extensionType": "CONTENT_AUTHZ",
                "processingMode": "FULL_DUPLEX_STREAMED",
                "producerExtension": "modelarmor.googleapis.com",
            },
        }
    ]
    violations = sol.validate_gke_agent_gateway_manifests(malformed, region=cfg.resource_region)
    assert len(violations) >= 2
    prefix = "[offline] " if offline else "[preview-dry-run] "
    return f"{prefix}Blocked {len(violations)} Preview GKE Agent Gateway policy defect(s): " + "; ".join(violations)


def main(argv: Sequence[str] | None = None) -> int:
    run_lesson_demo(
        lesson_name="l04_3_deploy_to_gke",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        runner_fn=run_stage3,
        break_it_fn=run_break_it,
        prompts=[
            "Confirm dry-run validation status of GKE Autopilot Workload Identity and Preview GKE Agent Gateway manifests."
        ],
        owner_tag=OWNER_TAG,
        required_apis=(),
        argv=sys.argv[1:] if argv is None else list(argv),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
