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
    CHEER_CODE_LABELS,
    Activity,
    Category,
    Checkpoint,
    CheckpointMetricSnapshot,
    DraftPhaseMetricTarget,
    FrequencyRule,
    Goal,
    GoalDraftHabit,
    GoalDraftMetric,
    GoalDraftPhase,
    GoalDraftPlan,
    GoalDraftTask,
    GoalPhase,
    HabitDaySummary,
    HabitMonthRollup,
    Household,
    HouseholdInvitation,
    IfThenPlan,
    LogEntryRequest,
    Measurement,
    MeasurementCreateRequest,
    Membership,
    Metric,
    MetricCreateRequest,
    OAuthPendingState,
    PartialSharingSettings,
    PhaseHabitOverride,
    PostponementRecord,
    PushSubscription,
    ScoreEvent,
    SessionRecord,
    SharingSettings,
    Task,
    TaskPostponeRequest,
    TaskRequest,
    TaskRequestDecideRequest,
    TimeEntry,
    User,
    UserSettingsUpdateRequest,
    WeeklyCapacityUpdateRequest,
    WeeklyReview,
    clamp_goal_draft_for_ai,
    validate_safe_id,
)
from stride.storage.base import StrideRepository
from stride.storage.firestore_repo import FirestoreRepository
from stride.storage.sqlite_repo import SQLiteRepository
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
    assert sharing.share_execution_summary is True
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

    # v2 domain entities Activity, Task, and TimeEntry accept optional category_id=None
    # while still rejecting malformed non-None category_id values.
    with pytest.raises(ValidationError):
        LogEntryRequest.model_validate({"minutes": 15, "idempotency_key": "k1"})
    act_no_cat = Activity.model_validate(
        {"user_id": "user_ana", "title": "Gym", "created_local_date": "2026-11-22"}
    )
    assert act_no_cat.category_id is None
    tsk_no_cat = Task.model_validate({"user_id": "user_ana", "title": "Tax prep"})
    assert tsk_no_cat.category_id is None
    ent_no_cat = TimeEntry.model_validate(
        {
            "user_id": "user_ana",
            "minutes": 20,
            "local_date": "2026-11-22",
            "idempotency_key": "k_no_cat",
        }
    )
    assert ent_no_cat.category_id is None
    for bad_cat in ("", "../evil", "__reserved__"):
        with pytest.raises(ValidationError):
            Activity(
                user_id="user_ana",
                category_id=bad_cat,
                title="Gym",
                created_local_date="2026-11-22",
            )
        with pytest.raises(ValidationError):
            Task(user_id="user_ana", category_id=bad_cat, title="Tax prep")
        with pytest.raises(ValidationError):
            TimeEntry(
                user_id="user_ana",
                category_id=bad_cat,
                minutes=10,
                local_date="2026-11-22",
                idempotency_key="k_bad_cat",
            )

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

    # Mandatory postpone / decline reason codes (accepting canonical snake_case & prose space aliases);
    # accept now allows optional category_id=None and optional goal_id in Stride v2.
    postpone = TaskPostponeRequest(to_date="2026-11-23", reason_code="avoiding discomfort")
    assert postpone.reason_code == "avoiding_discomfort"
    with pytest.raises(ValidationError):
        TaskPostponeRequest.model_validate({"to_date": "2026-11-23"})
    accept_no_cat = TaskRequestDecideRequest.model_validate({"decision": "accept"})
    assert accept_no_cat.category_id is None
    assert accept_no_cat.goal_id is None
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
    cats_a = repo.initialize_user_defaults("user_a")
    assert [c.name for c in cats_a] == [
        "Core work",
        "Housekeeping",
        "Self-improvement",
        "Other",
    ]
    assert [c.color for c in cats_a] == ["#2F66D0", "#E09B2D", "#6C9E78", "#D15F3B"]

    # Customizing category name is preserved on repeat initialize_user_defaults calls
    renamed = cats_a[0].model_copy(update={"name": "Deep Engineering"})
    repo.upsert_category("user_a", renamed)
    cats_a_again = repo.initialize_user_defaults("user_a")
    assert cats_a_again[0].name == "Deep Engineering"
    assert len(cats_a_again) == 4

    # User B gets deterministic category IDs distinct from User A
    cats_b = repo.initialize_user_defaults("user_b")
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
    cats = repo.initialize_user_defaults("user_a")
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
    cats_a = repo.initialize_user_defaults("user_a")
    cats_b = repo.initialize_user_defaults("user_b")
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
    cats_a = repo.initialize_user_defaults("user_a")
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
    cats_a = repo.initialize_user_defaults(ua.user_id)
    cats_b = repo.initialize_user_defaults(ub.user_id)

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
        "activities",
        "tasks",
        "time_entries",
        "daily_rollups",
        "habit_month_rollups",
        "score_events",
        "goals",
        "metrics",
        "measurements",
        "checkpoints",
    ):
        assert required_key in exported
    assert "budget" not in exported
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
        cats_a = r.initialize_user_defaults("user_a")
        cats_b = r.initialize_user_defaults("user_b")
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
        lambda r: r.get_habit_month_rollup(bad_id, "act_1", "2026-11"),
        lambda r: r.get_habit_month_rollup("user_a", bad_id, "2026-11"),
        lambda r: r.get_habit_month_rollup("user_a", "act_1", bad_id),
        lambda r: r.list_habit_month_rollups(bad_id),
        lambda r: r.get_checkpoint(bad_id, "chk_1"),
        lambda r: r.get_checkpoint("user_a", bad_id),
        lambda r: r.list_checkpoints(bad_id),
        lambda r: r.get_checkpoint_by_idempotency_key(bad_id, "idem_1"),
        lambda r: r.get_checkpoint_by_idempotency_key("user_a", bad_id),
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


def test_v2_domain_models_phases_frequency_metrics_draft_caps_and_sharing_alias() -> None:
    # 1. Goal phases: sorted chronologically, <= 8 phases, non-overlapping date ranges
    p2 = GoalPhase(
        phase_id="ph_2",
        title="Build",
        start_date="2026-12-01",
        end_date="2026-12-31",
        sort_order=2,
        metric_targets={"met_5k": 1500.0},
        habit_overrides=[PhaseHabitOverride(activity_id="act_run", daily_target=40)],
    )
    p1 = GoalPhase(
        phase_id="ph_1",
        title="Base",
        start_date="2026-11-01",
        end_date="2026-11-30",
        sort_order=1,
        metric_targets={"met_5k": 1650.0},
    )
    goal = Goal(
        goal_id="goal_5k",
        user_id="user_a",
        title="Run 5K under 22 minutes",
        start_date="2026-11-01",
        target_date="2026-12-31",
        color="#2f66d0",
        visibility="household",
        share_measurements_with_household=True,
        phases=[p2, p1],
        status="paused",
    )
    assert [p.phase_id for p in goal.phases] == ["ph_1", "ph_2"]
    assert goal.color == "#2F66D0"
    assert goal.status == "paused"

    # Overlapping phases rejected
    with pytest.raises(ValidationError, match="Overlapping"):
        Goal(
            goal_id="goal_overlap",
            user_id="user_a",
            title="Overlap",
            phases=[
                GoalPhase(phase_id="a", title="A", start_date="2026-11-01", end_date="2026-11-15"),
                GoalPhase(phase_id="b", title="B", start_date="2026-11-15", end_date="2026-11-30"),
            ],
        )

    # > 8 phases rejected
    with pytest.raises(ValidationError):
        Goal(
            goal_id="goal_too_many",
            user_id="user_a",
            title="Too many phases",
            phases=[
                GoalPhase(
                    phase_id=f"ph_{i}",
                    title=f"Phase {i}",
                    start_date=f"2026-0{i}-01",
                    end_date=f"2026-0{i}-20",
                )
                for i in range(1, 10)
            ],
        )

    # 2. FrequencyRule & Activity flexible scheduling across all 4 modes
    fr_fixed = FrequencyRule(
        effective_date="2026-11-01",
        schedule_mode="fixed_days",
        schedule_days=[4, 0, 2, 0],
        daily_target=30,
    )
    assert fr_fixed.schedule_days == [0, 2, 4]
    fr_tpw = FrequencyRule(
        effective_date="2026-11-15",
        schedule_mode="times_per_week",
        frequency_target=4,
        daily_target=40,
    )
    assert fr_tpw.frequency_target == 4
    fr_every = FrequencyRule(
        effective_date="2026-12-01",
        schedule_mode="every_n_days",
        frequency_target=3,
        daily_target=45,
    )
    assert fr_every.frequency_target == 3
    fr_tpm = FrequencyRule(
        effective_date="2027-01-01",
        schedule_mode="times_per_month",
        frequency_target=12,
        daily_target=30,
    )
    assert fr_tpm.frequency_target == 12

    for bad_rule in (
        {"effective_date": "2026-11-01", "schedule_mode": "fixed_days", "schedule_days": []},
        {"effective_date": "2026-11-01", "schedule_mode": "times_per_week", "frequency_target": 8},
        {"effective_date": "2026-11-01", "schedule_mode": "every_n_days", "frequency_target": 1},
        {"effective_date": "2026-11-01", "schedule_mode": "times_per_month", "frequency_target": 32},
    ):
        with pytest.raises(ValidationError):
            FrequencyRule.model_validate(bad_rule)

    act_flex = Activity(
        activity_id="act_flex",
        user_id="user_a",
        goal_id="goal_5k",
        title="Tempo run",
        kind="duration",
        daily_target=35,
        schedule_mode="times_per_week",
        frequency_target=3,
        frequency_history=[fr_tpm, fr_fixed],
        if_then_plans=[
            IfThenPlan(trigger="If it rains at 7am", action="Run on treadmill for 20m"),
        ],
        planned_week_days=[5, 1, 3],
        created_local_date="2026-11-01",
    )
    assert [r.effective_date for r in act_flex.frequency_history] == ["2026-11-01", "2027-01-01"]
    assert act_flex.planned_week_days == [1, 3, 5]
    with pytest.raises(ValidationError):
        Activity(
            user_id="user_a",
            title="Too many plans",
            created_local_date="2026-11-01",
            if_then_plans=[
                IfThenPlan(trigger=f"T{i}", action=f"A{i}") for i in range(4)
            ],
        )

    # 3. Metric 5 measure kinds (number, duration_sec decrease, ordinal, milestone, cumulative)
    m_dur = Metric(
        goal_id="goal_5k",
        user_id="user_a",
        name="5K time",
        unit="sec",
        measure_kind="duration_sec",
        direction="decrease",
        baseline=1800.0,
        target=1320.0,
    )
    assert m_dur.measure_kind == "duration_sec"
    m_ord = Metric(
        goal_id="goal_5k",
        user_id="user_a",
        name="Spanish level",
        unit="CEFR",
        measure_kind="ordinal",
        direction="increase",
        baseline=0.0,
        target=3.0,
        ordinal_labels=["A1", "A2", "B1", "B2"],
    )
    assert m_ord.ordinal_labels == ["A1", "A2", "B1", "B2"]
    with pytest.raises(ValidationError):
        Metric(
            goal_id="goal_5k",
            user_id="user_a",
            name="Bad ordinal",
            unit="level",
            measure_kind="ordinal",
            direction="increase",
            baseline=0.0,
            target=1.0,
            ordinal_labels=["OnlyOne"],
        )
    with pytest.raises(ValidationError):
        Metric(
            goal_id="goal_5k",
            user_id="user_a",
            name="Out of range ordinal",
            unit="level",
            measure_kind="ordinal",
            direction="increase",
            baseline=0.0,
            target=5.0,
            ordinal_labels=["A1", "A2", "B1"],
        )
    m_mile = Metric(
        goal_id="goal_5k",
        user_id="user_a",
        name="Ship v2",
        unit="%",
        measure_kind="milestone",
        direction="increase",
        baseline=0.0,
        target=100.0,
    )
    m_cum = Metric(
        goal_id="goal_5k",
        user_id="user_a",
        name="Total running hours",
        unit="hrs",
        measure_kind="cumulative",
        direction="increase",
        baseline=0.0,
        target=50.0,
        source_activity_ids=["act_flex", "act_flex"],
        cumulative_source_field="hours",
    )
    assert m_mile.measure_kind == "milestone"
    assert m_cum.source_activity_ids == ["act_flex"]

    # 4. GoalDraftPlan user caps + typed-list & dict metric_targets + AI clamp (A-13)
    phase_from_dict = GoalDraftPhase(
        title="Foundation",
        duration_weeks=4,
        metric_targets={"5K time": 1620.0},
    )
    assert phase_from_dict.metric_targets == [
        DraftPhaseMetricTarget(metric_name="5K time", target_value=1620.0)
    ]
    full_draft = GoalDraftPlan(
        title="Full User Plan",
        metrics=[
            GoalDraftMetric(name=f"M{i}", unit="u", direction="increase", baseline=0.0, target=10.0)
            for i in range(5)
        ],
        phases=[GoalDraftPhase(title=f"P{i}", duration_weeks=2) for i in range(8)],
        habits=[GoalDraftHabit(title=f"H{i}") for i in range(12)],
        tasks=[GoalDraftTask(title=f"T{i}") for i in range(15)],
    )
    ai_clamped = clamp_goal_draft_for_ai(full_draft)
    assert len(ai_clamped.metrics) == 3
    assert len(ai_clamped.phases) == 4
    assert len(ai_clamped.habits) == 6
    assert len(ai_clamped.tasks) == 8

    with pytest.raises(ValidationError):
        GoalDraftPlan(
            title="Too many metrics",
            metrics=[
                GoalDraftMetric(name=f"M{i}", unit="u", direction="increase", baseline=0.0, target=10.0)
                for i in range(6)
            ],
        )

    # 5. SharingSettings bidirectional alias (A-14)
    s_exec_false = SharingSettings(share_execution_summary=False)
    assert s_exec_false.share_execution_summary is False
    assert s_exec_false.share_plan_vs_actual is False

    s_legacy_false = SharingSettings(share_plan_vs_actual=False)
    assert s_legacy_false.share_plan_vs_actual is False
    assert s_legacy_false.share_execution_summary is False

    merged_exec = UserSettingsUpdateRequest(
        sharing=PartialSharingSettings(share_execution_summary=False)
    ).merge_into_sharing(SharingSettings())
    assert merged_exec.share_execution_summary is False
    assert merged_exec.share_plan_vs_actual is False

    merged_legacy = UserSettingsUpdateRequest(
        sharing=PartialSharingSettings(share_plan_vs_actual=True)
    ).merge_into_sharing(merged_exec)
    assert merged_legacy.share_execution_summary is True
    assert merged_legacy.share_plan_vs_actual is True

    # 6. User weekly_capacity_hours & public projection + new cheer codes
    user_cap = User(
        user_id="user_cap",
        email="cap@example.com",
        name="Cap",
        weekly_capacity_hours=20.0,
        drift_alert_threshold_pct=70,
        weekly_accountability_digest=False,
    )
    pub = user_cap.to_public()
    assert pub.weekly_capacity_hours == 20.0
    assert pub.drift_alert_threshold_pct == 70
    assert pub.weekly_accountability_digest is False
    assert WeeklyCapacityUpdateRequest(weekly_capacity_hours=None).weekly_capacity_hours is None
    for bad_cap in (0.5, 113.0):
        with pytest.raises(ValidationError):
            WeeklyCapacityUpdateRequest(weekly_capacity_hours=bad_cap)

    assert set(CHEER_CODE_LABELS) == {
        "streak",
        "consistency",
        "milestone",
        "keep_going",
        "checkin_nudge",
        "phase_milestone",
    }
    assert CHEER_CODE_LABELS["streak"] == "Cheering your streak!"
    assert CHEER_CODE_LABELS["consistency"] == "Cheering your consistency!"
    assert CHEER_CODE_LABELS["milestone"] == "Celebrating your milestone!"
    assert CHEER_CODE_LABELS["keep_going"] == "Keep going — one small rep counts!"
    assert "checkin_nudge" in CHEER_CODE_LABELS
    assert "phase_milestone" in CHEER_CODE_LABELS


def test_parity_12_optional_category_id_and_goal_id_filtering(
    repo: StrideRepository,
) -> None:
    cats = repo.initialize_user_defaults("user_a")
    cat0 = cats[0].category_id

    act_goal_only = Activity(
        activity_id="act_goal_only",
        user_id="user_a",
        category_id=None,
        goal_id="goal_1",
        title="Run 5K prep",
        kind="duration",
        daily_target=30,
        created_local_date="2026-11-10",
    )
    act_cat_and_goal = Activity(
        activity_id="act_both",
        user_id="user_a",
        category_id=cat0,
        goal_id="goal_2",
        title="Strength",
        kind="duration",
        daily_target=45,
        created_local_date="2026-11-11",
    )
    repo.upsert_activity("user_a", act_goal_only)
    repo.upsert_activity("user_a", act_cat_and_goal)

    fetched_act = repo.get_activity("user_a", "act_goal_only")
    assert fetched_act is not None and fetched_act.category_id is None and fetched_act.goal_id == "goal_1"
    assert [a.activity_id for a in repo.list_activities("user_a", goal_id="goal_1")] == [
        "act_goal_only"
    ]
    assert [a.activity_id for a in repo.list_activities("user_a", category_id=cat0)] == [
        "act_both"
    ]

    tsk_goal_only = Task(
        task_id="tsk_goal_only",
        user_id="user_a",
        category_id=None,
        goal_id="goal_1",
        phase_id="ph_1",
        phase_label="Base",
        title="Buy running shoes",
        planned_date="2026-11-22",
    )
    tsk_cat = Task(
        task_id="tsk_cat",
        user_id="user_a",
        category_id=cat0,
        goal_id="goal_2",
        title="Book gym induction",
        planned_date="2026-11-23",
    )
    repo.upsert_task("user_a", tsk_goal_only)
    repo.upsert_task("user_a", tsk_cat)

    fetched_tsk = repo.get_task("user_a", "tsk_goal_only")
    assert fetched_tsk is not None and fetched_tsk.category_id is None and fetched_tsk.phase_id == "ph_1"
    assert [t.task_id for t in repo.list_tasks("user_a", goal_id="goal_1")] == ["tsk_goal_only"]
    assert [t.task_id for t in repo.list_tasks("user_a", category_id=cat0)] == ["tsk_cat"]

    # Recording a TimeEntry with category_id=None preserves None, skips daily_rollups,
    # and populates habit_month_rollups cleanly.
    ent_no_cat = TimeEntry(
        entry_id="ent_nocat_1",
        user_id="user_a",
        activity_id="act_goal_only",
        category_id=None,
        minutes=30,
        local_date="2026-11-22",
        idempotency_key="idem_nocat_1",
        created_at="2026-11-22T08:00:00Z",
    )
    stored, created = repo.record_time_entry("user_a", ent_no_cat)
    assert created is True and stored.category_id is None
    assert repo.list_daily_rollups("user_a") == []
    hmr = repo.get_habit_month_rollup("user_a", "act_goal_only", "2026-11")
    assert hmr is not None and hmr.days["2026-11-22"].is_met is True
    assert hmr.days["2026-11-22"].logged_minutes == 30


def test_parity_13_habit_month_rollup_upgrade_then_undo_and_phase_override_exactness(
    repo: StrideRepository,
) -> None:
    # Goal with a phase overriding act_run daily_target to 45 during 2026-11-20..2026-11-30
    goal = Goal(
        goal_id="goal_run",
        user_id="user_a",
        title="5K",
        phases=[
            GoalPhase(
                phase_id="ph_peak",
                title="Peak",
                start_date="2026-11-20",
                end_date="2026-11-30",
                habit_overrides=[PhaseHabitOverride(activity_id="act_run", daily_target=45)],
            )
        ],
    )
    repo.upsert_goal("user_a", goal)

    # Duration habit: baseline daily_target=30, frequency_history changes to 40 on 2026-11-15
    act_run = Activity(
        activity_id="act_run",
        user_id="user_a",
        goal_id="goal_run",
        title="Run",
        kind="duration",
        daily_target=30,
        frequency_history=[
            FrequencyRule(effective_date="2026-11-15", schedule_mode="fixed_days", daily_target=40)
        ],
        created_local_date="2026-11-01",
    )
    act_yn = Activity(
        activity_id="act_yn",
        user_id="user_a",
        title="Stretch",
        kind="yes_no",
        created_local_date="2026-11-01",
    )
    act_avoid = Activity(
        activity_id="act_avoid",
        user_id="user_a",
        title="No soda",
        kind="avoid",
        created_local_date="2026-11-01",
    )
    for act in (act_run, act_yn, act_avoid):
        repo.upsert_activity("user_a", act)

    # 1. Duration upgrade-then-undo inside phase override (effective target = 45m)
    repo.record_time_entry(
        "user_a",
        TimeEntry(
            entry_id="e_min",
            user_id="user_a",
            activity_id="act_run",
            minutes=2,
            outcome="minimum",
            local_date="2026-11-22",
            idempotency_key="k_min",
            created_at="2026-11-22T07:00:00Z",
        ),
    )
    day = repo.get_habit_month_rollup("user_a", "act_run", "2026-11").days["2026-11-22"]  # type: ignore[union-attr]
    assert day.logged_minutes == 2 and day.has_minimum is True and day.is_met is False and day.entry_count == 1

    repo.record_time_entry(
        "user_a",
        TimeEntry(
            entry_id="e_mid",
            user_id="user_a",
            activity_id="act_run",
            minutes=30,
            outcome="logged",
            local_date="2026-11-22",
            idempotency_key="k_mid",
            created_at="2026-11-22T08:00:00Z",
        ),
    )
    day = repo.get_habit_month_rollup("user_a", "act_run", "2026-11").days["2026-11-22"]  # type: ignore[union-attr]
    assert day.logged_minutes == 32 and day.has_minimum is True and day.is_met is False and day.entry_count == 2

    repo.record_time_entry(
        "user_a",
        TimeEntry(
            entry_id="e_top",
            user_id="user_a",
            activity_id="act_run",
            minutes=15,
            outcome="logged",
            local_date="2026-11-22",
            idempotency_key="k_top",
            created_at="2026-11-22T09:00:00Z",
        ),
    )
    day = repo.get_habit_month_rollup("user_a", "act_run", "2026-11").days["2026-11-22"]  # type: ignore[union-attr]
    assert day.logged_minutes == 47 and day.has_minimum is True and day.is_met is True and day.entry_count == 3

    # Undo 15m -> drops below 45m phase override -> is_met flips back to False
    repo.mark_time_entry_undone("user_a", "e_top", "2026-11-22T09:30:00Z")
    day = repo.get_habit_month_rollup("user_a", "act_run", "2026-11").days["2026-11-22"]  # type: ignore[union-attr]
    assert day.logged_minutes == 32 and day.has_minimum is True and day.is_met is False and day.entry_count == 2

    # Undo 30m -> restores pure minimum state
    repo.mark_time_entry_undone("user_a", "e_mid", "2026-11-22T09:35:00Z")
    day = repo.get_habit_month_rollup("user_a", "act_run", "2026-11").days["2026-11-22"]  # type: ignore[union-attr]
    assert day.logged_minutes == 2 and day.has_minimum is True and day.is_met is False and day.entry_count == 1

    # Undo 2m -> deletes empty month rollup row/doc cleanly
    repo.mark_time_entry_undone("user_a", "e_min", "2026-11-22T09:40:00Z")
    assert repo.get_habit_month_rollup("user_a", "act_run", "2026-11") is None

    # 2. Frequency history effective-date target check (2026-11-10 -> 30m; 2026-11-16 -> 40m)
    repo.record_time_entry(
        "user_a",
        TimeEntry(
            entry_id="e_hist_early",
            user_id="user_a",
            activity_id="act_run",
            minutes=30,
            local_date="2026-11-10",
            idempotency_key="k_hist_early",
            created_at="2026-11-10T08:00:00Z",
        ),
    )
    repo.record_time_entry(
        "user_a",
        TimeEntry(
            entry_id="e_hist_mid",
            user_id="user_a",
            activity_id="act_run",
            minutes=35,
            local_date="2026-11-16",
            idempotency_key="k_hist_mid",
            created_at="2026-11-16T08:00:00Z",
        ),
    )
    hmr_run = repo.get_habit_month_rollup("user_a", "act_run", "2026-11")
    assert hmr_run is not None
    assert hmr_run.days["2026-11-10"].is_met is True
    assert hmr_run.days["2026-11-16"].is_met is False

    # 3. yes_no upgrade-then-undo exactness
    repo.record_time_entry(
        "user_a",
        TimeEntry(
            entry_id="e_yn_min",
            user_id="user_a",
            activity_id="act_yn",
            outcome="minimum",
            local_date="2026-10-20",
            idempotency_key="k_yn_min",
            created_at="2026-10-20T08:00:00Z",
        ),
    )
    repo.record_time_entry(
        "user_a",
        TimeEntry(
            entry_id="e_yn_done",
            user_id="user_a",
            activity_id="act_yn",
            outcome="done",
            local_date="2026-10-20",
            idempotency_key="k_yn_done",
            created_at="2026-10-20T09:00:00Z",
        ),
    )
    yn_day = repo.get_habit_month_rollup("user_a", "act_yn", "2026-10").days["2026-10-20"]  # type: ignore[union-attr]
    assert yn_day.has_done is True and yn_day.has_minimum is True and yn_day.is_met is True
    repo.mark_time_entry_undone("user_a", "e_yn_done", "2026-10-20T09:10:00Z")
    yn_day = repo.get_habit_month_rollup("user_a", "act_yn", "2026-10").days["2026-10-20"]  # type: ignore[union-attr]
    assert yn_day.has_done is False and yn_day.has_minimum is True and yn_day.is_met is False

    # 4. avoid kept + slip -> undo slip restores is_met=True
    repo.record_time_entry(
        "user_a",
        TimeEntry(
            entry_id="e_av_kept",
            user_id="user_a",
            activity_id="act_avoid",
            outcome="kept",
            local_date="2026-12-05",
            idempotency_key="k_av_kept",
            created_at="2026-12-05T08:00:00Z",
        ),
    )
    repo.record_time_entry(
        "user_a",
        TimeEntry(
            entry_id="e_av_slip",
            user_id="user_a",
            activity_id="act_avoid",
            outcome="slip",
            local_date="2026-12-05",
            idempotency_key="k_av_slip",
            created_at="2026-12-05T18:00:00Z",
        ),
    )
    av_day = repo.get_habit_month_rollup("user_a", "act_avoid", "2026-12").days["2026-12-05"]  # type: ignore[union-attr]
    assert av_day.has_kept is True and av_day.has_slip is True and av_day.is_met is False
    repo.mark_time_entry_undone("user_a", "e_av_slip", "2026-12-05T18:05:00Z")
    av_day = repo.get_habit_month_rollup("user_a", "act_avoid", "2026-12").days["2026-12-05"]  # type: ignore[union-attr]
    assert av_day.has_kept is True and av_day.has_slip is False and av_day.is_met is True

    # 5. list_habit_month_rollups range & activity filters + empty-days upsert delete
    all_rollups = repo.list_habit_month_rollups("user_a")
    assert [(r.year_month, r.activity_id) for r in all_rollups] == [
        ("2026-10", "act_yn"),
        ("2026-11", "act_run"),
        ("2026-12", "act_avoid"),
    ]
    assert [
        r.activity_id
        for r in repo.list_habit_month_rollups("user_a", start_ym="2026-11", end_ym="2026-11")
    ] == ["act_run"]
    assert [
        r.year_month for r in repo.list_habit_month_rollups("user_a", activity_id="act_avoid")
    ] == ["2026-12"]

    repo.upsert_habit_month_rollup(
        HabitMonthRollup(user_id="user_a", activity_id="act_avoid", year_month="2026-12", days={})
    )
    assert repo.get_habit_month_rollup("user_a", "act_avoid", "2026-12") is None


def test_parity_14_commit_objective_plan_atomicity_and_rollback(
    repo: StrideRepository,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    goal = Goal(
        goal_id="goal_plan_1",
        user_id="user_a",
        title="Launch Portfolio",
        start_date="2026-11-01",
        target_date="2026-12-31",
        phases=[
            GoalPhase(phase_id="ph_1", title="Design", start_date="2026-11-01", end_date="2026-11-30"),
            GoalPhase(phase_id="ph_2", title="Ship", start_date="2026-12-01", end_date="2026-12-31"),
        ],
    )
    metrics = [
        Metric(
            metric_id="met_p1",
            goal_id="goal_plan_1",
            user_id="user_a",
            name="Case studies published",
            unit="count",
            direction="increase",
            baseline=0.0,
            target=3.0,
        )
    ]
    activities = [
        Activity(
            activity_id="act_p1",
            user_id="user_a",
            goal_id="goal_plan_1",
            title="Write case study",
            kind="duration",
            daily_target=45,
            created_local_date="2026-11-01",
        )
    ]
    tasks = [
        Task(
            task_id="tsk_p1",
            user_id="user_a",
            goal_id="goal_plan_1",
            phase_id="ph_1",
            phase_label="Design",
            title="Pick domain name",
            planned_date="2026-11-05",
        )
    ]

    # Cross-tenant owner violation rejected before any writes
    with pytest.raises(PermissionError):
        repo.commit_objective_plan("user_b", goal, metrics, activities, tasks)
    assert repo.get_goal("user_a", "goal_plan_1") is None

    # Cap (> 15 tasks / > 33 writes) rejected before any writes
    too_many_tasks = [
        Task(task_id=f"tsk_cap_{i}", user_id="user_a", goal_id="goal_plan_1", title=f"T{i}")
        for i in range(35)
    ]
    with pytest.raises(ValueError, match="cannot exceed 15 tasks"):
        repo.commit_objective_plan("user_a", goal, metrics, activities, too_many_tasks)
    assert repo.get_goal("user_a", "goal_plan_1") is None

    # Inject genuine mid-commit failure AFTER goal/metrics/activities are written inside transaction/batch
    if isinstance(repo, SQLiteRepository):
        def _boom_sqlite(user_id: str, task: Task) -> None:
            raise RuntimeError("injected sqlite mid-commit failure")

        monkeypatch.setattr(repo, "_upsert_task_locked", _boom_sqlite)
    elif isinstance(repo, FirestoreRepository):
        orig_batch = repo._db.batch

        def _failing_batch():
            batch = orig_batch()
            orig_commit = batch.commit

            def _commit_with_tail_boom() -> None:
                def _tail_boom() -> None:
                    raise RuntimeError("injected firestore mid-commit failure")

                batch._ops.append(_tail_boom)  # type: ignore[attr-defined]
                orig_commit()

            batch.commit = _commit_with_tail_boom  # type: ignore[method-assign]
            return batch

        monkeypatch.setattr(repo._db, "batch", _failing_batch)

    with pytest.raises(RuntimeError, match="injected .* mid-commit failure"):
        repo.commit_objective_plan("user_a", goal, metrics, activities, tasks)

    # ZERO partial writes remain after rollback on BOTH SQLite and Firestore!
    assert repo.get_goal("user_a", "goal_plan_1") is None
    assert repo.list_metrics("user_a", goal_id="goal_plan_1") == []
    assert repo.list_activities("user_a", goal_id="goal_plan_1") == []
    assert repo.list_tasks("user_a", goal_id="goal_plan_1") == []

    # Undo monkeypatch and verify clean happy-path atomic commit
    monkeypatch.undo()
    g_out, m_out, a_out, t_out = repo.commit_objective_plan(
        "user_a", goal, metrics, activities, tasks
    )
    assert g_out.goal_id == "goal_plan_1"
    assert [m.metric_id for m in m_out] == ["met_p1"]
    assert [a.activity_id for a in a_out] == ["act_p1"]
    assert [t.task_id for t in t_out] == ["tsk_p1"]
    assert repo.get_goal("user_a", "goal_plan_1") == goal
    assert [m.metric_id for m in repo.list_metrics("user_a", goal_id="goal_plan_1")] == ["met_p1"]
    assert [a.activity_id for a in repo.list_activities("user_a", goal_id="goal_plan_1")] == ["act_p1"]
    assert [t.task_id for t in repo.list_tasks("user_a", goal_id="goal_plan_1")] == ["tsk_p1"]


def test_parity_15_commit_checkpoint_idempotency_ordering_and_rollback(
    repo: StrideRepository,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    goal = Goal(
        goal_id="goal_chk",
        user_id="user_a",
        title="Run 5K",
        start_date="2026-11-01",
        target_date="2026-12-31",
        next_checkpoint_date="2026-11-15",
    )
    met = Metric(
        metric_id="met_chk",
        goal_id="goal_chk",
        user_id="user_a",
        name="5K time",
        unit="sec",
        measure_kind="duration_sec",
        direction="decrease",
        baseline=1800.0,
        target=1320.0,
    )
    act = Activity(
        activity_id="act_chk",
        user_id="user_a",
        goal_id="goal_chk",
        title="Easy run",
        kind="duration",
        daily_target=30,
        created_local_date="2026-11-01",
    )
    repo.commit_objective_plan("user_a", goal, [met], [act], [])

    chk1 = Checkpoint(
        checkpoint_id="chk_1",
        goal_id="goal_chk",
        user_id="user_a",
        local_date="2026-11-15",
        window_start_date="2026-11-09",
        window_end_date="2026-11-15",
        idempotency_key="chk-idem-2026-11-15",
        planned_actions=4,
        completed_actions=3,
        minimum_rescued_actions=1,
        missed_actions=0,
        adherence_pct=93.75,
        verdict="working_on_track",
        metric_snapshots=[
            CheckpointMetricSnapshot(
                metric_id="met_chk",
                metric_name="5K time",
                measure_kind="duration_sec",
                unit="sec",
                recorded_value=1680.0,
                expected_value=1700.0,
                actual_progress_pct=25.0,
                expected_progress_pct=20.8,
                pace_delta_pct=4.2,
                projected_completion_date="2026-12-20",
            )
        ],
        reflection_note="Legs felt great",
        adjustments_applied=["keep_plan"],
        points_awarded=50,
        created_at="2026-11-15T19:00:00Z",
    )
    goal_after_1 = goal.model_copy(
        update={"last_checkpoint_date": "2026-11-15", "next_checkpoint_date": "2026-11-22"}
    )
    act_after_1 = act.model_copy(update={"daily_target": 35})
    ms1 = Measurement(
        measurement_id="msr_chk_1",
        metric_id="met_chk",
        goal_id="goal_chk",
        user_id="user_a",
        value=1680.0,
        local_date="2026-11-15",
        created_at="2026-11-15T19:00:00Z",
    )
    t1 = Task(
        task_id="tsk_chk_1",
        user_id="user_a",
        goal_id="goal_chk",
        title="Schedule gait check",
        planned_date="2026-11-18",
    )
    ev1 = ScoreEvent(
        event_id="pts_chk_1",
        user_id="user_a",
        local_date="2026-11-15",
        points=50,
        reason="checkpoint_complete",
        created_at="2026-11-15T19:00:00Z",
    )

    stored1, dedup1 = repo.commit_checkpoint(
        "user_a",
        chk1,
        updated_goal=goal_after_1,
        new_measurements=[ms1],
        updated_activities=[act_after_1],
        new_tasks=[t1],
        score_event=ev1,
    )
    assert dedup1 is False
    assert stored1 == chk1
    assert repo.get_checkpoint("user_a", "chk_1") == chk1
    assert repo.get_checkpoint_by_idempotency_key("user_a", "chk-idem-2026-11-15") == chk1
    assert repo.get_goal("user_a", "goal_chk").next_checkpoint_date == "2026-11-22"  # type: ignore[union-attr]
    assert repo.get_activity("user_a", "act_chk").daily_target == 35  # type: ignore[union-attr]
    assert len(repo.list_measurements("user_a", metric_id="met_chk")) == 1
    assert len(repo.list_tasks("user_a", goal_id="goal_chk")) == 1
    assert repo.sum_score_points("user_a") == 50

    # Replay same idempotency_key with different checkpoint_id & mutations -> deduplicated=True, ZERO duplicate writes!
    chk1_replay = chk1.model_copy(update={"checkpoint_id": "chk_1_dup", "points_awarded": 999})
    stored_replay, dedup_replay = repo.commit_checkpoint(
        "user_a",
        chk1_replay,
        updated_goal=goal.model_copy(update={"next_checkpoint_date": "2026-12-30"}),
        new_measurements=[
            ms1.model_copy(update={"measurement_id": "msr_chk_dup", "value": 1200.0})
        ],
        new_tasks=[Task(task_id="tsk_dup", user_id="user_a", goal_id="goal_chk", title="Dup")],
        score_event=ev1.model_copy(update={"event_id": "pts_chk_dup", "points": 999}),
    )
    assert dedup_replay is True
    assert stored_replay.checkpoint_id == "chk_1"
    assert repo.get_checkpoint("user_a", "chk_1_dup") is None
    assert repo.get_goal("user_a", "goal_chk").next_checkpoint_date == "2026-11-22"  # type: ignore[union-attr]
    assert len(repo.list_measurements("user_a", metric_id="met_chk")) == 1
    assert len(repo.list_tasks("user_a", goal_id="goal_chk")) == 1
    assert repo.sum_score_points("user_a") == 50

    # Rollback on duplicate score_event.event_id (fails late in commit after checkpoint/goal/task staged)
    chk_fail_dup = chk1.model_copy(
        update={
            "checkpoint_id": "chk_fail_dup",
            "local_date": "2026-11-22",
            "idempotency_key": "chk-idem-fail-dup",
            "created_at": "2026-11-22T19:00:00Z",
        }
    )
    with pytest.raises(ValueError, match="Duplicate ScoreEvent"):
        repo.commit_checkpoint(
            "user_a",
            chk_fail_dup,
            updated_goal=goal.model_copy(update={"next_checkpoint_date": "2026-11-29"}),
            new_tasks=[
                Task(task_id="tsk_should_rollback", user_id="user_a", goal_id="goal_chk", title="Ghost")
            ],
            score_event=ev1,  # duplicate event_id!
        )
    assert repo.get_checkpoint("user_a", "chk_fail_dup") is None
    assert repo.get_checkpoint_by_idempotency_key("user_a", "chk-idem-fail-dup") is None
    assert repo.get_goal("user_a", "goal_chk").next_checkpoint_date == "2026-11-22"  # type: ignore[union-attr]
    assert repo.get_task("user_a", "tsk_should_rollback") is None

    # Inject mid-commit runtime failure during commit_checkpoint -> full rollback on BOTH backends
    chk_fail_boom = chk_fail_dup.model_copy(
        update={"checkpoint_id": "chk_fail_boom", "idempotency_key": "chk-idem-fail-boom"}
    )
    if isinstance(repo, SQLiteRepository):
        def _boom_score(user_id: str, event: ScoreEvent) -> None:
            raise RuntimeError("injected sqlite checkpoint boom")

        monkeypatch.setattr(repo, "_insert_score_event_locked", _boom_score)
    elif isinstance(repo, FirestoreRepository):
        orig_batch = repo._db.batch

        def _failing_chk_batch():
            batch = orig_batch()
            orig_commit = batch.commit

            def _commit_boom() -> None:
                def _tail_boom() -> None:
                    raise RuntimeError("injected firestore checkpoint boom")

                batch._ops.append(_tail_boom)  # type: ignore[attr-defined]
                orig_commit()

            batch.commit = _commit_boom  # type: ignore[method-assign]
            return batch

        monkeypatch.setattr(repo._db, "batch", _failing_chk_batch)

    with pytest.raises(RuntimeError, match="injected .* checkpoint boom"):
        repo.commit_checkpoint(
            "user_a",
            chk_fail_boom,
            updated_goal=goal.model_copy(update={"next_checkpoint_date": "2026-12-01"}),
            new_tasks=[
                Task(task_id="tsk_boom_rollback", user_id="user_a", goal_id="goal_chk", title="Boom")
            ],
            score_event=ev1.model_copy(update={"event_id": "pts_chk_boom"}),
        )
    assert repo.get_checkpoint("user_a", "chk_fail_boom") is None
    assert repo.get_checkpoint_by_idempotency_key("user_a", "chk-idem-fail-boom") is None
    assert repo.get_goal("user_a", "goal_chk").next_checkpoint_date == "2026-11-22"  # type: ignore[union-attr]
    assert repo.get_task("user_a", "tsk_boom_rollback") is None
    monkeypatch.undo()

    # Second checkpoint on a later date + DESC ordering & goal_id filter check
    chk2 = chk1.model_copy(
        update={
            "checkpoint_id": "chk_2",
            "local_date": "2026-11-22",
            "window_start_date": "2026-11-16",
            "window_end_date": "2026-11-22",
            "idempotency_key": "chk-idem-2026-11-22",
            "created_at": "2026-11-22T19:00:00Z",
        }
    )
    chk_other_goal = chk1.model_copy(
        update={
            "checkpoint_id": "chk_other",
            "goal_id": "goal_other",
            "local_date": "2026-11-20",
            "idempotency_key": "chk-idem-other",
            "created_at": "2026-11-20T19:00:00Z",
        }
    )
    repo.commit_checkpoint("user_a", chk2)
    repo.commit_checkpoint("user_a", chk_other_goal)

    assert [c.checkpoint_id for c in repo.list_checkpoints("user_a")] == [
        "chk_2",
        "chk_other",
        "chk_1",
    ]
    assert [c.checkpoint_id for c in repo.list_checkpoints("user_a", goal_id="goal_chk")] == [
        "chk_2",
        "chk_1",
    ]


def test_parity_16_ai_draft_usage_durable_quota_and_reset(repo: StrideRepository) -> None:
    for expected in (1, 2, 3):
        usage, allowed = repo.increment_ai_draft_usage(
            "user_a", "2026-11-22", limit=3, updated_at=f"2026-11-22T10:0{expected}:00Z"
        )
        assert allowed is True
        assert usage.request_count == expected
        assert usage.local_date == "2026-11-22"

    # 4th call on same day rejected without incrementing
    blocked, allowed_4 = repo.increment_ai_draft_usage(
        "user_a", "2026-11-22", limit=3, updated_at="2026-11-22T10:04:00Z"
    )
    assert allowed_4 is False
    assert blocked.request_count == 3

    # Next local_date resets cleanly
    next_day, allowed_next = repo.increment_ai_draft_usage(
        "user_a", "2026-11-23", limit=3, updated_at="2026-11-23T08:00:00Z"
    )
    assert allowed_next is True
    assert next_day.request_count == 1

    # Tenant isolation: user_b has independent daily counter
    user_b_usage, allowed_b = repo.increment_ai_draft_usage(
        "user_b", "2026-11-22", limit=3, updated_at="2026-11-22T10:05:00Z"
    )
    assert allowed_b is True
    assert user_b_usage.request_count == 1

    # limit=0 rejects immediately without mutating
    zero_usage, allowed_zero = repo.increment_ai_draft_usage(
        "user_zero", "2026-11-22", limit=0, updated_at="2026-11-22T10:05:00Z"
    )
    assert allowed_zero is False
    assert zero_usage.request_count == 0


def test_parity_17_export_and_delete_account_include_v2_collections(
    repo: StrideRepository,
) -> None:
    repo.upsert_user(User(user_id="user_a", email="a@example.com", name="Ana"))
    repo.upsert_user(User(user_id="user_b", email="b@example.com", name="Beto"))

    for uid in ("user_a", "user_b"):
        repo.upsert_habit_month_rollup(
            HabitMonthRollup(
                user_id=uid,
                activity_id=f"act_{uid}",
                year_month="2026-11",
                days={
                    "2026-11-22": HabitDaySummary(
                        local_date="2026-11-22",
                        logged_minutes=30,
                        is_met=True,
                        entry_count=1,
                    )
                },
                updated_at="2026-11-22T12:00:00Z",
            )
        )
        repo.commit_checkpoint(
            uid,
            Checkpoint(
                checkpoint_id=f"chk_{uid}",
                goal_id=f"goal_{uid}",
                user_id=uid,
                local_date="2026-11-22",
                window_start_date="2026-11-16",
                window_end_date="2026-11-22",
                idempotency_key=f"idem_{uid}",
                created_at="2026-11-22T12:00:00Z",
            ),
        )
        repo.increment_ai_draft_usage(uid, "2026-11-22", limit=5, updated_at="2026-11-22T12:00:00Z")

    exported = repo.export_user_data("user_a")
    assert exported is not None
    assert len(exported["checkpoints"]) == 1
    assert exported["checkpoints"][0]["checkpoint_id"] == "chk_user_a"
    assert len(exported["habit_month_rollups"]) == 1
    assert exported["habit_month_rollups"][0]["activity_id"] == "act_user_a"

    # Delete user_a: all v2 tables/subcollections purged while user_b remains untouched
    repo.delete_user_account("user_a")
    assert repo.list_checkpoints("user_a") == []
    assert repo.get_checkpoint_by_idempotency_key("user_a", "idem_user_a") is None
    assert repo.list_habit_month_rollups("user_a") == []
    # Confirm ai_draft_usage was also purged for user_a (counter restarts at 1)
    fresh_usage, allowed = repo.increment_ai_draft_usage(
        "user_a", "2026-11-22", limit=5, updated_at="2026-11-22T13:00:00Z"
    )
    assert allowed is True and fresh_usage.request_count == 1

    # user_b untouched
    assert [c.checkpoint_id for c in repo.list_checkpoints("user_b")] == ["chk_user_b"]
    assert [r.activity_id for r in repo.list_habit_month_rollups("user_b")] == ["act_user_b"]


def test_fake_write_batch_500_op_cap_and_rollback_in_both_conftests() -> None:
    from e2e_tests.conftest import FakeFirestoreClient as E2EFakeFirestoreClient

    for client_cls in (FakeFirestoreClient, E2EFakeFirestoreClient):
        db = client_cls()
        col = db.collection("stride_test_items")
        col.document("existing").set({"val": "original"})

        # 1. 500-op cap enforcement with zero partial mutations
        over_batch = db.batch()
        for i in range(501):
            over_batch.set(col.document(f"doc_{i}"), {"idx": i})
        with pytest.raises(ValueError, match="500"):
            over_batch.commit()
        assert col.document("doc_0").get().exists is False
        assert col.document("existing").get().to_dict() == {"val": "original"}

        # 2. Mid-commit exception restores pre-commit store state completely
        rb_batch = db.batch()
        rb_batch.set(col.document("existing"), {"val": "mutated"})
        rb_batch.set(col.document("brand_new"), {"val": "new"})

        def _boom() -> None:
            raise RuntimeError("boom during batch commit")

        rb_batch._ops.append(_boom)  # type: ignore[attr-defined]
        with pytest.raises(RuntimeError, match="boom during batch commit"):
            rb_batch.commit()

        assert col.document("existing").get().to_dict() == {"val": "original"}
        assert col.document("brand_new").get().exists is False

