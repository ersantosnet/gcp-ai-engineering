"""Phase 2 Test Suite: Hardened Session Cookies, CSRF Guard, Method Allow-List, Rate Limit & Collaborative Inbox."""

from __future__ import annotations

from fastapi import Depends, FastAPI, Request, Response
from fastapi.testclient import TestClient
import pytest

from data.seed_data import (
    DEMO_OWNER_UID,
    DEMO_PARTNER_UID,
    DEMO_RAW_INVITE_TOKEN,
    seed_demo_repository,
)
from services.collaboration_service import CollaborationService
from services.security import (
    CSRF_HEADER_NAME,
    SESSION_COOKIE_NAME_HTTPS,
    SESSION_COOKIE_NAME_LOCAL,
    HardenedBFFMiddleware,
    SessionAndSecurityManager,
    SessionRecord,
    is_request_https,
    make_session_dependency,
)
from storage.repository import SQLiteStrideRepository


def _build_test_app() -> tuple[FastAPI, SessionAndSecurityManager, CollaborationService, SQLiteStrideRepository]:
  repo = SQLiteStrideRepository(":memory:")
  seed_demo_repository(repo)
  sec = SessionAndSecurityManager(max_age_seconds=3600)
  collab = CollaborationService(repo)
  session_dep = make_session_dependency(sec)

  app = FastAPI()
  app.add_middleware(HardenedBFFMiddleware, security_manager=sec)

  @app.post("/api/v1/auth/session")
  def login_demo(
      user_id: str, request: Request, response: Response
  ) -> dict[str, str]:
    session = sec.create_session(user_id)
    sec.attach_session_cookie(
        response, session, is_https=is_request_https(request)
    )
    return {"user_id": session.user_id, "csrf_token": session.csrf_token}

  @app.post("/api/v1/auth/logout")
  def logout_demo(
      response: Response,
      session: SessionRecord = Depends(session_dep),
  ) -> dict[str, str]:
    sec.revoke_session(session.session_id)
    sec.clear_session_cookie(response)
    return {"status": "logged_out"}

  @app.post("/api/v1/tasks/mutate")
  def protected_mutate(
      session: SessionRecord = Depends(session_dep),
  ) -> dict[str, str]:
    return {"ok": "mutated", "user_id": session.user_id}

  @app.post("/api/v1/public/share/{token}/propose")
  def public_propose(token: str, title: str) -> dict[str, str]:
    req = collab.submit_invite_link_proposal(
        raw_token=token,
        sender_name="Neighbor Pat",
        sender_email="pat@example.com",
        title=title,
        description="Can we borrow the ladder?",
        suggested_due_date="2026-10-18",
    )
    return {"request_id": req.request_id, "status": req.status}

  return app, sec, collab, repo


def test_cookie_flags_csrf_method_allowlist_and_headers() -> None:
  app, _, _, _ = _build_test_app()
  client = TestClient(app)

  # 1a. Plain HTTP local login sets RFC 6265bis-safe `stride_session` (never `__Host-` without `Secure`)
  res = client.post("/api/v1/auth/session", params={"user_id": DEMO_OWNER_UID})
  assert res.status_code == 200
  csrf_token = res.json()["csrf_token"]
  set_cookie_hdr = res.headers.get("set-cookie", "")
  assert f"{SESSION_COOKIE_NAME_LOCAL}=" in set_cookie_hdr
  assert "__Host-" not in set_cookie_hdr
  assert "HttpOnly" in set_cookie_hdr
  assert "SameSite=lax" in set_cookie_hdr
  assert res.headers["X-Frame-Options"] == "DENY"
  assert res.headers["X-Content-Type-Options"] == "nosniff"
  assert "frame-ancestors 'none'" in res.headers["Content-Security-Policy"]

  # 1b. HTTPS / proxy login (`X-Forwarded-Proto: https`) sets `__Host-stride_session` WITH `Secure`
  https_client = TestClient(app, base_url="https://stride.example.com")
  https_res = https_client.post(
      "/api/v1/auth/session", params={"user_id": DEMO_OWNER_UID}
  )
  assert https_res.status_code == 200
  https_cookie_hdr = https_res.headers.get("set-cookie", "")
  assert f"{SESSION_COOKIE_NAME_HTTPS}=" in https_cookie_hdr
  assert "Secure" in https_cookie_hdr
  assert "HttpOnly" in https_cookie_hdr

  # 2. POST without X-CSRF-Token must fail with 403 Forbidden
  no_csrf_res = client.post("/api/v1/tasks/mutate")
  assert no_csrf_res.status_code == 403
  assert "CSRF" in no_csrf_res.json()["detail"]

  # 3. POST with valid X-CSRF-Token succeeds
  ok_res = client.post(
      "/api/v1/tasks/mutate", headers={CSRF_HEADER_NAME: csrf_token}
  )
  assert ok_res.status_code == 200
  assert ok_res.json()["user_id"] == DEMO_OWNER_UID

  # 4. Disallowed HTTP methods (DELETE, PUT, TRACE) must return 405 Method Not Allowed
  for bad_method in ("DELETE", "PUT", "TRACE"):
    m_res = client.request(bad_method, "/api/v1/tasks/mutate")
    assert m_res.status_code == 405

  # 5. Logout revokes server-side session immediately
  logout_res = client.post(
      "/api/v1/auth/logout", headers={CSRF_HEADER_NAME: csrf_token}
  )
  assert logout_res.status_code == 200
  after_logout = client.post(
      "/api/v1/tasks/mutate", headers={CSRF_HEADER_NAME: csrf_token}
  )
  assert after_logout.status_code == 401


def test_collaborative_inbox_accept_reschedule_decline_and_link_revocation() -> None:
  app, _, collab, repo = _build_test_app()
  client = TestClient(app)

  # 1. Authenticated peer proposal stays isolated in pending inbox
  initial_tasks = len(repo.list_tasks(DEMO_OWNER_UID))
  peer_req = collab.submit_peer_proposal(
      sender_user_id=DEMO_PARTNER_UID,
      recipient_user_id=DEMO_OWNER_UID,
      title="Pick up organic olive oil at Trader Joe's",
      description="For Sunday dinner salad",
      suggested_due_date="2026-10-17",
      urgency="high",
  )
  assert peer_req.status == "pending"
  assert "High load alert" in peer_req.workload_conflict_summary
  assert len(repo.list_tasks(DEMO_OWNER_UID)) == initial_tasks

  # 2. Owner accepts & reschedules to 2026-10-18 -> spawns TaskItem with source_request_id
  accepted_req, spawned_task = collab.decide_collaborative_request(
      owner_user_id=DEMO_OWNER_UID,
      request_id=peer_req.request_id,
      decision="accept",
      override_due_date="2026-10-18",
      response_note="Happy to grab it tomorrow morning!",
  )
  assert accepted_req.status == "accepted"
  assert spawned_task is not None
  assert spawned_task.due_date == "2026-10-18"
  assert spawned_task.source_request_id == peer_req.request_id
  assert len(repo.list_tasks(DEMO_OWNER_UID)) == initial_tasks + 1

  # 3. Owner declines a request -> does not spawn a task
  declined_req, none_task = collab.decide_collaborative_request(
      owner_user_id=DEMO_OWNER_UID,
      request_id="req_sam_patio_lights",
      decision="decline",
      response_note="Can we do this next weekend instead?",
  )
  assert declined_req.status == "declined"
  assert none_task is None

  # 4. Capability link submission works while active, and returns 410 Gone after revocation
  pub_ok = client.post(
      f"/api/v1/public/share/{DEMO_RAW_INVITE_TOKEN}/propose",
      params={"title": "Return borrowed extension cord"},
  )
  assert pub_ok.status_code == 200

  collab.revoke_invite_link(DEMO_OWNER_UID, "lnk_family_partner")
  pub_revoked = client.post(
      f"/api/v1/public/share/{DEMO_RAW_INVITE_TOKEN}/propose",
      params={"title": "Should fail with 410"},
  )
  assert pub_revoked.status_code == 410
