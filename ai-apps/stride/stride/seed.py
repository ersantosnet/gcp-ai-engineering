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
    Checkpoint,
    CheckpointMetricSnapshot,
    Goal,
    GoalPhase,
    Household,
    HouseholdCheer,
    HouseholdInvitation,
    IfThenPlan,
    Measurement,
    Membership,
    Metric,
    PhaseHabitOverride,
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
    cats = repo.initialize_user_defaults(user_id)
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
    """Seeds two sample personas (`user_ana`, `user_eri`) and 14 days of v2 objective data."""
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
            weekly_capacity_hours=15.0,
            drift_alert_threshold_pct=60,
            weekly_accountability_digest=True,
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
            weekly_capacity_hours=16.0,
            drift_alert_threshold_pct=60,
            weekly_accountability_digest=True,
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

    # ------------------------------------------------------------------
    # 1. Goals & Phased Plans (created BEFORE TimeEntries for rollups)
    # ------------------------------------------------------------------

    # Ana Goal 1 (Private): Lose 6 kg — on track, due checkpoint today
    ana_weight_goal = repo.upsert_goal(
        ana.user_id,
        Goal(
            goal_id="goal_ana_weight",
            user_id=ana.user_id,
            title="Lose 6 kg",
            why="Protect daily energy, stamina, and comfortable weekend hikes",
            identity_statement="I am someone who moves daily and fuels my body intentionally",
            start_date=start_iso,
            target_date=(today_date + timedelta(days=84)).isoformat(),
            category_id=ana_cats["Self-improvement"],
            color="#059669",
            blueprint_id="weight_loss",
            visibility="private",
            share_measurements_with_household=False,
            phases=[
                GoalPhase(
                    phase_id="phs_ana_wt1",
                    title="Foundation",
                    start_date=start_iso,
                    end_date=(today_date + timedelta(days=27)).isoformat(),
                    sort_order=0,
                    metric_targets={"met_ana_weight": 71.5},
                    habit_overrides=[
                        PhaseHabitOverride(activity_id="act_ana_walk", daily_target=35)
                    ],
                ),
                GoalPhase(
                    phase_id="phs_ana_wt2",
                    title="Steady Cut",
                    start_date=(today_date + timedelta(days=28)).isoformat(),
                    end_date=(today_date + timedelta(days=84)).isoformat(),
                    sort_order=1,
                    metric_targets={"met_ana_weight": 68.0},
                    habit_overrides=[
                        PhaseHabitOverride(activity_id="act_ana_walk", daily_target=45)
                    ],
                ),
            ],
            checkpoint_cadence="weekly",
            checkpoint_interval_days=7,
            checkpoint_weekday=today_date.weekday(),
            next_checkpoint_date=today_iso,
            expected_lag_days=14,
            linked_activity_ids=["act_ana_walk", "act_ana_no_sugar"],
            status="active",
            created_at=now_iso,
        ),
    )

    # Ana Goal 2 (Household, measurements hidden): Conversational Spanish B1 — execution_gap + drift alert
    ana_spanish_goal = repo.upsert_goal(
        ana.user_id,
        Goal(
            goal_id="goal_ana_spanish",
            user_id=ana.user_id,
            title="Conversational Spanish B1",
            why="Hold natural 30-minute conversations on family trips without switching to English",
            identity_statement="I am a daily Spanish speaker who shows up even for 5 minutes",
            start_date=start_iso,
            target_date=(today_date + timedelta(days=90)).isoformat(),
            category_id=ana_cats["Self-improvement"],
            color="#0284c7",
            blueprint_id="new_language",
            visibility="household",
            share_measurements_with_household=False,
            phases=[
                GoalPhase(
                    phase_id="phs_ana_es1",
                    title="A1-A2 Core",
                    start_date=start_iso,
                    end_date=(today_date + timedelta(days=41)).isoformat(),
                    sort_order=0,
                    metric_targets={"met_ana_cefr": 1.0},
                    habit_overrides=[
                        PhaseHabitOverride(activity_id="act_ana_spanish", daily_target=25)
                    ],
                ),
                GoalPhase(
                    phase_id="phs_ana_es2",
                    title="B1 Fluency",
                    start_date=(today_date + timedelta(days=42)).isoformat(),
                    end_date=(today_date + timedelta(days=90)).isoformat(),
                    sort_order=1,
                    metric_targets={"met_ana_cefr": 2.0},
                    habit_overrides=[
                        PhaseHabitOverride(activity_id="act_ana_spanish", daily_target=35)
                    ],
                ),
            ],
            checkpoint_cadence="weekly",
            checkpoint_interval_days=7,
            checkpoint_weekday=6,
            next_checkpoint_date=(today_date + timedelta(days=5)).isoformat(),
            expected_lag_days=14,
            linked_activity_ids=["act_ana_spanish"],
            status="active",
            created_at=now_iso,
        ),
    )

    # Eri Goal 1 (Household + measurements shared): Run Half-Marathon — 4 phases with Taper dip
    eri_marathon_goal = repo.upsert_goal(
        eri.user_id,
        Goal(
            goal_id="goal_eri_marathon",
            user_id=eri.user_id,
            title="Run Half-Marathon",
            why="Finish 21.1 km feeling strong and steady without overuse injuries",
            identity_statement="I am a consistent endurance runner who respects recovery and taper",
            start_date=start_iso,
            target_date=(today_date + timedelta(days=98)).isoformat(),
            category_id=eri_cats["Self-improvement"],
            color="#ea580c",
            blueprint_id="run_marathon",
            visibility="household",
            share_measurements_with_household=True,
            phases=[
                GoalPhase(
                    phase_id="phs_eri_hm1",
                    title="Base",
                    start_date=start_iso,
                    end_date=(today_date + timedelta(days=20)).isoformat(),
                    sort_order=0,
                    metric_targets={
                        "met_eri_long_run": 12.0,
                        "met_eri_5k_pace": 1620.0,
                    },
                    habit_overrides=[
                        PhaseHabitOverride(
                            activity_id="act_eri_run",
                            daily_target=40,
                            schedule_mode="times_per_week",
                            frequency_target=3,
                        )
                    ],
                ),
                GoalPhase(
                    phase_id="phs_eri_hm2",
                    title="Build",
                    start_date=(today_date + timedelta(days=21)).isoformat(),
                    end_date=(today_date + timedelta(days=55)).isoformat(),
                    sort_order=1,
                    metric_targets={
                        "met_eri_long_run": 16.0,
                        "met_eri_5k_pace": 1530.0,
                    },
                    habit_overrides=[
                        PhaseHabitOverride(
                            activity_id="act_eri_run",
                            daily_target=50,
                            schedule_mode="times_per_week",
                            frequency_target=4,
                        )
                    ],
                ),
                GoalPhase(
                    phase_id="phs_eri_hm3",
                    title="Peak",
                    start_date=(today_date + timedelta(days=56)).isoformat(),
                    end_date=(today_date + timedelta(days=83)).isoformat(),
                    sort_order=2,
                    metric_targets={
                        "met_eri_long_run": 19.0,
                        "met_eri_5k_pace": 1460.0,
                    },
                    habit_overrides=[
                        PhaseHabitOverride(
                            activity_id="act_eri_run",
                            daily_target=60,
                            schedule_mode="times_per_week",
                            frequency_target=4,
                        )
                    ],
                ),
                GoalPhase(
                    phase_id="phs_eri_hm4",
                    title="Taper",
                    start_date=(today_date + timedelta(days=84)).isoformat(),
                    end_date=(today_date + timedelta(days=98)).isoformat(),
                    sort_order=3,
                    metric_targets={
                        "met_eri_long_run": 12.0,
                        "met_eri_5k_pace": 1440.0,
                    },
                    habit_overrides=[
                        PhaseHabitOverride(
                            activity_id="act_eri_run",
                            daily_target=30,
                            schedule_mode="times_per_week",
                            frequency_target=3,
                        )
                    ],
                ),
            ],
            checkpoint_cadence="every_two_weeks",
            checkpoint_interval_days=14,
            checkpoint_weekday=6,
            next_checkpoint_date=(today_date + timedelta(days=6)).isoformat(),
            expected_lag_days=14,
            linked_activity_ids=["act_eri_run"],
            status="active",
            created_at=now_iso,
        ),
    )

    # Eri Goal 2 (Private): Cloud Architect Cert — high adherence + flat metrics => plan_adjustment_needed
    eri_cert_goal = repo.upsert_goal(
        eri.user_id,
        Goal(
            goal_id="goal_eri_cert",
            user_id=eri.user_id,
            title="Cloud Architect Cert",
            why="Validate multi-region architecture skills and pass on the first sitting",
            identity_statement="I am a deliberate systems engineer who tests understanding under exam timing",
            start_date=start_iso,
            target_date=(today_date + timedelta(days=70)).isoformat(),
            category_id=eri_cats["Core work"],
            color="#7c3aed",
            blueprint_id="new_profession",
            visibility="private",
            share_measurements_with_household=False,
            phases=[
                GoalPhase(
                    phase_id="phs_eri_cert1",
                    title="Core Domains",
                    start_date=start_iso,
                    end_date=(today_date + timedelta(days=27)).isoformat(),
                    sort_order=0,
                    metric_targets={
                        "met_eri_mock_exam": 72.0,
                        "met_eri_study_hours": 20.0,
                    },
                    habit_overrides=[
                        PhaseHabitOverride(activity_id="act_eri_cert_study", daily_target=45)
                    ],
                ),
                GoalPhase(
                    phase_id="phs_eri_cert2",
                    title="Mock Exam Sprint",
                    start_date=(today_date + timedelta(days=28)).isoformat(),
                    end_date=(today_date + timedelta(days=70)).isoformat(),
                    sort_order=1,
                    metric_targets={
                        "met_eri_mock_exam": 85.0,
                        "met_eri_study_hours": 40.0,
                    },
                    habit_overrides=[
                        PhaseHabitOverride(activity_id="act_eri_cert_study", daily_target=60)
                    ],
                ),
            ],
            checkpoint_cadence="weekly",
            checkpoint_interval_days=7,
            checkpoint_weekday=6,
            last_checkpoint_date=(today_date - timedelta(days=6)).isoformat(),
            next_checkpoint_date=(today_date + timedelta(days=1)).isoformat(),
            expected_lag_days=7,
            linked_activity_ids=["act_eri_cert_study"],
            status="active",
            created_at=now_iso,
        ),
    )

    # ------------------------------------------------------------------
    # 2. Metrics & Measurements (covering number, ordinal, duration_sec, cumulative)
    # ------------------------------------------------------------------

    ana_weight_metric = repo.upsert_metric(
        ana.user_id,
        Metric(
            metric_id="met_ana_weight",
            goal_id=ana_weight_goal.goal_id,
            user_id=ana.user_id,
            name="Body weight",
            unit="kg",
            measure_kind="number",
            direction="decrease",
            baseline=74.0,
            target=68.0,
            min_valid=30.0,
            max_valid=250.0,
            cadence="weekly",
            created_at=now_iso,
        ),
    )
    for back_days, weight_val in ((13, 74.0), (6, 72.8), (1, 72.1)):
        repo.add_measurement(
            ana.user_id,
            Measurement(
                measurement_id=next_monotonic_id("msr"),
                metric_id=ana_weight_metric.metric_id,
                goal_id=ana_weight_goal.goal_id,
                user_id=ana.user_id,
                value=weight_val,
                local_date=(today_date - timedelta(days=back_days)).isoformat(),
                note="Morning check-in",
                created_at=now_iso,
            ),
        )

    ana_cefr_metric = repo.upsert_metric(
        ana.user_id,
        Metric(
            metric_id="met_ana_cefr",
            goal_id=ana_spanish_goal.goal_id,
            user_id=ana.user_id,
            name="CEFR proficiency",
            unit="level",
            measure_kind="ordinal",
            direction="increase",
            baseline=0.0,
            target=2.0,
            min_valid=0.0,
            max_valid=5.0,
            ordinal_labels=["A1", "A2", "B1", "B2", "C1", "C2"],
            cadence="every_two_weeks",
            created_at=now_iso,
        ),
    )
    repo.add_measurement(
        ana.user_id,
        Measurement(
            measurement_id=next_monotonic_id("msr"),
            metric_id=ana_cefr_metric.metric_id,
            goal_id=ana_spanish_goal.goal_id,
            user_id=ana.user_id,
            value=0.0,
            local_date=start_iso,
            note="Initial placement check",
            created_at=now_iso,
        ),
    )

    eri_5k_metric = repo.upsert_metric(
        eri.user_id,
        Metric(
            metric_id="met_eri_5k_pace",
            goal_id=eri_marathon_goal.goal_id,
            user_id=eri.user_id,
            name="5K time",
            unit="sec",
            measure_kind="duration_sec",
            direction="decrease",
            baseline=1680.0,
            target=1440.0,
            min_valid=600.0,
            max_valid=5400.0,
            cadence="every_two_weeks",
            created_at=now_iso,
        ),
    )
    for back_days, pace_sec in ((13, 1680.0), (1, 1610.0)):
        repo.add_measurement(
            eri.user_id,
            Measurement(
                measurement_id=next_monotonic_id("msr"),
                metric_id=eri_5k_metric.metric_id,
                goal_id=eri_marathon_goal.goal_id,
                user_id=eri.user_id,
                value=pace_sec,
                local_date=(today_date - timedelta(days=back_days)).isoformat(),
                note="Track 5K benchmark",
                created_at=now_iso,
            ),
        )

    eri_long_run_metric = repo.upsert_metric(
        eri.user_id,
        Metric(
            metric_id="met_eri_long_run",
            goal_id=eri_marathon_goal.goal_id,
            user_id=eri.user_id,
            name="Longest weekly run",
            unit="km",
            measure_kind="number",
            direction="increase",
            baseline=8.0,
            target=21.1,
            min_valid=1.0,
            max_valid=50.0,
            cadence="weekly",
            created_at=now_iso,
        ),
    )
    for back_days, dist_km in ((13, 8.0), (6, 9.5), (1, 10.5)):
        repo.add_measurement(
            eri.user_id,
            Measurement(
                measurement_id=next_monotonic_id("msr"),
                metric_id=eri_long_run_metric.metric_id,
                goal_id=eri_marathon_goal.goal_id,
                user_id=eri.user_id,
                value=dist_km,
                local_date=(today_date - timedelta(days=back_days)).isoformat(),
                note="Saturday long run",
                created_at=now_iso,
            ),
        )

    eri_mock_metric = repo.upsert_metric(
        eri.user_id,
        Metric(
            metric_id="met_eri_mock_exam",
            goal_id=eri_cert_goal.goal_id,
            user_id=eri.user_id,
            name="Practice exam score",
            unit="%",
            measure_kind="number",
            direction="increase",
            baseline=58.0,
            target=85.0,
            min_valid=0.0,
            max_valid=100.0,
            cadence="weekly",
            created_at=now_iso,
        ),
    )
    for back_days, score_val in ((13, 58.0), (11, 58.0), (6, 58.0)):
        repo.add_measurement(
            eri.user_id,
            Measurement(
                measurement_id=next_monotonic_id("msr"),
                metric_id=eri_mock_metric.metric_id,
                goal_id=eri_cert_goal.goal_id,
                user_id=eri.user_id,
                value=score_val,
                local_date=(today_date - timedelta(days=back_days)).isoformat(),
                note="Timed 30-question domain quiz",
                created_at=now_iso,
            ),
        )

    eri_hours_metric = repo.upsert_metric(
        eri.user_id,
        Metric(
            metric_id="met_eri_study_hours",
            goal_id=eri_cert_goal.goal_id,
            user_id=eri.user_id,
            name="Hands-on lab hours",
            unit="hrs",
            measure_kind="cumulative",
            direction="increase",
            baseline=4.0,
            target=40.0,
            min_valid=0.0,
            max_valid=500.0,
            cadence="weekly",
            source_activity_ids=[],
            cumulative_source_field="hours",
            created_at=now_iso,
        ),
    )
    for back_days, hrs_val in ((13, 4.0), (11, 4.0), (6, 4.0)):
        repo.add_measurement(
            eri.user_id,
            Measurement(
                measurement_id=next_monotonic_id("msr"),
                metric_id=eri_hours_metric.metric_id,
                goal_id=eri_cert_goal.goal_id,
                user_id=eri.user_id,
                value=hrs_val,
                local_date=(today_date - timedelta(days=back_days)).isoformat(),
                note="Sandbox labs completed",
                created_at=now_iso,
            ),
        )

    # ------------------------------------------------------------------
    # 3. Activities (Goal-linked + Standalone General Habits)
    # ------------------------------------------------------------------

    ana_walk = repo.upsert_activity(
        ana.user_id,
        Activity(
            activity_id="act_ana_walk",
            user_id=ana.user_id,
            category_id=ana_cats["Self-improvement"],
            goal_id=ana_weight_goal.goal_id,
            title="Brisk walk",
            kind="duration",
            daily_target=35,
            schedule_mode="fixed_days",
            schedule_days=[0, 1, 2, 3, 4, 5],
            quick_increments=[15, 25, 35],
            minimum_version="10-min neighborhood loop",
            if_then_plans=[
                IfThenPlan(
                    trigger="If afternoon rain hits",
                    action="Do a 15-min indoor brisk step workout before dinner",
                )
            ],
            identity_label="Daily mover",
            cue_time="17:30",
            cue_location="Neighborhood park loop",
            reward_bundle="Favorite podcast during warm-up",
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
            goal_id=ana_weight_goal.goal_id,
            title="No refined sugar",
            kind="avoid",
            daily_target=1,
            schedule_mode="fixed_days",
            schedule_days=[0, 1, 2, 3, 4, 5, 6],
            friction_plan="Keep sweets off the counter; swap dessert cravings for sparkling water with lime",
            if_then_plans=[
                IfThenPlan(
                    trigger="If evening sweet cravings hit",
                    action="Pour sparkling water with lime and brew mint tea",
                )
            ],
            created_local_date=start_iso,
            created_at=now_iso,
        ),
    )
    ana_spanish = repo.upsert_activity(
        ana.user_id,
        Activity(
            activity_id="act_ana_spanish",
            user_id=ana.user_id,
            category_id=ana_cats["Self-improvement"],
            goal_id=ana_spanish_goal.goal_id,
            title="Spanish speaking & audio drill",
            kind="duration",
            daily_target=25,
            schedule_mode="fixed_days",
            schedule_days=[0, 1, 2, 3, 4, 5, 6],
            quick_increments=[10, 15, 25],
            minimum_version="5-min Spanish voice memo",
            if_then_plans=[
                IfThenPlan(
                    trigger="If meetings run past 6pm",
                    action="Record a 5-min Spanish voice memo during kitchen cleanup",
                )
            ],
            identity_label="Daily Spanish speaker",
            cue_time="08:15",
            cue_location="Kitchen table with headphones",
            stack_after_text="After pouring morning espresso",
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
            goal_id=None,
            title="Evening home reset",
            kind="duration",
            daily_target=30,
            schedule_mode="fixed_days",
            schedule_days=[0, 1, 2, 3, 4, 5, 6],
            quick_increments=[10, 15, 30],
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

    eri_run = repo.upsert_activity(
        eri.user_id,
        Activity(
            activity_id="act_eri_run",
            user_id=eri.user_id,
            category_id=eri_cats["Self-improvement"],
            goal_id=eri_marathon_goal.goal_id,
            title="Training run",
            kind="duration",
            daily_target=40,
            schedule_mode="times_per_week",
            frequency_target=3,
            schedule_days=[],
            planned_week_days=[1, 3, 5],
            quick_increments=[15, 30, 40],
            minimum_version="15-min easy shakeout jog",
            if_then_plans=[
                IfThenPlan(
                    trigger="If legs feel heavy before a run",
                    action="Run 15 easy minutes at conversational pace and stretch calves",
                )
            ],
            identity_label="Consistent endurance runner",
            cue_time="07:00",
            cue_location="Park loop",
            reward_bundle="Upbeat running mix",
            created_local_date=start_iso,
            created_at=now_iso,
        ),
    )
    eri_cert_study = repo.upsert_activity(
        eri.user_id,
        Activity(
            activity_id="act_eri_cert_study",
            user_id=eri.user_id,
            category_id=eri_cats["Core work"],
            goal_id=eri_cert_goal.goal_id,
            title="Architecture lab & study",
            kind="duration",
            daily_target=45,
            schedule_mode="fixed_days",
            schedule_days=[0, 1, 2, 3, 4, 5, 6],
            quick_increments=[15, 30, 45],
            minimum_version="10-min flashcard review",
            if_then_plans=[
                IfThenPlan(
                    trigger="If evening energy dips",
                    action="Complete 10 timed practice questions instead of reading chapters",
                )
            ],
            identity_label="Deliberate systems engineer",
            cue_time="08:30",
            cue_location="Home office",
            stack_after_text="After morning coffee",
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
            goal_id=None,
            title="Kitchen reset",
            kind="duration",
            daily_target=30,
            schedule_mode="fixed_days",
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

    # ------------------------------------------------------------------
    # 4. 14-day Ledger-Consistent TimeEntry + ScoreEvent History (day -13 .. day 0)
    # ------------------------------------------------------------------

    spanish_full_offsets = {13, 10, 7, 4}
    for offset in range(13, -1, -1):
        day = today_date - timedelta(days=offset)
        day_iso = day.isoformat()

        # Ana: Brisk walk (high adherence -> Lose 6 kg working_on_track)
        if is_activity_due_on_date(ana_walk, day):
            walk_mins = 20 if offset == 0 else 35
            _seed_entry_and_points(
                repo=repo,
                user=ana,
                activity=ana_walk,
                local_date=day_iso,
                minutes=walk_mins,
                outcome="logged",
                idempotency_key=f"seed-ana-walk-{day_iso}",
                now_iso=now_iso,
            )

        # Ana: No refined sugar (kept every past day)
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

        # Ana: Spanish (~34.6% adherence: 4 full + 1 minimum over 13 past days -> execution_gap + drift)
        if offset in spanish_full_offsets:
            _seed_entry_and_points(
                repo=repo,
                user=ana,
                activity=ana_spanish,
                local_date=day_iso,
                minutes=25,
                outcome="logged",
                idempotency_key=f"seed-ana-es-{day_iso}",
                now_iso=now_iso,
            )
        elif offset == 2:
            _seed_entry_and_points(
                repo=repo,
                user=ana,
                activity=ana_spanish,
                local_date=day_iso,
                minutes=5,
                outcome="minimum",
                idempotency_key=f"seed-ana-es-min-{day_iso}",
                now_iso=now_iso,
            )

        # Ana: Standalone Evening home reset
        if is_activity_due_on_date(ana_home, day):
            home_mins = 15 if offset == 0 else 30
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

        # Eri: Training run (times_per_week=3 on Tue/Thu/Sat -> 100% weekly quota met)
        if day.weekday() in (1, 3, 5) and offset > 0:
            _seed_entry_and_points(
                repo=repo,
                user=eri,
                activity=eri_run,
                local_date=day_iso,
                minutes=40,
                outcome="logged",
                idempotency_key=f"seed-eri-run-{day_iso}",
                now_iso=now_iso,
            )

        # Eri: Cert study (100% adherence on past 13 days + flat scores -> plan_adjustment_needed)
        if offset > 0:
            _seed_entry_and_points(
                repo=repo,
                user=eri,
                activity=eri_cert_study,
                local_date=day_iso,
                minutes=45,
                outcome="logged",
                idempotency_key=f"seed-eri-cert-{day_iso}",
                now_iso=now_iso,
            )

        # Eri: Standalone Kitchen reset
        if offset > 0:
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

    # ------------------------------------------------------------------
    # 5. Persisted Checkpoints for Eri's Cloud Architect Cert
    # ------------------------------------------------------------------

    repo.commit_checkpoint(
        eri.user_id,
        Checkpoint(
            checkpoint_id="chk_eri_cert_1",
            goal_id=eri_cert_goal.goal_id,
            user_id=eri.user_id,
            local_date=(today_date - timedelta(days=11)).isoformat(),
            window_start_date=start_iso,
            window_end_date=(today_date - timedelta(days=11)).isoformat(),
            idempotency_key="seed-chk-eri-cert-1",
            planned_actions=3,
            completed_actions=3,
            minimum_rescued_actions=0,
            missed_actions=0,
            adherence_pct=100.0,
            verdict="plateau_early",
            metric_snapshots=[
                CheckpointMetricSnapshot(
                    metric_id=eri_mock_metric.metric_id,
                    metric_name=eri_mock_metric.name,
                    measure_kind=eri_mock_metric.measure_kind,
                    unit=eri_mock_metric.unit,
                    recorded_value=58.0,
                    actual_progress_pct=0.0,
                )
            ],
            reflection_note="Built steady daily study rhythm during week 1.",
            obstacle_note="Still warming up on networking labs.",
            adjustments_applied=["keep_plan"],
            active_phase_id="phs_eri_cert1",
            points_awarded=15,
            created_at=now_iso,
        ),
    )
    repo.commit_checkpoint(
        eri.user_id,
        Checkpoint(
            checkpoint_id="chk_eri_cert_2",
            goal_id=eri_cert_goal.goal_id,
            user_id=eri.user_id,
            local_date=(today_date - timedelta(days=6)).isoformat(),
            window_start_date=(today_date - timedelta(days=10)).isoformat(),
            window_end_date=(today_date - timedelta(days=6)).isoformat(),
            idempotency_key="seed-chk-eri-cert-2",
            planned_actions=5,
            completed_actions=5,
            minimum_rescued_actions=0,
            missed_actions=0,
            adherence_pct=100.0,
            verdict="plan_adjustment_needed",
            metric_snapshots=[
                CheckpointMetricSnapshot(
                    metric_id=eri_mock_metric.metric_id,
                    metric_name=eri_mock_metric.name,
                    measure_kind=eri_mock_metric.measure_kind,
                    unit=eri_mock_metric.unit,
                    recorded_value=58.0,
                    actual_progress_pct=0.0,
                )
            ],
            reflection_note="100% study adherence, yet practice exam scores remain flat at 58%.",
            obstacle_note="Too much passive reading instead of timed scenario drills.",
            adjustments_applied=["add_corrective_task"],
            active_phase_id="phs_eri_cert1",
            points_awarded=15,
            created_at=now_iso,
        ),
    )

    # ------------------------------------------------------------------
    # 6. Hard Task, Milestone Tasks, Bidirectional TaskRequests & Cheer
    # ------------------------------------------------------------------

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
    repo.upsert_task(
        ana.user_id,
        Task(
            task_id="tsk_ana_spanish_tutor",
            user_id=ana.user_id,
            category_id=ana_cats["Self-improvement"],
            goal_id=ana_spanish_goal.goal_id,
            phase_id="phs_ana_es1",
            phase_label="A1-A2 Core",
            title="Book weekly 30-min Spanish tutor session",
            notes="Pick a repeatable Thursday evening slot",
            due_date=(today_date + timedelta(days=2)).isoformat(),
            planned_date=today_iso,
            estimated_minutes=20,
            status="todo",
            created_at=now_iso,
        ),
    )
    repo.upsert_task(
        eri.user_id,
        Task(
            task_id="tsk_eri_race_reg",
            user_id=eri.user_id,
            category_id=eri_cats["Self-improvement"],
            goal_id=eri_marathon_goal.goal_id,
            phase_id="phs_eri_hm1",
            phase_label="Base",
            title="Register for autumn city half-marathon",
            notes="Confirmed corral B bib",
            due_date=(today_date - timedelta(days=8)).isoformat(),
            planned_date=(today_date - timedelta(days=10)).isoformat(),
            estimated_minutes=15,
            status="done",
            completed_at=now_iso,
            completed_local_date=(today_date - timedelta(days=10)).isoformat(),
            created_at=now_iso,
        ),
    )
    repo.upsert_task(
        eri.user_id,
        Task(
            task_id="tsk_eri_shoes_fit",
            user_id=eri.user_id,
            category_id=eri_cats["Self-improvement"],
            goal_id=eri_marathon_goal.goal_id,
            phase_id="phs_eri_hm1",
            phase_label="Base",
            title="Get gait check and reserve race-day trainers",
            notes="Local running store opens at 10:00",
            due_date=(today_date + timedelta(days=4)).isoformat(),
            planned_date=today_iso,
            estimated_minutes=30,
            status="todo",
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
