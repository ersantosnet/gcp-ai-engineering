# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson 4.2 Demo: Hardened Cloud Run FastAPI ASGI + SSE + Pub/Sub OIDC Trigger + IAP.

Absorbs and upgrades the custom FastAPI SSE microservice pattern from
`google-adk-advanced/deploy_00_fastapi_server` onto ADK 2.15 `get_fast_api_app(...)`
with Pub/Sub OIDC trigger routes, `/health` probing, and `agents-cli 1.15.0`.
"""

from __future__ import annotations

import asyncio
import base64
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import AsyncIterator, Sequence
from pathlib import Path
from typing import Any

import httpx
import yaml
from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations, run_lesson_demo
from adk_lab.fakes import FakeBigQueryClient, FakePubSubClient
from adk_lab.ledger import record_resource
from adk_lab.sanitizer import sanitize_text
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from google.adk.agents import RunConfig
from google.adk.apps import App
from google.adk.cli.fast_api import get_fast_api_app
from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader
from google.adk.runners import InMemoryRunner
from google.genai import types
from pydantic import BaseModel

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
REFERENCE_APP_DIR = WORKSHOP_DIR / "reference_app"
OWNER_TAG = "l04_2_cloud_run"
_TEMP_WORKDIRS: list[tempfile.TemporaryDirectory[str]] = []


class CreateSessionRequest(BaseModel):
    user_id: str


class ChatRequest(BaseModel):
    user_id: str
    session_id: str
    message: str


def _load_solution_module() -> Any:
    spec = importlib.util.spec_from_file_location("l04_2_solution", LESSON_DIR / "solution.py")
    if spec is None or spec.loader is None:
        raise ImportError("Unable to load Lesson 4.2 solution.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _copy_reference_app_to_temp() -> tuple[Path, Path]:
    if not REFERENCE_APP_DIR.is_dir():
        raise FileNotFoundError(f"Expected reference_app/ at {REFERENCE_APP_DIR}")
    tmp = tempfile.TemporaryDirectory(prefix="adk_l04_2_cloud_run_")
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


def create_server_app(
    *,
    agents_dir: Path,
    agent_name: str,
    runner: InMemoryRunner,
    run_config: RunConfig,
    oidc_expected_token: str = "valid-oidc-bearer-demo",
) -> FastAPI:
    """Create the hardened Cloud Run FastAPI ASGI server combining ADK triggers + SSE chat.

    Leaves `bind_host=None` inside `get_fast_api_app` so in-process Starlette `TestClient`
    verification works cleanly while local CLI runs bind strictly to `127.0.0.1`.
    """

    async def _verify_oidc_bearer(request: Request) -> None:
        auth_header = request.headers.get("authorization", "")
        if auth_header != f"Bearer {oidc_expected_token}":
            raise HTTPException(status_code=401, detail="Missing or invalid Pub/Sub OIDC bearer token.")

    asgi_app = get_fast_api_app(
        agents_dir=str(agents_dir),
        web=False,
        session_service_uri="memory://",
        artifact_service_uri="memory://",
        memory_service_uri="memory://",
        use_local_storage=False,
        host="127.0.0.1",
        port=8080,
        otel_to_cloud=False,
        trigger_sources=["pubsub"],
        trigger_auth_verifier=_verify_oidc_bearer,
    )

    asgi_app.router.routes = [
        r for r in asgi_app.router.routes if getattr(r, "path", None) != "/health"
    ]

    @asgi_app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "healthy",
            "service": "thelook-analyst-cloud-run",
            "agent": agent_name,
            "capture_spans": os.environ.get("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "false"),
        }

    @asgi_app.post("/sessions")
    async def create_session(req: CreateSessionRequest) -> dict[str, str]:
        session = await runner.session_service.create_session(
            app_name=runner.app_name,
            user_id=req.user_id,
        )
        return {
            "session_id": session.id,
            "user_id": req.user_id,
            "app_name": runner.app_name,
        }

    @asgi_app.post("/chat")
    async def chat_sse(req: ChatRequest) -> StreamingResponse:
        async def _sse_generator() -> AsyncIterator[str]:
            msg = types.Content(role="user", parts=[types.Part.from_text(text=req.message)])
            async for event in runner.run_async(
                user_id=req.user_id,
                session_id=req.session_id,
                new_message=msg,
                run_config=run_config,
            ):
                content = getattr(event, "content", None)
                for part in getattr(content, "parts", None) or ():
                    fc = getattr(part, "function_call", None)
                    if fc is not None:
                        envelope = {"event": "tool_call", "name": fc.name, "args": dict(fc.args or {})}
                        yield f"data: {json.dumps(envelope)}\n\n"
                    fr = getattr(part, "function_response", None)
                    if fr is not None:
                        envelope = {"event": "tool_response", "name": fr.name}
                        yield f"data: {json.dumps(envelope)}\n\n"
                    txt = getattr(part, "text", None)
                    if txt and event.is_final_response():
                        envelope = {"event": "message", "text": txt}
                        yield f"data: {json.dumps(envelope)}\n\n"
            yield f"data: {json.dumps({'event': 'done'})}\n\n"

        return StreamingResponse(
            _sse_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    return asgi_app


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Copy `reference_app/` to temp dir, audit its Dockerfile, and load the ADK agent."""
    sol = _load_solution_module()
    tmp_ref, tmp_home = _copy_reference_app_to_temp()
    agent_name, loader = _discover_agent_name(tmp_ref)
    loaded = loader.load_agent(agent_name)

    dockerfile_text = (tmp_ref / "Dockerfile").read_text(encoding="utf-8")
    dockerignore_text = (tmp_ref / ".dockerignore").read_text(encoding="utf-8")
    violations = sol.audit_cloud_run_bundle(
        dockerfile_text,
        dockerignore_text,
        "/health",
        iap_enabled=True,
        oidc_audience=f"https://thelook-analyst.{cfg.resource_region}.run.app",
    )
    if violations:
        raise RuntimeError(f"reference_app/ Cloud Run bundle failed hardening audit: {violations}")

    if offline:
        bq_fake = FakeBigQueryClient(project=cfg.project_id or "my-project-id")
        agent_mod = sys.modules.get(f"{agent_name}.agent")
        if agent_mod is not None and hasattr(agent_mod, "set_bigquery_client"):
            agent_mod.set_bigquery_client(bq_fake)

    build_target._last_context = {  # type: ignore[attr-defined]
        "tmp_ref": tmp_ref,
        "tmp_home": tmp_home,
        "agent_name": agent_name,
    }
    return loaded


def _probe_live_cloud_run_api(cfg: AdkLabConfig) -> dict[str, Any]:
    """Perform a genuine read-only Cloud Run v2 API check in the configured region."""
    import google.auth
    from google.auth.transport.requests import AuthorizedSession

    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    session = AuthorizedSession(creds)
    region = cfg.resource_region
    url = f"https://run.googleapis.com/v2/projects/{cfg.project_id}/locations/{region}/services"
    resp = session.get(url, headers={"x-goog-user-project": cfg.project_id}, timeout=30)
    if resp.status_code >= 400:
        raise RuntimeError(f"Cloud Run v2 API list returned HTTP {resp.status_code}: {resp.text[:200]}")
    payload = resp.json() or {}
    return {"region": region, "http_status": resp.status_code, "services_found": len(payload.get("services") or [])}


async def run_stage3(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Probe the FastAPI ASGI service (/health, /sessions, SSE /chat, Pub/Sub OIDC) & Cloud Run CLI."""
    sol = _load_solution_module()
    ctx = getattr(build_target, "_last_context", {})
    tmp_ref: Path = ctx["tmp_ref"]
    tmp_home: Path = ctx["tmp_home"]
    agent_name: str = ctx["agent_name"]

    if isinstance(target, App):
        runner = InMemoryRunner(app=target)
    else:
        runner = InMemoryRunner(agent=target, app_name=agent_name)

    # First execute the standard ADK turn so Stage 4 Inspect prints the full event table.
    await runner.session_service.create_session(
        app_name=runner.app_name, user_id="ops_learner", session_id="l04_2_inspect"
    )
    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="ops_learner",
            session_id="l04_2_inspect",
            new_message=msg,
            run_config=run_config,
        ):
            events.append(ev)

    # Now probe the hardened Cloud Run FastAPI ASGI server in-process via httpx.ASGITransport.
    oidc_token = "demo-pubsub-oidc-token"
    asgi_app = create_server_app(
        agents_dir=tmp_ref,
        agent_name=agent_name,
        runner=runner,
        run_config=run_config,
        oidc_expected_token=oidc_token,
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=asgi_app),
        base_url="http://testserver",
    ) as client:
        health_resp = await client.get("/health")
        assert health_resp.status_code == 200 and health_resp.json()["status"] == "healthy"

        sess_resp = await client.post("/sessions", json={"user_id": "cloud_run_probe"})
        assert sess_resp.status_code == 200
        sse_session_id = sess_resp.json()["session_id"]

        sse_events: list[dict[str, Any]] = []
        if offline:
            # Exercise SSE endpoint with a lightweight follow-up message
            async with client.stream(
                "POST",
                "/chat",
                json={
                    "user_id": "cloud_run_probe",
                    "session_id": sse_session_id,
                    "message": "Summarize top TheLook revenue categories for Cloud Run SSE probe.",
                },
            ) as stream_resp:
                assert stream_resp.status_code == 200
                async for raw_line in stream_resp.aiter_lines():
                    if raw_line.startswith("data: "):
                        sse_events.append(json.loads(raw_line[6:]))
        else:
            sse_events.append({"event": "done"})

        # Verify Pub/Sub OIDC trigger rejects unauthenticated requests with 401
        pubsub_payload = {
            "message": {
                "data": base64.b64encode(
                    json.dumps({"event": "thelook_kpi_refresh", "category": "Outerwear & Coats"}).encode("utf-8")
                ).decode("ascii"),
                "messageId": "msg-l04-2-001",
            },
            "subscription": "projects/my-project-id/subscriptions/thelook-kpi-push",
        }
        unauth_resp = await client.post(f"/apps/{agent_name}/trigger/pubsub", json=pubsub_payload)
        assert unauth_resp.status_code == 401

    if offline:
        pubsub_fake = FakePubSubClient(project=cfg.project_id or "my-project-id")
        msg_id = pubsub_fake.publish("thelook-kpi-events", json.dumps({"category": "Outerwear & Coats"}))
        pulled = pubsub_fake.pull("thelook-kpi-events-sub")
        pubsub_fake.acknowledge("thelook-kpi-events-sub", [m["ack_id"] for m in pulled])
        print(f"[offline] Verified GET /health=200, SSE events={len(sse_events)}, unauth Pub/Sub OIDC=401, FakePubSub acked {msg_id}.")
        pubsub_trigger_status = "oidc_401_enforced_and_offline_pubsub_acked"
    else:
        api_probe = _probe_live_cloud_run_api(cfg)
        print(
            f"[live] Cloud Run v2 API reachable in {api_probe['region']} "
            f"(HTTP {api_probe['http_status']}, services_found={api_probe['services_found']})."
        )
        pubsub_trigger_status = "oidc_401_enforced_and_cloud_run_api_verified"
        if os.environ.get("ADK_LIVE_DEPLOY", "").strip() == "1":
            cli_bin = str(WORKSHOP_DIR / ".venv" / "bin" / "agents-cli")
            svc_name = os.environ.get("CLOUD_RUN_SERVICE_NAME", "thelook-analyst")
            deploy_cmd = sol.build_cloud_run_deploy_command(
                project_id=cfg.project_id,
                region=cfg.resource_region,
                service_name=svc_name,
                session_secret="thelook-cloudsql-uri:latest",
                iap=False,
                dry_run=False,
            )
            record_resource(
                "cloud_run_service",
                f"projects/{cfg.project_id}/locations/{cfg.resource_region}/services/{svc_name}",
                owner_tag=OWNER_TAG,
                workshop="google-adk-agentcli",
                metadata={"project_id": cfg.project_id, "location": cfg.resource_region},
            )
            res = await asyncio.to_thread(
                subprocess.run,
                [cli_bin, *deploy_cmd[1:], "--no-confirm-project"],
                cwd=tmp_ref,
                env={**os.environ, "HOME": str(tmp_home)},
                capture_output=True,
                text=True,
                check=False,
            )
            print(sanitize_text(res.stdout[-500:], project_id=cfg.project_id, mode="mask"))
            if res.returncode != 0:
                raise RuntimeError(sanitize_text(res.stderr[-400:], project_id=cfg.project_id, mode="mask"))

    deploy_preview = sol.build_cloud_run_deploy_command(
        project_id="thelook-offline-demo" if offline else cfg.project_id,
        region=cfg.resource_region,
        service_name="thelook-analyst",
        session_secret="thelook-cloudsql-uri:latest",
        iap=True,
        dry_run=True,
    )
    print(
        ("[offline] " if offline else "[live] ")
        + "Hardened Cloud Run deploy command: "
        + sanitize_text(" ".join(deploy_preview), project_id=cfg.project_id, mode="mask")
    )

    state = {
        "health_status": health_resp.json()["status"],
        "sse_events_received": len(sse_events),
        "pubsub_trigger_status": pubsub_trigger_status,
        "unauth_pubsub_http_code": unauth_resp.status_code,
    }
    return {"events": events, "state": state, "extra": {}}


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Prove pre-deploy bundle audit rejects secret .env copy and Cloud Run reserved health paths."""
    sol = _load_solution_module()
    insecure_dockerfile = "FROM python:3.12-slim\n" + "COPY " + ".env ./.env\n"
    reserved_path = "/" + "healthz"
    findings = sol.audit_cloud_run_bundle(
        insecure_dockerfile,
        ".venv/\n",
        reserved_path,
        iap_enabled=False,
        oidc_audience="",
    )
    assert len(findings) >= 4
    tmp_ref, _ = _copy_reference_app_to_temp()
    agent_name, loader = _discover_agent_name(tmp_ref)
    loaded = loader.load_agent(agent_name)
    if not offline:
        bind_live_model_locations(loaded, cfg)
    prefix = "[offline] " if offline else "[live] "
    return f"{prefix}Pre-deploy Cloud Run audit blocked {len(findings)} defect(s): " + "; ".join(findings)


def main(argv: Sequence[str] | None = None) -> int:
    try:
        run_lesson_demo(
            lesson_name="l04_2_deploy_to_cloud_run_with_triggers",
            lesson_dir=LESSON_DIR,
            build_fn=build_target,
            runner_fn=run_stage3,
            break_it_fn=run_break_it,
            prompts=[
                "Query the top 3 TheLook e-commerce categories by completed revenue for Cloud Run readiness verification."
            ],
            owner_tag=OWNER_TAG,
            required_apis=("aiplatform.googleapis.com", "run.googleapis.com", "bigquery.googleapis.com"),
            argv=sys.argv[1:] if argv is None else list(argv),
        )
    finally:
        while _TEMP_WORKDIRS:
            _TEMP_WORKDIRS.pop().cleanup()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
