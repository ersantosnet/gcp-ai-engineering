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
"""Tier 5 white-box adversarial test suite covering all 29 backend modules across SQLite and Firestore."""

from __future__ import annotations

from datetime import UTC, date, datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient

from stride.api import today as today_api
from stride.api.goals import (
    _is_json_content_type,
    _sanitize_nonfinite_json_data,
    build_sanitized_validation_response,
)
from stride.api.me import validate_push_subscription_endpoint
from stride.clock import (
    Clock,
    FixedClock,
    is_valid_timezone,
    parse_hhmm_minutes,
    parse_iso_date,
    parse_utc_timestamp,
    validate_timezone,
)
from stride.config import AppConfig, _read_optional_secret
from stride.main import create_app
from stride.models import (
    Activity,
    Category,
    Goal,
    Measurement,
    MeasurementCreateRequest,
    Membership,
    Metric,
    PostponementRecord,
    PushSubscription,
    ScoreEvent,
    Task,
    TimeEntry,
    User,
)
from stride.security import (
    CSRF_HEADER_NAME,
    OAuthVerificationError,
    SessionAndSecurityManager,
    default_google_id_token_verifier,
    default_oauth_code_exchanger,
    validate_google_id_claims,
)
from stride.services import goals_service, scoring_service
from stride.services.budget_service import (
    BudgetValidationError,
    compute_pace_summary,
    compute_plan_vs_actual,
    ensure_user_budget,
    is_category_allocated_in_budget,
    validate_owned_categories,
)
from stride.services.consistency_service import (
    compute_today_consistency_bundle,
    next_monotonic_id,
)
from stride.services.goals_service import ResourceNotFoundError, record_measurement
from stride.services.logging_service import format_praise_message
from stride.services.reminders_service import (
    _b64u_decode,
    _b64u_encode,
    dispatch_cron_window,
    load_vapid_keypair,
    send_web_push_vapid,
    validate_push_delivery_ssrf,
)
from stride.storage.base import StrideRepository


class _AuthedClient:
    """Thin CSRF-attaching TestClient wrapper for white-box route assertions."""

    def __init__(
        self,
        client: TestClient,
        *,
        user_id: str = "usr_adv_ana",
        email: str = "ana.adv@example.com",
        name: str = "Ana Adv",
        timezone: str = "UTC",
    ) -> None:
        self.client = client
        self.user_id = user_id
        res = client.post(
            "/api/auth/dev-login",
            json={
                "user_id": user_id,
                "email": email,
                "name": name,
                "timezone": timezone,
            },
        )
        assert res.status_code == 200, res.text
        self.csrf_token: str = res.json()["csrf_token"]

    def get(self, path: str, **kwargs: Any) -> httpx.Response:
        return self.client.get(path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> httpx.Response:
        headers = dict(kwargs.pop("headers", {}) or {})
        headers.setdefault(CSRF_HEADER_NAME, self.csrf_token)
        return self.client.post(path, headers=headers, **kwargs)

    def categories_by_name(self) -> dict[str, dict[str, Any]]:
        res = self.get("/api/me")
        assert res.status_code == 200, res.text
        return {c["name"]: c for c in res.json()["categories"]}


def _make_app_client(
    repo: StrideRepository,
    clock: Clock | None = None,
    *,
    config: AppConfig | None = None,
    oidc_verifier: Any = None,
    push_sender: Any = None,
    email_sender: Any = None,
    static_dir: Path | None = None,
) -> tuple[TestClient, FixedClock]:
    active_clock = clock if isinstance(clock, FixedClock) else FixedClock("2026-11-18T14:00:00Z")
    active_cfg = config or AppConfig(
        app_env="test",
        storage_backend="sqlite",
        sqlite_db_path=":memory:",
    )
    app = create_app(
        config=active_cfg,
        repo=repo,
        clock=active_clock,
        oidc_verifier=oidc_verifier,
        push_sender=push_sender,
        email_sender=email_sender,
        static_dir=static_dir,
    )
    return TestClient(app, raise_server_exceptions=False), active_clock


def _generate_p256_vapid_pem_and_pub() -> tuple[str, str]:
    priv = ec.generate_private_key(ec.SECP256R1())
    pem = priv.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("ascii")
    pub_raw = priv.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )
    return pem, _b64u_encode(pub_raw)


def _generate_subscriber_keys() -> tuple[str, str]:
    sub_priv = ec.generate_private_key(ec.SECP256R1())
    p256dh = _b64u_encode(
        sub_priv.public_key().public_bytes(
            serialization.Encoding.X962,
            serialization.PublicFormat.UncompressedPoint,
        )
    )
    auth = _b64u_encode(b"0123456789abcdef")
    return p256dh, auth


# ---------------------------------------------------------------------------
# 1. Challenge 1: Deeply Nested JSON -> HTTP 422 + CSP Across All 20 Body POSTs
# ---------------------------------------------------------------------------


def test_adv_01_deep_nested_json_arrays_and_objects_all_20_post_routes_422_with_csp(
    repo: StrideRepository,
) -> None:
    """Verifies 10,000-deep JSON arrays/objects return HTTP 422 with CSP on all 20 body POST routes."""
    client, _clock = _make_app_client(repo)
    authed = _AuthedClient(client)

    body_post_routes: tuple[str, ...] = (
        "/api/auth/dev-login",
        "/api/family/households",
        "/api/family/invitations",
        "/api/family/requests",
        "/api/family/requests/req_sample/decide",
        "/api/goals",
        "/api/goals/goal_sample/metrics",
        "/api/log",
        "/api/me/categories",
        "/api/me/delete-account",
        "/api/me/push-subscriptions",
        "/api/me/settings",
        "/api/metrics/met_sample/measurements",
        "/api/plan/activities",
        "/api/plan/budget",
        "/api/plan/weekly-review",
        "/api/tasks",
        "/api/tasks/tsk_sample/complete",
        "/api/tasks/tsk_sample/hard-timer",
        "/api/tasks/tsk_sample/postpone",
    )
    assert len(body_post_routes) == 20

    deep_array_10k = b"[" * 10_000 + b"]" * 10_000
    deep_object_10k = b'{"a":' * 10_000 + b"1" + b"}" * 10_000
    deep_array_600 = b"[" * 600 + b"]" * 600

    for path in body_post_routes:
        resp = authed.post(
            path,
            content=deep_array_10k,
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 422, f"{path} returned {resp.status_code}: {resp.text[:160]}"
        lower_headers = {k.lower(): v for k, v in resp.headers.items()}
        assert "content-security-policy" in lower_headers, f"{path} missing CSP"
        assert "no-store" in lower_headers.get("cache-control", ""), f"{path} missing no-store"
        detail = resp.json()["detail"]
        assert isinstance(detail, list) and detail[0]["type"] == "json_invalid"

    for payload_bytes in (deep_object_10k, deep_array_600):
        resp_obj = authed.post(
            "/api/goals",
            content=payload_bytes,
            headers={"Content-Type": "application/problem+json"},
        )
        assert resp_obj.status_code == 422
        assert "content-security-policy" in {k.lower() for k in resp_obj.headers}

    # Iteratively build a 10,500-deep Python list to verify _sanitize_nonfinite_json_data repr guard
    deep_py_list: Any = ["leaf\ud800"]
    for _ in range(10_500):
        deep_py_list = [deep_py_list]
    sanitized = _sanitize_nonfinite_json_data(deep_py_list)
    assert isinstance(sanitized, list)


# ---------------------------------------------------------------------------
# 2. Challenge 2a: complete_task Cross-Task & Cross-Endpoint Idempotency -> 422
# ---------------------------------------------------------------------------


def test_adv_02_complete_task_cross_task_and_cross_endpoint_idempotency_collision_422(
    repo: StrideRepository,
) -> None:
    """Rejects reusing a Task A or /api/log idempotency_key on Task B while preserving same-task replay."""
    client, _clock = _make_app_client(repo)
    ana = _AuthedClient(client)
    cats = ana.categories_by_name()
    work_id = cats["Core work"]["category_id"]
    self_id = cats["Self-improvement"]["category_id"]

    task_a = ana.post(
        "/api/tasks",
        json={"title": "Task Alpha", "category_id": work_id, "estimated_minutes": 25},
    ).json()["task"]
    task_b = ana.post(
        "/api/tasks",
        json={"title": "Task Beta", "category_id": work_id, "estimated_minutes": 40},
    ).json()["task"]
    no_sugar = ana.post(
        "/api/plan/activities",
        json={"title": "No Sugar", "category_id": self_id, "kind": "avoid"},
    ).json()["activity"]

    # 1. Complete Task A with key "k-task-alpha" -> 200 (+10 pts)
    comp_a = ana.post(
        f"/api/tasks/{task_a['task_id']}/complete",
        json={"idempotency_key": "k-task-alpha"},
    )
    assert comp_a.status_code == 200
    assert comp_a.json()["points_awarded"] == 10

    # 2. Reusing "k-task-alpha" on Task B must fail with HTTP 422 and leave Task B open
    collision_b = ana.post(
        f"/api/tasks/{task_b['task_id']}/complete",
        json={"idempotency_key": "k-task-alpha"},
    )
    assert collision_b.status_code == 422, collision_b.text
    stored_b = repo.get_task(ana.user_id, task_b["task_id"])
    assert stored_b is not None and stored_b.status == "todo"

    # 3. Bind keys via POST /api/log (a 0-pt avoid slip and a category quick-log), then try on Task B -> 422
    slip_res = ana.post(
        "/api/log",
        json={
            "activity_id": no_sugar["activity_id"],
            "category_id": self_id,
            "outcome": "slip",
            "idempotency_key": "k-avoid-slip",
        },
    )
    assert slip_res.status_code == 200
    qlog_res = ana.post(
        "/api/log",
        json={
            "category_id": work_id,
            "minutes": 15,
            "idempotency_key": "k-quick-log",
        },
    )
    assert qlog_res.status_code == 200

    for foreign_key in ("k-avoid-slip", "k-quick-log"):
        cross_ep = ana.post(
            f"/api/tasks/{task_b['task_id']}/complete",
            json={"idempotency_key": foreign_key},
        )
        assert cross_ep.status_code == 422, f"{foreign_key} unexpectedly succeeded: {cross_ep.text}"
        stored_b_after = repo.get_task(ana.user_id, task_b["task_id"])
        assert stored_b_after is not None and stored_b_after.status == "todo"

    # 4. Same-task replay, secondary alias, and post-undo replay on Task A remain HTTP 200 with 0 points
    replay_a1 = ana.post(
        f"/api/tasks/{task_a['task_id']}/complete",
        json={"idempotency_key": "k-task-alpha"},
    )
    assert replay_a1.status_code == 200 and replay_a1.json()["points_awarded"] == 0

    alias_a2 = ana.post(
        f"/api/tasks/{task_a['task_id']}/complete",
        json={"idempotency_key": "k-task-alpha-alias"},
    )
    assert alias_a2.status_code == 200 and alias_a2.json()["points_awarded"] == 0

    # Reusing Task A's secondary alias on Task B must ALSO fail with HTTP 422
    alias_cross = ana.post(
        f"/api/tasks/{task_b['task_id']}/complete",
        json={"idempotency_key": "k-task-alpha-alias"},
    )
    assert alias_cross.status_code == 422

    undo_a = ana.post(f"/api/log/{comp_a.json()['entry']['entry_id']}/undo")
    assert undo_a.status_code == 200
    replay_after_undo = ana.post(
        f"/api/tasks/{task_a['task_id']}/complete",
        json={"idempotency_key": "k-task-alpha-alias"},
    )
    assert replay_after_undo.status_code == 200
    assert replay_after_undo.json()["points_awarded"] == 0


# ---------------------------------------------------------------------------
# 3. Challenge 2b: log_time_entry Cross-Endpoint & Cross-Entity Idempotency -> 422
# ---------------------------------------------------------------------------


def test_adv_03_log_time_entry_cross_endpoint_and_cross_entity_idempotency_collision_422(
    repo: StrideRepository,
) -> None:
    """Rejects reusing complete_task or mismatched-entity idempotency keys on POST /api/log."""
    client, clock = _make_app_client(repo, FixedClock("2026-11-18T23:50:00Z"))
    ana = _AuthedClient(client)
    cats = ana.categories_by_name()
    work_id = cats["Core work"]["category_id"]
    self_id = cats["Self-improvement"]["category_id"]

    gym = ana.post(
        "/api/plan/activities",
        json={"title": "Gym", "category_id": self_id, "kind": "duration", "daily_target": 60},
    ).json()["activity"]
    reading = ana.post(
        "/api/plan/activities",
        json={"title": "Reading", "category_id": self_id, "kind": "duration", "daily_target": 30},
    ).json()["activity"]
    no_sugar = ana.post(
        "/api/plan/activities",
        json={"title": "No Sugar", "category_id": self_id, "kind": "avoid"},
    ).json()["activity"]
    task_a = ana.post(
        "/api/tasks",
        json={"title": "Ship PR", "category_id": work_id, "estimated_minutes": 30},
    ).json()["task"]

    comp = ana.post(
        f"/api/tasks/{task_a['task_id']}/complete",
        json={"idempotency_key": "k-from-task-complete"},
    )
    assert comp.status_code == 200

    # Reusing a complete_task key on POST /api/log must return 422 even if task_id matches
    reuse_tc = ana.post(
        "/api/log",
        json={
            "task_id": task_a["task_id"],
            "category_id": work_id,
            "minutes": 30,
            "idempotency_key": "k-from-task-complete",
        },
    )
    assert reuse_tc.status_code == 422

    # Log 30 min on Gym with "k-gym-30"
    gym_log = ana.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "minutes": 30,
            "idempotency_key": "k-gym-30",
        },
    )
    assert gym_log.status_code == 200 and gym_log.json()["deduplicated"] is False

    # Reusing "k-gym-30" on Reading (different activity_id), Core work (different category_id),
    # different minutes (45), or different explicit local_date ("2026-11-17") must all return 422
    assert (
        ana.post(
            "/api/log",
            json={
                "activity_id": reading["activity_id"],
                "category_id": self_id,
                "minutes": 30,
                "idempotency_key": "k-gym-30",
            },
        ).status_code
        == 422
    )
    assert (
        ana.post(
            "/api/log",
            json={
                "activity_id": gym["activity_id"],
                "category_id": work_id,
                "minutes": 30,
                "idempotency_key": "k-gym-30",
            },
        ).status_code
        == 422
    )
    assert (
        ana.post(
            "/api/log",
            json={
                "activity_id": gym["activity_id"],
                "category_id": self_id,
                "minutes": 45,
                "idempotency_key": "k-gym-30",
            },
        ).status_code
        == 422
    )
    assert (
        ana.post(
            "/api/log",
            json={
                "activity_id": gym["activity_id"],
                "category_id": self_id,
                "minutes": 30,
                "local_date": "2026-11-17",
                "idempotency_key": "k-gym-30",
            },
        ).status_code
        == 422
    )

    # Reusing an avoid "kept" key as "slip" must return 422
    kept = ana.post(
        "/api/log",
        json={
            "activity_id": no_sugar["activity_id"],
            "category_id": self_id,
            "outcome": "kept",
            "idempotency_key": "k-ns-kept",
        },
    )
    assert kept.status_code == 200
    assert (
        ana.post(
            "/api/log",
            json={
                "activity_id": no_sugar["activity_id"],
                "category_id": self_id,
                "outcome": "slip",
                "idempotency_key": "k-ns-kept",
            },
        ).status_code
        == 422
    )

    # Exact replay (including across midnight when local_date is omitted) remains 200 deduplicated
    clock.advance(minutes=25)
    replay_ok = ana.post(
        "/api/log",
        json={
            "activity_id": gym["activity_id"],
            "category_id": self_id,
            "minutes": 30,
            "idempotency_key": "k-gym-30",
        },
    )
    assert replay_ok.status_code == 200
    assert replay_ok.json()["deduplicated"] is True
    assert replay_ok.json()["points_awarded"] == 0


# ---------------------------------------------------------------------------
# 4. Latent White-Box Bug: Reserved Internal `source` Spoofing on POST /api/log
# ---------------------------------------------------------------------------


def test_adv_04_log_time_entry_rejects_reserved_internal_source_spoofing_422(
    repo: StrideRepository,
) -> None:
    """Blocks client-supplied internal sentinel sources ('task_complete', 'dedup:*', 'dedup_alias')."""
    client, _clock = _make_app_client(repo)
    ana = _AuthedClient(client)
    work_id = ana.categories_by_name()["Core work"]["category_id"]

    task = ana.post(
        "/api/tasks",
        json={"title": "Write design doc", "category_id": work_id, "estimated_minutes": 30},
    ).json()["task"]

    for reserved_source in ("task_complete", "dedup:ent_fake_target", "dedup_alias"):
        spoof = ana.post(
            "/api/log",
            json={
                "task_id": task["task_id"],
                "category_id": work_id,
                "minutes": 5,
                "idempotency_key": f"k-spoof-{reserved_source[:12]}",
                "source": reserved_source,
            },
        )
        assert spoof.status_code == 422, f"Reserved source {reserved_source!r} was not rejected"

    # Legitimate external sources ('offline_replay', 'catch_up') succeed and do not block task undo
    legit = ana.post(
        "/api/log",
        json={
            "task_id": task["task_id"],
            "category_id": work_id,
            "minutes": 10,
            "idempotency_key": "k-legit-work",
            "source": "offline_replay",
        },
    )
    assert legit.status_code == 200
    comp = ana.post(
        f"/api/tasks/{task['task_id']}/complete",
        json={"idempotency_key": "k-real-complete"},
    )
    assert comp.status_code == 200
    undo = ana.post(f"/api/log/{comp.json()['entry']['entry_id']}/undo")
    assert undo.status_code == 200
    reverted = repo.get_task(ana.user_id, task["task_id"])
    assert reverted is not None and reverted.status == "todo"


# ---------------------------------------------------------------------------
# 5. Sanitizer Boundaries: Surrogates, >14,000-bit Ints, Raw Bytes & Content-Type
# ---------------------------------------------------------------------------


def test_adv_05_nonfinite_surrogate_bigint_bytes_and_rfc2822_content_type_sanitization(
    repo: StrideRepository,
) -> None:
    """Exercises _sanitize_nonfinite_json_data, _is_json_content_type, and lone UTF-16 surrogates."""
    huge_int = 1 << 15_000
    nested: Any = "tail\ud800"
    for _ in range(132):
        nested = [nested]

    payload = {
        "nan": float("nan"),
        "inf": float("-inf"),
        "raw_bytes": b"bad\xffbytes",
        "raw_bytearray": bytearray(b"arr\xfe"),
        "bigint": huge_int,
        "deep": nested,
        42: "int_key_preserved",
    }
    cleaned = _sanitize_nonfinite_json_data(payload)
    assert cleaned["nan"] == "nan"
    assert cleaned["inf"] == "-inf"
    assert "\\xff" in cleaned["raw_bytes"]
    assert "\\xfe" in cleaned["raw_bytearray"]
    assert cleaned["bigint"].startswith("<int:15001bits>")
    assert cleaned[42] == "int_key_preserved"

    # Recursive self-referential structure inside RequestValidationError triggers fallback encoder
    cycle: list[Any] = []
    cycle.append(cycle)
    exc = RequestValidationError(
        [{"type": "custom_cycle", "loc": ("body", "field"), "msg": "Cyclic input", "input": cycle}]
    )
    resp_422 = build_sanitized_validation_response(exc)
    assert resp_422.status_code == 422

    assert _is_json_content_type(None) is False
    assert _is_json_content_type("") is False
    assert _is_json_content_type("application/vnd.stride+json; charset=utf-8") is True
    assert _is_json_content_type("text/plain") is False

    # Lone surrogate inside JSON payload over FiniteSafeAPIRoute -> HTTP 422 string_unicode with CSP
    client, _clock = _make_app_client(repo)
    ana = _AuthedClient(client)
    surrogate_resp = ana.post(
        "/api/goals",
        content=b'{"title": "Bad \\ud800 Surrogate"}',
        headers={"Content-Type": "application/json"},
    )
    assert surrogate_resp.status_code == 422
    assert surrogate_resp.json()["detail"][0]["type"] == "string_unicode"
    assert "content-security-policy" in {k.lower() for k in surrogate_resp.headers}


# ---------------------------------------------------------------------------
# 6. Zombie Session Revocation When User Record Is Missing
# ---------------------------------------------------------------------------


def test_adv_06_deleted_user_zombie_session_revocation_on_protected_api_and_session_probe(
    repo: StrideRepository,
) -> None:
    """Verifies require_current_user (401) and GET /api/auth/session revoke orphaned sessions."""
    clock = FixedClock("2026-11-18T10:00:00Z")
    cfg = AppConfig(app_env="test", storage_backend="sqlite", sqlite_db_path=":memory:")
    security = SessionAndSecurityManager(config=cfg, repo=repo, clock=clock)

    raw_s1, rec_s1 = security.create_session("usr_ghost_one")
    raw_s2, rec_s2 = security.create_session("usr_ghost_two")
    assert repo.get_session(rec_s1.session_hash) is not None
    assert repo.get_session(rec_s2.session_hash) is not None

    client, _ = _make_app_client(repo, clock, config=cfg)
    client.cookies.set("stride_session", raw_s1)
    r_today = client.get("/api/today")
    assert r_today.status_code == 401
    assert repo.get_session(rec_s1.session_hash) is None

    client.cookies.set("stride_session", raw_s2)
    r_sess = client.get("/api/auth/session")
    assert r_sess.status_code == 200
    assert r_sess.json()["authenticated"] is False
    assert repo.get_session(rec_s2.session_hash) is None


# ---------------------------------------------------------------------------
# 7. Cron OIDC Boolean Stub Block in Production, Control Chars & Flexible Verifiers
# ---------------------------------------------------------------------------


def test_adv_07_oidc_cron_boolean_verifier_prod_block_control_char_bearer_and_async_kwonly(
    sqlite_repo: StrideRepository,
) -> None:
    """Tests OIDC Bearer control-char rejection, prod boolean-stub block, and kwonly/async verifiers."""
    clock = FixedClock("2026-11-18T12:00:00Z")
    now_ts = int(clock.timestamp())

    prod_cfg = AppConfig(
        app_env="production",
        storage_backend="sqlite",
        sqlite_db_path=":memory:",
        session_secret_key="S" * 48,
        csrf_secret_key="C" * 48,
        cron_oidc_audience="https://stride.example.run.app/api/cron",
        cron_service_account_email="scheduler@stride-prod.iam.gserviceaccount.com",
    )
    prod_sec = SessionAndSecurityManager(
        config=prod_cfg,
        repo=sqlite_repo,
        clock=clock,
        oidc_verifier=lambda token, audience: True,
    )
    with pytest.raises(OAuthVerificationError, match="not permitted in production"):
        prod_sec.verify_cron_oidc_bearer("Bearer validlookingtoken")

    false_sec = SessionAndSecurityManager(
        config=AppConfig(app_env="test", cron_oidc_audience="https://stride.test/cron"),
        repo=sqlite_repo,
        clock=clock,
        oidc_verifier=lambda token, audience: False,
    )
    with pytest.raises(OAuthVerificationError, match="returned False"):
        false_sec.verify_cron_oidc_bearer("Bearer tok")

    with pytest.raises(OAuthVerificationError, match="Malformed Authorization Bearer token"):
        false_sec.verify_cron_oidc_bearer("Bearer tok with spaces")

    def kwonly_verifier(*, token: str, audience: str) -> dict[str, Any]:
        return {
            "iss": "https://accounts.google.com",
            "aud": audience,
            "email": "scheduler@stride-prod.iam.gserviceaccount.com",
            "email_verified": True,
            "exp": now_ts + 300,
        }

    kw_sec = SessionAndSecurityManager(
        config=prod_cfg,
        repo=sqlite_repo,
        clock=clock,
        oidc_verifier=kwonly_verifier,
    )
    claims = kw_sec.verify_cron_oidc_bearer("Bearer clean.jwt.token")
    assert claims["aud"] == prod_cfg.cron_oidc_audience

    async def async_verifier(token: str, audience: str) -> dict[str, Any]:
        return {
            "iss": "accounts.google.com",
            "aud": audience,
            "email": "scheduler@stride-prod.iam.gserviceaccount.com",
            "email_verified": True,
            "exp": now_ts + 300,
        }

    async_sec = SessionAndSecurityManager(
        config=prod_cfg,
        repo=sqlite_repo,
        clock=clock,
        oidc_verifier=async_verifier,
    )
    assert async_sec.verify_cron_oidc_bearer("Bearer async.jwt.token")["email_verified"] is True


# ---------------------------------------------------------------------------
# 8. OAuth Exchanger & ID Token Verifier Network/Claim Failure Modes
# ---------------------------------------------------------------------------


def test_adv_08_oauth_default_exchanger_and_id_verifier_failure_modes(
    sqlite_repo: StrideRepository,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exercises default_oauth_code_exchanger, default_google_id_token_verifier, and claim edge cases."""
    def _raise_http_err(*args: Any, **kwargs: Any) -> Any:
        raise httpx.ConnectError("network unreachable")

    monkeypatch.setattr(httpx, "post", _raise_http_err)
    with pytest.raises(OAuthVerificationError, match="Failed to reach"):
        default_oauth_code_exchanger(
            "code", "verifier", "https://app.example/cb", client_id="cid", client_secret="sec"
        )

    monkeypatch.setattr(
        httpx,
        "post",
        lambda *a, **kw: httpx.Response(400, json={"error": "invalid_grant"}),
    )
    with pytest.raises(OAuthVerificationError, match="exchange failed"):
        default_oauth_code_exchanger(
            "code", "verifier", "https://app.example/cb", client_id="cid", client_secret="sec"
        )

    monkeypatch.setattr(
        httpx,
        "post",
        lambda *a, **kw: httpx.Response(200, json={"access_token": "no_id_token"}),
    )
    with pytest.raises(OAuthVerificationError, match="id_token"):
        default_oauth_code_exchanger(
            "code", "verifier", "https://app.example/cb", client_id="cid", client_secret="sec"
        )

    with pytest.raises(OAuthVerificationError, match="audience must be configured"):
        default_google_id_token_verifier("raw.jwt", "")

    with pytest.raises(OAuthVerificationError, match="Invalid Google ID token"):
        default_google_id_token_verifier("not-a-valid-jwt", "client-123.apps.googleusercontent.com")

    now_ts = 1_795_000_000.0
    with pytest.raises(OAuthVerificationError, match="missing audience"):
        validate_google_id_claims(
            {
                "iss": "https://accounts.google.com",
                "sub": "12345",
                "email": "user@example.com",
                "email_verified": True,
                "exp": now_ts + 600,
                "nonce": "nonce-123",
            },
            expected_client_id="",
            expected_nonce="nonce-123",
            now_ts=now_ts,
        )

    # Flexible exchanger returning nested dict id_token claims via exchange_and_verify_google_oauth
    clock = FixedClock("2026-11-18T12:00:00Z")
    cfg = AppConfig(
        app_env="test",
        google_oauth_client_id="cid-test",
        google_oauth_client_secret="csec-test",
    )
    pending_box: list[Any] = []
    sec = SessionAndSecurityManager(
        config=cfg,
        repo=sqlite_repo,
        clock=clock,
        oauth_exchanger=lambda code, verifier, uri: {
            "id_token": {
                "iss": "accounts.google.com",
                "aud": "cid-test",
                "sub": "sub-99",
                "email": "ana@example.com",
                "email_verified": True,
                "nonce": pending_box[0].nonce,
                "exp": clock.timestamp() + 300,
            }
        },
    )
    pending, _challenge = sec.create_oauth_pending_state(
        redirect_uri="https://stride.test/api/auth/google/callback"
    )
    pending_box.append(pending)
    verified = sec.exchange_and_verify_google_oauth(
        code="auth-code-1",
        pending=pending,
        redirect_uri=pending.redirect_uri,
        expected_client_id="cid-test",
    )
    assert verified["sub"] == "sub-99"


# ---------------------------------------------------------------------------
# 9. Rate Limiter Clock Rollback, Zero-Limit Fail-Closed & >512 Bucket Auto-Sweep
# ---------------------------------------------------------------------------


def test_adv_09_rate_limiter_clock_rollback_zero_limit_and_512_bucket_autosweep(
    sqlite_repo: StrideRepository,
) -> None:
    """Verifies rate limiter handles backward clock jumps, max_requests=0, and >512 IP buckets."""
    clock = FixedClock("2026-11-18T12:00:00Z")
    cfg = AppConfig(app_env="test")
    sec = SessionAndSecurityManager(config=cfg, repo=sqlite_repo, clock=clock)

    assert sec.check_rate_limit("ip:zero", max_requests=0, window_seconds=60.0) is False
    assert sec.check_rate_limit("ip:one", max_requests=2, window_seconds=60.0) is True

    # Roll clock backwards by 120 seconds (now < _rate_last_sweep)
    clock.set_utc("2026-11-18T11:58:00Z")
    assert sec.check_rate_limit("ip:rollback", max_requests=2, window_seconds=60.0) is True

    # Advance past 60s window and populate 515 buckets so >512 auto-sweep triggers
    clock.set_utc("2026-11-18T12:05:00Z")
    for idx in range(515):
        assert sec.check_rate_limit(f"ip:bulk:{idx}", max_requests=3, window_seconds=10.0) is True
    clock.advance(seconds=15.0)
    assert sec.check_rate_limit("ip:post-sweep", max_requests=3, window_seconds=10.0) is True
    assert len(sec._rate_windows) <= 5


# ---------------------------------------------------------------------------
# 10. Tampered Persisted Session CSRF Re-Minting & Malformed Dot Tokens
# ---------------------------------------------------------------------------


def test_adv_10_csrf_tampered_persisted_session_rebind_and_malformed_dot_tokens(
    repo: StrideRepository,
) -> None:
    """Verifies malformed persisted CSRF tokens (>=16 chars) are rejected and re-bound on load."""
    clock = FixedClock("2026-11-18T12:00:00Z")
    cfg = AppConfig(app_env="test")
    sec = SessionAndSecurityManager(config=cfg, repo=repo, clock=clock)

    raw_sid, record = sec.create_session("usr_ana")
    for bad_token in ("nodottoken1234567890", ".missingraw1234567890", "missingsig1234567890."):
        tampered = record.model_copy(update={"csrf_token": bad_token})
        assert sec.verify_csrf_token_signature(tampered) is False
        assert sec.verify_csrf_token(tampered, bad_token) is False

    repo.upsert_session(record.model_copy(update={"csrf_token": "nodottoken1234567890"}))
    clock.advance(seconds=60.0)
    rebound = sec.get_valid_session(raw_sid, roll_expiry=True)
    assert rebound is not None
    assert sec.verify_csrf_token_signature(rebound) is True
    assert sec.verify_csrf_token(rebound, rebound.csrf_token) is True

    sec.revoke_session(raw_sid)
    assert sec.get_valid_session(raw_sid) is None


# ---------------------------------------------------------------------------
# 11. Web Push Endpoint SSRF Obfuscated IPs, Zone IDs, Port 0 & Delivery DNS Guards
# ---------------------------------------------------------------------------


def test_adv_11_push_endpoint_ssrf_hex_ip_numeric_tld_zone_id_port_zero_and_dns_failures() -> None:
    """Challenges push subscription and delivery SSRF guards with non-canonical IPs and DNS errors."""
    rejected_endpoints = (
        "https://push.example.com/path with space",
        "https://push.example.com\\evil",
        "ftp://push.example.com/sub",
        "https://user:pass@push.example.com/sub",
        "https://push.example.com:0/sub",
        "https://[fe80::1%25eth0]/sub",
        "https://push..example.com/sub",
        "https://[::zzzz]/sub",
        "https://10.0.0.1/sub",
        "https://[::ffff:169.254.169.254]/sub",
        "https://localhost/sub",
        "https://metadata.google.internal/sub",
        "https://singlelabel/sub",
        "https://0x7f.0.0.1/sub",
        "https://relay.12345/sub",
        "https://-badlabel.example.com/sub",
    )
    for url in rejected_endpoints:
        with pytest.raises(ValueError):
            validate_push_subscription_endpoint(url, app_env="production")

    assert (
        validate_push_subscription_endpoint("https://8.8.8.8/push/v1", app_env="production")
        == "https://8.8.8.8/push/v1"
    )
    assert (
        validate_push_delivery_ssrf("https://8.8.8.8/push/v1", app_env="production")
        == "https://8.8.8.8/push/v1"
    )

    def _dns_oserror(*args: Any) -> list[Any]:
        raise OSError("DNS timeout")

    with pytest.raises(ValueError, match="Unable to resolve"):
        validate_push_delivery_ssrf(
            "https://fcm.googleapis.com/fcm/send/abc",
            app_env="production",
            dns_resolver=_dns_oserror,
        )

    with pytest.raises(ValueError, match="zero addresses"):
        validate_push_delivery_ssrf(
            "https://fcm.googleapis.com/fcm/send/abc",
            app_env="production",
            dns_resolver=lambda *a: [],
        )


# ---------------------------------------------------------------------------
# 12. VAPID Key Curve/Scalar Validation & Relay 404 Auto-Delete vs 503 Resilience
# ---------------------------------------------------------------------------


def test_adv_12_vapid_invalid_curves_scalars_and_relay_404_auto_prune_vs_503_preserve(
    repo: StrideRepository,
) -> None:
    """Rejects non-P256 VAPID keys/scalars and verifies 404 prunes stale sub while 503 keeps it."""
    with pytest.raises(ValueError, match="cannot be empty"):
        _b64u_decode("   ")
    with pytest.raises(ValueError, match="required"):
        load_vapid_keypair("")

    p384_key = ec.generate_private_key(ec.SECP384R1())
    p384_pem = p384_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("ascii")
    with pytest.raises(ValueError, match="SECP256R1"):
        load_vapid_keypair(p384_pem)

    with pytest.raises(ValueError, match="32 bytes"):
        load_vapid_keypair(_b64u_encode(b"short"))
    with pytest.raises(ValueError, match="Invalid VAPID private scalar"):
        load_vapid_keypair(_b64u_encode(b"\x00" * 32))

    vapid_pem, vapid_pub = _generate_p256_vapid_pem_and_pub()
    p256dh, auth = _generate_subscriber_keys()
    cfg = AppConfig(
        app_env="test",
        vapid_private_key=vapid_pem,
        vapid_public_key=vapid_pub,
        vapid_subject="mailto:alerts@example.com",
    )

    user = User(
        user_id="usr_push",
        email="push@example.com",
        name="Push User",
        timezone="UTC",
        reminder_channels=["web_push", "email"],
    )
    repo.upsert_user(user)
    repo.initialize_user_defaults(user.user_id)

    sub_404 = PushSubscription(
        subscription_id="sub_stale_404",
        user_id=user.user_id,
        endpoint="https://fcm.googleapis.com/fcm/send/stale404",
        p256dh=p256dh,
        auth=auth,
    )
    sub_503 = PushSubscription(
        subscription_id="sub_temp_503",
        user_id=user.user_id,
        endpoint="https://fcm.googleapis.com/fcm/send/temp503",
        p256dh=p256dh,
        auth=auth,
    )
    repo.upsert_push_subscription(user.user_id, sub_404)
    repo.upsert_push_subscription(user.user_id, sub_503)

    def _mock_handler(req: httpx.Request) -> httpx.Response:
        if str(req.url).endswith("stale404"):
            return httpx.Response(404)
        return httpx.Response(503)

    mock_http = httpx.Client(transport=httpx.MockTransport(_mock_handler))

    def public_dns(host: str, port: int, *rest: Any) -> list[Any]:
        return [(2, 1, 6, "", ("8.8.8.8", port))]

    status_404 = send_web_push_vapid(
        subscription=sub_404,
        payload={"title": "T", "body": "B"},
        config=cfg,
        now_ts=1_795_000_000,
        http_client=mock_http,
        dns_resolver=public_dns,
    )
    assert status_404 == 404
    with pytest.raises(RuntimeError, match="HTTP 503"):
        send_web_push_vapid(
            subscription=sub_503,
            payload={"title": "T", "body": "B"},
            config=cfg,
            now_ts=1_795_000_000,
            http_client=mock_http,
            dns_resolver=public_dns,
        )

    emails_sent: list[str] = []
    clock = FixedClock("2026-11-18T08:00:00Z")

    def _push_dispatch(subscription: PushSubscription, payload: dict[str, Any]) -> bool:
        if subscription.subscription_id == "sub_stale_404":
            repo.delete_push_subscription(user.user_id, subscription.subscription_id)
            return False
        raise RuntimeError("temporary relay outage")

    res = dispatch_cron_window(
        repo=repo,
        clock=clock,
        config=cfg,
        window="morning",
        push_sender=_push_dispatch,
        email_sender=lambda to_email, subject, body: emails_sent.append(to_email),
    )
    assert res.dispatched_count == 1
    assert emails_sent == ["push@example.com"]
    remaining_ids = [s.subscription_id for s in repo.list_push_subscriptions(user.user_id)]
    assert remaining_ids == ["sub_temp_503"]


# ---------------------------------------------------------------------------
# 13. Cron Flexible Senders, Coroutines, Empty Channels & All Window/Tone Branches
# ---------------------------------------------------------------------------


def test_adv_13_cron_flexible_sender_signatures_coroutines_and_all_window_tones(
    sqlite_repo: StrideRepository,
) -> None:
    """Covers midday on-pace tones, evening all-met/no-minimum branches, and sender arities."""
    cfg = AppConfig(app_env="test", cron_oidc_audience="https://stride.test/cron")
    p256dh, auth = _generate_subscriber_keys()

    for idx, tone in enumerate(("direct", "supportive", "balanced")):
        uid = f"usr_tone_{tone}"
        u = User(
            user_id=uid,
            email=f"{tone}@example.com",
            name=f"User {tone}",
            timezone="UTC",
            tone=tone,
            reminder_channels=["web_push", "email"],
        )
        sqlite_repo.upsert_user(u)
        cats, _ = sqlite_repo.initialize_user_defaults(uid)
        work_cat = cats[0].category_id
        # Log 480 min so user is strictly "on_track" / "ahead" at midday
        sqlite_repo.record_time_entry(
            uid,
            TimeEntry(
                entry_id=f"ent_mid_{idx}",
                user_id=uid,
                category_id=work_cat,
                minutes=480,
                outcome="logged",
                local_date="2026-11-18",
                idempotency_key=f"mid-k-{idx}",
                created_at="2026-11-18T09:00:00Z",
            ),
        )
        if tone != "balanced":
            sqlite_repo.upsert_activity(
                uid,
                Activity(
                    activity_id=f"act_nomin_{idx}",
                    user_id=uid,
                    category_id=work_cat,
                    title="Deep Focus",
                    kind="duration",
                    daily_target=600,
                    minimum_version="",
                    created_local_date="2026-11-18",
                ),
            )
        sqlite_repo.upsert_push_subscription(
            uid,
            PushSubscription(
                subscription_id=f"sub_{idx}",
                user_id=uid,
                endpoint=f"https://fcm.googleapis.com/fcm/send/{idx}",
                p256dh=p256dh,
                auth=auth,
            ),
        )

    sqlite_repo.upsert_user(
        User(
            user_id="usr_muted",
            email="muted@example.com",
            name="Muted",
            timezone="UTC",
            reminder_channels=[],
        )
    )

    captured_msgs: list[EmailMessage] = []
    push_endpoints: list[str] = []

    async def _async_endpoint_push(endpoint: str, payload: dict[str, Any]) -> bool:
        push_endpoints.append(endpoint)
        return True

    def _msg_email_sender(msg: EmailMessage) -> bool:
        captured_msgs.append(msg)
        return True

    midday_res = dispatch_cron_window(
        repo=sqlite_repo,
        clock=FixedClock("2026-11-18T13:00:00Z"),
        config=cfg,
        window="midday",
        push_sender=_async_endpoint_push,
        email_sender=_msg_email_sender,
    )
    assert midday_res.dispatched_count == 6
    assert len(push_endpoints) == 3
    assert len(captured_msgs) == 3

    zero_arg_calls: list[int] = []
    two_arg_emails: list[tuple[str, str]] = []
    evening_res = dispatch_cron_window(
        repo=sqlite_repo,
        clock=FixedClock("2026-11-18T20:00:00Z"),
        config=cfg,
        window="evening",
        push_sender=lambda: (zero_arg_calls.append(1) or True),
        email_sender=lambda to, body: (two_arg_emails.append((to, body)) or True),
    )
    assert evening_res.dispatched_count == 6
    assert len(zero_arg_calls) == 3
    bodies = "\n".join(b for _, b in two_arg_emails)
    assert "+15 min quick log" in bodies
    assert "All scheduled activities met for today." in bodies


# ---------------------------------------------------------------------------
# 14. Hard Task Postpone Demotion of Target-Day Todo Hard Task & Archived Guards
# ---------------------------------------------------------------------------


def test_adv_14_hard_task_postpone_demotes_target_day_todo_hard_task_and_blocks_done_day(
    repo: StrideRepository,
) -> None:
    """Verifies postponing a hard task demotes an open target-day hard task and blocks a done day."""
    client, clock = _make_app_client(repo, FixedClock("2026-11-18T10:00:00Z"))
    ana = _AuthedClient(client)
    work_id = ana.categories_by_name()["Core work"]["category_id"]

    hard_mon = ana.post(
        "/api/tasks",
        json={
            "title": "Hard Monday",
            "category_id": work_id,
            "planned_date": "2026-11-16",
            "is_hard_task": True,
        },
    ).json()["task"]
    hard_tue = ana.post(
        "/api/tasks",
        json={
            "title": "Hard Tuesday",
            "category_id": work_id,
            "planned_date": "2026-11-17",
            "is_hard_task": True,
        },
    ).json()["task"]
    hard_wed = ana.post(
        "/api/tasks",
        json={
            "title": "Hard Wednesday",
            "category_id": work_id,
            "planned_date": "2026-11-18",
            "is_hard_task": True,
        },
    ).json()["task"]

    assert ana.post(f"/api/tasks/{hard_wed['task_id']}/complete", json={}).status_code == 200

    # Postponing Monday's hard task onto Wednesday (already has completed hard task) -> 422
    r_block = ana.post(
        f"/api/tasks/{hard_mon['task_id']}/postpone",
        json={"to_date": "2026-11-18", "reason_code": "underestimated_time"},
    )
    assert r_block.status_code == 422

    # Postponing Monday's hard task onto Tuesday (has open todo hard task) -> 200 & demotes Tuesday's
    r_demote = ana.post(
        f"/api/tasks/{hard_mon['task_id']}/postpone",
        json={"to_date": "2026-11-17", "reason_code": "real_emergency"},
    )
    assert r_demote.status_code == 200
    tue_after = repo.get_task(ana.user_id, hard_tue["task_id"])
    assert tue_after is not None and tue_after.is_hard_task is False

    # Postponing a completed task -> 422; completing an archived task -> 422
    assert (
        ana.post(
            f"/api/tasks/{hard_wed['task_id']}/postpone",
            json={"to_date": "2026-11-19", "reason_code": "low_energy"},
        ).status_code
        == 422
    )
    archived_task = Task(
        task_id="tsk_archived_01",
        user_id=ana.user_id,
        category_id=work_id,
        title="Archived Legacy",
        status="archived",
        created_at=clock.now_utc_iso(),
    )
    repo.upsert_task(ana.user_id, archived_task)
    assert ana.post("/api/tasks/tsk_archived_01/complete", json={}).status_code == 422


# ---------------------------------------------------------------------------
# 15. Hard Timer Client started_at Finish & Unsafe/Invalid Timestamp Guards
# ---------------------------------------------------------------------------


def test_adv_15_hard_timer_finish_from_client_started_at_and_timestamp_validation(
    repo: StrideRepository,
) -> None:
    """Covers handle_hard_timer unsafe IDs (404), malformed/future started_at (422), and >=10m bonus."""
    client, _clock = _make_app_client(repo, FixedClock("2026-11-18T14:00:00Z"))
    ana = _AuthedClient(client)
    work_id = ana.categories_by_name()["Core work"]["category_id"]

    hard = ana.post(
        "/api/tasks",
        json={"title": "Architecture RFC", "category_id": work_id, "is_hard_task": True},
    ).json()["task"]

    assert (
        ana.post("/api/tasks/bad..id/hard-timer", json={"action": "start"}).status_code == 404
    )
    assert (
        ana.post(
            f"/api/tasks/{hard['task_id']}/hard-timer",
            json={"action": "start", "started_at": "not-an-iso-ts"},
        ).status_code
        == 422
    )
    assert (
        ana.post(
            f"/api/tasks/{hard['task_id']}/hard-timer",
            json={"action": "start", "started_at": "2026-11-18T14:05:00Z"},
        ).status_code
        == 422
    )
    assert (
        ana.post(
            f"/api/tasks/{hard['task_id']}/hard-timer",
            json={"action": "finish", "started_at": "2026-11-18T15:00:00Z"},
        ).status_code
        == 422
    )

    fin = ana.post(
        f"/api/tasks/{hard['task_id']}/hard-timer",
        json={"action": "finish", "started_at": "2026-11-18T13:48:00Z"},
    )
    assert fin.status_code == 200, fin.text
    assert fin.json()["points_awarded"] == 10


# ---------------------------------------------------------------------------
# 16. Quick Log Activity Kind/Outcome Matrix, Timer Done & Praise Tones
# ---------------------------------------------------------------------------


def test_adv_16_quick_log_activity_kind_outcome_matrix_and_timer_done_resolution(
    repo: StrideRepository,
) -> None:
    """Covers timer-derived duration Done, count/minimum/category 0-value 422s, and praise tones."""
    client, _clock = _make_app_client(repo, FixedClock("2026-11-18T14:00:00Z"))
    ana = _AuthedClient(client)
    self_id = ana.categories_by_name()["Self-improvement"]["category_id"]

    dur = ana.post(
        "/api/plan/activities",
        json={"title": "Piano", "category_id": self_id, "kind": "duration", "daily_target": 30},
    ).json()["activity"]
    cnt = ana.post(
        "/api/plan/activities",
        json={"title": "Water", "category_id": self_id, "kind": "count", "daily_target": 8},
    ).json()["activity"]
    yn = ana.post(
        "/api/plan/activities",
        json={"title": "Vitamins", "category_id": self_id, "kind": "yes_no"},
    ).json()["activity"]

    assert (
        ana.post(
            "/api/log",
            json={"activity_id": "bad..act", "category_id": self_id, "minutes": 10, "idempotency_key": "e1"},
        ).status_code
        == 422
    )
    assert (
        ana.post(
            "/api/log",
            json={"activity_id": "act_missing", "category_id": self_id, "minutes": 10, "idempotency_key": "e2"},
        ).status_code
        == 404
    )
    assert (
        ana.post(
            "/api/log",
            json={"task_id": "bad..tsk", "category_id": self_id, "minutes": 10, "idempotency_key": "e3"},
        ).status_code
        == 422
    )
    assert (
        ana.post(
            "/api/log",
            json={"task_id": "tsk_missing", "category_id": self_id, "minutes": 10, "idempotency_key": "e4"},
        ).status_code
        == 404
    )

    assert (
        ana.post(
            "/api/log",
            json={
                "activity_id": dur["activity_id"],
                "category_id": self_id,
                "outcome": "minimum",
                "minutes": 0,
                "idempotency_key": "e5",
            },
        ).status_code
        == 422
    )
    assert (
        ana.post(
            "/api/log",
            json={
                "activity_id": cnt["activity_id"],
                "category_id": self_id,
                "count_value": 0,
                "idempotency_key": "e6",
            },
        ).status_code
        == 422
    )
    assert (
        ana.post(
            "/api/log",
            json={"category_id": self_id, "minutes": 0, "idempotency_key": "e7"},
        ).status_code
        == 422
    )

    timer_done = ana.post(
        "/api/log",
        json={
            "activity_id": dur["activity_id"],
            "category_id": self_id,
            "outcome": "done",
            "started_at": "2026-11-18T13:40:00Z",
            "idempotency_key": "k-timer-done",
        },
    )
    assert timer_done.status_code == 200
    assert timer_done.json()["entry"]["minutes"] == 20

    yn_min = ana.post(
        "/api/log",
        json={
            "activity_id": yn["activity_id"],
            "category_id": self_id,
            "outcome": "minimum",
            "idempotency_key": "k-yn-min",
        },
    )
    assert yn_min.status_code == 200
    assert yn_min.json()["points_awarded"] == 2

    for tone in ("direct", "supportive", "balanced"):
        msg_slip = format_praise_message(
            label="No Sugar", minutes=0, outcome="slip", points_awarded=0, total_points=10, tone=tone
        )
        msg_zero = format_praise_message(
            label="Vitamins", minutes=0, outcome="done", points_awarded=15, total_points=25, tone=tone
        )
        assert "No Sugar" in msg_slip and "Vitamins" in msg_zero


# ---------------------------------------------------------------------------
# 17. Pace Catch-Up Full 6-Tier Priority Ladder & Archived Logged Category
# ---------------------------------------------------------------------------


def test_adv_17_pace_catch_up_full_6_tier_priority_ladder_and_archived_logged_category(
    repo: StrideRepository,
) -> None:
    """Walks all 6 _select_catch_up_step priority tiers and archived-category historical rollups."""
    clock = FixedClock("2026-11-18T18:00:00Z")
    user = User(user_id="usr_pace6", email="pace6@example.com", name="Pace Six", timezone="UTC")
    repo.upsert_user(user)
    budget = ensure_user_budget(repo, user.user_id)
    cats = repo.list_categories(user.user_id)
    work_cat = next(c for c in cats if c.name == "Core work")
    other_cat = next(c for c in cats if c.name == "Other")
    assert budget.tracked_hours_per_day > 0

    # Priority 6: Category-level fallback when no tasks/activities exist in largest-deficit category ("Core work")
    p6 = compute_pace_summary(repo, clock, user, local_date="2026-11-18")
    assert p6.catch_up_step is not None
    assert p6.catch_up_step.target_type == "category" and p6.catch_up_step.target_id == ""

    # Add a duration activity (target 30m) -> Priority 2 (unfinished due duration)
    act_dur = Activity(
        activity_id="act_p_dur",
        user_id=user.user_id,
        category_id=work_cat.category_id,
        title="Code Review",
        kind="duration",
        daily_target=30,
        quick_increments=[10, 20],
        created_local_date="2026-11-18",
    )
    repo.upsert_activity(user.user_id, act_dur)
    p2 = compute_pace_summary(repo, clock, user, local_date="2026-11-18")
    assert p2.catch_up_step is not None and p2.catch_up_step.target_id == "act_p_dur"

    # Add an open hard task today -> Priority 1 beats Priority 2
    t_hard = Task(
        task_id="tsk_p_hard",
        user_id=user.user_id,
        category_id=work_cat.category_id,
        title="Hard Migration",
        planned_date="2026-11-18",
        estimated_minutes=25,
        is_hard_task=True,
    )
    repo.upsert_task(user.user_id, t_hard)
    p1 = compute_pace_summary(repo, clock, user, local_date="2026-11-18")
    assert p1.catch_up_step is not None and p1.catch_up_step.target_id == "tsk_p_hard"

    # Complete hard task and satisfy duration activity (30m logged, Core work still has deficit) -> Priority 5!
    repo.upsert_task(user.user_id, t_hard.model_copy(update={"status": "done"}))
    repo.record_time_entry(
        user.user_id,
        TimeEntry(
            entry_id="ent_p_30",
            user_id=user.user_id,
            activity_id="act_p_dur",
            category_id=work_cat.category_id,
            minutes=30,
            outcome="logged",
            local_date="2026-11-18",
            idempotency_key="p-dur-30",
            created_at=clock.now_utc_iso(),
        ),
    )
    p5 = compute_pace_summary(repo, clock, user, local_date="2026-11-18")
    assert p5.catch_up_step is not None
    assert p5.catch_up_step.target_id == "act_p_dur"
    assert p5.catch_up_step.suggested_minutes == 10

    # Add a yes_no activity -> Priority 4 beats Priority 5
    act_yn = Activity(
        activity_id="act_p_yn",
        user_id=user.user_id,
        category_id=work_cat.category_id,
        title="Standup Notes",
        kind="yes_no",
        created_local_date="2026-11-18",
    )
    repo.upsert_activity(user.user_id, act_yn)
    p4 = compute_pace_summary(repo, clock, user, local_date="2026-11-18")
    assert p4.catch_up_step is not None and p4.catch_up_step.target_id == "act_p_yn"

    # Add a standard todo task today -> Priority 3 beats Priority 4
    t_std = Task(
        task_id="tsk_p_std",
        user_id=user.user_id,
        category_id=work_cat.category_id,
        title="Standard Spec",
        planned_date="2026-11-18",
        estimated_minutes=20,
        is_hard_task=False,
    )
    repo.upsert_task(user.user_id, t_std)
    p3 = compute_pace_summary(repo, clock, user, local_date="2026-11-18")
    assert p3.catch_up_step is not None and p3.catch_up_step.target_id == "tsk_p_std"

    # Reallocate "Other" to 0%, log 25m on "Other", archive it, verify positive allocation rejected & 25m kept
    reallocated = budget.model_copy(
        update={
            "allocations": [
                a.model_copy(
                    update={
                        "percent": (
                            50.0
                            if a.category_id == work_cat.category_id
                            else (0.0 if a.category_id == other_cat.category_id else a.percent)
                        )
                    }
                )
                for a in budget.allocations
            ]
        }
    )
    repo.upsert_time_budget(user.user_id, reallocated)
    assert is_category_allocated_in_budget(repo, user.user_id, other_cat.category_id) is False
    repo.record_time_entry(
        user.user_id,
        TimeEntry(
            entry_id="ent_other_25",
            user_id=user.user_id,
            category_id=other_cat.category_id,
            minutes=25,
            outcome="logged",
            local_date="2026-11-18",
            idempotency_key="p-other-25",
            created_at=clock.now_utc_iso(),
        ),
    )
    repo.upsert_category(user.user_id, other_cat.model_copy(update={"archived": True}))
    with pytest.raises(BudgetValidationError, match="archived category"):
        validate_owned_categories(
            repo,
            user.user_id,
            [other_cat.category_id],
            reject_archived_positive={other_cat.category_id},
        )
    pva = compute_plan_vs_actual(
        repo,
        user,
        reallocated,
        period="today",
        today_date=date(2026, 11, 18),
        week_monday=date(2026, 11, 16),
    )
    other_rows = [r for r in pva.categories if r.category_id == other_cat.category_id]
    assert len(other_rows) == 1 and other_rows[0].logged_minutes == 25


# ---------------------------------------------------------------------------
# 18. Timezone DST Spring-Forward / Fall-Back, Leap-Year Month & Clock Guards
# ---------------------------------------------------------------------------


def test_adv_18_dst_spring_forward_fall_back_leap_day_month_and_future_created_activity(
    sqlite_repo: StrideRepository,
) -> None:
    """Verifies DST transitions, 29-day leap February vs 28-day February, and clock guards."""
    assert is_valid_timezone("America/New_York") is True
    assert is_valid_timezone("Mars/Olympus_Mons") is False
    with pytest.raises(ValueError):
        validate_timezone(123)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        parse_iso_date(20261118)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        parse_hhmm_minutes(800)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        parse_utc_timestamp("")
    with pytest.raises(ValueError):
        parse_utc_timestamp("not-a-timestamp")
    with pytest.raises(ValueError):
        parse_utc_timestamp(12345)  # type: ignore[arg-type]
    assert parse_utc_timestamp(datetime(2026, 11, 18, 12, 0)).tzinfo == UTC

    ny_clock = FixedClock("2026-03-08T06:30:00Z")
    assert ny_clock.time_hhmm_local("America/New_York") == "01:30"
    ny_clock.advance(hours=1.0)
    assert ny_clock.time_hhmm_local("America/New_York") == "03:30"

    fb_clock = FixedClock("2026-11-01T05:30:00Z")
    assert fb_clock.time_hhmm_local("America/New_York") == "01:30"
    fb_clock.advance(hours=1.0)
    assert fb_clock.time_hhmm_local("America/New_York") == "01:30"

    user = User(
        user_id="usr_leap",
        email="leap@example.com",
        name="Leap User",
        timezone="America/New_York",
    )
    sqlite_repo.upsert_user(user)
    cats, budget = sqlite_repo.initialize_user_defaults(user.user_id)

    feb_2026 = compute_plan_vs_actual(
        sqlite_repo,
        user,
        budget,
        period="this_month",
        today_date=date(2026, 2, 15),
        week_monday=date(2026, 2, 9),
    )
    feb_2028_leap = compute_plan_vs_actual(
        sqlite_repo,
        user,
        budget,
        period="this_month",
        today_date=date(2028, 2, 29),
        week_monday=date(2028, 2, 28),
    )
    assert feb_2026.days_in_period == 28
    assert feb_2028_leap.days_in_period == 29

    sqlite_repo.upsert_activity(
        user.user_id,
        Activity(
            activity_id="act_future",
            user_id=user.user_id,
            category_id=cats[0].category_id,
            title="Future Habit",
            kind="yes_no",
            created_local_date="2029-01-01",
            created_at="2029-01-01T00:00:00Z",
        ),
    )
    cards, _extras, score, _formula, streak = compute_today_consistency_bundle(
        sqlite_repo, user, "2026-11-18"
    )
    assert len(cards) == 1 and cards[0].current_streak == 0 and score == 0 and streak == 0


# ---------------------------------------------------------------------------
# 19. Personal Records Multi-Postpone Interior Gap & Task-Only Engagement
# ---------------------------------------------------------------------------


def test_adv_19_personal_records_multi_postpone_interior_gap_and_task_only_engagement(
    repo: StrideRepository,
) -> None:
    """Verifies longest_no_postpone_run interior gap calculation with task-only engagement."""
    clock = FixedClock("2026-11-18T12:00:00Z")
    user = User(user_id="usr_pr_gap", email="pr@example.com", name="PR Gap", timezone="UTC")
    repo.upsert_user(user)
    cats, _ = repo.initialize_user_defaults(user.user_id)
    work_id = cats[0].category_id

    done_task = Task(
        task_id="tsk_anchor",
        user_id=user.user_id,
        category_id=work_id,
        title="Anchor Task",
        status="done",
        completed_local_date="2026-11-01",
        completed_at="2026-11-01T12:00:00Z",
        postponements=[
            PostponementRecord(
                postponed_at="2026-11-03T09:00:00Z",
                from_date="2026-11-03",
                to_date="2026-11-04",
                reason_code="low_energy",
            ),
            PostponementRecord(
                postponed_at="",
                from_date="2026-11-14",
                to_date="2026-11-15",
                reason_code="underestimated_time",
            ),
        ],
    )
    repo.upsert_task(user.user_id, done_task)

    # Start Nov 1, blocked Nov 3 & Nov 14, today Nov 18 -> interior gap Nov 4..13 = 10 days wins
    records = scoring_service.compute_personal_records(
        repo, clock, user, today_local="2026-11-18"
    )
    assert records.longest_no_postpone_run == 10


# ---------------------------------------------------------------------------
# 20. Family All 9 Privacy Flags Isolation, Decline Alias & Orphan Member Skip
# ---------------------------------------------------------------------------


def test_adv_20_family_all_9_privacy_flags_toggle_isolation_and_orphan_member_resilience(
    repo: StrideRepository,
) -> None:
    """Tests all 9 SharingSettings flags (all-OFF, all-ON) and orphan memberships."""
    clock = FixedClock("2026-11-18T14:00:00Z")
    cfg = AppConfig(app_env="test")
    app = create_app(config=cfg, repo=repo, clock=clock)

    ana_client = _AuthedClient(
        TestClient(app, raise_server_exceptions=False),
        user_id="usr_fam_ana",
        email="fam.ana@example.com",
        name="Ana",
    )
    eri_client = _AuthedClient(
        TestClient(app, raise_server_exceptions=False),
        user_id="usr_fam_eri",
        email="fam.eri@example.com",
        name="Eri",
    )
    hh = ana_client.post("/api/family/households", json={"name": "Santos Home"}).json()
    hid = hh["household"]["household_id"]
    inv_res = ana_client.post(
        "/api/family/invitations",
        json={"email": "pending.peer@example.com"},
    )
    assert inv_res.status_code == 200, inv_res.text

    repo.upsert_membership(
        Membership(
            household_id=hid,
            user_id="usr_fam_eri",
            role="member",
            joined_at=clock.now_utc_iso(),
        )
    )
    repo.upsert_membership(
        Membership(
            household_id=hid,
            user_id="usr_deleted_member",
            role="member",
            joined_at=clock.now_utc_iso(),
        )
    )

    eri_self = eri_client.categories_by_name()["Self-improvement"]["category_id"]
    act = eri_client.post(
        "/api/plan/activities",
        json={"title": "Secret Guitar", "category_id": eri_self, "kind": "duration", "daily_target": 30},
    ).json()["activity"]
    eri_client.post(
        "/api/log",
        json={"activity_id": act["activity_id"], "category_id": eri_self, "minutes": 30, "idempotency_key": "fg-1"},
    )
    t_secret = eri_client.post(
        "/api/tasks",
        json={"title": "Secret Surprise Task", "category_id": eri_self, "estimated_minutes": 20},
    ).json()["task"]
    eri_client.post(
        f"/api/tasks/{t_secret['task_id']}/postpone",
        json={"to_date": "2026-11-19", "reason_code": "low_energy"},
    )
    goal = eri_client.post("/api/goals", json={"title": "Secret Marathon"}).json()["goal"]
    met = eri_client.post(
        f"/api/goals/{goal['goal_id']}/metrics",
        json={"name": "5K Time", "unit": "min", "direction": "decrease", "baseline": 28.0, "target": 22.0},
    ).json()["metric"]
    eri_client.post(
        f"/api/metrics/{met['metric_id']}/measurements",
        json={"value": 25.5},
    )

    all_9_flags = (
        "share_points",
        "share_streaks",
        "share_plan_vs_actual",
        "share_sent_task_status",
        "share_measurements",
        "share_task_titles",
        "share_time_entries",
        "share_discipline_score",
        "share_postpone_reasons",
    )

    # 1. All 9 flags OFF -> every shared key strictly omitted from Eri's member card
    assert (
        eri_client.post(
            "/api/me/settings", json={"sharing": {flag: False for flag in all_9_flags}}
        ).status_code
        == 200
    )
    fam_off = ana_client.get("/api/family").json()
    eri_card_off = next(m for m in fam_off["members"] if m["user_id"] == "usr_fam_eri")
    for omitted_key in (
        "points",
        "total_points",
        "level",
        "streak_days",
        "streaks",
        "plan_vs_actual_summary",
        "sent_task_status",
        "measurements",
        "task_titles",
        "time_entries",
        "discipline_score",
        "postpone_reasons",
    ):
        assert omitted_key not in eri_card_off

    # 2. All 9 flags ON -> all 9 shared surfaces populated
    assert (
        eri_client.post(
            "/api/me/settings", json={"sharing": {flag: True for flag in all_9_flags}}
        ).status_code
        == 200
    )
    fam_on = ana_client.get("/api/family").json()
    eri_card_on = next(m for m in fam_on["members"] if m["user_id"] == "usr_fam_eri")
    assert eri_card_on["total_points"] > 0
    assert eri_card_on["streak_days"] >= 1
    assert eri_card_on["plan_vs_actual_summary"]["logged_minutes"] == 30
    assert "sent_task_status" in eri_card_on
    assert len(eri_card_on["measurements"]) == 1
    assert "Secret Surprise Task" in eri_card_on["task_titles"]
    assert len(eri_card_on["time_entries"]) == 1
    assert eri_card_on["discipline_score"] == 100
    assert eri_card_on["postpone_reasons"][0]["reason_code"] == "low_energy"

    treq = ana_client.post(
        "/api/family/requests",
        json={
            "recipient_user_id": "usr_fam_eri",
            "title": "Pick up parcels",
            "estimated_minutes": 20,
            "suggested_date": "2026-11-18",
        },
    ).json()["task_request"]
    dec = eri_client.post(
        f"/api/family/requests/{treq['request_id']}/decide",
        json={"decision": "decline", "decline_reason": "underestimated_time"},
    )
    assert dec.status_code == 200
    assert dec.json()["task_request"]["status"] == "declined"


# ---------------------------------------------------------------------------
# 21. Calendar Non-Duration 15m Default, Custom 30m, Unsafe IDs & Emoji Folding
# ---------------------------------------------------------------------------


def test_adv_21_calendar_non_duration_15m_default_custom_30m_unsafe_ids_and_emoji_ics_folding(
    sqlite_repo: StrideRepository,
) -> None:
    """Tests calendar defaults, unsafe ID 422s vs missing 404s, and <=75-octet UTF-8 emoji ICS lines."""
    client, _clock = _make_app_client(sqlite_repo, FixedClock("2026-11-18T14:00:00Z"))
    ana = _AuthedClient(client)
    self_id = ana.categories_by_name()["Self-improvement"]["category_id"]

    yn = ana.post(
        "/api/plan/activities",
        json={"title": "Morning Mobility", "category_id": self_id, "kind": "yes_no"},
    ).json()["activity"]

    link_yn = ana.get(f"/api/calendar/link?activity_id={yn['activity_id']}")
    assert link_yn.status_code == 200
    assert "20261118T090000" in link_yn.json()["google_calendar_url"]
    assert "20261118T091500" in link_yn.json()["google_calendar_url"]

    emoji_title = "Sprint 🔥🚀🎯 " * 10
    ics_res = ana.get(
        "/api/calendar/ics", params={"title": emoji_title, "date": "2026-11-18"}
    )
    assert ics_res.status_code == 200, ics_res.text
    raw_ics = ics_res.content
    assert b"\r\n" in raw_ics
    for raw_line in raw_ics.split(b"\r\n"):
        assert len(raw_line) <= 75
        raw_line.decode("utf-8")

    assert ana.get("/api/calendar/link?task_id=bad..id").status_code == 422
    assert ana.get("/api/calendar/link?activity_id=bad..id").status_code == 422
    assert ana.get("/api/calendar/link?task_id=tsk_missing").status_code == 404
    assert ana.get("/api/calendar/link?activity_id=act_missing").status_code == 404


# ---------------------------------------------------------------------------
# 22. Goals Max Linked Activities, Missing Parent Goal & Today Fallback Prompts
# ---------------------------------------------------------------------------


def test_adv_22_goals_max_linked_activities_parent_goal_missing_and_today_fallback_due_prompts(
    repo: StrideRepository,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Covers >100 linked activities (422), missing parent goal on measurement, and today.py fallback."""
    client, clock = _make_app_client(repo, FixedClock("2026-11-18T14:00:00Z"))
    ana = _AuthedClient(client)

    over_cap_ids = [f"act_item_{i}" for i in range(101)]
    r_too_many = ana.post(
        "/api/goals",
        json={"title": "Overlinked Goal", "linked_activity_ids": over_cap_ids},
    )
    assert r_too_many.status_code == 422

    orphan_metric = Metric(
        metric_id="met_orphan",
        goal_id="goal_deleted",
        user_id=ana.user_id,
        name="Orphan Metric",
        unit="kg",
        direction="decrease",
        baseline=80.0,
        target=75.0,
    )
    repo.upsert_metric(ana.user_id, orphan_metric)
    user_obj = repo.get_user(ana.user_id)
    assert user_obj is not None
    with pytest.raises(ResourceNotFoundError, match="Parent goal not found"):
        record_measurement(
            repo,
            clock,
            user_obj,
            "met_orphan",
            MeasurementCreateRequest(value=78.0),
        )

    real_goal = Goal(goal_id="goal_active_1", user_id=ana.user_id, title="Active Goal")
    repo.upsert_goal(ana.user_id, real_goal)
    real_metric = Metric(
        metric_id="met_active_1",
        goal_id="goal_active_1",
        user_id=ana.user_id,
        name="Resting HR",
        unit="bpm",
        direction="decrease",
        baseline=68.0,
        target=58.0,
        cadence="weekly",
    )
    repo.upsert_metric(ana.user_id, real_metric)
    for hook in (
        "list_due_measurement_prompts",
        "get_due_measurement_prompts",
        "compute_due_measurements",
        "list_due_measurements",
    ):
        if hasattr(goals_service, hook):
            monkeypatch.delattr(goals_service, hook)

    fallback_prompts = today_api._resolve_due_measurements(repo, clock, user_obj, "2026-11-18")
    assert any(p.metric_id == "met_active_1" for p in fallback_prompts)


# ---------------------------------------------------------------------------
# 23. Repository Pre-Seeded Custom Categories Equal Budget & Duplicate ID Guards
# ---------------------------------------------------------------------------


def test_adv_23_repository_preseeded_custom_categories_equal_budget_and_duplicate_id_guards(
    repo: StrideRepository,
) -> None:
    """Verifies equal-split budget on 3 pre-seeded categories and duplicate ID ValueErrors on both DBs."""
    uid = "usr_custom_seed"
    repo.upsert_user(User(user_id=uid, email="seed@example.com", name="Seed User"))
    for idx, cname in enumerate(("Research", "Music", "Fitness")):
        repo.upsert_category(
            uid,
            Category(
                category_id=f"cat_c{idx}",
                user_id=uid,
                name=cname,
                color="#2563EB",
                sort_order=idx,
            ),
        )

    cats, budget = repo.initialize_user_defaults(uid)
    assert len(cats) == 3
    pcts = sorted(float(a.percent) for a in budget.allocations)
    assert pcts == [33.33, 33.33, 33.34]
    assert round(sum(pcts), 2) == 100.0

    e1 = TimeEntry(
        entry_id="ent_dup_fixed",
        user_id=uid,
        category_id="cat_c0",
        minutes=20,
        outcome="logged",
        local_date="2026-11-18",
        idempotency_key="idem-u1",
        created_at="2026-11-18T10:00:00Z",
    )
    repo.record_time_entry(uid, e1)
    with pytest.raises(ValueError, match="Duplicate TimeEntry"):
        repo.record_time_entry(
            uid,
            e1.model_copy(update={"idempotency_key": "idem-u2"}),
        )

    ev = ScoreEvent(
        event_id="sev_dup_fixed",
        user_id=uid,
        local_date="2026-11-18",
        points=20,
        reason="duration_log",
    )
    stored_ev = repo.append_score_event(uid, ev)
    assert stored_ev.event_id == "sev_dup_fixed"
    with pytest.raises(ValueError, match="Duplicate ScoreEvent"):
        repo.append_score_event(uid, ev)

    g = Goal(goal_id="goal_g1", user_id=uid, title="G1")
    repo.upsert_goal(uid, g)
    m = Metric(
        metric_id="met_m1",
        goal_id="goal_g1",
        user_id=uid,
        name="M1",
        unit="u",
        direction="increase",
        baseline=0.0,
        target=10.0,
    )
    repo.upsert_metric(uid, m)
    msr = Measurement(
        measurement_id="msr_dup_1",
        metric_id="met_m1",
        goal_id="goal_g1",
        user_id=uid,
        value=5.0,
        local_date="2026-11-18",
    )
    repo.add_measurement(uid, msr)
    with pytest.raises(ValueError, match="Duplicate Measurement"):
        repo.add_measurement(uid, msr)

    assert repo.get_membership("hh_none", uid) is None
    assert len(repo.list_measurements(uid, goal_id="goal_g1", start_date="2026-11-18", end_date="2026-11-18")) == 1
    assert len(repo.list_daily_rollups(uid, category_id="cat_c0", start_date="2026-11-18", end_date="2026-11-18")) == 1
    assert len(repo.list_time_entries(uid, category_id="cat_c0")) == 1
    assert next_monotonic_id("ent").startswith("ent_")


# ---------------------------------------------------------------------------
# 24. App Factory Missing Static Dir Bootstrap, Query 422 Handler & Config Guards
# ---------------------------------------------------------------------------


def test_adv_24_app_factory_missing_static_bootstrap_query_validation_422_and_config_guards(
    sqlite_repo: StrideRepository,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verifies empty static_dir fallback HTML/404s, query-param 422 CSP handler, and AppConfig guards."""
    empty_static = tmp_path / "empty_static"
    empty_static.mkdir()
    client, _clock = _make_app_client(sqlite_repo, static_dir=empty_static)

    root_res = client.get("/")
    assert root_res.status_code == 200
    assert "<h1>Stride</h1>" in root_res.text
    assert "content-security-policy" in {k.lower() for k in root_res.headers}

    for missing_asset in ("/prototype.html", "/manifest.webmanifest", "/sw.js"):
        r404 = client.get(missing_asset)
        assert r404.status_code == 404
        assert "content-security-policy" in {k.lower() for k in r404.headers}

    ana = _AuthedClient(client)
    bad_query = ana.get("/api/calendar/link?minutes=not_an_integer")
    assert bad_query.status_code == 422
    assert "content-security-policy" in {k.lower() for k in bad_query.headers}

    secret_file = tmp_path / "opt_secret.txt"
    secret_file.write_text("  super-secret-from-file  \n", encoding="utf-8")
    monkeypatch.delenv("CUSTOM_OPT_SECRET", raising=False)
    assert _read_optional_secret("CUSTOM_OPT_SECRET", str(secret_file)) == "super-secret-from-file"

    cfg_csv = AppConfig(
        app_env="test",
        bootstrap_admin_emails=" Bob@Example.com , alice@example.com , ",  # type: ignore[arg-type]
    )
    assert cfg_csv.bootstrap_admin_emails == ("alice@example.com", "bob@example.com")

    with pytest.raises(ValueError, match="Invalid STORAGE_BACKEND"):
        AppConfig(app_env="test", storage_backend="postgres")
    with pytest.raises(ValueError, match="session_max_age_seconds must be positive"):
        AppConfig(app_env="test", session_max_age_seconds=0)
