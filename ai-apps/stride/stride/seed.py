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
"""14-day local development household seed (`APP_ENV=development` and empty storage only)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from stride.clock import Clock
from stride.models import (
    Activity,
    Goal,
    Household,
    HouseholdCheer,
    HouseholdInvitation,
    Measurement,
    Membership,
    Metric,
    PostponementRecord,
    Task,
    TaskRequest,
    TimeEntry,
    TimeEntryOutcomeType,
    User,
)
from stride.services import scoring_service
from stride.services.consistency_service import (
    is_activity_due_on_date,
    next_monotonic_id,
)
from stride.storage.base import StrideRepository, deterministic_household_cheer_id


def _category_lookup(repo: StrideRepository, user_id: str) -> dict[str, str]:
    cats, _budget = repo.initialize_user_defaults(user_id)
    return {c.name: c.category_id for c in cats}


def _seed_entry_and_points(
    *,
    repo: StrideRepository,
    user: User,
    activity: Activity,
    local_date: str,
    minutes: int,
    outcome: TimeEntryOutcomeType,
    idempotency_key: str,
    now_iso: str,
) -> None:
    entry = TimeEntry(
        entry_id=next_monotonic_id("ent"),
        user_id=user.user_id,
        activity_id=activity.activity_id,
        category_id=activity.category_id,
        minutes=minutes,
        count_value=0,
        outcome=outcome,
        local_date=local_date,
        logged_late=False,
        source="seed",
        idempotency_key=idempotency_key,
        created_at=now_iso,
    )
    stored, created = repo.record_time_entry(user.user_id, entry)
    if created:
        scoring_service.award_points_for_entry(
            repo,
            user,
            stored,
            activity,
            eligible_for_points=True,
            now_iso=now_iso,
        )


def seed_development_data(
    repo: StrideRepository,
    clock: Clock,
    *,
    app_env: str | None = None,
) -> dict[str, Any]:
    """Seeds two sample personas (`user_ana`, `user_eri`) and 14 days of household data when empty."""
    if app_env is not None and app_env.strip().lower() != "development":
        return {"seeded": False, "reason": "non_development_env"}
    if repo.count_users() != 0:
        return {"seeded": False, "reason": "non_empty_storage"}

    now_iso = clock.now_utc_iso()
    ana = repo.upsert_user(
        User(
            user_id="user_ana",
            email="ana@example.com",
            name="Ana",
            timezone="America/Los_Angeles",
            tone="balanced",
            created_at=now_iso,
        )
    )
    eri = repo.upsert_user(
        User(
            user_id="user_eri",
            email="eri@example.com",
            name="Eri",
            timezone="America/Los_Angeles",
            tone="supportive",
            created_at=now_iso,
        )
    )

    ana_cats = _category_lookup(repo, ana.user_id)
    eri_cats = _category_lookup(repo, eri.user_id)

    household = repo.upsert_household(
        Household(
            household_id="hh_casa_santos",
            name="Casa Santos",
            created_by_user_id=ana.user_id,
            created_at=now_iso,
        )
    )
    repo.upsert_membership(
        Membership(
            household_id=household.household_id,
            user_id=ana.user_id,
            role="admin",
            joined_at=now_iso,
        )
    )
    repo.upsert_membership(
        Membership(
            household_id=household.household_id,
            user_id=eri.user_id,
            role="member",
            joined_at=now_iso,
        )
    )
    repo.upsert_invitation(
        HouseholdInvitation(
            invite_id="inv_seed_eri",
            household_id=household.household_id,
            invited_email_normalized="eri@example.com",
            role="member",
            invited_by_user_id=ana.user_id,
            status="accepted",
            created_at=now_iso,
        )
    )

    today_date = clock.today_local_date(ana.timezone)
    today_iso = today_date.isoformat()
    start_date = today_date - timedelta(days=13)
    start_iso = start_date.isoformat()

    ana_deep_work = repo.upsert_activity(
        ana.user_id,
        Activity(
            activity_id="act_ana_deep_work",
            user_id=ana.user_id,
            category_id=ana_cats["Core work"],
            title="Deep work",
            kind="duration",
            daily_target=180,
            schedule_days=[0, 1, 2, 3, 4],
            quick_increments=[30, 60, 90],
            minimum_version="15-min single focus sprint",
            identity_label="Focused builder",
            cue_time="08:30",
            cue_location="Desk with phone in another room",
            stack_after_text="After pouring morning espresso",
            reward_bundle="Specialty pour-over coffee playlist",
            created_local_date=start_iso,
            created_at=now_iso,
        ),
    )
    ana_gym = repo.upsert_activity(
        ana.user_id,
        Activity(
            activity_id="act_ana_gym",
            user_id=ana.user_id,
            category_id=ana_cats["Self-improvement"],
            title="Gym",
            kind="duration",
            daily_target=60,
            schedule_days=[0, 1, 2, 3, 4, 5],
            quick_increments=[15, 30, 60],
            minimum_version="10-min mobility + air squats",
            cue_time="17:30",
            cue_location="Neighborhood gym",
            stack_after_activity_id="act_ana_deep_work",
            reward_bundle="Favorite podcast during warm-up",
            created_local_date=start_iso,
            created_at=now_iso,
        ),
    )
    ana_home = repo.upsert_activity(
        ana.user_id,
        Activity(
            activity_id="act_ana_home_reset",
            user_id=ana.user_id,
            category_id=ana_cats["Housekeeping"],
            title="Evening home reset",
            kind="duration",
            daily_target=45,
            schedule_days=[0, 1, 2, 3, 4, 5, 6],
            quick_increments=[15, 30, 45],
            minimum_version="2-min counter clear",
            identity_label="Calm space keeper",
            cue_time="20:30",
            cue_location="Kitchen & living room",
            stack_after_text="After clearing dinner plates",
            reward_bundle="Herbal tea & 10 min reading",
            created_local_date=start_iso,
            created_at=now_iso,
        ),
    )
    ana_no_sugar = repo.upsert_activity(
        ana.user_id,
        Activity(
            activity_id="act_ana_no_sugar",
            user_id=ana.user_id,
            category_id=ana_cats["Self-improvement"],
            title="No refined sugar",
            kind="avoid",
            daily_target=1,
            schedule_days=[0, 1, 2, 3, 4, 5, 6],
            friction_plan="Keep sweets off the counter; swap dessert cravings for sparkling water with lime",
            created_local_date=start_iso,
            created_at=now_iso,
        ),
    )

    eri_focus = repo.upsert_activity(
        eri.user_id,
        Activity(
            activity_id="act_eri_arch_focus",
            user_id=eri.user_id,
            category_id=eri_cats["Core work"],
            title="Architecture focus",
            kind="duration",
            daily_target=180,
            schedule_days=[0, 1, 2, 3, 4],
            quick_increments=[30, 60, 90],
            minimum_version="15-min design review",
            identity_label="Systems architect",
            cue_time="09:00",
            cue_location="Home office",
            stack_after_activity_id="act_eri_morning_run",
            created_local_date=start_iso,
            created_at=now_iso,
        ),
    )
    eri_run = repo.upsert_activity(
        eri.user_id,
        Activity(
            activity_id="act_eri_morning_run",
            user_id=eri.user_id,
            category_id=eri_cats["Self-improvement"],
            title="Morning run",
            kind="duration",
            daily_target=45,
            schedule_days=[0, 1, 2, 3, 4, 5],
            quick_increments=[15, 30, 45],
            minimum_version="2-min brisk walk",
            cue_time="07:00",
            cue_location="Park loop",
            reward_bundle="Upbeat running mix",
            created_local_date=start_iso,
            created_at=now_iso,
        ),
    )
    eri_kitchen = repo.upsert_activity(
        eri.user_id,
        Activity(
            activity_id="act_eri_kitchen_reset",
            user_id=eri.user_id,
            category_id=eri_cats["Housekeeping"],
            title="Kitchen reset",
            kind="duration",
            daily_target=30,
            schedule_days=[0, 1, 2, 3, 4, 5, 6],
            quick_increments=[15, 30],
            minimum_version="2-min sink clear",
            cue_time="20:00",
            cue_location="Kitchen sink",
            stack_after_text="After dinner cleanup",
            created_local_date=start_iso,
            created_at=now_iso,
        ),
    )

    # Seed 14-day ledger-consistent TimeEntry + ScoreEvent history (day -13 .. day 0)
    for offset in range(13, -1, -1):
        day = today_date - timedelta(days=offset)
        day_iso = day.isoformat()

        if is_activity_due_on_date(ana_deep_work, day):
            dw_mins = 120 if offset == 0 else (180 if offset % 4 != 0 else 150)
            _seed_entry_and_points(
                repo=repo,
                user=ana,
                activity=ana_deep_work,
                local_date=day_iso,
                minutes=dw_mins,
                outcome="logged",
                idempotency_key=f"seed-ana-dw-{day_iso}",
                now_iso=now_iso,
            )
        if is_activity_due_on_date(ana_gym, day) and offset % 5 != 3:
            gym_mins = 45 if offset == 0 else 60
            _seed_entry_and_points(
                repo=repo,
                user=ana,
                activity=ana_gym,
                local_date=day_iso,
                minutes=gym_mins,
                outcome="logged",
                idempotency_key=f"seed-ana-gym-{day_iso}",
                now_iso=now_iso,
            )
        if is_activity_due_on_date(ana_home, day):
            home_mins = 30 if offset == 0 else 45
            _seed_entry_and_points(
                repo=repo,
                user=ana,
                activity=ana_home,
                local_date=day_iso,
                minutes=home_mins,
                outcome="logged",
                idempotency_key=f"seed-ana-home-{day_iso}",
                now_iso=now_iso,
            )
        if offset > 0:
            _seed_entry_and_points(
                repo=repo,
                user=ana,
                activity=ana_no_sugar,
                local_date=day_iso,
                minutes=0,
                outcome="kept",
                idempotency_key=f"seed-ana-sugar-{day_iso}",
                now_iso=now_iso,
            )

        if is_activity_due_on_date(eri_focus, day):
            ef_mins = 120 if offset == 0 else 180
            _seed_entry_and_points(
                repo=repo,
                user=eri,
                activity=eri_focus,
                local_date=day_iso,
                minutes=ef_mins,
                outcome="logged",
                idempotency_key=f"seed-eri-focus-{day_iso}",
                now_iso=now_iso,
            )
        if is_activity_due_on_date(eri_run, day) and offset % 4 != 2:
            _seed_entry_and_points(
                repo=repo,
                user=eri,
                activity=eri_run,
                local_date=day_iso,
                minutes=45,
                outcome="logged",
                idempotency_key=f"seed-eri-run-{day_iso}",
                now_iso=now_iso,
            )
        if is_activity_due_on_date(eri_kitchen, day):
            _seed_entry_and_points(
                repo=repo,
                user=eri,
                activity=eri_kitchen,
                local_date=day_iso,
                minutes=30,
                outcome="logged",
                idempotency_key=f"seed-eri-kitchen-{day_iso}",
                now_iso=now_iso,
            )

    # Goals, Metrics & Measurements for both personas
    target_90d = (today_date + timedelta(days=90)).isoformat()
    ana_goal = repo.upsert_goal(
        ana.user_id,
        Goal(
            goal_id="goal_ana_strong",
            user_id=ana.user_id,
            title="Strong & Energized",
            why="Keep high daily energy for work and family hikes",
            identity_statement="I am someone who protects daily energy and moves consistently",
            target_date=target_90d,
            linked_activity_ids=[ana_gym.activity_id, ana_no_sugar.activity_id],
            status="active",
            created_at=now_iso,
        ),
    )
    ana_metric = repo.upsert_metric(
        ana.user_id,
        Metric(
            metric_id="met_ana_weight",
            goal_id=ana_goal.goal_id,
            user_id=ana.user_id,
            name="Body weight",
            unit="kg",
            direction="decrease",
            baseline=74.0,
            target=68.0,
            min_valid=30.0,
            max_valid=250.0,
            cadence="weekly",
            created_at=now_iso,
        ),
    )
    for back_days, weight_val in ((13, 74.0), (6, 72.4), (1, 71.2)):
        repo.add_measurement(
            ana.user_id,
            Measurement(
                measurement_id=next_monotonic_id("msr"),
                metric_id=ana_metric.metric_id,
                goal_id=ana_goal.goal_id,
                user_id=ana.user_id,
                value=weight_val,
                local_date=(today_date - timedelta(days=back_days)).isoformat(),
                note="Morning check-in",
                created_at=now_iso,
            ),
        )

    eri_goal = repo.upsert_goal(
        eri.user_id,
        Goal(
            goal_id="goal_eri_10k",
            user_id=eri.user_id,
            title="10K Endurance Base",
            why="Build steady aerobic base without burnout",
            identity_statement="I am a steady runner who never misses two workouts in a row",
            target_date=target_90d,
            linked_activity_ids=[eri_run.activity_id],
            status="active",
            created_at=now_iso,
        ),
    )
    eri_metric = repo.upsert_metric(
        eri.user_id,
        Metric(
            metric_id="met_eri_5k",
            goal_id=eri_goal.goal_id,
            user_id=eri.user_id,
            name="5K time",
            unit="min",
            direction="decrease",
            baseline=28.0,
            target=24.0,
            min_valid=10.0,
            max_valid=90.0,
            cadence="every_two_weeks",
            created_at=now_iso,
        ),
    )
    for back_days, run_val in ((13, 28.0), (1, 26.2)):
        repo.add_measurement(
            eri.user_id,
            Measurement(
                measurement_id=next_monotonic_id("msr"),
                metric_id=eri_metric.metric_id,
                goal_id=eri_goal.goal_id,
                user_id=eri.user_id,
                value=run_val,
                local_date=(today_date - timedelta(days=back_days)).isoformat(),
                note="Track time trial",
                created_at=now_iso,
            ),
        )

    # Daily hard task (carried over once) + bidirectional household TaskRequests
    yesterday_iso = (today_date - timedelta(days=1)).isoformat()
    repo.upsert_task(
        ana.user_id,
        Task(
            task_id="tsk_ana_hard_tax_docs",
            user_id=ana.user_id,
            category_id=ana_cats["Core work"],
            title="Finalize quarterly budget spreadsheet",
            notes="Start with 10-minute focus timer",
            due_date=today_iso,
            planned_date=today_iso,
            estimated_minutes=45,
            status="todo",
            carry_over_count=1,
            is_hard_task=True,
            postponements=[
                PostponementRecord(
                    postponed_at=now_iso,
                    from_date=yesterday_iso,
                    to_date=today_iso,
                    reason_code="avoiding_discomfort",
                )
            ],
            created_at=now_iso,
        ),
    )

    repo.upsert_task_request(
        TaskRequest(
            request_id="req_seed_dentist",
            household_id=household.household_id,
            sender_user_id=eri.user_id,
            sender_name=eri.name,
            recipient_user_id=ana.user_id,
            title="Book Saturday dentist checkup",
            notes="Morning slot preferred",
            estimated_minutes=20,
            suggested_category_id=ana_cats["Other"],
            suggested_date=today_iso,
            status="pending",
            created_at=now_iso,
        )
    )

    eri_spawned_task = repo.upsert_task(
        eri.user_id,
        Task(
            task_id="tsk_eri_farmers_market",
            user_id=eri.user_id,
            category_id=eri_cats["Housekeeping"],
            title="Pick up farmers market produce",
            notes="Avocados, greens, and berries",
            due_date=today_iso,
            planned_date=today_iso,
            estimated_minutes=30,
            sender_user_id=ana.user_id,
            sender_name=ana.name,
            source_request_id="req_seed_produce",
            status="todo",
            created_at=now_iso,
        ),
    )
    repo.upsert_task_request(
        TaskRequest(
            request_id="req_seed_produce",
            household_id=household.household_id,
            sender_user_id=ana.user_id,
            sender_name=ana.name,
            recipient_user_id=eri.user_id,
            title="Pick up farmers market produce",
            notes="Avocados, greens, and berries",
            estimated_minutes=30,
            suggested_category_id=eri_cats["Housekeeping"],
            suggested_date=today_iso,
            status="accepted",
            spawned_task_id=eri_spawned_task.task_id,
            created_at=now_iso,
            decided_at=now_iso,
        )
    )

    repo.record_household_cheer(
        HouseholdCheer(
            cheer_id=deterministic_household_cheer_id(
                household.household_id,
                eri.user_id,
                ana.user_id,
                today_iso,
            ),
            household_id=household.household_id,
            sender_user_id=eri.user_id,
            sender_display_name=eri.name,
            recipient_user_id=ana.user_id,
            recipient_display_name=ana.name,
            cheer_code="streak",
            local_date=today_iso,
            created_at=clock.timestamp(),
        )
    )

    return {
        "seeded": True,
        "household_id": household.household_id,
        "users": [ana.user_id, eri.user_id],
    }
