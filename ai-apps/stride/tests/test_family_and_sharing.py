# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""M3 tests for households, email invitations, TaskRequest decisions, privacy-filtered sharing, and 14-day dev seed."""

from __future__ import annotations

from typing import Any
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient

from stride.clock import FixedClock
from stride.config import AppConfig
from stride.main import create_app
from stride.models import Membership
from stride.security import CSRF_HEADER_NAME
from stride.seed import seed_development_data
from stride.storage.base import StrideRepository
from stride.storage.sqlite_repo import SQLiteRepository


def _make_config(**overrides: Any) -> AppConfig:
    defaults: dict[str, Any] = {
        "app_env": "test",
        "local_dev_auth": True,
        "google_oauth_client_id": "stride-m3-family-client.apps.googleusercontent.com",
        "google_oauth_client_secret": "stride-m3-family-secret",
        "bootstrap_admin_emails": ("ana@example.com",),
        "rate_limit_max_requests": 2000,
    }
    defaults.update(overrides)
    return AppConfig(**defaults)


class _AuthActor:
    """TestClient wrapper maintaining session cookie and X-CSRF-Token header."""

    def __init__(
        self,
        app: Any,
        *,
        user_id: str,
        email: str,
        name: str,
        timezone_name: str = "UTC",
    ) -> None:
        self.client = TestClient(app)
        resp = self.client.post(
            "/api/auth/dev-login",
            json={
                "user_id": user_id,
                "email": email,
                "name": name,
                "timezone": timezone_name,
            },
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        self.user_id: str = body["user"]["user_id"]
        self.csrf_token: str = body["csrf_token"]

    def get(self, path: str) -> Any:
        return self.client.get(path)

    def post(self, path: str, json: dict[str, Any] | None = None) -> Any:
        return self.client.post(
            path,
            json=json if json is not None else {},
            headers={CSRF_HEADER_NAME: self.csrf_token},
        )

    def category_map(self) -> dict[str, dict[str, Any]]:
        res = self.get("/api/me")
        assert res.status_code == 200, res.text
        return {c["name"]: c for c in res.json()["categories"]}


def _setup_two_member_household(
    app: Any,
    repo: StrideRepository,
    clock: FixedClock,
) -> tuple[_AuthActor, _AuthActor, str]:
    ana = _AuthActor(app, user_id="user_ana", email="ana@example.com", name="Ana")
    eri = _AuthActor(app, user_id="user_eri", email="eri@example.com", name="Eri")
    hh_res = ana.post("/api/family/households", json={"name": "Casa Santos"})
    assert hh_res.status_code == 200, hh_res.text
    hh_id = hh_res.json()["household"]["household_id"]
    repo.upsert_membership(
        Membership(
            household_id=hh_id,
            user_id=eri.user_id,
            role="member",
            joined_at=clock.now_utc_iso(),
        )
    )
    return ana, eri, hh_id


def test_household_creation_admin_role_duplicate_409_and_admin_only_invitations(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-16T10:00:00Z")
    oauth_state: dict[str, str] = {}

    def fake_exchanger(**_kwargs: Any) -> dict[str, Any]:
        return {"id_token": "fake-id-token"}

    def fake_id_verifier(
        _token: str,
        _audience: str | None = None,
        **_kwargs: Any,
    ) -> dict[str, Any]:
        return {
            "iss": "https://accounts.google.com",
            "aud": "stride-m3-family-client.apps.googleusercontent.com",
            "sub": "google-sub-eri-001",
            "email": "eri@example.com",
            "email_verified": True,
            "name": "Eri",
            "nonce": oauth_state["nonce"],
            "exp": int(clock.timestamp()) + 3600,
        }

    app = create_app(
        config=_make_config(),
        repo=repo,
        clock=clock,
        oauth_exchanger=fake_exchanger,
        id_token_verifier=fake_id_verifier,
    )
    ana = _AuthActor(app, user_id="user_ana", email="ana@example.com", name="Ana")
    solo = _AuthActor(app, user_id="user_solo", email="solo@example.com", name="Solo")

    # Unattached user cannot invite
    assert (
        solo.post("/api/family/invitations", json={"email": "x@example.com"}).status_code
        == 403
    )

    hh_res = ana.post("/api/family/households", json={"name": "Casa Santos"})
    assert hh_res.status_code == 200, hh_res.text
    assert hh_res.json()["membership"]["role"] == "admin"

    # Duplicate household creation returns 409
    assert ana.post("/api/family/households", json={"name": "Second Home"}).status_code == 409

    # Normalized email invitation masks raw email
    inv_res = ana.post(
        "/api/family/invitations",
        json={"email": "  Eri@Example.com  ", "role": "member"},
    )
    assert inv_res.status_code == 200, inv_res.text
    assert "eri@example.com" not in inv_res.text.lower()
    assert "***" in inv_res.json()["invitation"]["invited_email_masked"]
    assert inv_res.json()["invitation"]["email_masked"] == inv_res.json()["invitation"]["invited_email_masked"]

    # Idempotent re-invite updates role without error
    inv_res_2 = ana.post(
        "/api/family/invitations",
        json={"email": "eri@example.com", "role": "member"},
    )
    assert inv_res_2.status_code == 200
    assert inv_res_2.json()["invitation"]["invite_id"] == inv_res.json()["invitation"]["invite_id"]

    # Invited member signs in via OAuth callback and joins household automatically
    eri_client = TestClient(app)
    start = eri_client.get("/api/auth/google/start", follow_redirects=False)
    assert start.status_code == 302
    qs = parse_qs(urlsplit(start.headers["location"]).query)
    oauth_state["state"] = qs["state"][0]
    oauth_state["nonce"] = qs["nonce"][0]
    cb = eri_client.get(
        f"/api/auth/google/callback?code=auth-code-123&state={oauth_state['state']}",
        follow_redirects=False,
    )
    assert cb.status_code == 302

    fam_ana = ana.get("/api/family").json()
    assert fam_ana["role"] == "admin"
    assert len(fam_ana["members"]) == 2

    # Inviting an existing member returns 409
    assert (
        ana.post("/api/family/invitations", json={"email": "eri@example.com"}).status_code
        == 409
    )

    # Non-admin member cannot invite
    eri_sess = eri_client.get("/api/auth/session").json()
    assert (
        eri_client.post(
            "/api/family/invitations",
            json={"email": "guest@example.com"},
            headers={CSRF_HEADER_NAME: eri_sess["csrf_token"]},
        ).status_code
        == 403
    )


def test_family_request_send_auth_and_csrf_guards(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-16T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    anon = TestClient(app)

    for path, body in (
        ("/api/family/households", {"name": "H"}),
        ("/api/family/invitations", {"email": "eri@example.com"}),
        (
            "/api/family/requests",
            {"recipient_user_id": "user_eri", "title": "T", "suggested_date": "2026-11-16"},
        ),
        ("/api/family/requests/req_1/decide", {"decision": "decline", "decline_reason": "low_energy"}),
    ):
        assert anon.post(path, json=body).status_code == 401

    ana, eri, _hh_id = _setup_two_member_household(app, repo, clock)
    outsider = _AuthActor(app, user_id="user_out", email="out@example.com", name="Outsider")

    for path, body in (
        ("/api/family/households", {"name": "H"}),
        ("/api/family/invitations", {"email": "x@example.com"}),
        (
            "/api/family/requests",
            {"recipient_user_id": eri.user_id, "title": "T", "suggested_date": "2026-11-16"},
        ),
        ("/api/family/requests/req_1/decide", {"decision": "decline", "decline_reason": "low_energy"}),
    ):
        assert ana.client.post(path, json=body).status_code == 403
        assert (
            ana.client.post(path, json=body, headers={CSRF_HEADER_NAME: outsider.csrf_token}).status_code
            == 403
        )

    # Outsider -> Ana (no shared household) -> 403; Ana -> Outsider -> 403; Ana -> unknown -> 403
    assert (
        outsider.post(
            "/api/family/requests",
            json={"recipient_user_id": ana.user_id, "title": "Sneak", "suggested_date": "2026-11-16"},
        ).status_code
        == 403
    )
    assert (
        ana.post(
            "/api/family/requests",
            json={"recipient_user_id": outsider.user_id, "title": "Out", "suggested_date": "2026-11-16"},
        ).status_code
        == 403
    )
    assert (
        ana.post(
            "/api/family/requests",
            json={"recipient_user_id": "user_ghost", "title": "Ghost", "suggested_date": "2026-11-16"},
        ).status_code
        == 403
    )

    # Self-send -> 422; bad suggested_category_id -> 422
    assert (
        ana.post(
            "/api/family/requests",
            json={"recipient_user_id": ana.user_id, "title": "Self", "suggested_date": "2026-11-16"},
        ).status_code
        == 422
    )
    assert (
        ana.post(
            "/api/family/requests",
            json={
                "recipient_user_id": eri.user_id,
                "title": "Bad cat",
                "suggested_category_id": "../bad",
                "suggested_date": "2026-11-16",
            },
        ).status_code
        == 422
    )

    # Valid send within shared household -> 200
    ok = ana.post(
        "/api/family/requests",
        json={
            "recipient_user_id": eri.user_id,
            "title": "Pick up groceries",
            "estimated_minutes": 30,
            "suggested_date": "2026-11-16",
        },
    )
    assert ok.status_code == 200, ok.text


def test_family_request_decide_matrix_accept_decline_counter_propose_and_conflicts(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-16T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana, eri, hh_id = _setup_two_member_household(app, repo, clock)
    third = _AuthActor(app, user_id="user_leo", email="leo@example.com", name="Leo")
    repo.upsert_membership(
        Membership(
            household_id=hh_id,
            user_id=third.user_id,
            role="member",
            joined_at=clock.now_utc_iso(),
        )
    )

    ana_cat = ana.category_map()["Housekeeping"]["category_id"]
    eri_cat = eri.category_map()["Housekeeping"]["category_id"]

    # Missing / unsafe request_id -> 404
    assert (
        eri.post(
            "/api/family/requests/req_missing/decide",
            json={"decision": "decline", "decline_reason": "low_energy"},
        ).status_code
        == 404
    )
    assert (
        eri.post(
            "/api/family/requests/__reserved__/decide",
            json={"decision": "decline", "decline_reason": "low_energy"},
        ).status_code
        == 404
    )

    req_1 = ana.post(
        "/api/family/requests",
        json={
            "recipient_user_id": eri.user_id,
            "title": "Clean patio",
            "estimated_minutes": 40,
            "suggested_date": "2026-11-16",
        },
    ).json()["task_request"]["request_id"]

    # Non-recipient (sender or third household member) -> 403
    assert (
        ana.post(
            f"/api/family/requests/{req_1}/decide",
            json={"decision": "accept", "category_id": ana_cat},
        ).status_code
        == 403
    )
    assert (
        third.post(
            f"/api/family/requests/{req_1}/decide",
            json={"decision": "decline", "decline_reason": "low_energy"},
        ).status_code
        == 403
    )

    # Validation checks on accept / decline / counter_propose (v2: category_id & goal_id are optional)
    ana_goal = ana.post("/api/goals", json={"title": "Ana Private Goal"}).json()["goal"]["goal_id"]
    eri_goal = eri.post("/api/goals", json={"title": "Eri Home Goal"}).json()["goal"]["goal_id"]
    assert (
        eri.post(
            f"/api/family/requests/{req_1}/decide",
            json={"decision": "accept", "category_id": ana_cat},
        ).status_code
        == 422
    )
    assert (
        eri.post(
            f"/api/family/requests/{req_1}/decide",
            json={"decision": "accept", "goal_id": ana_goal},
        ).status_code
        == 404
    )
    assert (
        eri.post(f"/api/family/requests/{req_1}/decide", json={"decision": "decline"}).status_code
        == 422
    )
    assert (
        eri.post(
            f"/api/family/requests/{req_1}/decide",
            json={"decision": "counter_propose"},
        ).status_code
        == 422
    )

    # Counter-propose -> remains actionable -> Accept spawns Task linked to request
    cp = eri.post(
        f"/api/family/requests/{req_1}/decide",
        json={"decision": "counter_propose", "counter_proposed_date": "2026-11-18"},
    )
    assert cp.status_code == 200, cp.text
    assert cp.json()["task_request"]["status"] == "counter_proposed"

    acc = eri.post(
        f"/api/family/requests/{req_1}/decide",
        json={"decision": "accept", "category_id": eri_cat},
    )
    assert acc.status_code == 200, acc.text
    spawned = acc.json()["spawned_task"]
    assert spawned["due_date"] == "2026-11-18"
    assert spawned["planned_date"] == "2026-11-18"
    assert spawned["sender_user_id"] == ana.user_id
    assert spawned["sender_name"] == "Ana"
    assert spawned["source_request_id"] == req_1

    # Accept WITHOUT category_id (category-less v2 task) and linked to owned goal_id -> 200
    req_nocat = ana.post(
        "/api/family/requests",
        json={
            "recipient_user_id": eri.user_id,
            "title": "Order trail shoes",
            "estimated_minutes": 15,
            "suggested_date": "2026-11-19",
        },
    ).json()["task_request"]["request_id"]
    acc_nocat = eri.post(
        f"/api/family/requests/{req_nocat}/decide",
        json={"decision": "accept", "goal_id": eri_goal},
    )
    assert acc_nocat.status_code == 200, acc_nocat.text
    spawned_nocat = acc_nocat.json()["spawned_task"]
    assert spawned_nocat["category_id"] is None
    assert spawned_nocat["goal_id"] == eri_goal

    # Re-deciding an accepted request -> 409
    assert (
        eri.post(
            f"/api/family/requests/{req_1}/decide",
            json={"decision": "decline", "decline_reason": "low_energy"},
        ).status_code
        == 409
    )

    # Decline second request -> 200, omitted from sender's sent_requests, repeat decide -> 409
    req_2 = ana.post(
        "/api/family/requests",
        json={
            "recipient_user_id": eri.user_id,
            "title": "Paint fence",
            "estimated_minutes": 90,
            "suggested_date": "2026-11-17",
        },
    ).json()["task_request"]["request_id"]
    dec = eri.post(
        f"/api/family/requests/{req_2}/decide",
        json={"decision": "decline", "decline_reason": "underestimated_time"},
    )
    assert dec.status_code == 200, dec.text
    assert all(r["request_id"] != req_2 for r in ana.get("/api/family").json()["sent_requests"])
    assert (
        eri.post(
            f"/api/family/requests/{req_2}/decide",
            json={"decision": "accept", "category_id": eri_cat},
        ).status_code
        == 409
    )


def test_sender_status_transitions_opt_out_and_my_on_time_rate_pct_math(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-18T10:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana, eri, _hh_id = _setup_two_member_household(app, repo, clock)
    eri_cat = eri.category_map()["Housekeeping"]["category_id"]

    r1 = ana.post(
        "/api/family/requests",
        json={
            "recipient_user_id": eri.user_id,
            "title": "Task One",
            "estimated_minutes": 25,
            "suggested_date": "2026-11-18",
        },
    ).json()["task_request"]["request_id"]
    r2 = ana.post(
        "/api/family/requests",
        json={
            "recipient_user_id": eri.user_id,
            "title": "Task Two",
            "estimated_minutes": 35,
            "suggested_date": "2026-11-18",
        },
    ).json()["task_request"]["request_id"]

    assert eri.get("/api/family").json()["my_on_time_rate_pct"] is None
    assert {r["sender_status"] for r in ana.get("/api/family").json()["sent_requests"]} == {"pending"}

    t1 = eri.post(
        f"/api/family/requests/{r1}/decide",
        json={"decision": "accept", "category_id": eri_cat, "planned_date": "2026-11-18"},
    ).json()["spawned_task"]["task_id"]
    t2 = eri.post(
        f"/api/family/requests/{r2}/decide",
        json={"decision": "accept", "category_id": eri_cat, "planned_date": "2026-11-18"},
    ).json()["spawned_task"]["task_id"]

    # Both accepted & scheduled for today (none done or overdue yet) -> None
    assert eri.get("/api/family").json()["my_on_time_rate_pct"] is None
    assert {r["sender_status"] for r in ana.get("/api/family").json()["sent_requests"]} == {"scheduled"}

    # Complete Task 1 on time on 2026-11-18 while Task 2 is still todo on 2026-11-18 -> 100%
    assert eri.post(f"/api/tasks/{t1}/complete", json={"idempotency_key": "done-t1"}).status_code == 200
    assert eri.get("/api/family").json()["my_on_time_rate_pct"] == 100

    # Postpone Task 2 planned_date to 2026-11-22 -> due_date stays 2026-11-18
    assert (
        eri.post(
            f"/api/tasks/{t2}/postpone",
            json={"to_date": "2026-11-22", "reason_code": "low_energy"},
        ).status_code
        == 200
    )

    # Advance to 2026-11-20 -> Task 2 is past original due_date (overdue), on-time rate drops to 50%
    clock.set_utc("2026-11-20T14:00:00Z")
    sent_by_id = {r["request_id"]: r["sender_status"] for r in ana.get("/api/family").json()["sent_requests"]}
    assert sent_by_id == {r1: "done", r2: "overdue"}
    assert eri.get("/api/family").json()["my_on_time_rate_pct"] == 50

    # Recipient opts out of share_sent_task_status -> sender sees "pending"
    assert (
        eri.post(
            "/api/me/settings",
            json={"sharing": {"share_sent_task_status": False}},
        ).status_code
        == 200
    )
    assert {r["sender_status"] for r in ana.get("/api/family").json()["sent_requests"]} == {"pending"}
    assert (
        eri.post(
            "/api/me/settings",
            json={"sharing": {"share_sent_task_status": True}},
        ).status_code
        == 200
    )

    # Completing Task 2 late on 2026-11-20 -> sender sees "done", on-time rate stays 50%
    assert eri.post(f"/api/tasks/{t2}/complete", json={"idempotency_key": "done-t2"}).status_code == 200
    assert {r["sender_status"] for r in ana.get("/api/family").json()["sent_requests"]} == {"done"}
    assert eri.get("/api/family").json()["my_on_time_rate_pct"] == 50


def test_strict_privacy_filter_omits_five_opt_in_keys_by_default_and_toggles_cleanly(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-16T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana, eri, _hh_id = _setup_two_member_household(app, repo, clock)
    eri_self = eri.category_map()["Self-improvement"]["category_id"]

    act_id = eri.post(
        "/api/activities",
        json={"title": "Mobility", "category_id": eri_self, "kind": "duration", "daily_target": 30},
    ).json()["activity"]["activity_id"]
    eri.post(
        "/api/log",
        json={"activity_id": act_id, "category_id": eri_self, "minutes": 30, "idempotency_key": "e-l1"},
    )
    t_a = eri.post(
        "/api/tasks",
        json={"title": "Secret Anniversary Ring", "category_id": eri_self, "planned_date": "2026-11-16"},
    ).json()["task"]["task_id"]
    t_b = eri.post(
        "/api/tasks",
        json={"title": "Private Journal", "category_id": eri_self, "planned_date": "2026-11-16"},
    ).json()["task"]["task_id"]
    eri.post(f"/api/tasks/{t_a}/postpone", json={"to_date": "2026-11-17", "reason_code": "distracted"})
    eri.post(f"/api/tasks/{t_a}/postpone", json={"to_date": "2026-11-18", "reason_code": "distracted"})
    eri.post(f"/api/tasks/{t_b}/postpone", json={"to_date": "2026-11-17", "reason_code": "low_energy"})

    # Household-visible goal (measurements opt-in via share_measurements)
    g_id = eri.post(
        "/api/goals",
        json={
            "title": "Household Health Goal",
            "why": "Health",
            "target_date": "2027-02-01",
            "visibility": "household",
        },
    ).json()["goal"]["goal_id"]
    m_id = eri.post(
        f"/api/goals/{g_id}/metrics",
        json={
            "name": "Weight",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 74.0,
            "target": 68.0,
        },
    ).json()["metric"]["metric_id"]
    eri.post(f"/api/metrics/{m_id}/measurements", json={"value": 71.2})

    # Private goal (default visibility="private") MUST NEVER leak even if share_measurements=True
    g_priv = eri.post(
        "/api/goals",
        json={"title": "Ultra Private Salary Goal", "why": "Private", "target_date": "2027-02-01"},
    ).json()["goal"]["goal_id"]
    m_priv = eri.post(
        f"/api/goals/{g_priv}/metrics",
        json={
            "name": "Savings",
            "unit": "k",
            "direction": "increase",
            "baseline": 10.0,
            "target": 50.0,
        },
    ).json()["metric"]["metric_id"]
    eri.post(f"/api/metrics/{m_priv}/measurements", json={"value": 33.7})

    fam_res = ana.get("/api/family")
    assert fam_res.status_code == 200, fam_res.text
    assert "Secret Anniversary Ring" not in fam_res.text
    assert "Ultra Private Salary Goal" not in fam_res.text
    assert "33.7" not in fam_res.text
    assert "71.2" not in fam_res.text
    assert "eri@example.com" not in fam_res.text

    eri_card = next(c for c in fam_res.json()["members"] if c["user_id"] == eri.user_id)
    for default_on in ("points", "streak_days", "execution_summary", "sent_task_status", "shared_objectives"):
        assert default_on in eri_card
    assert "plan_vs_actual_summary" not in eri_card
    assert [o["goal_id"] for o in eri_card["shared_objectives"]] == [g_id]
    assert eri_card["shared_objectives"][0]["measurements"] == []
    for opt_in_off in (
        "measurements",
        "task_titles",
        "time_entries",
        "discipline_score",
        "postpone_reasons",
    ):
        assert opt_in_off not in eri_card

    # Opt into all 5 private fields and disable default-ON points
    assert (
        eri.post(
            "/api/me/settings",
            json={
                "sharing": {
                    "share_points": False,
                    "share_measurements": True,
                    "share_task_titles": True,
                    "share_time_entries": True,
                    "share_discipline_score": True,
                    "share_postpone_reasons": True,
                }
            },
        ).status_code
        == 200
    )
    fam_all_res = ana.get("/api/family")
    assert "Ultra Private Salary Goal" not in fam_all_res.text
    assert "33.7" not in fam_all_res.text
    card_all = next(c for c in fam_all_res.json()["members"] if c["user_id"] == eri.user_id)
    assert "points" not in card_all and "total_points" not in card_all
    assert len(card_all["measurements"]) == 1
    assert card_all["measurements"][0]["value"] == 71.2
    assert "Secret Anniversary Ring" in card_all["task_titles"]
    assert len(card_all["time_entries"]) == 1
    assert isinstance(card_all["discipline_score"], int)
    assert card_all["postpone_reasons"][0]["reason_code"] == "distracted"
    assert card_all["postpone_reasons"][0]["count"] == 2

    # Revoke all 5 opt-in flags -> strictly omitted again
    assert (
        eri.post(
            "/api/me/settings",
            json={
                "sharing": {
                    "share_points": True,
                    "share_measurements": False,
                    "share_task_titles": False,
                    "share_time_entries": False,
                    "share_discipline_score": False,
                    "share_postpone_reasons": False,
                }
            },
        ).status_code
        == 200
    )
    fam_revoked = ana.get("/api/family")
    assert "Secret Anniversary Ring" not in fam_revoked.text
    assert "71.2" not in fam_revoked.text
    card_revoked = next(
        c for c in fam_revoked.json()["members"] if c["user_id"] == eri.user_id
    )
    for opt_in_off in (
        "measurements",
        "task_titles",
        "time_entries",
        "discipline_score",
        "postpone_reasons",
    ):
        assert opt_in_off not in card_revoked


def test_partner_account_deletion_leaves_surviving_household_family_view_healthy(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-16T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana, eri, _hh_id = _setup_two_member_household(app, repo, clock)

    ana.post(
        "/api/family/requests",
        json={"recipient_user_id": eri.user_id, "title": "Water plants", "suggested_date": "2026-11-16"},
    )
    assert eri.post("/api/me/delete-account", json={"confirm": "DELETE"}).status_code == 200

    surviving = ana.get("/api/family")
    assert surviving.status_code == 200, surviving.text
    assert [m["user_id"] for m in surviving.json()["members"]] == [ana.user_id]


def test_dev_seed_14_day_household_ledger_rollup_parity_and_env_guards(
    repo: StrideRepository,
    sqlite_repo: SQLiteRepository,
) -> None:
    clock = FixedClock("2026-11-22T16:00:00Z")

    # Guard 1: explicit non-development app_env does not seed
    assert seed_development_data(sqlite_repo, clock, app_env="production")["seeded"] is False
    assert seed_development_data(sqlite_repo, clock, app_env="test")["seeded"] is False
    assert sqlite_repo.count_users() == 0

    # Full create_app startup seed when app_env == "development" and repo is empty
    dev_app = create_app(
        config=_make_config(app_env="development", local_dev_auth=True),
        repo=repo,
        clock=clock,
    )
    client = TestClient(dev_app)
    sess = client.get("/api/auth/session").json()
    assert [p["user_id"] for p in sess["personas"]] == ["user_ana", "user_eri"]

    # Guard 2: second call on non-empty storage is a no-op
    assert seed_development_data(repo, clock, app_env="development")["seeded"] is False

    for uid in ("user_ana", "user_eri"):
        user = repo.get_user(uid)
        assert user is not None
        assert user.email.endswith("@example.com")

        login = client.post("/api/auth/dev-login", json={"user_id": uid})
        assert login.status_code == 200
        me = client.get("/api/me").json()
        assert me["total_points"] > 0
        assert me["total_points"] == me["score_events_total_check"]

        checkins = client.get("/api/checkins?period=last_30_days").json()
        assert len(checkins["objective_execution"]) == 2
        assert sum(r["planned_actions"] for r in checkins["objective_execution"]) > 0
        assert sum(r["completed_actions"] for r in checkins["objective_execution"]) > 0
        assert len(repo.list_habit_month_rollups(uid)) >= 2

        goals_payload = client.get("/api/goals").json()
        gmap = {g["goal"]["goal_id"]: g for g in goals_payload["goals"]}
        assert len(gmap) == 2
        if uid == "user_ana":
            assert gmap["goal_ana_weight"]["diagnostic"]["verdict"] == "working_on_track"
            assert gmap["goal_ana_spanish"]["diagnostic"]["verdict"] == "execution_gap"
            assert gmap["goal_ana_spanish"]["diagnostic"]["drift_alert"] is True
            today_payload = client.get("/api/today").json()
            assert any(c["goal_id"] == "goal_ana_weight" for c in today_payload["due_checkpoints"])
        else:
            assert gmap["goal_eri_marathon"]["diagnostic"]["verdict"] == "working_on_track"
            assert len(gmap["goal_eri_marathon"]["goal"]["phases"]) == 4
            assert gmap["goal_eri_cert"]["diagnostic"]["verdict"] == "plan_adjustment_needed"

        fam = client.get("/api/family").json()
        assert fam["household"]["household_id"] == "hh_casa_santos"
        shared_ids = {
            o["goal_id"] for m in fam["members"] for o in m["shared_objectives"]
        }
        # Strict privacy: Ana's private weight & Eri's private cert NEVER appear in Family
        assert "goal_ana_weight" not in shared_ids
        assert "goal_eri_cert" not in shared_ids
        assert shared_ids == {"goal_ana_spanish", "goal_eri_marathon"}


def test_family_post_routes_reject_raw_nonfinite_json_numbers_with_422(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-18T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    client = TestClient(app, raise_server_exceptions=False)
    login = client.post(
        "/api/auth/dev-login",
        json={"user_id": "user_ana", "email": "ana@example.com", "name": "Ana"},
    )
    assert login.status_code == 200, login.text
    headers = {
        CSRF_HEADER_NAME: login.json()["csrf_token"],
        "Content-Type": "application/json",
    }

    routes = (
        "/api/family/households",
        "/api/family/invitations",
        "/api/family/requests",
        "/api/family/requests/req_1/decide",
    )
    nonfinite_literals = ("1e500", "-1e500", "NaN", "Infinity", "-Infinity")
    raw_bodies: list[bytes] = []
    for tok in nonfinite_literals:
        raw_bodies.extend(
            [
                f'{{"name": {tok}}}'.encode(),
                f'{{"email": {tok}}}'.encode(),
                (
                    f'{{"recipient_user_id": "user_eri", "title": "T", '
                    f'"estimated_minutes": {tok}, "suggested_date": "2026-11-18"}}'
                ).encode(),
                f'{{"decision": {tok}}}'.encode(),
                f'{{"decision": "accept", "extra": {tok}}}'.encode(),
                f'{{"unknown": {tok}}}'.encode(),
            ]
        )
    raw_bodies.extend([b"[1e500, NaN, -Infinity]", b"1e500", b"NaN"])

    for route in routes:
        for raw in raw_bodies:
            resp = client.post(route, content=raw, headers=headers)
            assert resp.status_code == 422, (
                f"{repo.backend_name} {route} {raw!r} -> {resp.status_code}: {resp.text}"
            )
            payload = resp.json()
            assert isinstance(payload.get("detail"), list) and len(payload["detail"]) >= 1
            assert "no-store" in resp.headers.get("cache-control", "")


def test_opt_in_shared_measurements_exclude_archived_and_private_goals_preserving_list_shape(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-18T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana, eri, _hh_id = _setup_two_member_household(app, repo, clock)

    assert (
        eri.post(
            "/api/me/settings",
            json={"sharing": {"share_measurements": True}},
        ).status_code
        == 200
    )
    empty_card = next(
        c for c in ana.get("/api/family").json()["members"] if c["user_id"] == eri.user_id
    )
    assert empty_card["measurements"] == []

    g_active = eri.post(
        "/api/goals",
        json={
            "title": "Active Goal",
            "why": "Health",
            "target_date": "2027-02-01",
            "visibility": "household",
            "share_measurements_with_household": True,
        },
    ).json()["goal"]["goal_id"]
    m_active = eri.post(
        f"/api/goals/{g_active}/metrics",
        json={
            "name": "Weight",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 74.0,
            "target": 68.0,
        },
    ).json()["metric"]["metric_id"]
    assert eri.post(f"/api/metrics/{m_active}/measurements", json={"value": 71.2}).status_code == 200

    g_achieved = eri.post(
        "/api/goals",
        json={
            "title": "Achieved Goal",
            "why": "Done",
            "target_date": "2027-02-01",
            "status": "achieved",
            "visibility": "household",
        },
    ).json()["goal"]["goal_id"]
    m_achieved = eri.post(
        f"/api/goals/{g_achieved}/metrics",
        json={
            "name": "5K",
            "unit": "min",
            "direction": "decrease",
            "baseline": 28.0,
            "target": 24.0,
        },
    ).json()["metric"]["metric_id"]
    assert eri.post(f"/api/metrics/{m_achieved}/measurements", json={"value": 23.8}).status_code == 200

    # Private goal MUST NEVER leak even when share_measurements=True
    g_private = eri.post(
        "/api/goals",
        json={"title": "Private Goal", "why": "Personal", "target_date": "2027-02-01"},
    ).json()["goal"]["goal_id"]
    m_private = eri.post(
        f"/api/goals/{g_private}/metrics",
        json={
            "name": "Private Metric",
            "unit": "pts",
            "direction": "increase",
            "baseline": 0.0,
            "target": 100.0,
        },
    ).json()["metric"]["metric_id"]
    assert eri.post(f"/api/metrics/{m_private}/measurements", json={"value": 88.8}).status_code == 200

    g_archived = eri.post(
        "/api/goals",
        json={
            "title": "Archived Goal",
            "why": "Old",
            "target_date": "2027-02-01",
            "visibility": "household",
        },
    ).json()["goal"]["goal_id"]
    m_archived = eri.post(
        f"/api/goals/{g_archived}/metrics",
        json={
            "name": "Legacy Metric",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 99.0,
            "target": 90.0,
        },
    ).json()["metric"]["metric_id"]
    assert eri.post(f"/api/metrics/{m_archived}/measurements", json={"value": 94.6}).status_code == 200
    assert (
        eri.post(
            "/api/goals",
            json={
                "goal_id": g_archived,
                "title": "Archived Goal",
                "why": "Old",
                "target_date": "2027-02-01",
                "status": "archived",
                "visibility": "household",
            },
        ).status_code
        == 200
    )

    fam_res = ana.get("/api/family")
    assert fam_res.status_code == 200, fam_res.text
    assert "94.6" not in fam_res.text
    assert "88.8" not in fam_res.text
    assert "Private Goal" not in fam_res.text
    eri_card = next(
        c for c in fam_res.json()["members"] if c["user_id"] == eri.user_id
    )
    assert isinstance(eri_card["measurements"], list)
    assert sorted(ms["value"] for ms in eri_card["measurements"]) == [23.8, 71.2]


def test_family_shared_objectives_privacy_measurements_gate_and_six_cheer_codes(
    repo: StrideRepository,
) -> None:
    clock = FixedClock("2026-11-18T12:00:00Z")
    app = create_app(config=_make_config(), repo=repo, clock=clock)
    ana, eri, _hh_id = _setup_two_member_household(app, repo, clock)

    # Disable ALL standard sharing flags on Eri
    all_flags_off = {
        "share_points": False,
        "share_streaks": False,
        "share_execution_summary": False,
        "share_sent_task_status": False,
        "share_measurements": False,
        "share_task_titles": False,
        "share_time_entries": False,
        "share_discipline_score": False,
        "share_postpone_reasons": False,
    }
    assert eri.post("/api/me/settings", json={"sharing": all_flags_off}).status_code == 200

    # With 0 household objectives and all sharing off -> can_cheer omitted & cheering returns 403
    fam_before = ana.get("/api/family").json()
    eri_card_before = next(c for c in fam_before["members"] if c["user_id"] == eri.user_id)
    assert "can_cheer" not in eri_card_before
    assert (
        ana.post(
            "/api/family/cheers",
            json={"recipient_user_id": eri.user_id, "cheer_code": "checkin_nudge"},
        ).status_code
        == 403
    )

    # Create 1 private objective + 2 household objectives (one with measurements shared, one hidden)
    eri.post(
        "/api/goals/plan",
        json={
            "title": "Secret Personal Debt Payoff",
            "visibility": "private",
            "share_measurements_with_household": True,
            "metrics": [
                {"name": "Debt", "unit": "USD", "direction": "decrease", "baseline": 5000, "target": 0}
            ],
        },
    )
    hh_hidden = eri.post(
        "/api/goals/plan",
        json={
            "title": "Shared Spanish B1",
            "visibility": "household",
            "share_measurements_with_household": False,
            "metrics": [
                {"name": "Lessons", "unit": "count", "direction": "increase", "baseline": 0, "target": 30}
            ],
        },
    ).json()
    eri.post(
        f"/api/metrics/{hh_hidden['metrics'][0]['metric_id']}/measurements",
        json={"value": 7.0},
    )
    hh_visible = eri.post(
        "/api/goals/plan",
        json={
            "title": "Shared Marathon Prep",
            "visibility": "household",
            "share_measurements_with_household": True,
            "metrics": [
                {"name": "Long run", "unit": "km", "direction": "increase", "baseline": 8.0, "target": 21.1}
            ],
        },
    ).json()
    eri.post(
        f"/api/metrics/{hh_visible['metrics'][0]['metric_id']}/measurements",
        json={"value": 12.5},
    )

    fam_after_res = ana.get("/api/family")
    assert fam_after_res.status_code == 200
    assert "Secret Personal Debt Payoff" not in fam_after_res.text
    assert "5000" not in fam_after_res.text
    assert "7.0" not in fam_after_res.text

    eri_card = next(c for c in fam_after_res.json()["members"] if c["user_id"] == eri.user_id)
    assert eri_card["can_cheer"] is True
    by_title = {o["title"]: o for o in eri_card["shared_objectives"]}
    assert set(by_title) == {"Shared Spanish B1", "Shared Marathon Prep"}
    assert by_title["Shared Spanish B1"]["measurements"] == []
    assert len(by_title["Shared Marathon Prep"]["measurements"]) == 1
    assert by_title["Shared Marathon Prep"]["measurements"][0]["latest_value"] == 12.5

    # All 6 cheer codes work across distinct days
    for idx, code in enumerate(
        ("streak", "consistency", "milestone", "keep_going", "checkin_nudge", "phase_milestone")
    ):
        clock.set_utc(f"2026-11-{18 + idx:02d}T12:00:00Z")
        res = ana.post(
            "/api/family/cheers",
            json={"recipient_user_id": eri.user_id, "cheer_code": code},
        )
        assert res.status_code == 200, (code, res.text)
        assert res.json()["cheer"]["cheer_code"] == code
