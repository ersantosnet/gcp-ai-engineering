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
"""Parametrized SQLite + FakeFirestore parity tests, clock tests, and Pydantic model guards."""

from __future__ import annotations

import hashlib
import random

import pytest
from pydantic import ValidationError

from stride.clock import FixedClock, validate_timezone
from stride.models import (
    Activity,
    Category,
    CategoryAllocation,
    Goal,
    Household,
    HouseholdInvitation,
    LogEntryRequest,
    Measurement,
    MeasurementCreateRequest,
    Membership,
    Metric,
    MetricCreateRequest,
    OAuthPendingState,
    PostponementRecord,
    PushSubscription,
    ScoreEvent,
    SessionRecord,
    SharingSettings,
    Task,
    TaskPostponeRequest,
    TaskRequest,
    TaskRequestDecideRequest,
    TimeBudget,
    TimeEntry,
    User,
    WeeklyReview,
    validate_safe_id,
)
from stride.storage.base import StrideRepository
from tests.conftest import FakeFirestoreClient


def test_clock_timezone_local_date_resolution_and_validation() -> None:
    # 2026-11-23T02:30:00Z is Sunday 2026-11-22 23:30 in America/Sao_Paulo (UTC-3)
    clock = FixedClock("2026-11-23T02:30:00Z")
    assert clock.today_local("America/Sao_Paulo") == "2026-11-22"
    assert clock.time_hhmm_local("America/Sao_Paulo") == "23:30"
    assert clock.today_local("UTC") == "2026-11-23"
    assert clock.time_hhmm_local("UTC") == "02:30"

    local_anchored = FixedClock.from_local("2026-11-22", "14:30", "America/Los_Angeles")
    assert local_anchored.today_local("America/Los_Angeles") == "2026-11-22"
    assert local_anchored.time_hhmm_local("America/Los_Angeles") == "14:30"

    with pytest.raises(ValueError):
        validate_timezone("Mars/Olympus_Mons")


def test_pydantic_domain_model_invariants_and_pii_masking() -> None:
    sharing = SharingSettings()
    assert sharing.share_points is True
    assert sharing.share_streaks is True
    assert sharing.share_plan_vs_actual is True
    assert sharing.share_sent_task_status is True
    assert sharing.share_measurements is False
    assert sharing.share_task_titles is False
    assert sharing.share_time_entries is False
    assert sharing.share_discipline_score is False
    assert sharing.share_postpone_reasons is False

    user = User(user_id="user_ana", email="Ana.Silva@Example.com", name="Ana", google_sub="sub_123")
    assert user.email == "ana.silva@example.com"
    pub = user.to_public().model_dump()
    assert pub["email_masked"] == "a***@example.com"
    assert "email" not in pub
    assert "google_sub" not in pub

    # TimeBudget must sum strictly to 100
    with pytest.raises(ValidationError):
        TimeBudget(
            user_id="user_ana",
            tracked_hours_per_day=10.0,
            allocations=[
                CategoryAllocation(category_id="cat_1", percent=50.0),
                CategoryAllocation(category_id="cat_2", percent=30.0),
            ],
        )

    # Mandatory category_id on Activity, Task, TimeEntry, and LogEntryRequest
    with pytest.raises(ValidationError):
        LogEntryRequest.model_validate({"minutes": 15, "idempotency_key": "k1"})
    with pytest.raises(ValidationError):
        Activity.model_validate({"user_id": "user_ana", "title": "Gym", "created_local_date": "2026-11-22"})
    with pytest.raises(ValidationError):
        Task.model_validate({"user_id": "user_ana", "title": "Tax prep"})

    # Measurement rejects NaN, Infinity, booleans, and non-numeric strings
    for bad_val in (float("nan"), float("inf"), float("-inf"), True, False, None, "not-a-number"):
        with pytest.raises(ValidationError):
            MeasurementCreateRequest.model_validate({"value": bad_val})

    # Smart default metric bounds & directional invariant
    dec_req = MetricCreateRequest(
        name="Body weight",
        unit="kg",
        direction="decrease",
        baseline=74.0,
        target=68.0,
        cadence="every two weeks",
    )
    assert dec_req.cadence == "every_two_weeks"
    assert dec_req.min_valid == 0.0
    assert dec_req.max_valid == 100_000.0

    with pytest.raises(ValidationError):
        MetricCreateRequest(
            name="Bad decrease",
            unit="kg",
            direction="decrease",
            baseline=68.0,
            target=74.0,
        )

    # Mandatory postpone / decline reason codes (accepting canonical snake_case & prose space aliases)
    postpone = TaskPostponeRequest(to_date="2026-11-23", reason_code="avoiding discomfort")
    assert postpone.reason_code == "avoiding_discomfort"
    with pytest.raises(ValidationError):
        TaskPostponeRequest.model_validate({"to_date": "2026-11-23"})
    with pytest.raises(ValidationError):
        TaskRequestDecideRequest.model_validate({"decision": "accept"})
    with pytest.raises(ValidationError):
        TaskRequestDecideRequest.model_validate({"decision": "decline"})


def test_parity_1_user_crud_and_unique_indexes(repo: StrideRepository) -> None:
    assert repo.count_users() == 0
    u1 = User(
        user_id="user_ana",
        email="Ana@Example.com",
        google_sub="sub_ana_1",
        name="Ana",
    )
    u2 = User(
        user_id="user_eri",
        email="eri@example.com",
        google_sub="sub_eri_1",
        name="Eri",
    )
    repo.upsert_user(u2)
    repo.upsert_user(u1)

    assert repo.count_users() == 2
    assert [u.user_id for u in repo.list_users()] == ["user_ana", "user_eri"]
    assert repo.get_user("user_ana") is not None
    assert repo.get_user_by_email("ANA@example.com").user_id == "user_ana"  # type: ignore[union-attr]
    assert repo.get_user_by_google_sub("sub_eri_1").user_id == "user_eri"  # type: ignore[union-attr]

    # Updating u1's email and sub cleans up old index entries so old keys no longer resolve
    repo.upsert_user(u1.model_copy(update={"email": "ana.new@example.com", "google_sub": "sub_ana_2"}))
    assert repo.get_user_by_email("ana@example.com") is None
    assert repo.get_user_by_email("ana.new@example.com").user_id == "user_ana"  # type: ignore[union-attr]
    assert repo.get_user_by_google_sub("sub_ana_1") is None
    assert repo.get_user_by_google_sub("sub_ana_2").user_id == "user_ana"  # type: ignore[union-attr]

    # Claiming an email or google_sub owned by another user raises ValueError
    with pytest.raises(ValueError):
        repo.upsert_user(User(user_id="user_intruder", email="eri@example.com", name="Intruder"))
    with pytest.raises(ValueError):
        repo.upsert_user(
            User(
                user_id="user_intruder",
                email="intruder@example.com",
                google_sub="sub_eri_1",
                name="Intruder",
            )
        )


def test_parity_2_sessions_and_single_use_oauth_states(repo: StrideRepository) -> None:
    h1 = hashlib.sha256(b"raw_tok_1").hexdigest()
    h2 = hashlib.sha256(b"raw_tok_2").hexdigest()
    h3 = hashlib.sha256(b"raw_tok_3").hexdigest()

    s1 = SessionRecord(session_hash=h1, user_id="user_a", csrf_token="csrf_token_aaaa_1234", created_at=100.0, expires_at=200.0)
    s2 = SessionRecord(session_hash=h2, user_id="user_a", csrf_token="csrf_token_aaaa_5678", created_at=100.0, expires_at=200.0)
    s3 = SessionRecord(session_hash=h3, user_id="user_b", csrf_token="csrf_token_bbbb_9999", created_at=100.0, expires_at=200.0)

    repo.upsert_session(s1)
    repo.upsert_session(s2)
    repo.upsert_session(s3)

    fetched = repo.get_session(h1)
    assert fetched is not None and fetched.user_id == "user_a"

    touched = repo.touch_session(h1, 500.0)
    assert touched is not None and touched.expires_at == 500.0
    assert repo.get_session(h1).expires_at == 500.0  # type: ignore[union-attr]
    assert repo.touch_session(hashlib.sha256(b"missing").hexdigest(), 500.0) is None

    assert repo.delete_session(h1) is True
    assert repo.delete_session(h1) is False
    assert repo.get_session(h1) is None

    deleted_count = repo.delete_user_sessions("user_a")
    assert deleted_count == 1
    assert repo.get_session(h2) is None
    assert repo.get_session(h3) is not None  # user_b's session untouched!

    pending = OAuthPendingState(
        state="oauth_state_secret_token_0001",
        code_verifier="v" * 48,
        nonce="oauth_nonce_secret_token_0001",
        redirect_after="/",
        created_at=100.0,
        expires_at=700.0,
    )
    repo.save_oauth_state(pending)
    assert repo.get_oauth_state(pending.state) is not None
    consumed = repo.consume_oauth_state(pending.state)
    assert consumed is not None and consumed.nonce == pending.nonce
    assert repo.consume_oauth_state(pending.state) is None
    assert repo.get_oauth_state(pending.state) is None


def test_parity_3_initialize_user_defaults_idempotency_and_cross_user_isolation(
    repo: StrideRepository,
) -> None:
    cats_a, budget_a = repo.initialize_user_defaults("user_a")
    assert [c.name for c in cats_a] == [
        "Core work",
        "Housekeeping",
        "Self-improvement",
        "Other",
    ]
    assert [c.color for c in cats_a] == ["#2F66D0", "#E09B2D", "#6C9E78", "#D15F3B"]
    assert budget_a.tracked_hours_per_day == 10.0
    assert [a.percent for a in budget_a.allocations] == [40.0, 30.0, 20.0, 10.0]
    assert sum(a.percent for a in budget_a.allocations) == pytest.approx(100.0)

    # Customizing category name is preserved on repeat initialize_user_defaults calls
    renamed = cats_a[0].model_copy(update={"name": "Deep Engineering"})
    repo.upsert_category("user_a", renamed)
    cats_a_again, _ = repo.initialize_user_defaults("user_a")
    assert cats_a_again[0].name == "Deep Engineering"
    assert len(cats_a_again) == 4

    # User B gets deterministic category IDs distinct from User A
    cats_b, _ = repo.initialize_user_defaults("user_b")
    assert {c.category_id for c in cats_a}.isdisjoint({c.category_id for c in cats_b})
    assert repo.get_category("user_a", cats_b[0].category_id) is None


def test_parity_4_households_memberships_and_invitations(repo: StrideRepository) -> None:
    hh = Household(household_id="hh_santos", name="Santos Family", created_by_user_id="user_ana")
    repo.upsert_household(hh)
    assert repo.get_household("hh_santos") == hh

    m_ana = Membership(
        household_id="hh_santos",
        user_id="user_ana",
        role="admin",
        joined_at="2026-11-20T10:00:00Z",
    )
    m_eri = Membership(
        household_id="hh_santos",
        user_id="user_eri",
        role="member",
        joined_at="2026-11-21T10:00:00Z",
    )
    repo.upsert_membership(m_eri)
    repo.upsert_membership(m_ana)

    assert [m.user_id for m in repo.list_household_memberships("hh_santos")] == [
        "user_ana",
        "user_eri",
    ]
    assert [m.household_id for m in repo.list_user_memberships("user_ana")] == ["hh_santos"]
    assert repo.share_household("user_ana", "user_eri") == "hh_santos"
    assert repo.share_household("user_ana", "user_stranger") is None

    inv = HouseholdInvitation(
        invite_id="inv_01",
        household_id="hh_santos",
        invited_email_normalized="Guest@Example.com",
        invited_by_user_id="user_ana",
        role="member",
        status="pending",
    )
    repo.upsert_invitation(inv)
    assert len(repo.list_invitations_by_email("guest@example.com", status="pending")) == 1
    assert len(repo.list_pending_invitations_by_email("GUEST@EXAMPLE.COM")) == 1
    assert len(repo.list_household_invitations("hh_santos", status="pending")) == 1

    assert repo.delete_membership("hh_santos", "user_eri") is True
    assert repo.delete_membership("hh_santos", "user_eri") is False
    assert repo.share_household("user_ana", "user_eri") is None


def test_parity_5_categories_activities_null_date_tasks_and_weekly_reviews(
    repo: StrideRepository,
) -> None:
    cats, _ = repo.initialize_user_defaults("user_a")
    cat_work = cats[0]
    cat_arch = Category(
        category_id="cat_archived",
        user_id="user_a",
        name="Old Hobby",
        color="#888888",
        sort_order=99,
        archived=True,
    )
    repo.upsert_category("user_a", cat_arch)
    assert len(repo.list_categories("user_a", include_archived=False)) == 4
    assert len(repo.list_categories("user_a", include_archived=True)) == 5

    act1 = Activity(
        activity_id="act_gym",
        user_id="user_a",
        category_id=cat_work.category_id,
        title="Gym",
        kind="duration",
        daily_target=60,
        created_local_date="2026-11-10",
    )
    act_arch = Activity(
        activity_id="act_old",
        user_id="user_a",
        category_id=cat_work.category_id,
        title="Retired",
        kind="yes_no",
        created_local_date="2026-11-01",
        archived=True,
    )
    repo.upsert_activity("user_a", act1)
    repo.upsert_activity("user_a", act_arch)
    assert [a.activity_id for a in repo.list_activities("user_a")] == ["act_gym"]
    assert [a.activity_id for a in repo.list_activities("user_a", include_archived=True)] == [
        "act_old",
        "act_gym",
    ]

    # Dated and undated tasks sort deterministically without NoneType comparison errors
    t_undated = Task(
        task_id="tsk_undated",
        user_id="user_a",
        category_id=cat_work.category_id,
        title="Someday backlog",
        planned_date=None,
        due_date=None,
    )
    t_early = Task(
        task_id="tsk_early",
        user_id="user_a",
        category_id=cat_work.category_id,
        title="Morning task",
        planned_date="2026-11-22",
        due_date="2026-11-22",
        postponements=[
            PostponementRecord(
                from_date="2026-11-21",
                to_date="2026-11-22",
                reason_code="underestimated_time",
            )
        ],
    )
    t_late = Task(
        task_id="tsk_late",
        user_id="user_a",
        category_id=cat_work.category_id,
        title="Next week task",
        planned_date="2026-11-25",
        due_date="2026-11-26",
    )
    repo.upsert_task("user_a", t_undated)
    repo.upsert_task("user_a", t_late)
    repo.upsert_task("user_a", t_early)

    ordered = repo.list_tasks("user_a")
    assert [t.task_id for t in ordered] == ["tsk_early", "tsk_late", "tsk_undated"]
    assert ordered[0].postponements[0].reason_code == "underestimated_time"
    assert [
        t.task_id
        for t in repo.list_tasks("user_a", start_date="2026-11-22", end_date="2026-11-24")
    ] == ["tsk_early"]

    rev1 = WeeklyReview(
        review_id="rev_w1",
        user_id="user_a",
        week_start_date="2026-11-09",
        wins_note="Consistent workouts",
        created_at="2026-11-15T20:00:00Z",
    )
    rev2 = WeeklyReview(
        review_id="rev_w2",
        user_id="user_a",
        week_start_date="2026-11-16",
        wins_note="Zero slips",
        created_at="2026-11-22T20:00:00Z",
    )
    repo.upsert_weekly_review("user_a", rev1)
    repo.upsert_weekly_review("user_a", rev2)
    assert [r.review_id for r in repo.list_weekly_reviews("user_a")] == ["rev_w2", "rev_w1"]
    assert repo.get_weekly_review_by_week("user_a", "2026-11-16") == rev2


def test_parity_6_time_entry_idempotency_double_undo_and_randomized_rollup_invariant(
    repo: StrideRepository,
) -> None:
    cats_a, _ = repo.initialize_user_defaults("user_a")
    cats_b, _ = repo.initialize_user_defaults("user_b")
    cat_a0, cat_a1 = cats_a[0].category_id, cats_a[1].category_id
    cat_b0 = cats_b[0].category_id

    e1 = TimeEntry(
        entry_id="ent_1",
        user_id="user_a",
        category_id=cat_a0,
        minutes=30,
        local_date="2026-11-22",
        idempotency_key="offline/key:1..special",
        created_at="2026-11-22T10:00:00Z",
    )
    stored1, created1 = repo.record_time_entry("user_a", e1)
    assert created1 is True
    assert stored1.entry_id == "ent_1"

    # Re-submitting same idempotency_key for user_a deduplicates without changing rollup
    e1_dup = e1.model_copy(update={"entry_id": "ent_different", "minutes": 99})
    stored_dup, created_dup = repo.record_time_entry("user_a", e1_dup)
    assert created_dup is False
    assert stored_dup.entry_id == "ent_1"
    assert stored_dup.minutes == 30
    rollup = repo.get_daily_rollup("user_a", "2026-11-22", cat_a0)
    assert rollup is not None and rollup.logged_minutes == 30 and rollup.entry_count == 1

    # Same idempotency_key for user_b succeeds independently
    eb = TimeEntry(
        entry_id="ent_b1",
        user_id="user_b",
        category_id=cat_b0,
        minutes=45,
        local_date="2026-11-22",
        idempotency_key="offline/key:1..special",
        created_at="2026-11-22T10:05:00Z",
    )
    _, created_b = repo.record_time_entry("user_b", eb)
    assert created_b is True

    # First undo soft-voids entry and removes zeroed rollup; second undo is idempotent (False)
    undo1 = repo.mark_time_entry_undone("user_a", "ent_1", "2026-11-22T10:10:00Z")
    assert undo1 is not None and undo1[1] is True and undo1[0].undone_at == "2026-11-22T10:10:00Z"
    assert repo.get_daily_rollup("user_a", "2026-11-22", cat_a0) is None

    undo2 = repo.mark_time_entry_undone("user_a", "ent_1", "2026-11-22T10:15:00Z")
    assert undo2 is not None and undo2[1] is False

    # Randomized 40-operation log + undo sequence checking exact DailyRollup parity
    rng = random.Random(20261122)
    dates = ["2026-11-20", "2026-11-21", "2026-11-22"]
    cat_choices = [cat_a0, cat_a1]
    known_ids: list[str] = []

    for step in range(40):
        if known_ids and rng.random() < 0.35:
            target_eid = rng.choice(known_ids)
            repo.mark_time_entry_undone("user_a", target_eid, f"2026-11-22T12:{step:02d}:00Z")
        else:
            eid = f"ent_rand_{step}"
            idem = f"idem_rand_{step // 2 if rng.random() < 0.15 else step}"
            entry = TimeEntry(
                entry_id=eid,
                user_id="user_a",
                category_id=rng.choice(cat_choices),
                minutes=rng.choice([15, 25, 30, 45, 60]),
                local_date=rng.choice(dates),
                idempotency_key=idem,
                created_at=f"2026-11-22T11:{step:02d}:00Z",
            )
            stored, was_created = repo.record_time_entry("user_a", entry)
            if was_created:
                known_ids.append(stored.entry_id)

    active_entries = repo.list_time_entries("user_a", include_undone=False)
    rollups = {(r.local_date, r.category_id): r for r in repo.list_daily_rollups("user_a")}

    for d in dates:
        for cid in cat_choices:
            matching = [e for e in active_entries if e.local_date == d and e.category_id == cid]
            expected_mins = sum(e.minutes for e in matching)
            expected_cnt = len(matching)
            actual = rollups.get((d, cid))
            if expected_cnt == 0:
                assert actual is None
            else:
                assert actual is not None
                assert actual.logged_minutes == expected_mins
                assert actual.entry_count == expected_cnt


def test_parity_7_score_events_goals_metrics_measurements_requests_and_push(
    repo: StrideRepository,
) -> None:
    ev1 = ScoreEvent(
        event_id="pts_1",
        user_id="user_a",
        local_date="2026-11-22",
        points=30,
        reason="activity_minutes",
        source_entry_id="ent_1",
        created_at="2026-11-22T09:00:00Z",
    )
    ev2 = ScoreEvent(
        event_id="pts_2",
        user_id="user_a",
        local_date="2026-11-22",
        points=-10,
        reason="undo_reversal",
        source_entry_id="ent_1",
        created_at="2026-11-22T09:05:00Z",
    )
    repo.append_score_event("user_a", ev1)
    repo.append_score_event("user_a", ev2)
    with pytest.raises(ValueError):
        repo.append_score_event("user_a", ev1)
    assert repo.sum_score_points("user_a") == 20
    assert repo.sum_score_points("user_a", local_date="2026-11-22") == 20
    assert len(repo.list_score_events("user_a", source_entry_id="ent_1")) == 2

    g1 = Goal(goal_id="goal_1", user_id="user_a", title="Run 5K", target_date="2026-12-31")
    g_open = Goal(goal_id="goal_open", user_id="user_a", title="Lifelong mobility", target_date=None)
    repo.upsert_goal("user_a", g_open)
    repo.upsert_goal("user_a", g1)
    assert [g.goal_id for g in repo.list_goals("user_a")] == ["goal_1", "goal_open"]

    met = Metric(
        metric_id="met_weight",
        goal_id="goal_1",
        user_id="user_a",
        name="Weight",
        unit="kg",
        direction="decrease",
        baseline=74.0,
        target=68.0,
        cadence="weekly",
    )
    repo.upsert_metric("user_a", met)
    assert repo.get_metric("user_a", "met_weight") == met

    ms1 = Measurement(
        measurement_id="msr_1",
        metric_id="met_weight",
        goal_id="goal_1",
        user_id="user_a",
        value=72.5,
        local_date="2026-11-15",
        created_at="2026-11-15T08:00:00Z",
    )
    ms2 = Measurement(
        measurement_id="msr_2",
        metric_id="met_weight",
        goal_id="goal_1",
        user_id="user_a",
        value=71.2,
        local_date="2026-11-22",
        created_at="2026-11-22T08:00:00Z",
    )
    repo.add_measurement("user_a", ms2)
    repo.add_measurement("user_a", ms1)
    assert [m.value for m in repo.list_measurements("user_a", metric_id="met_weight")] == [
        72.5,
        71.2,
    ]

    req = TaskRequest(
        request_id="req_1",
        household_id="hh_1",
        sender_user_id="user_a",
        sender_name="Ana",
        recipient_user_id="user_b",
        title="Pick up groceries",
        estimated_minutes=30,
        suggested_date="2026-11-22",
    )
    repo.upsert_task_request(req)
    assert repo.get_task_request("req_1") == req
    assert len(repo.list_task_requests_for_sender("user_a")) == 1
    assert len(repo.list_task_requests_for_recipient("user_b")) == 1

    # PushSubscription deduplicates by (user_id, endpoint)
    sub1 = PushSubscription(
        subscription_id="sub_1",
        user_id="user_a",
        endpoint="https://push.example.com/dev/1",
        p256dh="key_p1",
        auth="auth_1",
        created_at="2026-11-22T08:00:00Z",
    )
    sub2 = PushSubscription(
        subscription_id="sub_2",
        user_id="user_a",
        endpoint="https://push.example.com/dev/1",
        p256dh="key_p2",
        auth="auth_2",
        created_at="2026-11-22T09:00:00Z",
    )
    repo.upsert_push_subscription("user_a", sub1)
    repo.upsert_push_subscription("user_a", sub2)
    subs = repo.list_push_subscriptions("user_a")
    assert len(subs) == 1 and subs[0].subscription_id == "sub_2" and subs[0].p256dh == "key_p2"
    assert repo.delete_push_subscription("user_a", "sub_2") is True
    assert repo.list_push_subscriptions("user_a") == []


def test_parity_8_cross_tenant_anti_idor_isolation(repo: StrideRepository) -> None:
    cats_a, _ = repo.initialize_user_defaults("user_a")
    cat_a = cats_a[0].category_id

    entry_a = TimeEntry(
        entry_id="ent_secret_a",
        user_id="user_a",
        category_id=cat_a,
        minutes=20,
        local_date="2026-11-22",
        idempotency_key="idem_a",
    )
    repo.record_time_entry("user_a", entry_a)

    # User B cannot read or undo User A's records
    assert repo.get_category("user_b", cat_a) is None
    assert repo.get_time_entry("user_b", "ent_secret_a") is None
    assert repo.mark_time_entry_undone("user_b", "ent_secret_a", "2026-11-22T12:00:00Z") is None

    # Attempting to write a user_a record under user_b's tenant context raises PermissionError
    with pytest.raises(PermissionError):
        repo.upsert_category("user_b", cats_a[0])
    with pytest.raises(PermissionError):
        repo.record_time_entry("user_b", entry_a)


def test_parity_9_export_masks_pii_and_delete_account_cascades_cleanly(
    repo: StrideRepository,
) -> None:
    ua = repo.upsert_user(
        User(user_id="user_a", email="ana@example.com", google_sub="sub_a", name="Ana")
    )
    ub = repo.upsert_user(
        User(user_id="user_b", email="eri@example.com", google_sub="sub_b", name="Eri")
    )
    cats_a, _ = repo.initialize_user_defaults(ua.user_id)
    cats_b, _ = repo.initialize_user_defaults(ub.user_id)

    repo.upsert_session(
        SessionRecord(
            session_hash=hashlib.sha256(b"sa").hexdigest(),
            user_id=ua.user_id,
            csrf_token="csrf_aaaa_12345678",
            created_at=100.0,
            expires_at=900.0,
        )
    )
    repo.record_time_entry(
        ua.user_id,
        TimeEntry(
            entry_id="ent_a1",
            user_id=ua.user_id,
            category_id=cats_a[0].category_id,
            minutes=25,
            local_date="2026-11-22",
            idempotency_key="k_a1",
        ),
    )
    repo.record_time_entry(
        ub.user_id,
        TimeEntry(
            entry_id="ent_b1",
            user_id=ub.user_id,
            category_id=cats_b[0].category_id,
            minutes=40,
            local_date="2026-11-22",
            idempotency_key="k_b1",
        ),
    )

    # Orphaned single-member household owned by user_a
    repo.upsert_household(Household(household_id="hh_solo", name="Solo", created_by_user_id="user_a"))
    repo.upsert_membership(Membership(household_id="hh_solo", user_id="user_a", role="admin"))
    repo.upsert_invitation(
        HouseholdInvitation(
            invite_id="inv_solo",
            household_id="hh_solo",
            invited_email_normalized="friend@example.com",
            invited_by_user_id="user_a",
        )
    )

    exported = repo.export_user_data("user_a")
    assert exported is not None
    for required_key in (
        "user",
        "categories",
        "budget",
        "activities",
        "tasks",
        "time_entries",
        "daily_rollups",
        "score_events",
        "goals",
        "metrics",
        "measurements",
    ):
        assert required_key in exported
    assert exported["user"]["email_masked"] == "a***@example.com"
    assert "email" not in exported["user"]
    assert "google_sub" not in exported["user"]

    # Delete user_a and confirm full cascading purge while user_b remains intact
    repo.delete_user_account("user_a")
    assert repo.get_user("user_a") is None
    assert repo.get_user_by_email("ana@example.com") is None
    assert repo.get_user_by_google_sub("sub_a") is None
    assert repo.export_user_data("user_a") is None
    assert repo.get_session(hashlib.sha256(b"sa").hexdigest()) is None
    assert repo.list_categories("user_a", include_archived=True) == []
    assert repo.list_time_entries("user_a", include_undone=True) == []
    assert repo.list_daily_rollups("user_a") == []
    assert repo.get_household("hh_solo") is None
    assert repo.get_invitation("inv_solo") is None

    # User B's data is completely untouched
    assert repo.get_user("user_b") is not None
    assert len(repo.list_time_entries("user_b")) == 1

    # Re-registering with Ana's deleted email and google_sub succeeds cleanly
    recreated = repo.upsert_user(
        User(user_id="user_a_v2", email="ana@example.com", google_sub="sub_a", name="Ana V2")
    )
    assert recreated.user_id == "user_a_v2"


@pytest.mark.parametrize(
    "reserved_id",
    ["____", "__a__", "__reserved__", "__id__", "  __reserved__  "],
)
def test_firestore_reserved_double_underscore_ids_rejected(reserved_id: str) -> None:
    with pytest.raises(ValueError):
        validate_safe_id(reserved_id)
    with pytest.raises(ValidationError):
        User(user_id=reserved_id, email="ana@example.com", name="Ana")
    fake_col = FakeFirestoreClient().collection("stride_test_users")
    with pytest.raises(ValueError):
        fake_col.document(reserved_id.strip())

    # Single/triple or one-sided double underscores remain valid in Firestore and SafeIdStr
    for allowed_id in ("___", "__prefix", "suffix__"):
        assert validate_safe_id(allowed_id) == allowed_id
        assert fake_col.document(allowed_id).id == allowed_id


@pytest.mark.parametrize(
    "bad_id",
    [
        "",
        ".",
        "..",
        "a..b",
        "a/b",
        "a/b/c",
        "../user_b/time_entries/ent_1",
        "ent_1/subcol/subdoc",
        "__reserved__",
        "____",
        " user_a ",
        "user_a\n",
        "a" * 65,
    ],
)
def test_parity_10_malformed_traversal_and_reserved_ids_never_diverge_or_raise(
    sqlite_repo: StrideRepository,
    firestore_repo: StrideRepository,
    bad_id: str,
) -> None:
    for r in (sqlite_repo, firestore_repo):
        r.upsert_user(User(user_id="user_a", email="a@example.com", name="Ana"))
        r.upsert_user(User(user_id="user_b", email="b@example.com", name="Beto"))
        cats_a, _ = r.initialize_user_defaults("user_a")
        cats_b, _ = r.initialize_user_defaults("user_b")
        r.upsert_household(
            Household(household_id="hh_1", name="Home", created_by_user_id="user_a")
        )
        r.upsert_membership(Membership(household_id="hh_1", user_id="user_a", role="admin"))
        r.record_time_entry(
            "user_a",
            TimeEntry(
                entry_id="ent_1",
                user_id="user_a",
                category_id=cats_a[0].category_id,
                minutes=25,
                local_date="2026-11-22",
                idempotency_key="idem_1",
            ),
        )
        r.record_time_entry(
            "user_b",
            TimeEntry(
                entry_id="ent_1",
                user_id="user_b",
                category_id=cats_b[0].category_id,
                minutes=40,
                local_date="2026-11-22",
                idempotency_key="idem_1",
            ),
        )

    cat_a0 = sqlite_repo.list_categories("user_a")[0].category_id
    call_table = [
        lambda r: r.get_user(bad_id),
        lambda r: r.get_session(bad_id),
        lambda r: r.touch_session(bad_id, 999.0),
        lambda r: r.delete_session(bad_id),
        lambda r: r.delete_user_sessions(bad_id),
        lambda r: r.get_household(bad_id),
        lambda r: r.get_membership(bad_id, "user_a"),
        lambda r: r.get_membership("hh_1", bad_id),
        lambda r: r.list_household_memberships(bad_id),
        lambda r: r.list_user_memberships(bad_id),
        lambda r: r.share_household(bad_id, "user_a"),
        lambda r: r.delete_membership(bad_id, "user_a"),
        lambda r: r.delete_membership("hh_1", bad_id),
        lambda r: r.get_invitation(bad_id),
        lambda r: r.list_household_invitations(bad_id),
        lambda r: r.get_category("user_a", bad_id),
        lambda r: r.get_category(bad_id, cat_a0),
        lambda r: r.list_categories(bad_id),
        lambda r: r.get_time_budget(bad_id),
        lambda r: r.get_activity("user_a", bad_id),
        lambda r: r.get_activity(bad_id, "act_1"),
        lambda r: r.list_activities(bad_id),
        lambda r: r.get_task("user_a", bad_id),
        lambda r: r.get_task(bad_id, "tsk_1"),
        lambda r: r.list_tasks(bad_id),
        lambda r: r.get_time_entry("user_a", bad_id),
        lambda r: r.get_time_entry(bad_id, "ent_1"),
        lambda r: r.get_time_entry_by_idempotency_key(bad_id, "idem_1"),
        lambda r: r.mark_time_entry_undone("user_a", bad_id, "2026-11-22T12:00:00Z"),
        lambda r: r.mark_time_entry_undone(bad_id, "ent_1", "2026-11-22T12:00:00Z"),
        lambda r: r.list_time_entries(bad_id),
        lambda r: r.get_daily_rollup(bad_id, "2026-11-22", cat_a0),
        lambda r: r.get_daily_rollup("user_a", bad_id, cat_a0),
        lambda r: r.get_daily_rollup("user_a", "2026-11-22", bad_id),
        lambda r: r.list_daily_rollups(bad_id),
        lambda r: r.get_weekly_review_by_week(bad_id, "2026-11-16"),
        lambda r: r.list_weekly_reviews(bad_id),
        lambda r: r.list_score_events(bad_id),
        lambda r: r.sum_score_points(bad_id),
        lambda r: r.get_goal("user_a", bad_id),
        lambda r: r.get_goal(bad_id, "goal_1"),
        lambda r: r.list_goals(bad_id),
        lambda r: r.get_metric("user_a", bad_id),
        lambda r: r.get_metric(bad_id, "met_1"),
        lambda r: r.list_metrics(bad_id),
        lambda r: r.list_measurements(bad_id),
        lambda r: r.get_task_request(bad_id),
        lambda r: r.list_task_requests_for_recipient(bad_id),
        lambda r: r.list_task_requests_for_sender(bad_id),
        lambda r: r.list_push_subscriptions(bad_id),
        lambda r: r.delete_push_subscription("user_a", bad_id),
        lambda r: r.delete_push_subscription(bad_id, "sub_1"),
        lambda r: r.export_user_data(bad_id),
        lambda r: r.delete_user_account(bad_id),
    ]
    for fn in call_table:
        assert fn(sqlite_repo) == fn(firestore_repo)

    # Confirm padded/malformed calls did not mutate or delete legitimate user_a or user_b data
    assert sqlite_repo.get_user("user_a") is not None
    assert firestore_repo.get_user("user_a") is not None
    assert len(firestore_repo.list_time_entries("user_a")) == 1
    assert len(firestore_repo.list_time_entries("user_b")) == 1


def test_parity_11_delete_user_account_deduplicates_self_addressed_task_requests(
    repo: StrideRepository,
) -> None:
    # Confirm FakeWriteBatch enforces unique paths per commit
    fake_db = FakeFirestoreClient()
    dup_ref = fake_db.collection("stride_test_task_requests").document("req_dup")
    batch = fake_db.batch()
    batch.delete(dup_ref)
    with pytest.raises(ValueError, match="twice in one commit"):
        batch.delete(dup_ref)

    repo.upsert_user(User(user_id="user_self", email="self@example.com", name="Self"))
    repo.upsert_household(
        Household(household_id="hh_self", name="Self Home", created_by_user_id="user_self")
    )
    repo.upsert_membership(
        Membership(household_id="hh_self", user_id="user_self", role="admin")
    )
    repo.upsert_task_request(
        TaskRequest(
            request_id="req_self_loop",
            household_id="hh_self",
            sender_user_id="user_self",
            sender_name="Self",
            recipient_user_id="user_self",
            title="Remind myself",
            estimated_minutes=15,
            suggested_date="2026-11-22",
        )
    )

    repo.delete_user_account("user_self")
    assert repo.get_user("user_self") is None
    assert repo.get_task_request("req_self_loop") is None
    assert repo.list_task_requests_for_recipient("user_self") == []
    assert repo.list_task_requests_for_sender("user_self") == []
