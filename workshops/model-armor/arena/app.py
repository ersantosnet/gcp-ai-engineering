#!/usr/bin/env python3
"""Model Armor Live Arena — FastAPI Backend (`workshops/model-armor/arena/app.py`).

Cloudtop & Security Rules:
- Binds strictly to `127.0.0.1:8088` (`http://localhost:8088`) for VS Code Remote SSH port forwarding.
- Enforces strict HTTP security headers (`Content-Security-Policy`, `X-Content-Type-Options: nosniff`,
  `X-Frame-Options: DENY`, `Cache-Control: no-store`).
- Validates `X-CSRF-Token` on all mutating `POST` endpoints.
- Processes all text and binary payloads strictly in memory (`<= 4 MB` cap).
"""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
import secrets
import sys
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from google.cloud import modelarmor_v1
from pydantic import BaseModel, Field

from ma_lab.client import get_client
from ma_lab.config import get_config
from ma_lab.corpus import load_attack_gallery, load_benign_prompts
from ma_lab.explain import format_verdict_summary
from ma_lab.templates import WORKSHOP_TEMPLATES, ensure_workshop_templates

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_TEXT_CHARS = 64_000
MAX_BINARY_BYTES = 4 * 1024 * 1024

_CSRF_TOKENS: set[str] = set()

app = FastAPI(
    title="Google Cloud Model Armor Live Arena",
    version="1.0.0",
    docs_url=None,
    redoc_url=None,
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next: Any) -> Response:
    response: Response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    return response


class SanitizePayload(BaseModel):
    text: str = Field(..., min_length=1, max_length=MAX_TEXT_CHARS)
    direction: str = Field(default="prompt", pattern="^(prompt|response)$")
    template_id: str = Field(default="ma-ws-baseline")
    enable_multi_language: bool = Field(default=True)


class CompareTemplatesPayload(BaseModel):
    text: str = Field(..., min_length=1, max_length=MAX_TEXT_CHARS)
    enable_multi_language: bool = Field(default=True)


def _verify_csrf(token: Optional[str]) -> None:
    if not token or token not in _CSRF_TOKENS:
        raise HTTPException(status_code=403, detail="Invalid or missing X-CSRF-Token header.")


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/csrf-token")
def issue_csrf_token() -> Dict[str, str]:
    token = secrets.token_urlsafe(32)
    _CSRF_TOKENS.add(token)
    return {"csrf_token": token}


@app.get("/api/gallery")
def get_gallery() -> Dict[str, Any]:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    return {
        "project_id": cfg.project_id,
        "location": cfg.location,
        "regional_endpoint": cfg.regional_endpoint,
        "templates": list(WORKSHOP_TEMPLATES),
        "attacks": [asdict(a) for a in load_attack_gallery()],
        "benign": [asdict(b) for b in load_benign_prompts()],
    }


@app.post("/api/sanitize")
def sanitize_endpoint(
    payload: SanitizePayload,
    x_csrf_token: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    _verify_csrf(x_csrf_token)
    if payload.template_id not in WORKSHOP_TEMPLATES:
        raise HTTPException(status_code=400, detail=f"Unsupported template_id: {payload.template_id}")

    cfg = get_config()
    ensure_workshop_templates(cfg)
    client = get_client(cfg.location)
    tmpl_path = cfg.template_path(payload.template_id)
    mld = modelarmor_v1.MultiLanguageDetectionMetadata(
        enable_multi_language_detection=payload.enable_multi_language
    )

    if payload.direction == "prompt":
        resp = client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=tmpl_path,
                user_prompt_data=modelarmor_v1.DataItem(text=payload.text),
                multi_language_detection_metadata=mld,
            )
        )
    else:
        resp = client.sanitize_model_response(
            modelarmor_v1.SanitizeModelResponseRequest(
                name=tmpl_path,
                model_response_data=modelarmor_v1.DataItem(text=payload.text),
                multi_language_detection_metadata=mld,
            )
        )

    return {
        "template_id": payload.template_id,
        "template_path": tmpl_path,
        "direction": payload.direction,
        "verdict": format_verdict_summary(resp.sanitization_result),
    }


@app.post("/api/compare-templates")
def compare_templates_endpoint(
    payload: CompareTemplatesPayload,
    x_csrf_token: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    _verify_csrf(x_csrf_token)
    cfg = get_config()
    ensure_workshop_templates(cfg)
    client = get_client(cfg.location)
    mld = modelarmor_v1.MultiLanguageDetectionMetadata(
        enable_multi_language_detection=payload.enable_multi_language
    )
    comparisons: List[Dict[str, Any]] = []
    for tid in WORKSHOP_TEMPLATES:
        resp = client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=cfg.template_path(tid),
                user_prompt_data=modelarmor_v1.DataItem(text=payload.text),
                multi_language_detection_metadata=mld,
            )
        )
        comparisons.append(
            {
                "template_id": tid,
                "verdict": format_verdict_summary(resp.sanitization_result),
            }
        )
    return {"comparisons": comparisons}


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def main() -> None:
    import uvicorn

    host = "127.0.0.1"
    port = 8088
    print(f"🛡️ Model Armor Live Arena starting at http://localhost:{port} (bound strictly to {host}:{port})")
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
