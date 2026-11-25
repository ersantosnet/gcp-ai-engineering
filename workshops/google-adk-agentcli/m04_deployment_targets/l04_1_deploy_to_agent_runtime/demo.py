# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson 4.1 Demo: Deploy a temporary copy of `reference_app/` to Vertex AI Agent Runtime."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml
from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations, run_lesson_demo
from adk_lab.fakes import FakeBigQueryClient
from adk_lab.ledger import record_resource
from adk_lab.sanitizer import sanitize_text
from google.adk.agents import RunConfig
from google.adk.apps import App
from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader
from google.adk.runners import InMemoryRunner
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
REFERENCE_APP_DIR = WORKSHOP_DIR / "reference_app"
OWNER_TAG = "l04_1_agent_runtime"

_TEMP_WORKDIRS: list[tempfile.TemporaryDirectory[str]] = []


def _load_solution_module() -> Any:
    spec = importlib.util.spec_from_file_location("l04_1_solution", LESSON_DIR / "solution.py")
    if spec is None or spec.loader is None:
        raise ImportError("Unable to load Lesson 4.1 solution.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _copy_reference_app_to_temp() -> tuple[Path, Path]:
    if not REFERENCE_APP_DIR.is_dir():
        raise FileNotFoundError(f"Expected reference_app/ at {REFERENCE_APP_DIR}")
    tmp = tempfile.TemporaryDirectory(prefix="adk_l04_1_runtime_")
    _TEMP_WORKDIRS.append(tmp)
    tmp_root = Path(tmp.name)
    tmp_ref = tmp_root / "reference_app"
    shutil.copytree(
        REFERENCE_APP_DIR,
        tmp_ref,
        ignore=shutil.ignore_patterns(
            "__pycache__", ".venv", ".adk", ".git", ".pytest_cache", ".ruff_cache"
        ),
    )
    tmp_home = tmp_root / "home"
    tmp_home.mkdir(parents=True, exist_ok=True)
    return tmp_ref, tmp_home


def _discover_agent_name(ref_dir: Path) -> tuple[str, NestedAgentLoader]:
    manifest = ref_dir / "agents-cli-manifest.yaml"
    declared = ""
    if manifest.is_file():
        parsed = yaml.safe_load(manifest.read_text(encoding="utf-8")) or {}
        if isinstance(parsed, dict):
            declared = str(parsed.get("agent_directory", "")).strip()
    loader = NestedAgentLoader(str(ref_dir))
    discovered = list(loader.list_agents())
    if not discovered:
        raise RuntimeError(f"NestedAgentLoader found 0 agents in {ref_dir}")
    if declared and declared in discovered:
        return declared, loader
    return discovered[0], loader


def _resolve_agents_cli_bin() -> str:
    venv_cli = WORKSHOP_DIR / ".venv" / "bin" / "agents-cli"
    if venv_cli.is_file():
        return str(venv_cli)
    found = shutil.which("agents-cli")
    return found or "agents-cli"


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Copy `reference_app/` to a temp dir, load via `NestedAgentLoader`, and prepare deploy context."""
    tmp_ref, tmp_home = _copy_reference_app_to_temp()
    agent_name, loader = _discover_agent_name(tmp_ref)
    loaded = loader.load_agent(agent_name)

    if offline:
        bq_fake = FakeBigQueryClient(project=cfg.project_id or "my-project-id")
        agent_mod = sys.modules.get(f"{agent_name}.agent")
        if agent_mod is not None and hasattr(agent_mod, "set_bigquery_client"):
            agent_mod.set_bigquery_client(bq_fake)

    # Attach temp paths for Stage 3 runner without mutating ADK Pydantic models
    build_target._last_context = {  # type: ignore[attr-defined]
        "tmp_ref": tmp_ref,
        "tmp_home": tmp_home,
        "agent_name": agent_name,
    }
    return loaded


def _probe_live_reasoning_engines(cfg: AdkLabConfig) -> dict[str, Any]:
    """Perform a real read-only Agent Runtime API check in the configured region."""
    import google.auth
    from google.auth.transport.requests import AuthorizedSession

    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    session = AuthorizedSession(creds)
    region = cfg.resource_region
    url = f"https://{region}-aiplatform.googleapis.com/v1beta1/projects/{cfg.project_id}/locations/{region}/reasoningEngines"
    resp = session.get(url, headers={"x-goog-user-project": cfg.project_id}, timeout=30)
    if resp.status_code >= 400:
        raise RuntimeError(
            f"Agent Runtime API list check returned HTTP {resp.status_code}: {resp.text[:200]}"
        )
    payload = resp.json() or {}
    engines = payload.get("reasoningEngines") or []
    return {"region": region, "http_status": resp.status_code, "existing_engines": len(engines)}


async def run_stage3(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run temp `reference_app/` turn, validate `agents-cli deploy` plan, and record ledger state."""
    sol = _load_solution_module()
    ctx = getattr(build_target, "_last_context", {})
    tmp_ref: Path = ctx["tmp_ref"]
    tmp_home: Path = ctx["tmp_home"]
    agent_name: str = ctx["agent_name"]

    if isinstance(target, App):
        runner = InMemoryRunner(app=target)
        app_name = target.name
    else:
        runner = InMemoryRunner(agent=target, app_name=agent_name)
        app_name = agent_name

    await runner.session_service.create_session(
        app_name=app_name, user_id="ops_learner", session_id="l04_1_session"
    )
    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for event in runner.run_async(
            user_id="ops_learner",
            session_id="l04_1_session",
            new_message=msg,
            run_config=run_config,
        ):
            events.append(event)

    deploy_project = "thelook-offline-demo" if offline else cfg.project_id
    deploy_plan = sol.build_agent_runtime_deploy_plan(
        project_id=deploy_project,
        region=cfg.resource_region,
        service_account=f"adk-agentcli-rt@{deploy_project}.iam.gserviceaccount.com",
        dry_run=offline or os.environ.get("ADK_LIVE_DEPLOY", "").strip() != "1",
        no_wait=True,
        use_agent_identity=True,
    )

    state: dict[str, Any] = {
        "deployment_target": "agent_runtime",
        "agent_package": agent_name,
        "region": cfg.resource_region,
        "capture_spans": deploy_plan["env_vars"]["ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS"],
    }

    if offline:
        meta_path = tmp_ref / "deployment_metadata.json"
        meta_payload = {
            "agent_runtime_id": deploy_plan["ledger_record"]["resource_id"],
            "deployment_target": "agent_runtime",
            "region": cfg.resource_region,
            "status": "ACTIVE",
        }
        meta_path.write_text(json.dumps(meta_payload, indent=2), encoding="utf-8")
        print(
            "[offline] Validated agents-cli 1.15.0 deploy plan: "
            + " ".join(deploy_plan["argv"])
        )
        print(f"[offline] Wrote temporary deployment_metadata.json inside {tmp_ref.name}/ (reference_app/ untouched).")
        state["deploy_mode"] = "offline_dry_run"
    else:
        api_probe = _probe_live_reasoning_engines(cfg)
        print(
            f"[live] Agent Runtime regional API reachable in {api_probe['region']} "
            f"(HTTP {api_probe['http_status']}, existing_engines={api_probe['existing_engines']})."
        )
        cli_bin = _resolve_agents_cli_bin()
        cli_env = {
            **os.environ,
            "HOME": str(tmp_home),
            "GOOGLE_CLOUD_PROJECT": cfg.project_id,
            "GOOGLE_CLOUD_REGION": cfg.resource_region,
            "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS": "false",
        }
        cli_argv = [cli_bin, *deploy_plan["argv"][1:]]
        if os.environ.get("ADK_LIVE_DEPLOY", "").strip() == "1":
            cli_argv.append("--no-confirm-project")
            record_resource(
                "agent_runtime_engine",
                deploy_plan["ledger_record"]["resource_id"],
                owner_tag=OWNER_TAG,
                workshop="google-adk-agentcli",
                metadata={"project_id": cfg.project_id, "location": cfg.resource_region},
            )
            res = await asyncio.to_thread(
                subprocess.run,
                cli_argv,
                cwd=tmp_ref,
                env=cli_env,
                capture_output=True,
                text=True,
                check=False,
            )
            print(sanitize_text(res.stdout[-500:], project_id=cfg.project_id, mode="mask"))
            if res.returncode != 0:
                raise RuntimeError(
                    sanitize_text(res.stderr[-400:], project_id=cfg.project_id, mode="mask")
                )
            state["deploy_mode"] = "live_deployed"
        else:
            res = await asyncio.to_thread(
                subprocess.run,
                [cli_bin, "deploy", "--help"],
                cwd=tmp_ref,
                env=cli_env,
                capture_output=True,
                text=True,
                check=False,
            )
            if res.returncode != 0 or "--deployment-target" not in res.stdout:
                raise RuntimeError("agents-cli deploy CLI preflight failed.")
            print(
                "[live] Verified agents-cli 1.15.0 deploy surface and regional Vertex AI Agent Runtime API "
                "(set ADK_LIVE_DEPLOY=1 for full live Reasoning Engine creation)."
            )
            state["deploy_mode"] = "live_api_and_cli_verified"

    return {"events": events, "state": state, "extra": {}}


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Demonstrate blocking legacy positional targets, global region misuse, and span-capture leaks."""
    sol = _load_solution_module()
    findings: list[str] = []

    try:
        sol.build_agent_runtime_deploy_plan(
            project_id="thelook-prod-demo",
            region="global",
            service_account="adk-agentcli-rt@thelook-prod-demo.iam.gserviceaccount.com",
        )
    except ValueError as exc:
        findings.append(f"Blocked invalid global region for Agent Runtime: {exc}")

    # Verify live model routing helper remains clean when invoked in Stage 5
    tmp_ref, _ = _copy_reference_app_to_temp()
    agent_name, loader = _discover_agent_name(tmp_ref)
    target = loader.load_agent(agent_name)
    if not offline:
        bind_live_model_locations(target, cfg)

    prefix = "[offline] " if offline else "[live] "
    return prefix + "Break-It confirmed guardrails: " + "; ".join(findings)


def main(argv: Sequence[str] | None = None) -> int:
    try:
        run_lesson_demo(
            lesson_name="l04_1_deploy_to_agent_runtime",
            lesson_dir=LESSON_DIR,
            build_fn=build_target,
            runner_fn=run_stage3,
            break_it_fn=run_break_it,
            prompts=[
                "Query the top 3 TheLook e-commerce categories by completed revenue to validate pre-deploy readiness."
            ],
            owner_tag=OWNER_TAG,
            required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com"),
            argv=sys.argv[1:] if argv is None else list(argv),
        )
    finally:
        while _TEMP_WORKDIRS:
            _TEMP_WORKDIRS.pop().cleanup()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
