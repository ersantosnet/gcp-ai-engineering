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
"""4-Tier opaque-box multi-day E2E test suite for Stride habit-building & 30s Video (F1-F18)."""

from __future__ import annotations

import hashlib
import math
import re
import sqlite3
import struct
import subprocess
import sys
import time
import wave
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from .conftest import (
    CSS_COMMENT_RE,
    STRIDE_ROOT,
    VALID_CRON_OIDC_TOKEN,
    E2EHarness,
    NodeTestRunner,
    StrideE2EClient,
    load_stride_symbol,
)
from .help_suite.helpers import (
    CSS_DIR,
    EXPECTED_VIDEO_CHAPTERS,
    FFMPEG_BIN,
    HYPERFRAMES_HTML_PATH,
    MP4_PATH,
    POSTER_PNG_PATH,
    SOUNDTRACK_SCRIPT_PATH,
    STATIC_DIR,
    VIDEO_DIR,
    VTT_PATH,
    assert_demo_directory_untouched,
    assert_stride_hygiene,
    evaluate_hyperframes_timeline_in_node,
    inspect_hyperframes_composition,
    inspect_iso_bmff_atoms,
    inspect_rgba_png,
    live_stride_http_bridge,
    parse_and_validate_webvtt,
    parse_webvtt_cues,
    probe_mp4_streams_and_format,
    run_node_esm,
)

ALL_CHEER_CODES: tuple[str, ...] = ("streak", "consistency", "milestone", "keep_going")
ALL_CHAIN_STATUSES: frozenset[str] = frozenset(
    {"met", "minimum", "slip", "missed", "not_due", "pending"}
)
EXPECTED_9_GUIDE_IDS: tuple[str, ...] = (
    "pace-and-core-loop",
    "quick-logging-and-honesty",
    "master-plan-and-capacity",
    "consistency-score-and-points",
    "hard-task-and-reasons",
    "goals-and-measurements",
    "family-and-privacy",
    "iphone-pwa-and-reminders",
    "habit-playbook",
)
EXPECTED_12_TOOLTIP_MAP: dict[str, str] = {
    "discipline-score": "consistency-score-and-points",
    "pace-and-catch-up": "pace-and-core-loop",
    "hard-task-timer": "hard-task-and-reasons",
    "quick-logging": "quick-logging-and-honesty",
    "capacity-strip": "master-plan-and-capacity",
    "cue-stack-and-swap": "habit-playbook",
    "master-time-budget": "master-plan-and-capacity",
    "sunday-weekly-review": "master-plan-and-capacity",
    "outcome-metrics": "goals-and-measurements",
    "identity-and-plateau": "habit-playbook",
    "task-requests": "family-and-privacy",
    "points-freezes-sharing": "family-and-privacy",
}


def _enable_push_and_email(client: StrideE2EClient, endpoint_suffix: str = "u1") -> None:
    sub_res = client.post(
        "/api/me/push-subscriptions",
        json={
            "endpoint": f"https://push.example.com/{endpoint_suffix}",
            "keys": {"p256dh": "k_p256dh_test_key", "auth": "k_auth_test_key"},
        },
    )
    assert sub_res.status_code == 200, sub_res.text
    cfg_res = client.post(
        "/api/me/settings",
        json={
            "reminder_channels": ["web_push", "email"],
            "quiet_hours_start": "22:00",
            "quiet_hours_end": "07:00",
        },
    )
    assert cfg_res.status_code == 200, cfg_res.text


def _extract_push_body(push_entry: dict[str, Any]) -> str:
    kwargs = push_entry.get("kwargs") or {}
    payload = kwargs.get("payload")
    if isinstance(payload, dict):
        return str(payload.get("body", ""))
    args = push_entry.get("args") or ()
    for arg in args:
        if isinstance(arg, dict) and "body" in arg:
            return str(arg["body"])
    return ""


def _activity_cards_by_id(today_json: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {card["activity_id"]: card for card in today_json["activities"]}


def _plan_activities_by_id(plan_json: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {act["activity_id"]: act for act in plan_json["activities"]}


def _member_card_for(family_json: dict[str, Any], user_id: str) -> dict[str, Any]:
    for card in family_json["members"]:
        if card.get("user_id") == user_id:
            return card
    raise AssertionError(f"Member card for {user_id!r} not found in {family_json['members']}")


# ===========================================================================
# Tier 1 — Happy-Path Feature Coverage (14 Tests: test_ah_t1_01 .. test_ah_t1_14)
# ===========================================================================


def test_ah_t1_01_goal_and_activity_atomic_fields_create_and_preserve_on_none_roundtrip(
    dual_backend_harness: E2EHarness,
    tmp_path: Path,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    cats = ana.category_map()
    self_cat = cats["Self-improvement"]["category_id"]

    dur_res = ana.post(
        "/api/plan/activities",
        json={
            "title": "Morning Mobility",
            "category_id": self_cat,
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "quick_increments": [15, 30],
            "minimum_version": "2-min stretch",
            "identity_label": "Daily mover",
            "cue_time": "07:30",
            "cue_location": "Living room mat",
            "stack_after_text": "Morning espresso",
            "reward_bundle": "Podcast episode",
        },
    )
    assert dur_res.status_code == 200, dur_res.text
    dur_act = dur_res.json()["activity"]
    assert dur_act["identity_label"] == "Daily mover"
    assert dur_act["cue_time"] == "07:30"
    assert dur_act["cue_location"] == "Living room mat"
    assert dur_act["stack_after_text"] == "Morning espresso"
    assert dur_act["reward_bundle"] == "Podcast episode"
    assert dur_act["minimum_version"] == "2-min stretch"

    avoid_res = ana.post(
        "/api/plan/activities",
        json={
            "title": "No doomscrolling",
            "category_id": self_cat,
            "kind": "avoid",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "friction_plan": "Phone in kitchen charger; sparkling water",
        },
    )
    assert avoid_res.status_code == 200, avoid_res.text
    avoid_act = avoid_res.json()["activity"]
    assert avoid_act["friction_plan"] == "Phone in kitchen charger; sparkling water"

    goal_res = ana.post(
        "/api/goals",
        json={
            "title": "Supple & Strong",
            "why": "Pain-free posture",
            "target_date": "2027-03-01",
            "linked_activity_ids": [dur_act["activity_id"]],
            "identity_statement": "I am someone who moves daily",
        },
    )
    assert goal_res.status_code == 200, goal_res.text
    goal = goal_res.json()["goal"]
    assert goal["identity_statement"] == "I am someone who moves daily"

    # Update Goal & Activities omitting all optional habit-building fields (None -> preserve)
    goal_upd = ana.post(
        "/api/goals",
        json={
            "goal_id": goal["goal_id"],
            "title": "Supple, Strong & Energized",
            "why": "Pain-free posture",
            "target_date": "2027-03-01",
            "linked_activity_ids": [dur_act["activity_id"]],
        },
    )
    assert goal_upd.status_code == 200, goal_upd.text
    assert goal_upd.json()["goal"]["identity_statement"] == "I am someone who moves daily"

    dur_upd = ana.post(
        "/api/plan/activities",
        json={
            "activity_id": dur_act["activity_id"],
            "title": "Morning Mobility",
            "category_id": self_cat,
            "kind": "duration",
            "daily_target": 45,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    )
    assert dur_upd.status_code == 200, dur_upd.text

    avoid_upd = ana.post(
        "/api/plan/activities",
        json={
            "activity_id": avoid_act["activity_id"],
            "title": "No late doomscrolling",
            "category_id": self_cat,
            "kind": "avoid",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    )
    assert avoid_upd.status_code == 200, avoid_upd.text

    plan_by_id = _plan_activities_by_id(ana.get("/api/plan?period=today").json())
    dur_plan = plan_by_id[dur_act["activity_id"]]
    assert dur_plan["daily_target"] == 45
    assert dur_plan["minimum_version"] == "2-min stretch"
    assert dur_plan["identity_label"] == "Daily mover"
    assert dur_plan["cue_time"] == "07:30"
    assert dur_plan["cue_location"] == "Living room mat"
    assert dur_plan["stack_after_text"] == "Morning espresso"
    assert dur_plan["reward_bundle"] == "Podcast episode"
    assert (
        plan_by_id[avoid_act["activity_id"]]["friction_plan"]
        == "Phone in kitchen charger; sparkling water"
    )

    goals_list = ana.get("/api/goals").json()["goals"]
    assert goals_list[0]["goal"]["identity_statement"] == "I am someone who moves daily"

    today_cards = _activity_cards_by_id(ana.get("/api/today").json())
    dur_card = today_cards[dur_act["activity_id"]]
    assert dur_card["identity_label"] == "Daily mover"
    assert dur_card["identity_statement"] == "I am someone who moves daily"
    assert dur_card["cue_time"] == "07:30"
    assert dur_card["cue_location"] == "Living room mat"
    assert dur_card["stack_after_text"] == "Morning espresso"
    assert dur_card["stack_after_label"] == "Morning espresso"
    assert dur_card["reward_bundle"] == "Podcast episode"
    assert dur_card["minimum_version"] == "2-min stretch"
    assert (
        today_cards[avoid_act["activity_id"]]["friction_plan"]
        == "Phone in kitchen charger; sparkling water"
    )

    # Verify legacy pre-habit-building SQLite file seamless ALTER TABLE upgrade
    if dual_backend_harness.backend_name == "sqlite":
        legacy_db = tmp_path / "legacy_pre_atomic_habits.sqlite3"
        with sqlite3.connect(str(legacy_db)) as conn:
            conn.executescript(
                """
                CREATE TABLE activities (
                    user_id TEXT NOT NULL,
                    activity_id TEXT NOT NULL,
                    category_id TEXT NOT NULL,
                    created_local_date TEXT NOT NULL,
                    archived INTEGER NOT NULL DEFAULT 0,
                    payload_json TEXT NOT NULL,
                    PRIMARY KEY (user_id, activity_id)
                );
                CREATE TABLE goals (
                    user_id TEXT NOT NULL,
                    goal_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    target_date TEXT,
                    payload_json TEXT NOT NULL,
                    PRIMARY KEY (user_id, goal_id)
                );
                """
            )
        sqlite_cls = load_stride_symbol("stride.storage.sqlite_repo", "SQLiteRepository")
        migrated_repo = sqlite_cls(str(legacy_db))
        try:
            with sqlite3.connect(str(legacy_db)) as conn:
                act_cols = {
                    str(row[1]) for row in conn.execute("PRAGMA table_info(activities)").fetchall()
                }
                goal_cols = {
                    str(row[1]) for row in conn.execute("PRAGMA table_info(goals)").fetchall()
                }
            assert {"stack_after_activity_id", "cue_time"}.issubset(act_cols)
            assert "identity_statement" in goal_cols
        finally:
            close_fn = getattr(migrated_repo, "close", None)
            if callable(close_fn):
                close_fn()


def test_ah_t1_02_habit_stack_topological_sort_and_server_stack_after_label(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-15", "08:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    work_cat = ana.category_map()["Core work"]["category_id"]

    u1 = ana.post(
        "/api/plan/activities",
        json={
            "title": "Evening reading",
            "category_id": work_cat,
            "kind": "duration",
            "daily_target": 20,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]

    dual_backend_harness.clock.set_local("2026-11-16", "08:00", "UTC")
    t2 = ana.post(
        "/api/plan/activities",
        json={
            "title": "Mid-morning walk",
            "category_id": work_cat,
            "kind": "duration",
            "daily_target": 20,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "cue_time": "08:30",
        },
    ).json()["activity"]
    t1 = ana.post(
        "/api/plan/activities",
        json={
            "title": "Pour morning coffee",
            "category_id": work_cat,
            "kind": "yes_no",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "cue_time": "07:00",
        },
    ).json()["activity"]
    f1 = ana.post(
        "/api/plan/activities",
        json={
            "title": "Mobility flow",
            "category_id": work_cat,
            "kind": "duration",
            "daily_target": 15,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "stack_after_activity_id": t1["activity_id"],
            "stack_after_text": "Fallback anchor text",
        },
    ).json()["activity"]
    f2 = ana.post(
        "/api/plan/activities",
        json={
            "title": "Deep work sprint",
            "category_id": work_cat,
            "kind": "duration",
            "daily_target": 60,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "stack_after_activity_id": f1["activity_id"],
        },
    ).json()["activity"]
    s_text = ana.post(
        "/api/plan/activities",
        json={
            "title": "Evening journal",
            "category_id": work_cat,
            "kind": "yes_no",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "stack_after_text": "After shower",
        },
    ).json()["activity"]

    today = ana.get("/api/today").json()
    ordered_ids = [card["activity_id"] for card in today["activities"]]
    assert ordered_ids == [
        t1["activity_id"],
        f1["activity_id"],
        f2["activity_id"],
        t2["activity_id"],
        u1["activity_id"],
        s_text["activity_id"],
    ]

    by_id = _activity_cards_by_id(today)
    assert by_id[f1["activity_id"]]["stack_after_label"] == "Pour morning coffee"
    assert by_id[f2["activity_id"]]["stack_after_label"] == "Mobility flow"
    assert by_id[s_text["activity_id"]]["stack_after_label"] == "After shower"
    assert by_id[u1["activity_id"]]["stack_after_label"] == ""


def test_ah_t1_03_post_log_praise_untouched_and_identity_vote_plus_stacked_prompt(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-10", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    work_cat = ana.category_map()["Core work"]["category_id"]

    a1 = ana.post(
        "/api/plan/activities",
        json={
            "title": "Deep Focus",
            "category_id": work_cat,
            "kind": "duration",
            "daily_target": 60,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "quick_increments": [15, 30, 60],
        },
    ).json()["activity"]
    a2 = ana.post(
        "/api/plan/activities",
        json={
            "title": "Post-Focus Stretch",
            "category_id": work_cat,
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "quick_increments": [15, 30],
            "minimum_version": "2-min outline",
            "stack_after_activity_id": a1["activity_id"],
        },
    ).json()["activity"]
    goal = ana.post(
        "/api/goals",
        json={
            "title": "Ship Architecture v2",
            "linked_activity_ids": [a1["activity_id"]],
            "identity_statement": "I am a focused builder",
        },
    ).json()["goal"]

    tones = ("supportive", "balanced", "direct")
    for idx, tone in enumerate(tones, start=1):
        day_iso = (date(2026, 11, 10) + timedelta(days=idx - 1)).isoformat()
        dual_backend_harness.clock.set_local(day_iso, "09:30", "UTC")
        assert ana.post("/api/me/settings", json={"tone": tone}).status_code == 200

        log_res = ana.post(
            "/api/log",
            json={
                "activity_id": a1["activity_id"],
                "category_id": work_cat,
                "minutes": 15,
                "idempotency_key": f"t1-03-{tone}",
            },
        )
        assert log_res.status_code == 200, log_res.text
        body = log_res.json()
        pts = body["points_awarded"]
        tot = body["total_points"]
        msg = body["praise_message"]

        expected_msg = {
            "supportive": f"Nice work on Deep Focus: +15 min logged (+{pts} pts, {tot} pts total).",
            "balanced": f"Logged on Deep Focus: +15 min (+{pts} pts, {tot} pts total).",
            "direct": f"Deep Focus: +15 min, +{pts} pts ({tot} pts total).",
        }[tone]
        assert msg == expected_msg
        assert [int(x) for x in re.findall(r"\d+", msg)] == [15, pts, tot]
        assert "vote" not in msg.lower()

        assert body["identity_vote"] == {
            "goal_id": goal["goal_id"],
            "goal_title": "Ship Architecture v2",
            "identity_statement": "I am a focused builder",
            "votes_30d": idx,
            "votes_total": idx,
        }
        assert body["next_stacked_activity"] == {
            "activity_id": a2["activity_id"],
            "title": "Post-Focus Stretch",
            "category_id": work_cat,
            "kind": "duration",
            "suggested_minutes": 15,
            "minimum_version": "2-min outline",
        }

    # Resolve A2 on Day 3 -> subsequent log on A1 must have next_stacked_activity == None
    resolve_a2 = ana.post(
        "/api/log",
        json={
            "activity_id": a2["activity_id"],
            "category_id": work_cat,
            "minutes": 2,
            "outcome": "minimum",
            "idempotency_key": "t1-03-a2-min",
        },
    )
    assert resolve_a2.status_code == 200, resolve_a2.text
    second_chunk = ana.post(
        "/api/log",
        json={
            "activity_id": a1["activity_id"],
            "category_id": work_cat,
            "minutes": 15,
            "idempotency_key": "t1-03-a1-after-a2",
        },
    ).json()
    assert second_chunk["next_stacked_activity"] is None


def test_ah_t1_04_positive_effort_build_and_avoid_votes_and_avoid_kept_ratio(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-10", "08:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    self_cat = ana.category_map()["Self-improvement"]["category_id"]

    dur = ana.post(
        "/api/plan/activities",
        json={
            "title": "Strength Session",
            "category_id": self_cat,
            "kind": "duration",
            "daily_target": 60,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "minimum_version": "2-min air squats",
        },
    ).json()["activity"]
    cnt = ana.post(
        "/api/plan/activities",
        json={
            "title": "Hydration Glasses",
            "category_id": self_cat,
            "kind": "count",
            "daily_target": 5,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]
    avd = ana.post(
        "/api/plan/activities",
        json={
            "title": "No Soda",
            "category_id": self_cat,
            "kind": "avoid",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "friction_plan": "Sparkling water with lime",
        },
    ).json()["activity"]
    ana.post(
        "/api/goals",
        json={
            "title": "Athletic Baseline",
            "linked_activity_ids": [dur["activity_id"], cnt["activity_id"], avd["activity_id"]],
            "identity_statement": "Consistent athlete",
        },
    )

    # Day 1 (Nov 10): partial +10m (< 60m) on dur + kept on avd -> 2 votes
    ana.post(
        "/api/log",
        json={"activity_id": dur["activity_id"], "category_id": self_cat, "minutes": 10, "idempotency_key": "d1-dur"},
    )
    ana.post(
        "/api/log",
        json={"activity_id": avd["activity_id"], "category_id": self_cat, "outcome": "kept", "idempotency_key": "d1-avd"},
    )

    # Day 2 (Nov 11): minimum on dur + kept on avd -> +2 votes (4 total)
    dual_backend_harness.clock.set_local("2026-11-11", "09:00", "UTC")
    ana.post(
        "/api/log",
        json={
            "activity_id": dur["activity_id"],
            "category_id": self_cat,
            "minutes": 2,
            "outcome": "minimum",
            "idempotency_key": "d2-dur",
        },
    )
    ana.post(
        "/api/log",
        json={"activity_id": avd["activity_id"], "category_id": self_cat, "outcome": "kept", "idempotency_key": "d2-avd"},
    )

    # Day 3 (Nov 12): full 60m on dur + partial count=1 (< 5) on cnt, avd missed -> +2 votes (6 total)
    dual_backend_harness.clock.set_local("2026-11-12", "09:00", "UTC")
    ana.post(
        "/api/log",
        json={"activity_id": dur["activity_id"], "category_id": self_cat, "minutes": 60, "idempotency_key": "d3-dur"},
    )
    ana.post(
        "/api/log",
        json={"activity_id": cnt["activity_id"], "category_id": self_cat, "count_value": 1, "idempotency_key": "d3-cnt"},
    )

    # Day 4 (Nov 13): full count=5 on cnt + kept on avd -> +2 votes (8 total)
    dual_backend_harness.clock.set_local("2026-11-13", "09:00", "UTC")
    ana.post(
        "/api/log",
        json={"activity_id": cnt["activity_id"], "category_id": self_cat, "count_value": 5, "idempotency_key": "d4-cnt"},
    )
    ana.post(
        "/api/log",
        json={"activity_id": avd["activity_id"], "category_id": self_cat, "outcome": "kept", "idempotency_key": "d4-avd"},
    )

    # Day 5 (Nov 14): kept on avd -> +1 vote (9 total)
    dual_backend_harness.clock.set_local("2026-11-14", "09:00", "UTC")
    last_log = ana.post(
        "/api/log",
        json={"activity_id": avd["activity_id"], "category_id": self_cat, "outcome": "kept", "idempotency_key": "d5-avd"},
    ).json()
    assert last_log["identity_vote"]["votes_30d"] == 9
    assert last_log["identity_vote"]["votes_total"] == 9

    goal_view = ana.get("/api/goals").json()["goals"][0]
    assert goal_view["identity_votes_30d"] == 9
    assert goal_view["identity_votes_total"] == 9

    today = ana.get("/api/today").json()
    cards = _activity_cards_by_id(today)
    assert cards[avd["activity_id"]]["avoid_days_kept"] == 4
    assert cards[avd["activity_id"]]["avoid_days_due"] == 5
    assert cards[dur["activity_id"]]["avoid_days_kept"] == 0
    assert cards[dur["activity_id"]]["avoid_days_due"] == 0
    assert cards[cnt["activity_id"]]["avoid_days_kept"] == 0
    assert cards[cnt["activity_id"]]["avoid_days_due"] == 0

    # Discipline Score stays strictly tied to is_met (only Day 3 met 60m on dur)
    terms_by_act = {t["activity_id"]: t for t in today["formula_display"]["terms"]}
    assert terms_by_act[dur["activity_id"]]["days_met"] == 1
    assert terms_by_act[cnt["activity_id"]]["days_met"] == 1


def test_ah_t1_05_never_miss_twice_to_chain_rescued_and_evening_reminder_priority(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-14", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    _enable_push_and_email(ana, "t1-05")
    self_cat = ana.category_map()["Self-improvement"]["category_id"]

    # Create H_ok on 2026-11-14 and H_risk on 2026-11-15 so H_ok deterministically precedes H_risk in list_activities
    h_ok = ana.post(
        "/api/plan/activities",
        json={
            "title": "Morning Walk",
            "category_id": self_cat,
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "cue_time": "07:00",
        },
    ).json()["activity"]
    ana.post(
        "/api/log",
        json={"activity_id": h_ok["activity_id"], "category_id": self_cat, "minutes": 30, "idempotency_key": "ok-d0"},
    )

    dual_backend_harness.clock.set_local("2026-11-15", "09:00", "UTC")
    h_risk = ana.post(
        "/api/plan/activities",
        json={
            "title": "Evening Piano",
            "category_id": self_cat,
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "cue_time": "19:00",
            "minimum_version": "2-min pushups",
        },
    ).json()["activity"]

    # Meet H_ok yesterday (2026-11-15); miss H_risk yesterday
    ana.post(
        "/api/log",
        json={"activity_id": h_ok["activity_id"], "category_id": self_cat, "minutes": 30, "idempotency_key": "ok-yest"},
    )

    dual_backend_harness.clock.set_local("2026-11-16", "20:00", "UTC")
    today_before = _activity_cards_by_id(ana.get("/api/today").json())
    assert today_before[h_ok["activity_id"]]["previous_due_date"] == "2026-11-15"
    assert today_before[h_ok["activity_id"]]["at_risk_of_miss_twice"] is False
    assert today_before[h_ok["activity_id"]]["rescued_miss_twice_today"] is False

    assert today_before[h_risk["activity_id"]]["previous_due_date"] == "2026-11-15"
    assert today_before[h_risk["activity_id"]]["at_risk_of_miss_twice"] is True
    assert today_before[h_risk["activity_id"]]["rescued_miss_twice_today"] is False

    cron_res = dual_backend_harness.trigger_cron("evening", bearer_token=VALID_CRON_OIDC_TOKEN)
    assert cron_res.status_code == 200, cron_res.text
    assert cron_res.json()["dispatched_count"] == 2
    push_body = _extract_push_body(dual_backend_harness.fake_push.sent[-1])
    email_body = dual_backend_harness.fake_email.sent[-1]["body"]
    assert "Evening Piano" in push_body and "2-min pushups" in push_body
    assert "Evening Piano" in email_body and "2-min pushups" in email_body

    # Rescue H_risk with its 2-minute minimum version
    rescue_res = ana.post(
        "/api/log",
        json={
            "activity_id": h_risk["activity_id"],
            "category_id": self_cat,
            "minutes": 2,
            "outcome": "minimum",
            "idempotency_key": "rescue-today",
        },
    )
    assert rescue_res.status_code == 200, rescue_res.text

    today_after = _activity_cards_by_id(ana.get("/api/today").json())
    assert today_after[h_risk["activity_id"]]["at_risk_of_miss_twice"] is False
    assert today_after[h_risk["activity_id"]]["rescued_miss_twice_today"] is True


def test_ah_t1_06_me_30_day_chain_statuses_and_7d_consistency_delta(
    dual_backend_harness: E2EHarness,
) -> None:
    # Start on 2026-10-26 (Mon); target Today = 2026-11-16 (Mon).
    # [2026-10-18 .. 2026-10-25] are prior to creation -> "not_due".
    dual_backend_harness.clock.set_local("2026-10-26", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    self_cat = ana.category_map()["Self-improvement"]["category_id"]

    b_act = ana.post(
        "/api/plan/activities",
        json={
            "title": "Study Session",
            "category_id": self_cat,
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [0, 1, 2, 3, 4],
            "minimum_version": "2-min flashcards",
        },
    ).json()["activity"]
    v_act = ana.post(
        "/api/plan/activities",
        json={
            "title": "No Late Sugar",
            "category_id": self_cat,
            "kind": "avoid",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4],
        },
    ).json()["activity"]

    # Days outside 14d delta window (2026-10-26 .. 2026-10-30) exercise minimum, slip, missed, met
    ana.post(
        "/api/log",
        json={
            "activity_id": b_act["activity_id"],
            "category_id": self_cat,
            "minutes": 2,
            "outcome": "minimum",
            "idempotency_key": "c30-min-b",
        },
    )
    ana.post(
        "/api/log",
        json={"activity_id": v_act["activity_id"], "category_id": self_cat, "outcome": "kept", "idempotency_key": "c30-min-v"},
    )

    dual_backend_harness.clock.set_local("2026-10-27", "09:00", "UTC")
    ana.post(
        "/api/log",
        json={"activity_id": b_act["activity_id"], "category_id": self_cat, "minutes": 30, "idempotency_key": "c30-slip-b"},
    )
    ana.post(
        "/api/log",
        json={"activity_id": v_act["activity_id"], "category_id": self_cat, "outcome": "slip", "idempotency_key": "c30-slip-v"},
    )

    # 2026-10-28 left unlogged -> "missed"; 2026-10-29 both met -> "met"
    dual_backend_harness.clock.set_local("2026-10-29", "09:00", "UTC")
    ana.post(
        "/api/log",
        json={"activity_id": b_act["activity_id"], "category_id": self_cat, "minutes": 30, "idempotency_key": "c30-met-b"},
    )
    ana.post(
        "/api/log",
        json={"activity_id": v_act["activity_id"], "category_id": self_cat, "outcome": "kept", "idempotency_key": "c30-met-v"},
    )

    # Prior 7d [2026-11-03 .. 2026-11-09] has 5 weekdays: meet 2 of 5 (40%)
    for met_day in ("2026-11-03", "2026-11-04"):
        dual_backend_harness.clock.set_local(met_day, "09:00", "UTC")
        ana.post(
            "/api/log",
            json={"activity_id": b_act["activity_id"], "category_id": self_cat, "minutes": 30, "idempotency_key": f"p7-b-{met_day}"},
        )
        ana.post(
            "/api/log",
            json={"activity_id": v_act["activity_id"], "category_id": self_cat, "outcome": "kept", "idempotency_key": f"p7-v-{met_day}"},
        )

    # Current 7d [2026-11-10 .. 2026-11-16] has 5 weekdays: meet Tue..Fri (4/5 = 80%), leave Mon Nov 16 pending
    for met_day in ("2026-11-10", "2026-11-11", "2026-11-12", "2026-11-13"):
        dual_backend_harness.clock.set_local(met_day, "09:00", "UTC")
        ana.post(
            "/api/log",
            json={"activity_id": b_act["activity_id"], "category_id": self_cat, "minutes": 30, "idempotency_key": f"c7-b-{met_day}"},
        )
        ana.post(
            "/api/log",
            json={"activity_id": v_act["activity_id"], "category_id": self_cat, "outcome": "kept", "idempotency_key": f"c7-v-{met_day}"},
        )

    dual_backend_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    me_pending = ana.get("/api/me").json()
    chain = me_pending["chain_30d"]
    assert len(chain) == 30
    expected_dates = [
        (date(2026, 11, 16) - timedelta(days=offset)).isoformat()
        for offset in range(29, -1, -1)
    ]
    assert [item["local_date"] for item in chain] == expected_dates
    observed_statuses = {item["status"] for item in chain}
    assert observed_statuses == ALL_CHAIN_STATUSES

    by_date = {item["local_date"]: item["status"] for item in chain}
    assert by_date["2026-10-18"] == "not_due"
    assert by_date["2026-10-26"] == "minimum"
    assert by_date["2026-10-27"] == "slip"
    assert by_date["2026-10-28"] == "missed"
    assert by_date["2026-10-29"] == "met"
    assert by_date["2026-11-16"] == "pending"
    assert isinstance(me_pending["consistency_7d_delta_pct"], int)
    assert me_pending["consistency_7d_delta_pct"] >= 40

    # Complete today's habits -> 5/5 (100%) vs prior 2/5 (40%) => exact +60 delta
    ana.post(
        "/api/log",
        json={"activity_id": b_act["activity_id"], "category_id": self_cat, "minutes": 30, "idempotency_key": "c7-b-today"},
    )
    ana.post(
        "/api/log",
        json={"activity_id": v_act["activity_id"], "category_id": self_cat, "outcome": "kept", "idempotency_key": "c7-v-today"},
    )
    me_done = ana.get("/api/me").json()
    assert me_done["chain_30d"][-1]["status"] == "met"
    assert me_done["consistency_7d_delta_pct"] == 60


def test_ah_t1_07_goals_five_momentum_signal_states(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-03", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    self_cat = ana.category_map()["Self-improvement"]["category_id"]

    act_high = ana.post(
        "/api/plan/activities",
        json={
            "title": "High Consistency Run",
            "category_id": self_cat,
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]
    act_low = ana.post(
        "/api/plan/activities",
        json={
            "title": "Low Consistency Mobility",
            "category_id": self_cat,
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]

    # Step 14 days (2026-11-03 .. 2026-11-16): act_high met 12/14 (86%), act_low met 3/14 (21%)
    for offset in range(14):
        d_iso = (date(2026, 11, 3) + timedelta(days=offset)).isoformat()
        dual_backend_harness.clock.set_local(d_iso, "09:00", "UTC")
        if offset < 12:
            ana.post(
                "/api/log",
                json={"activity_id": act_high["activity_id"], "category_id": self_cat, "minutes": 30, "idempotency_key": f"hi-{d_iso}"},
            )
        if offset < 3:
            ana.post(
                "/api/log",
                json={"activity_id": act_low["activity_id"], "category_id": self_cat, "minutes": 30, "idempotency_key": f"lo-{d_iso}"},
            )

    # Create fresh activity on Nov 15 (due_days_14d == 2 < 5 -> getting_started)
    dual_backend_harness.clock.set_local("2026-11-15", "09:00", "UTC")
    act_new = ana.post(
        "/api/plan/activities",
        json={
            "title": "Brand New Habit",
            "category_id": self_cat,
            "kind": "duration",
            "daily_target": 20,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]

    dual_backend_harness.clock.set_local("2026-11-16", "10:00", "UTC")

    # 1. achieved (metric >= 100%)
    g_ach = ana.post(
        "/api/goals",
        json={"title": "Goal Achieved", "linked_activity_ids": [act_high["activity_id"]], "identity_statement": "Finisher"},
    ).json()["goal"]
    m_ach = ana.post(
        f"/api/goals/{g_ach['goal_id']}/metrics",
        json={"name": "Pushups", "unit": "reps", "direction": "increase", "baseline": 10.0, "target": 20.0},
    ).json()["metric"]
    ana.post(f"/api/metrics/{m_ach['metric_id']}/measurements", json={"value": 20.0})

    # 2. getting_started (due_days_14d < 5)
    g_start = ana.post(
        "/api/goals",
        json={"title": "Goal Getting Started", "linked_activity_ids": [act_new["activity_id"]], "identity_statement": "Starter"},
    ).json()["goal"]

    # 3. plateau_stay_course (due_days_14d == 14 >= 5, effort 86% >= 75%, metric progress 10% < 25%)
    g_plat = ana.post(
        "/api/goals",
        json={"title": "Goal Plateau", "linked_activity_ids": [act_high["activity_id"]], "identity_statement": "Steady runner"},
    ).json()["goal"]
    m_plat = ana.post(
        f"/api/goals/{g_plat['goal_id']}/metrics",
        json={"name": "Weight", "unit": "kg", "direction": "decrease", "baseline": 80.0, "target": 70.0},
    ).json()["metric"]
    ana.post(f"/api/metrics/{m_plat['metric_id']}/measurements", json={"value": 79.0})

    # 4. compounding (due_days_14d == 14 >= 5, effort 86% >= 70%, metric progress 40% >= 25%)
    g_comp = ana.post(
        "/api/goals",
        json={"title": "Goal Compounding", "linked_activity_ids": [act_high["activity_id"]], "identity_statement": "Compounding runner"},
    ).json()["goal"]
    m_comp = ana.post(
        f"/api/goals/{g_comp['goal_id']}/metrics",
        json={"name": "5K Time", "unit": "min", "direction": "decrease", "baseline": 30.0, "target": 20.0},
    ).json()["metric"]
    ana.post(
        f"/api/metrics/{m_comp['metric_id']}/measurements",
        json={"value": 30.0, "local_date": "2026-11-04"},
    )
    ana.post(f"/api/metrics/{m_comp['metric_id']}/measurements", json={"value": 26.0})

    # 5. effort_gap (due_days_14d == 14 >= 5, effort 21% < 60%, metric progress 10%)
    g_gap = ana.post(
        "/api/goals",
        json={"title": "Goal Effort Gap", "linked_activity_ids": [act_low["activity_id"]], "identity_statement": "Rebuilding"},
    ).json()["goal"]
    m_gap = ana.post(
        f"/api/goals/{g_gap['goal_id']}/metrics",
        json={"name": "Plank", "unit": "sec", "direction": "increase", "baseline": 30.0, "target": 90.0},
    ).json()["metric"]
    ana.post(f"/api/metrics/{m_gap['metric_id']}/measurements", json={"value": 36.0})

    expected_states = {
        g_ach["goal_id"]: "achieved",
        g_start["goal_id"]: "getting_started",
        g_plat["goal_id"]: "plateau_stay_course",
        g_comp["goal_id"]: "compounding",
        g_gap["goal_id"]: "effort_gap",
    }

    list_views = {item["goal"]["goal_id"]: item for item in ana.get("/api/goals").json()["goals"]}
    for gid, expected_state in expected_states.items():
        view = list_views[gid]
        sig = view["momentum_signal"]
        assert sig["state"] == expected_state
        assert isinstance(sig["label"], str) and sig["label"].strip()
        assert isinstance(sig["summary"], str) and sig["summary"].strip()
        assert isinstance(sig["due_days_14d"], int)
        assert isinstance(sig["avg_effort_consistency_14d_pct"], int)
        assert isinstance(view["identity_votes_30d"], int)
        assert isinstance(view["identity_votes_total"], int)

        detail_res = ana.get(f"/api/goals/{gid}")
        assert detail_res.status_code == 200, detail_res.text
        assert detail_res.json()["momentum_signal"]["state"] == expected_state


def test_ah_t1_08_plan_review_digest_4_tiles_and_goldilocks_3_rules(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-03", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    work_cat = ana.category_map()["Core work"]["category_id"]

    # 1. scale_down: duration 60m -> 45m (met 4/14 = 29% < 50%, minimum_version non-empty so only scale_down fires)
    act_scale = ana.post(
        "/api/plan/activities",
        json={
            "title": "Deep Writing",
            "category_id": work_cat,
            "kind": "duration",
            "daily_target": 60,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "minimum_version": "2-min outline",
        },
    ).json()["activity"]
    # 2. add_minimum: duration 30m, minimum_version="" (met 8/14 = 57%, 50 <= 57 < 65 -> uniquely triggers add_minimum)
    act_min = ana.post(
        "/api/plan/activities",
        json={
            "title": "Spanish Drills",
            "category_id": work_cat,
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "minimum_version": "",
        },
    ).json()["activity"]
    # 3. level_up: duration 40m -> 45m (met 14/14 = 100% >= 90%, 0 misses in last 5 due days)
    act_up = ana.post(
        "/api/plan/activities",
        json={
            "title": "Code Review",
            "category_id": work_cat,
            "kind": "duration",
            "daily_target": 40,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "minimum_version": "5-min diff scan",
        },
    ).json()["activity"]

    for offset in range(14):
        d_iso = (date(2026, 11, 3) + timedelta(days=offset)).isoformat()
        dual_backend_harness.clock.set_local(d_iso, "10:00", "UTC")
        ana.post(
            "/api/log",
            json={"activity_id": act_up["activity_id"], "category_id": work_cat, "minutes": 40, "idempotency_key": f"up-{d_iso}"},
        )
        if offset in (0, 1, 2, 13):
            ana.post(
                "/api/log",
                json={"activity_id": act_scale["activity_id"], "category_id": work_cat, "minutes": 60, "idempotency_key": f"sc-{d_iso}"},
            )
        elif offset == 11:
            # Missed on offset=10 (Nov 13), rescued via minimum on offset=11 (Nov 14, inside 7d digest window!)
            ana.post(
                "/api/log",
                json={
                    "activity_id": act_scale["activity_id"],
                    "category_id": work_cat,
                    "minutes": 2,
                    "outcome": "minimum",
                    "idempotency_key": f"sc-rescue-{d_iso}",
                },
            )
        if offset in (0, 1, 2, 3, 9, 10, 11, 13):
            ana.post(
                "/api/log",
                json={"activity_id": act_min["activity_id"], "category_id": work_cat, "minutes": 30, "idempotency_key": f"mn-{d_iso}"},
            )

    # Record task postponements inside 7d window -> avoiding_discomfort x2, distracted x1
    dual_backend_harness.clock.set_local("2026-11-15", "11:00", "UTC")
    tsk = ana.post(
        "/api/tasks",
        json={"title": "Draft RFC", "category_id": work_cat, "planned_date": "2026-11-15", "estimated_minutes": 30},
    ).json()["task"]
    ana.post(
        f"/api/tasks/{tsk['task_id']}/postpone",
        json={"to_date": "2026-11-16", "reason_code": "avoiding_discomfort"},
    )
    dual_backend_harness.clock.set_local("2026-11-16", "11:00", "UTC")
    ana.post(
        f"/api/tasks/{tsk['task_id']}/postpone",
        json={"to_date": "2026-11-17", "reason_code": "avoiding_discomfort"},
    )
    tsk2 = ana.post(
        "/api/tasks",
        json={"title": "Clean inbox", "category_id": work_cat, "planned_date": "2026-11-16", "estimated_minutes": 15},
    ).json()["task"]
    ana.post(
        f"/api/tasks/{tsk2['task_id']}/postpone",
        json={"to_date": "2026-11-17", "reason_code": "distracted"},
    )

    plan = ana.get("/api/plan?period=this_week").json()
    digest = plan["review_digest"]
    assert digest["on_pace_days_7d"] >= 1
    assert digest["chains_rescued_7d"] >= 1
    assert digest["identity_votes_7d"] >= 10
    assert digest["top_postpone_reason"] == "avoiding_discomfort"

    suggestions = plan["goldilocks_suggestions"]
    assert len(suggestions) == 3
    by_rule = {s["rule"]: s for s in suggestions}
    assert set(by_rule.keys()) == {"scale_down", "add_minimum", "level_up"}

    assert by_rule["scale_down"]["activity_id"] == act_scale["activity_id"]
    assert by_rule["scale_down"]["current_target"] == 60
    assert by_rule["scale_down"]["suggested_target"] == 45

    assert by_rule["add_minimum"]["activity_id"] == act_min["activity_id"]
    assert by_rule["add_minimum"]["current_target"] == 30
    assert by_rule["add_minimum"]["suggested_target"] == 30
    assert by_rule["add_minimum"]["suggested_minimum_version"] == "2-min starter: Spanish Drills"

    assert by_rule["level_up"]["activity_id"] == act_up["activity_id"]
    assert by_rule["level_up"]["current_target"] == 40
    assert by_rule["level_up"]["suggested_target"] == 45


def test_ah_t1_09_household_cheer_happy_path_dedup_feeds_export_and_erasure(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-10", "10:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    eri = dual_backend_harness.onboard_household_member(
        ana,
        email="eri@example.com",
        name="Eri",
        household_name="Casa Santos",
    )
    assert eri.post("/api/me/settings", json={"timezone": "UTC"}).status_code == 200

    ana_id = ana.user["user_id"]
    eri_id = eri.user["user_id"]

    fam_eri_before = eri.get("/api/family").json()
    self_card = _member_card_for(fam_eri_before, eri_id)
    partner_card = _member_card_for(fam_eri_before, ana_id)
    assert "can_cheer" not in self_card
    assert "cheered_today" not in self_card
    assert partner_card["can_cheer"] is True
    assert partner_card["cheered_today"] is False

    # First cheer on Day 1 -> deduplicated=False; repeat same day -> deduplicated=True with same cheer_id
    c1 = eri.post(
        "/api/family/cheers",
        json={"recipient_user_id": ana_id, "cheer_code": "streak"},
    )
    assert c1.status_code == 200, c1.text
    c1_json = c1.json()
    assert c1_json["deduplicated"] is False
    assert c1_json["cheer"]["cheer_code"] == "streak"
    assert c1_json["cheer"]["sender_user_id"] == eri_id
    assert c1_json["cheer"]["recipient_user_id"] == ana_id
    assert isinstance(c1_json["cheer"]["label"], str) and c1_json["cheer"]["label"].strip()

    c1_dup = eri.post(
        "/api/family/cheers",
        json={"recipient_user_id": ana_id, "cheer_code": "milestone"},
    )
    assert c1_dup.status_code == 200, c1_dup.text
    assert c1_dup.json()["deduplicated"] is True
    assert c1_dup.json()["cheer"]["cheer_id"] == c1_json["cheer"]["cheer_id"]

    fam_eri_after = eri.get("/api/family").json()
    assert _member_card_for(fam_eri_after, ana_id)["cheered_today"] is True

    # Send across 6 consecutive days covering all 4 cheer codes to verify <= 5 Family & <= 3 Today caps
    for day_idx in range(1, 6):
        d_iso = (date(2026, 11, 10) + timedelta(days=day_idx)).isoformat()
        dual_backend_harness.clock.set_local(d_iso, "10:00", "UTC")
        code = ALL_CHEER_CODES[day_idx % len(ALL_CHEER_CODES)]
        r_eri = eri.post(
            "/api/family/cheers",
            json={"recipient_user_id": ana_id, "cheer_code": code},
        )
        assert r_eri.status_code == 200 and r_eri.json()["deduplicated"] is False

    fam_ana = ana.get("/api/family").json()
    today_ana = ana.get("/api/today").json()
    assert len(fam_ana["recent_cheers"]) == 5
    assert len(today_ana["recent_cheers"]) == 3
    assert fam_ana["recent_cheers"][0]["created_at"] >= fam_ana["recent_cheers"][-1]["created_at"]

    eri_export = eri.get("/api/me/export").json()
    ana_export = ana.get("/api/me/export").json()
    assert len(eri_export["sent_household_cheers"]) == 6
    assert len(eri_export["received_household_cheers"]) == 0
    assert len(ana_export["received_household_cheers"]) == 6
    assert len(ana_export["sent_household_cheers"]) == 0

    del_eri = eri.post("/api/me/delete-account", json={"confirm": "DELETE"})
    assert del_eri.status_code == 200, del_eri.text
    assert ana.get("/api/family").json()["recent_cheers"] == []
    assert ana.get("/api/today").json()["recent_cheers"] == []
    assert ana.get("/api/me/export").json()["received_household_cheers"] == []


def test_ah_t1_10_dev_seed_enrichment_preserves_entry_counts_and_point_ledgers(
    make_harness: Callable[..., E2EHarness],
) -> None:
    seed_utc = datetime(2026, 11, 16, 14, 30, 0, tzinfo=UTC)
    sq_harness = make_harness(
        backend_name="sqlite",
        app_env="development",
        local_dev_auth=True,
        initial_utc=seed_utc,
    )
    fs_harness = make_harness(
        backend_name="firestore",
        app_env="development",
        local_dev_auth=True,
        initial_utc=seed_utc,
    )

    snapshots: dict[str, dict[str, Any]] = {}
    for b_name, harness in (("sqlite", sq_harness), ("firestore", fs_harness)):
        ana = harness.make_actor()
        assert ana.dev_login("user_ana").status_code == 200
        eri = harness.make_actor()
        assert eri.dev_login("user_eri").status_code == 200

        ana_today = ana.get("/api/today").json()
        ana_goals = ana.get("/api/goals").json()["goals"]
        ana_fam = ana.get("/api/family").json()
        ana_me = ana.get("/api/me").json()
        ana_exp = ana.get("/api/me/export").json()

        eri_today = eri.get("/api/today").json()
        eri_goals = eri.get("/api/goals").json()["goals"]
        eri_me = eri.get("/api/me").json()
        eri_exp = eri.get("/api/me/export").json()

        ana_cards = _activity_cards_by_id(ana_today)
        assert any(c.get("cue_time") for c in ana_cards.values())
        assert any(c.get("stack_after_activity_id") and c.get("stack_after_label") for c in ana_cards.values())
        assert ana_cards["act_ana_no_sugar"]["friction_plan"] != ""
        assert ana_goals[0]["goal"]["identity_statement"] != ""
        assert eri_goals[0]["goal"]["identity_statement"] != ""
        assert any(c.get("stack_after_activity_id") for c in _activity_cards_by_id(eri_today).values())

        assert len(ana_fam["recent_cheers"]) == 1
        assert len(ana_today["recent_cheers"]) == 1
        assert len(ana_exp["received_household_cheers"]) == 1
        assert len(eri_exp["sent_household_cheers"]) == 1

        # Exact seeded TimeEntry counts & ledger check invariance
        assert len(ana_exp["time_entries"]) == 47
        assert len(eri_exp["time_entries"]) == 33
        assert ana_me["total_points"] == ana_me["score_events_total_check"] > 0
        assert eri_me["total_points"] == eri_me["score_events_total_check"] > 0

        snapshots[b_name] = {
            "ana_points": ana_me["total_points"],
            "eri_points": eri_me["total_points"],
            "ana_entries": len(ana_exp["time_entries"]),
            "eri_entries": len(eri_exp["time_entries"]),
        }

    assert snapshots["sqlite"] == snapshots["firestore"]


def test_ah_t1_11_calm_daylight_frontend_views_and_offline_prototype_parity(
    node_test_runner: NodeTestRunner,
) -> None:
    for css_name in ("components.css", "views.css"):
        raw_css = (CSS_DIR / css_name).read_text(encoding="utf-8")
        cleaned_css = CSS_COMMENT_RE.sub("", raw_css)
        hex_hits = re.findall(r"#[0-9a-fA-F]{3,8}\b", cleaned_css)
        assert hex_hits == [], f"Forbidden raw #hex color literals in {css_name}: {hex_hits}"

    proto_html = (STATIC_DIR / "prototype.html").read_text(encoding="utf-8")
    res = run_node_esm(
        r"""
        const { renderTodayView } = await import("./views/today.js");
        const { renderPlanView } = await import("./views/plan.js");
        const { renderGoalsView } = await import("./views/goals.js");
        const { renderFamilyView } = await import("./views/family.js");
        const { renderMeView } = await import("./views/me.js");
        const { showToast } = await import("./ui/toast.js");
        const { bootPrototype } = await import("./prototype.js");

        const doc = createTrackedMemoryDocument();
        const toastRegion = doc.createElement("div");
        toastRegion.id = "toast-region";
        doc.body.appendChild(toastRegion);

        // 1. Today view: cues, 2-min label, Never miss twice -> Chain rescued, avoid X/Y, Calendar cue_time, <=3 cheers
        let calArgs = null;
        const cToday = doc.createElement("div");
        const todayPayload = {
          local_date: "2026-11-22",
          local_time: "09:00",
          user: { user_id: "u1", name: "Ana", tone: "balanced", theme: "light", sound_enabled: true, motion_enabled: true },
          discipline_score: 80,
          formula_display: { score: 80, total_weight: 60, terms: [] },
          pace: { status: "on_pace", elapsed_fraction: 0.2, expected_minutes: 60, logged_minutes: 60, deficit_minutes: 0, unlogged_minutes: 0, categories: [] },
          hard_task: null,
          activities: [
            {
              activity_id: "act_1",
              title: "Gym",
              category_id: "cat_1",
              category_color: "#6C9E78",
              kind: "duration",
              daily_target: 60,
              logged_today_minutes: 0,
              logged_today_count: 0,
              today_outcome: null,
              is_met_today: false,
              quick_increments: [15, 30],
              minimum_version: "10 air squats",
              current_streak: 4,
              cue_time: "07:30",
              cue_location: "Garage",
              stack_after_label: "Morning coffee",
              reward_bundle: "Podcast",
              identity_statement: "Strong mover",
              at_risk_of_miss_twice: true,
              rescued_miss_twice_today: false,
              avoid_days_kept: 0,
              avoid_days_due: 0,
              consistency_7d: { days_met: 5, days_due: 7, pct: 71, week_strip: [] },
            },
            {
              activity_id: "act_2",
              title: "No Sugar",
              category_id: "cat_1",
              category_color: "#D15F3B",
              kind: "avoid",
              daily_target: 1,
              logged_today_minutes: 0,
              logged_today_count: 0,
              today_outcome: null,
              is_met_today: false,
              quick_increments: [],
              minimum_version: "",
              current_streak: 6,
              friction_plan: "Sparkling water with lime",
              at_risk_of_miss_twice: false,
              rescued_miss_twice_today: true,
              avoid_days_kept: 12,
              avoid_days_due: 14,
              consistency_7d: { days_met: 6, days_due: 7, pct: 86, week_strip: [] },
            },
          ],
          tasks: [],
          due_measurements: [],
          recent_cheers: [
            { cheer_id: "c1", sender_display_name: "Eri", cheer_code: "streak", label: "Cheer 1", local_date: "2026-11-22" },
            { cheer_id: "c2", sender_display_name: "Eri", cheer_code: "consistency", label: "Cheer 2", local_date: "2026-11-21" },
            { cheer_id: "c3", sender_display_name: "Eri", cheer_code: "milestone", label: "Cheer 3", local_date: "2026-11-20" },
            { cheer_id: "c4", sender_display_name: "Eri", cheer_code: "keep_going", label: "Cheer 4", local_date: "2026-11-19" },
          ],
        };
        renderTodayView(cToday, {
          data: todayPayload,
          state: {},
          actions: { onOpenCalendar: (opts) => { calArgs = opts; } },
          doc,
        });
        const todayText = cToday.textContent;
        const calBtn = cToday.querySelectorAll("button").find((b) => b.textContent.includes("Calendar"));
        if (calBtn) calBtn.click();

        // 2. Plan view: collapsed <details class="cue-drawer">, 4 starter chips, 4-tile digest, Goldilocks resize, 3 forms
        let savedActPayload = null;
        const cPlan = doc.createElement("div");
        renderPlanView(cPlan, {
          data: {
            period: "today",
            budget: { tracked_hours_per_day: 10, allocations: [{ category_id: "cat_1", percent: 100 }] },
            categories: [{ category_id: "cat_1", name: "Self", color: "#6C9E78", archived: false }],
            activities: [
              {
                activity_id: "act_1",
                title: "Gym",
                category_id: "cat_1",
                kind: "duration",
                daily_target: 60,
                schedule_days: [0, 1, 2, 3, 4, 5, 6],
                quick_increments: [15, 30],
                minimum_version: "10 air squats",
                cue_time: "07:30",
                cue_location: "Garage",
              },
            ],
            capacity_strip: [],
            plan_vs_actual: { total_budget_minutes: 600, total_logged_minutes: 300, unlogged_minutes: 300, categories: [] },
            week_tasks: [],
            review_digest: {
              on_pace_days_7d: 5,
              chains_rescued_7d: 2,
              identity_votes_7d: 11,
              top_postpone_reason: "low_energy",
            },
            goldilocks_suggestions: [
              {
                activity_id: "act_1",
                title: "Gym",
                kind: "duration",
                rule: "scale_down",
                days_due_14d: 14,
                consistency_14d_pct: 42,
                current_target: 60,
                suggested_target: 45,
                suggested_minimum_version: "",
                summary: "Try scaling Gym from 60m to 45m.",
              },
            ],
          },
          state: {},
          actions: { onSaveActivity: (p) => { savedActPayload = p; } },
          doc,
        });
        const cueDrawer = cPlan.querySelector(".cue-drawer");
        const resizeBtn = cPlan.querySelectorAll("button").find(
          (b) => b.textContent.includes("Apply resize") || b.textContent.includes("45")
        );
        if (resizeBtn) resizeBtn.click();

        // 3. Goals, Family & Me views
        const cGoals = doc.createElement("div");
        renderGoalsView(cGoals, {
          data: {
            goals: [
              {
                goal: { goal_id: "g1", title: "Strong", identity_statement: "I train steadily", status: "active" },
                metrics: [],
                linked_activities: [],
                identity_votes_30d: 14,
                identity_votes_total: 39,
                momentum_signal: {
                  state: "plateau_stay_course",
                  label: "Plateau of Latent Potential",
                  summary: "Effort is compounding underneath flat metrics.",
                  due_days_14d: 14,
                  avg_effort_consistency_14d_pct: 85,
                  avg_metric_progress_pct: 12,
                },
              },
            ],
          },
          state: {},
          actions: {},
          doc,
        });

        let cheerSent = null;
        const cFamily = doc.createElement("div");
        renderFamilyView(cFamily, {
          data: {
            household: { household_id: "hh1", name: "Casa Santos" },
            role: "admin",
            invitations: [],
            members: [
              { user_id: "u1", name: "Ana", role: "admin", is_self: true },
              { user_id: "u2", name: "Eri", role: "member", is_self: false, can_cheer: true, cheered_today: false, points_total: 200 },
              { user_id: "u3", name: "Locked", role: "member", is_self: false },
            ],
            inbox_requests: [],
            sent_requests: [],
            recent_cheers: [
              { cheer_id: "ch1", sender_display_name: "Eri", cheer_code: "streak", label: "Cheered streak", local_date: "2026-11-22" },
            ],
          },
          state: { meData: { user: { user_id: "u1" }, categories: [{ category_id: "cat_1", name: "Self", color: "#6C9E78" }] } },
          actions: { onSendCheer: (p) => { cheerSent = p; } },
          doc,
        });
        const cheerBtns = cFamily.querySelectorAll("button").filter(
          (b) => b.textContent.includes("Cheer") || b.textContent.includes("Keep going") || b.textContent.includes("Steady pace")
        );
        if (cheerBtns[0]) cheerBtns[0].click();

        const chain30 = Array.from({ length: 30 }, (_, idx) => ({
          local_date: `2026-11-${String((idx % 28) + 1).padStart(2, "0")}`,
          status: ["met", "minimum", "slip", "missed", "not_due", "pending"][idx % 6],
        }));
        const cMe = doc.createElement("div");
        renderMeView(cMe, {
          data: {
            user: { user_id: "u1", name: "Ana", email_masked: "a***@example.com", tone: "balanced", theme: "light" },
            sharing: {},
            total_points: 300,
            score_events_total_check: 300,
            level: 2,
            next_level_points: 500,
            discipline_score: 85,
            consistency_7d: [],
            consistency_30d: [],
            streaks: [],
            personal_records: {},
            postpone_reason_breakdown: [],
            categories: [],
            chain_30d: chain30,
            consistency_7d_delta_pct: 12,
          },
          actions: {},
          doc,
        });
        const chainSvg = cMe.querySelector(".chain-grid-svg") || cMe.querySelector("svg");

        // 4. Dual-action toast
        let undoFired = 0;
        let nextFired = 0;
        showToast(
          {
            message: "Logged on Gym: +15 min (+15 pts, 100 pts total).",
            kind: "success",
            badgeText: "Vote #9 · Strong mover",
            actionLabel: "Undo",
            onAction: () => { undoFired += 1; },
            secondaryActionLabel: "Next: Stretch",
            onSecondaryAction: () => { nextFired += 1; },
          },
          doc
        );
        const toastEl = toastRegion.querySelector(".toast-banner");
        const toastPrimaryTxt = toastEl?.querySelector(".toast-banner__text")?.textContent || "";
        const toastFullTxt = toastEl?.textContent || "";
        const nextBtn = toastEl?.querySelectorAll("button").find((b) => b.textContent === "Next: Stretch");
        if (nextBtn) nextBtn.click();

        // 5. Offline prototype parity (zero network)
        globalThis.fetch = () => { throw new Error("Network disabled in offline prototype"); };
        const protoDoc = hydrateHtmlFromString(PAYLOAD.protoHtml);
        const protoWin = createMockWindow();
        bootPrototype(protoDoc, protoWin);
        const protoTodayTxt = protoDoc.getElementById("panel-today").textContent;
        protoDoc.querySelector('[data-tab="me"]').click();
        const protoMeTxt = protoDoc.getElementById("panel-me").textContent;

        emitResult({
          todayHasCue: todayText.includes("07:30") && todayText.includes("Morning coffee"),
          todayHas2Min: todayText.includes("2-min: 10 air squats"),
          todayHasNmt: todayText.includes("Never miss twice"),
          todayHasRescued: todayText.includes("Chain rescued"),
          todayHasAvoidSwap: todayText.includes("Sparkling water with lime") && todayText.includes("12/14 kept"),
          todayCheer4Hidden: !todayText.includes("Cheer 4") && todayText.includes("Cheer 1"),
          calStartHhmm: calArgs?.startHhmm || null,
          planFormsCount: cPlan.querySelectorAll("form").length,
          cueDrawerCollapsed: Boolean(
            cueDrawer &&
              cueDrawer.tagName.toLowerCase() === "details" &&
              !cueDrawer.open &&
              !cueDrawer.hasAttribute("open")
          ),
          planDigestOk: cPlan.textContent.includes("11") && cPlan.textContent.toLowerCase().includes("low energy"),
          savedTarget: savedActPayload?.daily_target ?? null,
          savedCuePreserved: savedActPayload ? (savedActPayload.cue_time === undefined || savedActPayload.cue_time === "07:30") : false,
          goalsOk: cGoals.textContent.includes("I train steadily") && cGoals.textContent.includes("39") && cGoals.textContent.includes("Plateau"),
          familyFormsCount: cFamily.querySelectorAll("form").length,
          cheerRecipient: cheerSent?.recipient_user_id || null,
          meFormsCount: cMe.querySelectorAll("form").length,
          meGuidesText: cMe.textContent.includes("9 guides · 30s video"),
          meDeltaText: cMe.textContent.includes("+12%"),
          chainRectCount: chainSvg ? chainSvg.querySelectorAll("rect").length : 0,
          styledNodes: cMe.querySelectorAll("[style]").length,
          toastPrimaryTxt,
          toastHasVoteBadge: toastFullTxt.includes("Vote #9"),
          nextFired,
          protoTodayOk: protoTodayTxt.includes("07:30") || protoTodayTxt.includes("Never miss twice"),
          protoMeOk: protoMeTxt.includes("9 guides · 30s video"),
        });
        """,
        payload={"protoHtml": proto_html},
    )

    assert res["todayHasCue"] is True
    assert res["todayHas2Min"] is True
    assert res["todayHasNmt"] is True
    assert res["todayHasRescued"] is True
    assert res["todayHasAvoidSwap"] is True
    assert res["todayCheer4Hidden"] is True
    assert res["calStartHhmm"] == "07:30"
    assert res["planFormsCount"] == 3
    assert res["cueDrawerCollapsed"] is True
    assert res["planDigestOk"] is True
    assert res["savedTarget"] == 45
    assert res["savedCuePreserved"] is True
    assert res["goalsOk"] is True
    assert res["familyFormsCount"] == 2
    assert res["cheerRecipient"] == "u2"
    assert res["meFormsCount"] == 2
    assert res["meGuidesText"] is True
    assert res["meDeltaText"] is True
    assert res["chainRectCount"] == 30
    assert res["styledNodes"] == 0
    assert res["toastPrimaryTxt"] == "Logged on Gym: +15 min (+15 pts, 100 pts total)."
    assert res["toastHasVoteBadge"] is True
    assert res["nextFired"] == 1
    assert res["protoTodayOk"] is True
    assert res["protoMeOk"] is True

    atomic_mjs = STRIDE_ROOT / "static" / "js" / "tests" / "atomic_habits.test.mjs"
    assert atomic_mjs.is_file(), f"Expected M2 frontend unit suite at {atomic_mjs}"
    node_test_runner.run_all()


def test_ah_t1_12_help_center_9_guides_12_tooltips_and_pwa_v3_cache_sync(
    anon_client: StrideE2EClient,
) -> None:
    sw_http = anon_client.get("/sw.js")
    assert sw_http.status_code == 200
    assert '"stride-pwa-v3"' in sw_http.text

    res = run_node_esm(
        r"""
        const helpMod = await import("./data/help_articles.js");
        const { renderTodayView } = await import("./views/today.js");
        const { renderPlanView } = await import("./views/plan.js");
        const { renderGoalsView } = await import("./views/goals.js");
        const { renderFamilyView } = await import("./views/family.js");
        const { renderMeView } = await import("./views/me.js");
        const { openQuickLogSheet } = await import("./ui/sheet.js");

        const vmSw = evaluateServiceWorkerInVm();
        let installWait = null;
        vmSw.listeners.get("install")({ waitUntil(p) { installWait = p; } });
        await installWait;
        const v3Bucket = vmSw.cacheBuckets.get("stride-pwa-v3");

        const doc = hydrateHtmlShell("../index.html");
        const sToday = doc.createElement("section");
        const sPlan = doc.createElement("section");
        const sGoalsEmpty = doc.createElement("section");
        const sGoalsPop = doc.createElement("section");
        const sFam = doc.createElement("section");
        const sMe = doc.createElement("section");
        for (const s of [sToday, sPlan, sGoalsEmpty, sFam, sMe]) doc.body.appendChild(s);

        renderTodayView(sToday, {
          data: {
            local_date: "2026-11-22",
            pace: { status: "behind", categories: [] },
            hard_task: { task_id: "t1", title: "Hard", carry_over_count: 1, estimated_minutes: 30, category_id: "c1" },
            activities: [{ activity_id: "a1", title: "Gym", category_id: "c1", category_color: "#6C9E78", kind: "duration", daily_target: 30, logged_today_minutes: 0, logged_today_count: 0, is_met_today: false, quick_increments: [15], minimum_version: "", current_streak: 0, consistency_7d: { days_met: 0, days_due: 1, pct: 0, week_strip: [] } }],
            tasks: [],
            due_measurements: [],
          },
          state: {},
          actions: {},
          doc,
        });
        renderPlanView(sPlan, {
          data: { period: "today", budget: { tracked_hours_per_day: 10, allocations: [] }, categories: [], activities: [], capacity_strip: [], plan_vs_actual: { categories: [] }, week_tasks: [] },
          state: {},
          actions: {},
          doc,
        });
        renderGoalsView(sGoalsEmpty, { data: { goals: [] }, state: {}, actions: {}, doc });
        renderGoalsView(sGoalsPop, {
          data: { goals: [{ goal: { goal_id: "g1", title: "G1", identity_statement: "Runner", status: "active" }, metrics: [], linked_activities: [] }] },
          state: {},
          actions: {},
          doc,
        });
        renderFamilyView(sFam, {
          data: { household: { household_id: "h1", name: "Home" }, role: "admin", members: [], inbox_requests: [], sent_requests: [], invitations: [] },
          state: {},
          actions: {},
          doc,
        });
        renderMeView(sMe, {
          data: { user: { name: "Ana", email_masked: "a***@b.c" }, sharing: {}, total_points: 0, score_events_total_check: 0, categories: [] },
          actions: {},
          doc,
        });
        openQuickLogSheet({ activities: [], categories: [], localDate: "2026-11-22" }, doc);

        const allMountedAnchors = doc.querySelectorAll(".help-tip-anchor");
        const { list } = normalizeHelpTooltips(helpMod);

        emitResult({
          hasV3: Boolean(v3Bucket),
          precacheCount: v3Bucket ? v3Bucket.size : 0,
          articleIds: helpMod.HELP_ARTICLES.map((a) => a.id),
          tooltipMap: Object.fromEntries(list.map((t) => [t.id || t.topicId, t.articleId])),
          totalMounts: allMountedAnchors.length,
          uniqueMountedTopics: new Set(allMountedAnchors.map((a) => a.getAttribute("data-help-topic"))).size,
          todayTopics: sToday.querySelectorAll(".help-tip-anchor").map((a) => a.getAttribute("data-help-topic")).sort(),
          planTopics: sPlan.querySelectorAll(".help-tip-anchor").map((a) => a.getAttribute("data-help-topic")).sort(),
          goalsEmptyOrder: sGoalsEmpty.querySelectorAll(".help-tip-anchor").map((a) => a.getAttribute("data-help-topic")),
          goalsPopOrder: sGoalsPop.querySelectorAll(".help-tip-anchor").map((a) => a.getAttribute("data-help-topic")),
        });
        """
    )

    assert res["hasV3"] is True
    assert res["precacheCount"] == 33
    assert res["articleIds"] == list(EXPECTED_9_GUIDE_IDS)
    assert res["tooltipMap"] == EXPECTED_12_TOOLTIP_MAP
    assert res["totalMounts"] == 13
    assert res["uniqueMountedTopics"] == 12
    assert res["todayTopics"] == [
        "discipline-score",
        "hard-task-timer",
        "pace-and-catch-up",
        "quick-logging",
    ]
    assert res["planTopics"] == [
        "capacity-strip",
        "cue-stack-and-swap",
        "master-time-budget",
        "sunday-weekly-review",
    ]
    assert res["goalsEmptyOrder"] == ["outcome-metrics", "identity-and-plateau"]
    assert res["goalsPopOrder"] == ["outcome-metrics", "identity-and-plateau"]


def test_ah_t1_13_upbeat_112_bpm_soundtrack_dsp_peak_rms_crest_and_speed(
    tmp_path: Path,
) -> None:
    wav1 = tmp_path / "stride_ah_run1.wav"
    wav2 = tmp_path / "stride_ah_run2.wav"
    elapsed_runs: list[float] = []
    for target in (wav1, wav2):
        t0 = time.perf_counter()
        proc = subprocess.run(
            [sys.executable, "-B", str(SOUNDTRACK_SCRIPT_PATH), "--output", str(target)],
            cwd=str(tmp_path),
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        elapsed_runs.append(time.perf_counter() - t0)
        assert proc.returncode == 0, f"synthesize_soundtrack.py failed:\n{proc.stderr}"
        assert target.is_file()

    assert min(elapsed_runs) < 2.0, f"Expected soundtrack synthesis < 2.0s, got {elapsed_runs}"
    sha1 = hashlib.sha256(wav1.read_bytes()).hexdigest()
    sha2 = hashlib.sha256(wav2.read_bytes()).hexdigest()
    assert sha1 == sha2, "Soundtrack WAV synthesis must be 100% bit-exact deterministic"

    with wave.open(str(wav1), "rb") as wf:
        nch = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        nframes = wf.getnframes()
        pcm_bytes = wf.readframes(nframes)

    assert (nch, sampwidth, framerate, nframes) == (2, 2, 44_100, 1_323_000)
    total_samples = nframes * nch
    samples = struct.unpack(f"<{total_samples}h", pcm_bytes)
    assert [samples[0], samples[1]] == [0, 0]
    assert [samples[-2], samples[-1]] == [0, 0]

    peak_int16 = max(abs(s) for s in samples)
    peak_dbfs = 20.0 * math.log10(peak_int16 / 32767.0)
    assert -11.7 <= peak_dbfs <= -11.3, (
        f"Expected peak -11.5 dBFS ± 0.2 dB, got {peak_dbfs:.4f} dBFS (int16={peak_int16})"
    )

    act_start = int(4.5 * framerate) * nch
    act_end = int(26.0 * framerate) * nch
    active_slice = samples[act_start:act_end]
    active_rms = math.sqrt(sum(float(x) * float(x) for x in active_slice) / len(active_slice))
    active_rms_dbfs = 20.0 * math.log10(active_rms / 32767.0)
    assert -22.5 <= active_rms_dbfs <= -18.5, (
        f"Expected active 4.5-26.0s RMS in [-22.5, -18.5] dBFS, got {active_rms_dbfs:.4f} dBFS"
    )

    crest_db = peak_dbfs - active_rms_dbfs
    assert crest_db >= 8.0, f"Expected crest factor >= 8.0 dB, got {crest_db:.3f} dB"

    for _, start_s, end_s in EXPECTED_VIDEO_CHAPTERS:
        i0 = int(start_s * framerate) * nch
        i1 = min(total_samples, int(end_s * framerate) * nch)
        win = samples[i0 : i1 : nch * 4]
        chap_rms = math.sqrt(sum(float(x) * float(x) for x in win) / len(win))
        assert chap_rms > 40.0, f"Silent WAV chapter [{start_s}, {end_s}] rms={chap_rms}"

    aac_proc = subprocess.run(
        [
            str(FFMPEG_BIN),
            "-v",
            "error",
            "-i",
            str(MP4_PATH),
            "-f",
            "s16le",
            "-ac",
            "1",
            "-ar",
            "22050",
            "pipe:1",
        ],
        capture_output=True,
        timeout=25,
        check=True,
    )
    aac_count = len(aac_proc.stdout) // 2
    aac_samples = struct.unpack(f"<{aac_count}h", aac_proc.stdout[: aac_count * 2])
    for _, s_sec, e_sec in EXPECTED_VIDEO_CHAPTERS:
        i0 = int(s_sec * 22050)
        i1 = min(aac_count, int(e_sec * 22050))
        seg = aac_samples[i0:i1]
        seg_rms = math.sqrt(sum(float(v) * float(v) for v in seg) / len(seg))
        seg_peak = max(abs(v) for v in seg)
        assert seg_rms >= 80.0
        assert seg_peak < 32700


def test_ah_t1_14_hyperframes_30s_video_poster_and_6_cue_vtt_refresh(
    anon_client: StrideE2EClient,
) -> None:
    comp = inspect_hyperframes_composition(HYPERFRAMES_HTML_PATH)
    assert comp["root_attrs"] is not None
    assert comp["root_attrs"].get("data-width") == "1080"
    assert comp["root_attrs"].get("data-height") == "1920"
    assert "https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js" in comp["external_scripts"]

    tl_vm = evaluate_hyperframes_timeline_in_node(HYPERFRAMES_HTML_PATH)
    assert tl_vm["registeredSync"] is True
    assert tl_vm["paused"] is True
    assert abs(float(tl_vm["duration"]) - 30.0) < 1e-6

    txt = comp["rendered_text"].lower()
    for preserved_headline in (
        "know where your time goes",
        "log daily effort in two taps",
        "turn discomfort and excuses into action",
        "tie daily discipline to measured results",
        "plan together without losing privacy",
        "own your hours",
        "beat your records",
        "get results",
    ):
        assert preserved_headline in txt
    for chip in (
        "avoiding discomfort",
        "distracted",
        "underestimated time",
        "low energy",
        "real emergency",
    ):
        assert chip in txt
    assert any(tok in txt for tok in ("cue", "stack", "identity", "cheer", "never miss twice"))

    mp4_meta = probe_mp4_streams_and_format(MP4_PATH)
    assert mp4_meta["video_stream"]["codec_name"] == "h264"
    assert int(mp4_meta["video_stream"]["width"]) == 1080
    assert int(mp4_meta["video_stream"]["height"]) == 1920
    assert mp4_meta["video_stream"]["pix_fmt"] == "yuv420p"
    assert mp4_meta["audio_stream"]["codec_name"] == "aac"
    assert 29.85 <= mp4_meta["duration"] <= 30.15
    assert mp4_meta["size_bytes"] < 5 * 1024 * 1024

    bmff = inspect_iso_bmff_atoms(MP4_PATH)
    assert bmff["is_faststart"] is True
    assert bmff["moov_offset"] < bmff["mdat_offset"]

    range_res = anon_client.get(
        "/static/media/stride-overview-30s.mp4",
        headers={"Range": "bytes=0-1023"},
    )
    assert range_res.status_code == 206
    assert len(range_res.content) == 1024

    poster_info = inspect_rgba_png(POSTER_PNG_PATH, expected_size=(1080, 1920))
    assert poster_info["valid"] is True, poster_info["errors"]

    raw_vtt_bytes = VTT_PATH.read_bytes()
    assert not raw_vtt_bytes.startswith(b"\xef\xbb\xbf"), "WebVTT must not carry UTF-8 BOM"
    vtt_res = parse_and_validate_webvtt(VTT_PATH)
    assert vtt_res["valid"] is True, vtt_res["errors"]
    assert len(vtt_res["cues"]) == 6
    joined_vtt = " ".join(c["text"] for c in vtt_res["cues"]).lower()
    for required_word in ("time", "two taps", "measured results", "privacy", "stride"):
        assert required_word in joined_vtt


# ===========================================================================
# Tier 2 — Boundary, Negative, Security & Exclusion Cases (13 Tests: t2_01..13)
# ===========================================================================


def test_ah_t2_01_empty_string_explicit_clear_vs_none_preserve_matrix(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    cat_id = ana.category_map()["Self-improvement"]["category_id"]

    anchor = ana.post(
        "/api/plan/activities",
        json={
            "title": "Anchor Coffee",
            "category_id": cat_id,
            "kind": "yes_no",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]

    act = ana.post(
        "/api/plan/activities",
        json={
            "title": "Full Habit",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "minimum_version": "2-min starter",
            "identity_label": "Reader",
            "cue_time": "08:15",
            "cue_location": "Armchair",
            "stack_after_activity_id": anchor["activity_id"],
            "stack_after_text": "After breakfast",
            "reward_bundle": "Matcha latte",
            "friction_plan": "Phone away",
        },
    ).json()["activity"]

    goal = ana.post(
        "/api/goals",
        json={"title": "Read 24 Books", "identity_statement": "I am an avid reader"},
    ).json()["goal"]
    assert goal["identity_statement"] == "I am an avid reader"

    # Explicit "" on Goal clears identity_statement
    goal_cleared = ana.post(
        "/api/goals",
        json={"goal_id": goal["goal_id"], "title": "Read 24 Books", "identity_statement": ""},
    ).json()["goal"]
    assert goal_cleared["identity_statement"] == ""

    # Clear each Activity field one-by-one while omitting previously untouched fields (preserved!)
    clear_steps: list[tuple[str, Any]] = [
        ("minimum_version", ""),
        ("identity_label", ""),
        ("cue_time", None),
        ("cue_location", ""),
        ("stack_after_activity_id", None),
        ("stack_after_text", ""),
        ("reward_bundle", ""),
        ("friction_plan", ""),
    ]
    expected_current: dict[str, Any] = {
        "minimum_version": "2-min starter",
        "identity_label": "Reader",
        "cue_time": "08:15",
        "cue_location": "Armchair",
        "stack_after_activity_id": anchor["activity_id"],
        "stack_after_text": "After breakfast",
        "reward_bundle": "Matcha latte",
        "friction_plan": "Phone away",
    }

    for field_to_clear, expected_after in clear_steps:
        res = ana.post(
            "/api/plan/activities",
            json={
                "activity_id": act["activity_id"],
                "title": "Full Habit",
                "category_id": cat_id,
                "kind": "duration",
                "daily_target": 30,
                "schedule_days": [0, 1, 2, 3, 4, 5, 6],
                field_to_clear: "",
            },
        )
        assert res.status_code == 200, f"Clearing {field_to_clear} failed: {res.text}"
        updated = res.json()["activity"]
        expected_current[field_to_clear] = expected_after
        for k, exp_val in expected_current.items():
            assert updated[k] == exp_val, f"After clearing {field_to_clear}, expected {k}={exp_val!r}, got {updated[k]!r}"


def test_ah_t2_02_input_length_control_chars_and_hhmm_validation_422(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    cat_id = auth_client.category_map()["Core work"]["category_id"]

    # Over-length Goal identity_statement (max 160)
    assert (
        auth_client.post(
            "/api/goals",
            json={"title": "Valid Goal", "identity_statement": "a" * 160},
        ).status_code
        == 200
    )
    assert (
        auth_client.post(
            "/api/goals",
            json={"title": "Overlong Goal", "identity_statement": "a" * 161},
        ).status_code
        == 422
    )

    # Over-length Activity fields
    overlong_cases = [
        {"identity_label": "b" * 81},
        {"cue_location": "c" * 81},
        {"stack_after_text": "d" * 101},
        {"reward_bundle": "e" * 121},
        {"friction_plan": "f" * 161},
    ]
    for bad_fields in overlong_cases:
        res = auth_client.post(
            "/api/plan/activities",
            json={"title": "Len Probe", "category_id": cat_id, "kind": "duration", "daily_target": 15, **bad_fields},
        )
        assert res.status_code == 422, f"Expected 422 for {bad_fields.keys()}, got {res.status_code}"

    # ASCII control chars (\x00, \x07, \x1f)
    for ctrl in ("\x00", "\x07", "\x1f"):
        g_ctrl = auth_client.post(
            "/api/goals",
            json={"title": "Ctrl Goal", "identity_statement": f"Bad{ctrl}text"},
        )
        assert g_ctrl.status_code == 422
        a_ctrl = auth_client.post(
            "/api/plan/activities",
            json={"title": "Ctrl Act", "category_id": cat_id, "kind": "avoid", "friction_plan": f"Swap{ctrl}plan"},
        )
        assert a_ctrl.status_code == 422

    # Lone UTF-16 surrogate in raw JSON body -> sanitized 422 JSON
    e2e_harness.clock.advance_by(minutes=2)
    raw_surrogate = '{"title":"Surrogate Goal","identity_statement":"Bad \\ud800 surrogate"}'
    sur_res = auth_client.http.post(
        "/api/goals",
        content=raw_surrogate.encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "X-CSRF-Token": auth_client.csrf_token or "",
        },
    )
    assert sur_res.status_code == 422
    assert isinstance(sur_res.json().get("detail"), list)

    # Invalid HH:MM cue_time strings
    for bad_hhmm in ("24:00", "9:30", "12:60", "abc"):
        t_res = auth_client.post(
            "/api/plan/activities",
            json={
                "title": "Bad Time",
                "category_id": cat_id,
                "kind": "duration",
                "daily_target": 15,
                "cue_time": bad_hhmm,
            },
        )
        assert t_res.status_code == 422, f"Expected 422 for cue_time={bad_hhmm!r}"


def test_ah_t2_03_habit_stack_self_link_cycles_archived_anchor_and_foreign_404(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    eri = dual_backend_harness.onboard_household_member(
        ana,
        email="eri@example.com",
        name="Eri",
    )
    ana_cat = ana.category_map()["Core work"]["category_id"]
    eri_cat = eri.category_map()["Core work"]["category_id"]

    a = ana.post(
        "/api/plan/activities",
        json={"title": "Habit A", "category_id": ana_cat, "kind": "duration", "daily_target": 15, "cue_time": "09:00"},
    ).json()["activity"]
    b = ana.post(
        "/api/plan/activities",
        json={
            "title": "Habit B",
            "category_id": ana_cat,
            "kind": "duration",
            "daily_target": 15,
            "stack_after_activity_id": a["activity_id"],
            "stack_after_text": "Fallback when A archived",
        },
    ).json()["activity"]
    c = ana.post(
        "/api/plan/activities",
        json={
            "title": "Habit C",
            "category_id": ana_cat,
            "kind": "duration",
            "daily_target": 15,
            "stack_after_activity_id": b["activity_id"],
        },
    ).json()["activity"]
    archived_act = ana.post(
        "/api/plan/activities",
        json={"title": "Archived Anchor", "category_id": ana_cat, "kind": "yes_no", "daily_target": 1, "archived": True},
    ).json()["activity"]
    eri_act = eri.post(
        "/api/plan/activities",
        json={"title": "Eri Foreign Habit", "category_id": eri_cat, "kind": "duration", "daily_target": 20},
    ).json()["activity"]

    def _update_stack(act_obj: dict[str, Any], stack_id: str) -> Any:
        return ana.post(
            "/api/plan/activities",
            json={
                "activity_id": act_obj["activity_id"],
                "title": act_obj["title"],
                "category_id": ana_cat,
                "kind": act_obj["kind"],
                "daily_target": act_obj["daily_target"],
                "stack_after_activity_id": stack_id,
            },
        )

    # Self-link A -> A (422), 2-cycle A -> B -> A (422), 3-cycle A -> B -> C -> A (422)
    assert _update_stack(a, a["activity_id"]).status_code == 422
    assert _update_stack(a, b["activity_id"]).status_code == 422
    assert _update_stack(a, c["activity_id"]).status_code == 422

    # Malformed stack_after_activity_id (422) and archived anchor (422)
    assert _update_stack(a, "../bad_id").status_code == 422
    assert _update_stack(a, archived_act["activity_id"]).status_code == 422

    # Nonexistent ID (404) and foreign tenant's activity_id (404 without leaking existence)
    assert _update_stack(a, "act_nonexistent_999999").status_code == 404
    assert _update_stack(a, eri_act["activity_id"]).status_code == 404

    # Archive active anchor A while follower B still points to A -> Today falls back gracefully
    arch_a = ana.post(
        "/api/plan/activities",
        json={
            "activity_id": a["activity_id"],
            "title": a["title"],
            "category_id": ana_cat,
            "kind": a["kind"],
            "daily_target": a["daily_target"],
            "archived": True,
        },
    )
    assert arch_a.status_code == 200, arch_a.text

    today = ana.get("/api/today")
    assert today.status_code == 200, today.text
    cards = _activity_cards_by_id(today.json())
    assert a["activity_id"] not in cards
    assert cards[b["activity_id"]]["stack_after_label"] == "Fallback when A archived"
    assert [x["activity_id"] for x in today.json()["activities"]] == [
        b["activity_id"],
        c["activity_id"],
    ]


def test_ah_t2_04_anti_exploit_same_day_vote_cap_and_slip_zero_vote_rule(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    cat_id = ana.category_map()["Self-improvement"]["category_id"]

    gym = ana.post(
        "/api/plan/activities",
        json={
            "title": "Gym",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 60,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]
    no_sugar = ana.post(
        "/api/plan/activities",
        json={
            "title": "No Sugar",
            "category_id": cat_id,
            "kind": "avoid",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]
    goal_main = ana.post(
        "/api/goals",
        json={
            "title": "Fit & Clean",
            "linked_activity_ids": [gym["activity_id"], no_sugar["activity_id"]],
            "identity_statement": "Healthy athlete",
        },
    ).json()["goal"]

    # Log +15m four times on same day -> votes_30d == 1 and votes_total == 1 (never 4!)
    for chunk in range(1, 5):
        r = ana.post(
            "/api/log",
            json={
                "activity_id": gym["activity_id"],
                "category_id": cat_id,
                "minutes": 15,
                "idempotency_key": f"same-day-chunk-{chunk}",
            },
        ).json()
        assert r["identity_vote"]["votes_30d"] == 1
        assert r["identity_vote"]["votes_total"] == 1

    # Log outcome="kept" (+1 vote -> 2) then outcome="slip" on same day -> slip overrides kept (0 votes for avoid day!)
    kept_res = ana.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": cat_id, "outcome": "kept", "idempotency_key": "ns-kept"},
    ).json()
    assert kept_res["identity_vote"]["votes_total"] == 2

    slip_res = ana.post(
        "/api/log",
        json={"activity_id": no_sugar["activity_id"], "category_id": cat_id, "outcome": "slip", "idempotency_key": "ns-slip"},
    ).json()
    assert slip_res["identity_vote"] is None

    goals_by_id = {g["goal"]["goal_id"]: g for g in ana.get("/api/goals").json()["goals"]}
    assert goals_by_id[goal_main["goal_id"]]["identity_votes_total"] == 1
    today_cards = _activity_cards_by_id(ana.get("/api/today").json())
    assert today_cards[no_sugar["activity_id"]]["avoid_days_kept"] == 0

    # Empty goal identity_statement + empty activity identity_label -> identity_vote is None
    plain_act = ana.post(
        "/api/plan/activities",
        json={"title": "Plain Stretch", "category_id": cat_id, "kind": "yes_no", "daily_target": 1},
    ).json()["activity"]
    ana.post(
        "/api/goals",
        json={"title": "Plain Goal", "linked_activity_ids": [plain_act["activity_id"]], "identity_statement": ""},
    )
    plain_log = ana.post(
        "/api/log",
        json={"activity_id": plain_act["activity_id"], "category_id": cat_id, "outcome": "done", "idempotency_key": "plain-1"},
    ).json()
    assert plain_log["identity_vote"] is None

    # Active goal with empty identity_statement + non-empty activity.identity_label -> goal_id/title + activity.identity_label
    fallback_act = ana.post(
        "/api/plan/activities",
        json={
            "title": "Evening Read",
            "category_id": cat_id,
            "kind": "yes_no",
            "daily_target": 1,
            "identity_label": "Curious reader",
        },
    ).json()["activity"]
    empty_id_goal = ana.post(
        "/api/goals",
        json={
            "title": "Annual Reading Target",
            "linked_activity_ids": [fallback_act["activity_id"]],
            "identity_statement": "",
        },
    ).json()["goal"]
    fb_log = ana.post(
        "/api/log",
        json={"activity_id": fallback_act["activity_id"], "category_id": cat_id, "outcome": "done", "idempotency_key": "fb-1"},
    ).json()
    assert fb_log["identity_vote"] == {
        "goal_id": empty_id_goal["goal_id"],
        "goal_title": "Annual Reading Target",
        "identity_statement": "Curious reader",
        "votes_30d": 1,
        "votes_total": 1,
    }


def test_ah_t2_05_never_miss_twice_skips_unscheduled_rest_days_and_slips_resolve_risk(
    dual_backend_harness: E2EHarness,
) -> None:
    # Mon 2026-11-09: create Mon/Wed/Fri ([0, 2, 4]) build habit + daily avoid habit
    dual_backend_harness.clock.set_local("2026-11-09", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    cat_id = ana.category_map()["Self-improvement"]["category_id"]

    mwf = ana.post(
        "/api/plan/activities",
        json={
            "title": "MWF Kettlebell",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [0, 2, 4],
        },
    ).json()["activity"]
    avd = ana.post(
        "/api/plan/activities",
        json={
            "title": "No Midnight Snack",
            "category_id": cat_id,
            "kind": "avoid",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]

    # Meet Mon Nov 9 on MWF; miss Wed Nov 11 on MWF
    ana.post(
        "/api/log",
        json={"activity_id": mwf["activity_id"], "category_id": cat_id, "minutes": 30, "idempotency_key": "mwf-mon"},
    )

    # Thu Nov 12 (rest day for MWF, avd missed Wed Nov 11): MWF not due -> at_risk_of_miss_twice is False
    dual_backend_harness.clock.set_local("2026-11-12", "09:00", "UTC")
    thu_cards = _activity_cards_by_id(ana.get("/api/today").json())
    if mwf["activity_id"] in thu_cards:
        assert thu_cards[mwf["activity_id"]]["due_today"] is False
        assert thu_cards[mwf["activity_id"]]["at_risk_of_miss_twice"] is False

    # Avoid habit missed Wed Nov 11 -> on Thu Nov 12 starts at_risk_of_miss_twice=True; logging slip resolves risk (NOT rescued!)
    assert thu_cards[avd["activity_id"]]["at_risk_of_miss_twice"] is True
    ana.post(
        "/api/log",
        json={"activity_id": avd["activity_id"], "category_id": cat_id, "outcome": "slip", "idempotency_key": "avd-thu-slip"},
    )
    thu_after_slip = _activity_cards_by_id(ana.get("/api/today").json())
    assert thu_after_slip[avd["activity_id"]]["at_risk_of_miss_twice"] is False
    assert thu_after_slip[avd["activity_id"]]["rescued_miss_twice_today"] is False

    # Fri Nov 13 (next scheduled due day for MWF after missed Wed Nov 11, skipping Thu rest day!)
    dual_backend_harness.clock.set_local("2026-11-13", "09:00", "UTC")
    fri_cards = _activity_cards_by_id(ana.get("/api/today").json())
    assert fri_cards[mwf["activity_id"]]["previous_due_date"] == "2026-11-11"
    assert fri_cards[mwf["activity_id"]]["at_risk_of_miss_twice"] is True
    assert fri_cards[mwf["activity_id"]]["rescued_miss_twice_today"] is False


def test_ah_t2_06_me_cold_start_consistency_delta_none_and_empty_activities_chain(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )

    # 0 activities at all -> 30 "not_due" items and consistency_7d_delta_pct is None
    me_empty = ana.get("/api/me").json()
    assert me_empty["consistency_7d_delta_pct"] is None
    assert len(me_empty["chain_30d"]) == 30
    assert all(item["status"] == "not_due" for item in me_empty["chain_30d"])

    # Create Day-1 activity today (0 due days in prior 7d [today-13d .. today-7d]) -> delta remains None
    cat_id = ana.category_map()["Core work"]["category_id"]
    ana.post(
        "/api/plan/activities",
        json={"title": "Day 1 Focus", "category_id": cat_id, "kind": "duration", "daily_target": 30},
    )
    me_day1 = ana.get("/api/me").json()
    assert me_day1["consistency_7d_delta_pct"] is None
    assert len(me_day1["chain_30d"]) == 30
    assert all(item["status"] == "not_due" for item in me_day1["chain_30d"][:-1])
    assert me_day1["chain_30d"][-1]["status"] == "pending"


def test_ah_t2_07_goal_momentum_priority_tie_breakers_and_flat_metric_plateau(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-10-27", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    cat_id = ana.category_map()["Self-improvement"]["category_id"]

    act_20d = ana.post(
        "/api/plan/activities",
        json={
            "title": "SteadyZone2",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]

    g_flat = ana.post(
        "/api/goals",
        json={"title": "Body Recomp", "linked_activity_ids": [act_20d["activity_id"]]},
    ).json()["goal"]
    m_flat = ana.post(
        f"/api/goals/{g_flat['goal_id']}/metrics",
        json={"name": "Waist", "unit": "cm", "direction": "decrease", "baseline": 100.0, "target": 80.0},
    ).json()["metric"]
    # 35% progress (>= 25% and < 50%) recorded before 14d window and flat inside 14d window
    ana.post(
        f"/api/metrics/{m_flat['metric_id']}/measurements",
        json={"value": 93.0, "local_date": "2026-10-30"},
    )

    for step in range(21):
        d_iso = (date(2026, 10, 27) + timedelta(days=step)).isoformat()
        dual_backend_harness.clock.set_local(d_iso, "09:00", "UTC")
        ana.post(
            "/api/log",
            json={"activity_id": act_20d["activity_id"], "category_id": cat_id, "minutes": 30, "idempotency_key": f"z2-{d_iso}"},
        )
        if d_iso in ("2026-11-03", "2026-11-16"):
            ana.post(
                f"/api/metrics/{m_flat['metric_id']}/measurements",
                json={"value": 93.0, "local_date": d_iso},
            )

    # Create an activity with exact 4 due days in 14d (created 2026-11-13 -> Nov 13..16 = 4 due days)
    dual_backend_harness.clock.set_local("2026-11-13", "09:00", "UTC")
    act_4d = ana.post(
        "/api/plan/activities",
        json={"title": "4-Day Habit", "category_id": cat_id, "kind": "yes_no", "daily_target": 1},
    ).json()["activity"]
    for d_iso in ("2026-11-13", "2026-11-14", "2026-11-15", "2026-11-16"):
        dual_backend_harness.clock.set_local(d_iso, "09:30", "UTC")
        ana.post(
            "/api/log",
            json={"activity_id": act_4d["activity_id"], "category_id": cat_id, "outcome": "done", "idempotency_key": f"a4-{d_iso}"},
        )

    # Priority 1: status="achieved" with < 5 due days beats "getting_started"
    g_status_ach = ana.post(
        "/api/goals",
        json={"title": "Explicit Achieved", "linked_activity_ids": [act_4d["activity_id"]], "status": "achieved"},
    ).json()["goal"]

    # Priority 2: due_days_14d == 4 (< 5) resolves to "getting_started" despite 100% effort
    g_four = ana.post(
        "/api/goals",
        json={"title": "Day 4 Goal", "linked_activity_ids": [act_4d["activity_id"]]},
    ).json()["goal"]

    views = {
        item["goal"]["goal_id"]: item
        for item in ana.get("/api/goals?include_archived=true").json()["goals"]
    }
    assert views[g_status_ach["goal_id"]]["momentum_signal"]["state"] == "achieved"
    assert views[g_four["goal_id"]]["momentum_signal"]["due_days_14d"] == 4
    assert views[g_four["goal_id"]]["momentum_signal"]["state"] == "getting_started"
    assert views[g_flat["goal_id"]]["momentum_signal"]["state"] == "plateau_stay_course"


def test_ah_t2_08_goldilocks_cold_start_floors_caps_noop_and_max_3_limit(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-03", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    cat_id = ana.category_map()["Core work"]["category_id"]

    # Floor & cap boundary activities (must produce 0 suggestions!)
    dur_floor = ana.post(
        "/api/plan/activities",
        json={"title": "Floor 10m", "category_id": cat_id, "kind": "duration", "daily_target": 10, "minimum_version": "2m"},
    ).json()["activity"]
    cnt_floor = ana.post(
        "/api/plan/activities",
        json={"title": "Floor 2c", "category_id": cat_id, "kind": "count", "daily_target": 2, "minimum_version": "1c"},
    ).json()["activity"]
    dur_cap = ana.post(
        "/api/plan/activities",
        json={"title": "Cap 180m", "category_id": cat_id, "kind": "duration", "daily_target": 180, "minimum_version": "5m"},
    ).json()["activity"]
    cnt_cap = ana.post(
        "/api/plan/activities",
        json={"title": "Cap 500c", "category_id": cat_id, "kind": "count", "daily_target": 500, "quick_increments": [100], "minimum_version": "10c"},
    ).json()["activity"]
    # 13/14 = 93% >= 90%, but missed yesterday (offset=12) -> suppressed by last-5-due-days guard
    miss_recent = ana.post(
        "/api/plan/activities",
        json={"title": "Recent Miss 50m", "category_id": cat_id, "kind": "duration", "daily_target": 50, "minimum_version": "5m"},
    ).json()["activity"]
    # 13/13 completed days met (13/14 = 93% >= 90%) while today_local (offset=13) has 0 entries -> allowed!
    unlogged_today_ok = ana.post(
        "/api/plan/activities",
        json={"title": "Steady 50m", "category_id": cat_id, "kind": "duration", "daily_target": 50, "minimum_version": "5m"},
    ).json()["activity"]

    for offset in range(14):
        d_iso = (date(2026, 11, 3) + timedelta(days=offset)).isoformat()
        dual_backend_harness.clock.set_local(d_iso, "10:00", "UTC")
        ana.post(
            "/api/log",
            json={"activity_id": dur_cap["activity_id"], "category_id": cat_id, "minutes": 180, "idempotency_key": f"dc-{d_iso}"},
        )
        ana.post(
            "/api/log",
            json={"activity_id": cnt_cap["activity_id"], "category_id": cat_id, "count_value": 500, "idempotency_key": f"cc-{d_iso}"},
        )
        if offset != 12:
            ana.post(
                "/api/log",
                json={"activity_id": miss_recent["activity_id"], "category_id": cat_id, "minutes": 50, "idempotency_key": f"mr-{d_iso}"},
            )
        if offset < 13:
            ana.post(
                "/api/log",
                json={"activity_id": unlogged_today_ok["activity_id"], "category_id": cat_id, "minutes": 50, "idempotency_key": f"ut-{d_iso}"},
            )

    # Cold-start habit created 3 days ago (4 due days < 5)
    dual_backend_harness.clock.set_local("2026-11-13", "09:00", "UTC")
    cold_act = ana.post(
        "/api/plan/activities",
        json={"title": "Cold Start 60m", "category_id": cat_id, "kind": "duration", "daily_target": 60, "minimum_version": ""},
    ).json()["activity"]

    dual_backend_harness.clock.set_local("2026-11-16", "10:00", "UTC")
    sugg_1 = ana.get("/api/plan?period=today").json()["goldilocks_suggestions"]
    sugg_ids_1 = {s["activity_id"] for s in sugg_1}
    assert dur_floor["activity_id"] not in sugg_ids_1
    assert cnt_floor["activity_id"] not in sugg_ids_1
    assert dur_cap["activity_id"] not in sugg_ids_1
    assert cnt_cap["activity_id"] not in sugg_ids_1
    assert miss_recent["activity_id"] not in sugg_ids_1
    assert cold_act["activity_id"] not in sugg_ids_1
    assert unlogged_today_ok["activity_id"] in sugg_ids_1

    # Add 6 struggling qualifying habits on Nov 3 -> advance to Nov 16 and verify <= 3 cap
    dual_backend_harness.clock.set_local("2026-11-03", "09:00", "UTC")
    bob = dual_backend_harness.create_authenticated_actor(
        email="admin@example.com",
        name="AdminBob",
        timezone_name="UTC",
    )
    bob_cat = bob.category_map()["Core work"]["category_id"]
    for i in range(6):
        bob.post(
            "/api/plan/activities",
            json={
                "title": f"Heavy Habit {i}",
                "category_id": bob_cat,
                "kind": "duration",
                "daily_target": 90,
                "minimum_version": "2m",
            },
        )
    dual_backend_harness.clock.set_local("2026-11-10", "09:00", "UTC")
    bob.get("/api/auth/session")
    dual_backend_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    bob_sugg = bob.get("/api/plan?period=today").json()["goldilocks_suggestions"]
    assert len(bob_sugg) == 3


def test_ah_t2_09_household_cheer_csrf_self_cross_household_and_schema_guards(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-16", "10:00", "UTC")
    anon = dual_backend_harness.make_actor()
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    solo_admin = dual_backend_harness.create_authenticated_actor(
        email="admin@example.com",
        name="SoloAdmin",
        timezone_name="UTC",
    )

    ana_id = ana.user["user_id"]
    solo_id = solo_admin.user["user_id"]

    # Unauthenticated -> 401
    assert (
        anon.post(
            "/api/family/cheers",
            json={"recipient_user_id": ana_id, "cheer_code": "streak"},
            include_csrf=False,
        ).status_code
        == 401
    )

    # Solo user (no household yet) -> 403
    assert (
        solo_admin.post(
            "/api/family/cheers",
            json={"recipient_user_id": ana_id, "cheer_code": "streak"},
        ).status_code
        == 403
    )

    # Onboard Eri into Ana's household; SoloAdmin creates separate Household B
    eri = dual_backend_harness.onboard_household_member(ana, email="eri@example.com", name="Eri")
    eri_id = eri.user["user_id"]
    assert solo_admin.post("/api/family/households", json={"name": "Other Home"}).status_code == 200

    # Missing / wrong X-CSRF-Token -> 403
    assert (
        ana.post(
            "/api/family/cheers",
            json={"recipient_user_id": eri_id, "cheer_code": "streak"},
            include_csrf=False,
        ).status_code
        == 403
    )
    assert (
        ana.post(
            "/api/family/cheers",
            json={"recipient_user_id": eri_id, "cheer_code": "streak"},
            csrf_override="wrong.csrf",
        ).status_code
        == 403
    )

    # Self-cheer -> 422
    assert (
        ana.post(
            "/api/family/cheers",
            json={"recipient_user_id": ana_id, "cheer_code": "streak"},
        ).status_code
        == 422
    )

    # Invalid cheer_code, malformed recipient_user_id, or forbidden free-text field -> 422
    assert (
        ana.post(
            "/api/family/cheers",
            json={"recipient_user_id": eri_id, "cheer_code": "custom_chat"},
        ).status_code
        == 422
    )
    assert (
        ana.post(
            "/api/family/cheers",
            json={"recipient_user_id": "../bad/id", "cheer_code": "streak"},
        ).status_code
        == 422
    )
    assert (
        ana.post(
            "/api/family/cheers",
            json={"recipient_user_id": eri_id, "cheer_code": "streak", "message": "free text"},
        ).status_code
        == 422
    )

    # Cross-household valid user -> 403
    assert (
        ana.post(
            "/api/family/cheers",
            json={"recipient_user_id": solo_id, "cheer_code": "streak"},
        ).status_code
        == 403
    )


def test_ah_t2_10_household_cheer_privacy_lockdown_403_and_card_key_omission(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-16", "10:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    eri = dual_backend_harness.onboard_household_member(ana, email="eri@example.com", name="Eri")
    assert eri.post("/api/me/settings", json={"timezone": "UTC"}).status_code == 200
    eri_id = eri.user["user_id"]

    # Send a valid cheer while Eri shares default summary stats
    ok_cheer = ana.post(
        "/api/family/cheers",
        json={"recipient_user_id": eri_id, "cheer_code": "keep_going"},
    )
    assert ok_cheer.status_code == 200
    assert len(ana.get("/api/family").json()["recent_cheers"]) == 1
    assert len(eri.get("/api/today").json()["recent_cheers"]) == 1

    # Eri disables share_points, share_streaks, and share_plan_vs_actual while keeping share_sent_task_status=True
    lock_res = eri.update_sharing(
        share_points=False,
        share_streaks=False,
        share_plan_vs_actual=False,
        share_sent_task_status=True,
    )
    assert lock_res.status_code == 200, lock_res.text

    fam_ana = ana.get("/api/family").json()
    eri_card = _member_card_for(fam_ana, eri_id)
    assert "can_cheer" not in eri_card
    assert "cheered_today" not in eri_card
    assert fam_ana["recent_cheers"] == []
    assert eri.get("/api/today").json()["recent_cheers"] == []

    # Sending cheer to locked-down recipient on next day -> 403
    dual_backend_harness.clock.set_local("2026-11-17", "10:00", "UTC")
    blocked = ana.post(
        "/api/family/cheers",
        json={"recipient_user_id": eri_id, "cheer_code": "streak"},
    )
    assert blocked.status_code == 403


def test_ah_t2_11_excluded_optional_modules_n1_contracts_and_n2_gateway_timer_absent(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-16", "10:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    eri = dual_backend_harness.onboard_household_member(ana, email="eri@example.com", name="Eri")

    # N1 (HabitContract) must NOT exist
    n1_res = ana.post("/api/family/contracts", json={"partner_user_id": eri.user["user_id"]})
    assert n1_res.status_code in (404, 405)
    fam = ana.get("/api/family").json()
    exp = ana.get("/api/me/export").json()
    assert "contracts" not in fam and "habit_contracts" not in fam
    assert "contracts" not in exp and "habit_contracts" not in exp

    # N2 (120s gateway timer) must NOT exist; 125s (< 600s) does NOT complete hard-task timer
    work_cat = ana.category_map()["Core work"]["category_id"]
    hard_task = ana.post(
        "/api/tasks",
        json={
            "title": "Deep Architecture Doc",
            "category_id": work_cat,
            "planned_date": "2026-11-16",
            "estimated_minutes": 45,
            "is_hard_task": True,
        },
    ).json()["task"]

    assert (
        ana.post(f"/api/tasks/{hard_task['task_id']}/hard-timer", json={"action": "start"}).status_code
        == 200
    )
    dual_backend_harness.clock.advance_by(seconds=125)
    early_finish = ana.post(
        f"/api/tasks/{hard_task['task_id']}/hard-timer",
        json={"action": "finish"},
    )
    if early_finish.status_code == 200:
        ef_json = early_finish.json()
        assert ef_json["timer_completed"] is False
        assert ef_json["points_awarded"] == 0
    else:
        assert early_finish.status_code in (400, 409, 422)


def test_ah_t2_12_frontend_summary_nesting_ban_today_zero_new_tooltips_and_me_2_forms() -> None:
    res = run_node_esm(
        r"""
        const { renderTodayView } = await import("./views/today.js");
        const { renderPlanView } = await import("./views/plan.js");
        const { renderGoalsView } = await import("./views/goals.js");
        const { renderFamilyView } = await import("./views/family.js");
        const { renderMeView } = await import("./views/me.js");

        const doc = createTrackedMemoryDocument();
        const boxes = {
          today: doc.createElement("div"),
          plan: doc.createElement("div"),
          goalsEmpty: doc.createElement("div"),
          goalsPop: doc.createElement("div"),
          family: doc.createElement("div"),
          me: doc.createElement("div"),
        };
        for (const b of Object.values(boxes)) doc.body.appendChild(b);

        renderTodayView(boxes.today, {
          data: {
            local_date: "2026-11-22",
            pace: { status: "behind", categories: [] },
            hard_task: { task_id: "t1", title: "Hard", carry_over_count: 1, estimated_minutes: 30, category_id: "c1" },
            activities: [{ activity_id: "a1", title: "Gym", category_id: "c1", category_color: "#6C9E78", kind: "duration", daily_target: 30, logged_today_minutes: 0, logged_today_count: 0, is_met_today: false, quick_increments: [15], minimum_version: "2m", current_streak: 0, at_risk_of_miss_twice: true, consistency_7d: { days_met: 0, days_due: 1, pct: 0, week_strip: [] } }],
            tasks: [],
            due_measurements: [],
            recent_cheers: [{ cheer_id: "c1", sender_display_name: "Eri", cheer_code: "streak", label: "Nice", local_date: "2026-11-22" }],
          },
          state: {},
          actions: {},
          doc,
        });
        renderPlanView(boxes.plan, {
          data: { period: "today", budget: { tracked_hours_per_day: 10, allocations: [] }, categories: [{ category_id: "c1", name: "Work", color: "#2F66D0" }], activities: [], capacity_strip: [], plan_vs_actual: { categories: [] }, week_tasks: [] },
          state: {},
          actions: {},
          doc,
        });
        renderGoalsView(boxes.goalsEmpty, { data: { goals: [] }, state: {}, actions: {}, doc });
        renderGoalsView(boxes.goalsPop, {
          data: {
            goals: [
              { goal: { goal_id: "g1", title: "G1", identity_statement: "Id1", status: "active" }, metrics: [], linked_activities: [] },
              { goal: { goal_id: "g2", title: "G2", identity_statement: "Id2", status: "active" }, metrics: [], linked_activities: [] },
            ],
          },
          state: {},
          actions: {},
          doc,
        });
        renderFamilyView(boxes.family, {
          data: { household: { household_id: "h1", name: "Home" }, role: "admin", members: [{ user_id: "u2", name: "Eri", can_cheer: true, cheered_today: false }], inbox_requests: [], sent_requests: [], invitations: [] },
          state: {},
          actions: {},
          doc,
        });
        renderMeView(boxes.me, {
          data: {
            user: { name: "Ana", email_masked: "a***@b.c" },
            sharing: {},
            total_points: 500,
            score_events_total_check: 490,
            categories: [],
            consistency_7d_delta_pct: -8,
            chain_30d: Array.from({ length: 30 }, (_, i) => ({ local_date: `2026-11-${String((i % 28) + 1).padStart(2, "0")}`, status: "met" })),
          },
          actions: {},
          doc,
        });

        function hasSummaryAncestor(node) {
          let cur = node.parentNode;
          while (cur) {
            if (cur.tagName && cur.tagName.toLowerCase() === "summary") return true;
            cur = cur.parentNode;
          }
          return false;
        }

        const allButtonsAndTips = [
          ...doc.querySelectorAll("button"),
          ...doc.querySelectorAll(".help-tip-anchor"),
          ...doc.querySelectorAll(".help-tip-btn"),
        ];
        const nestedInSummary = allButtonsAndTips.filter(hasSummaryAncestor).length;

        emitResult({
          nestedInSummary,
          todayTopics: boxes.today.querySelectorAll(".help-tip-anchor").map((n) => n.getAttribute("data-help-topic")).sort(),
          goalsEmptyTopics: boxes.goalsEmpty.querySelectorAll(".help-tip-anchor").map((n) => n.getAttribute("data-help-topic")),
          goalsPopTopics: boxes.goalsPop.querySelectorAll(".help-tip-anchor").map((n) => n.getAttribute("data-help-topic")),
          meForms: boxes.me.querySelectorAll("form").length,
          meWarningBadges: boxes.me.querySelectorAll(".badge-chip--warning").length,
        });
        """
    )

    assert res["nestedInSummary"] == 0
    assert res["todayTopics"] == [
        "discipline-score",
        "hard-task-timer",
        "pace-and-catch-up",
        "quick-logging",
    ]
    assert res["goalsEmptyTopics"] == res["goalsPopTopics"] == [
        "outcome-metrics",
        "identity-and-plateau",
    ]
    assert res["meForms"] == 2
    assert res["meWarningBadges"] == 1


def test_ah_t2_13_media_hygiene_zero_untracked_wav_and_vtt_xss_guards() -> None:
    assert list(VIDEO_DIR.glob("*.wav")) == [], "Untracked .wav files must not exist under video/"
    vtt_bytes = VTT_PATH.read_bytes()
    assert not vtt_bytes.startswith(b"\xef\xbb\xbf")
    vtt_text = vtt_bytes.decode("utf-8")
    assert "<script" not in vtt_text.lower()
    for cue in parse_webvtt_cues(vtt_text):
        assert "-->" not in cue["text"]
        assert "<" not in cue["text"] and ">" not in cue["text"]

    assert_stride_hygiene([Path(__file__).resolve(), SOUNDTRACK_SCRIPT_PATH, HYPERFRAMES_HTML_PATH, VTT_PATH])
    assert_demo_directory_untouched()


# ===========================================================================
# Tier 3 — Pairwise Cross-Feature Interactions (8 Tests: test_ah_t3_01 .. 08)
# ===========================================================================


def test_ah_t3_01_stack_chain_log_to_undo_reverses_votes_rescue_points_and_30d_chain(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-15", "08:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    cat_id = ana.category_map()["Self-improvement"]["category_id"]

    act_a = ana.post(
        "/api/plan/activities",
        json={
            "title": "Kettlebell Swings",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "cue_time": "08:00",
            "minimum_version": "2-min dead-hang",
        },
    ).json()["activity"]
    act_b = ana.post(
        "/api/plan/activities",
        json={
            "title": "Cooldown Stretch",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 15,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "stack_after_activity_id": act_a["activity_id"],
        },
    ).json()["activity"]
    ana.post(
        "/api/goals",
        json={
            "title": "Daily Mobility",
            "linked_activity_ids": [act_a["activity_id"], act_b["activity_id"]],
            "identity_statement": "Consistent mover",
        },
    )

    # Miss yesterday (2026-11-15), advance to today (2026-11-16)
    dual_backend_harness.clock.set_local("2026-11-16", "08:30", "UTC")
    cards_0 = _activity_cards_by_id(ana.get("/api/today").json())
    assert cards_0[act_a["activity_id"]]["at_risk_of_miss_twice"] is True
    assert ana.get("/api/me").json()["chain_30d"][-1]["status"] == "pending"

    log_a = ana.post(
        "/api/log",
        json={
            "activity_id": act_a["activity_id"],
            "category_id": cat_id,
            "minutes": 30,
            "idempotency_key": "t3-01-a",
        },
    ).json()
    assert log_a["identity_vote"]["votes_total"] == 1
    assert log_a["next_stacked_activity"]["activity_id"] == act_b["activity_id"]
    cards_1 = _activity_cards_by_id(ana.get("/api/today").json())
    assert cards_1[act_a["activity_id"]]["rescued_miss_twice_today"] is True

    log_b = ana.post(
        "/api/log",
        json={
            "activity_id": act_b["activity_id"],
            "category_id": cat_id,
            "minutes": 15,
            "idempotency_key": "t3-01-b",
        },
    ).json()
    assert log_b["identity_vote"]["votes_total"] == 2
    assert log_b["points_awarded"] == 35  # 15m + 20 all_due_met_bonus
    assert ana.get("/api/me").json()["chain_30d"][-1]["status"] == "met"

    # Undo B then undo A -> complete reversal of points, votes, rescue flag, and 30d chain
    u_b = ana.post(f"/api/log/{log_b['entry']['entry_id']}/undo", json={})
    assert u_b.status_code == 200
    u_a = ana.post(f"/api/log/{log_a['entry']['entry_id']}/undo", json={})
    assert u_a.status_code == 200

    me_rev = ana.get("/api/me").json()
    assert me_rev["total_points"] == 0
    assert me_rev["score_events_total_check"] == 0
    assert me_rev["chain_30d"][-1]["status"] == "pending"

    goal_rev = ana.get("/api/goals").json()["goals"][0]
    assert goal_rev["identity_votes_total"] == 0
    assert goal_rev["identity_votes_30d"] == 0

    cards_rev = _activity_cards_by_id(ana.get("/api/today").json())
    assert cards_rev[act_a["activity_id"]]["at_risk_of_miss_twice"] is True
    assert cards_rev[act_a["activity_id"]]["rescued_miss_twice_today"] is False


def test_ah_t3_02_cue_time_drives_today_sort_and_stateless_calendar_prefill(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-16", "06:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    work_cat = ana.category_map()["Core work"]["category_id"]

    late = ana.post(
        "/api/plan/activities",
        json={
            "title": "Evening Review",
            "category_id": work_cat,
            "kind": "duration",
            "daily_target": 20,
            "cue_time": "18:00",
        },
    ).json()["activity"]
    early = ana.post(
        "/api/plan/activities",
        json={
            "title": "Dawn Writing",
            "category_id": work_cat,
            "kind": "duration",
            "daily_target": 45,
            "cue_time": "06:45",
        },
    ).json()["activity"]

    today = ana.get("/api/today").json()
    assert [c["activity_id"] for c in today["activities"]] == [
        early["activity_id"],
        late["activity_id"],
    ]
    first_card = today["activities"][0]
    assert first_card["cue_time"] == "06:45"

    start_hhmm = first_card["cue_time"]
    link_res = ana.get(
        f"/api/calendar/link?title=Dawn+Writing&date=2026-11-16&start_hhmm={start_hhmm}&minutes=45"
    )
    ics_res = ana.get(
        f"/api/calendar/ics?title=Dawn+Writing&date=2026-11-16&start_hhmm={start_hhmm}&minutes=45"
    )
    assert link_res.status_code == 200 and "064500" in link_res.json()["google_calendar_url"]
    assert ics_res.status_code == 200 and "064500" in ics_res.text


def test_ah_t3_03_goal_identity_inheritance_vs_activity_fallback_and_goal_archival(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    cat_id = ana.category_map()["Self-improvement"]["category_id"]

    hab = ana.post(
        "/api/plan/activities",
        json={
            "title": "Deep Reading",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 30,
            "identity_label": "Fallback reader",
        },
    ).json()["activity"]
    goal = ana.post(
        "/api/goals",
        json={
            "title": "50 Books",
            "linked_activity_ids": [hab["activity_id"]],
            "identity_statement": "Lifelong learner",
        },
    ).json()["goal"]

    card_active = _activity_cards_by_id(ana.get("/api/today").json())[hab["activity_id"]]
    assert card_active["identity_statement"] == "Lifelong learner"

    log_active = ana.post(
        "/api/log",
        json={"activity_id": hab["activity_id"], "category_id": cat_id, "minutes": 30, "idempotency_key": "inh-1"},
    ).json()
    assert log_active["identity_vote"]["goal_id"] == goal["goal_id"]
    assert log_active["identity_vote"]["identity_statement"] == "Lifelong learner"

    # Archive parent Goal -> Today card & POST /api/log fall back to activity.identity_label
    arch_res = ana.post(
        "/api/goals",
        json={
            "goal_id": goal["goal_id"],
            "title": "50 Books",
            "linked_activity_ids": [hab["activity_id"]],
            "status": "archived",
        },
    )
    assert arch_res.status_code == 200

    dual_backend_harness.clock.set_local("2026-11-17", "09:00", "UTC")
    card_fallback = _activity_cards_by_id(ana.get("/api/today").json())[hab["activity_id"]]
    assert card_fallback["identity_statement"] == "Fallback reader"

    log_fallback = ana.post(
        "/api/log",
        json={"activity_id": hab["activity_id"], "category_id": cat_id, "minutes": 30, "idempotency_key": "inh-2"},
    ).json()
    assert log_fallback["identity_vote"]["goal_id"] is None
    assert log_fallback["identity_vote"]["identity_statement"] == "Fallback reader"
    assert log_fallback["identity_vote"]["votes_total"] == 2


def test_ah_t3_04_evening_cron_prioritizes_miss_twice_across_push_and_email_with_tone(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-14", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    _enable_push_and_email(ana, "t3-04")
    cat_id = ana.category_map()["Self-improvement"]["category_id"]

    # Create H1 on 2026-11-14 so H1 deterministically precedes H2 (2026-11-15) in list_activities
    h1 = ana.post(
        "/api/plan/activities",
        json={"title": "Morning Mobility", "category_id": cat_id, "kind": "duration", "daily_target": 20, "cue_time": "07:00"},
    ).json()["activity"]
    ana.post("/api/log", json={"activity_id": h1["activity_id"], "category_id": cat_id, "minutes": 20, "idempotency_key": "d0-h1"})

    dual_backend_harness.clock.set_local("2026-11-15", "09:00", "UTC")
    h2 = ana.post(
        "/api/plan/activities",
        json={
            "title": "Evening Reflection",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 20,
            "cue_time": "19:00",
            "minimum_version": "2-min journal",
        },
    ).json()["activity"]
    h3 = ana.post(
        "/api/plan/activities",
        json={"title": "Tea Wind-Down", "category_id": cat_id, "kind": "yes_no", "daily_target": 1, "cue_time": "20:00"},
    ).json()["activity"]

    # Day 1 (2026-11-15): H1 and H3 met; H2 missed
    ana.post("/api/log", json={"activity_id": h1["activity_id"], "category_id": cat_id, "minutes": 20, "idempotency_key": "d1-h1"})
    ana.post("/api/log", json={"activity_id": h3["activity_id"], "category_id": cat_id, "outcome": "done", "idempotency_key": "d1-h3"})

    # Day 2 at 20:00: meet H3; leave H1 (normal unfinished) and H2 (at_risk_of_miss_twice=True) unfinished
    dual_backend_harness.clock.set_local("2026-11-16", "20:00", "UTC")
    ana.post("/api/log", json={"activity_id": h3["activity_id"], "category_id": cat_id, "outcome": "done", "idempotency_key": "d2-h3"})

    for tone in ("supportive", "balanced", "direct"):
        assert ana.post("/api/me/settings", json={"tone": tone}).status_code == 200
        c_res = dual_backend_harness.trigger_cron("evening", bearer_token=VALID_CRON_OIDC_TOKEN)
        assert c_res.status_code == 200
        p_body = _extract_push_body(dual_backend_harness.fake_push.sent[-1])
        e_body = dual_backend_harness.fake_email.sent[-1]["body"]
        assert "Evening Reflection" in p_body and "2-min journal" in p_body
        assert "Evening Reflection" in e_body and "2-min journal" in e_body

    # Rescue H2 via minimum -> re-triggering evening cron shifts focus to H1 ("Morning Mobility")
    ana.post(
        "/api/log",
        json={
            "activity_id": h2["activity_id"],
            "category_id": cat_id,
            "minutes": 2,
            "outcome": "minimum",
            "idempotency_key": "d2-h2-min",
        },
    )
    c_after = dual_backend_harness.trigger_cron("evening", bearer_token=VALID_CRON_OIDC_TOKEN)
    assert c_after.status_code == 200
    p_after = _extract_push_body(dual_backend_harness.fake_push.sent[-1])
    e_after = dual_backend_harness.fake_email.sent[-1]["body"]
    assert "Morning Mobility" in p_after
    assert "Morning Mobility" in e_after


def test_ah_t3_05_applying_goldilocks_resize_preserves_all_stored_cues_and_stacks(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-03", "08:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    work_cat = ana.category_map()["Core work"]["category_id"]

    anchor = ana.post(
        "/api/plan/activities",
        json={"title": "Brew Espresso", "category_id": work_cat, "kind": "yes_no", "daily_target": 1, "cue_time": "07:00"},
    ).json()["activity"]
    target_act = ana.post(
        "/api/plan/activities",
        json={
            "title": "Long Essay Draft",
            "category_id": work_cat,
            "kind": "duration",
            "daily_target": 80,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "minimum_version": "5-min outline",
            "identity_label": "Daily writer",
            "cue_time": "07:15",
            "cue_location": "Quiet study desk",
            "stack_after_activity_id": anchor["activity_id"],
            "stack_after_text": "After espresso",
            "reward_bundle": "Lo-fi playlist",
        },
    ).json()["activity"]

    # Meet only 2/14 days -> triggers scale_down (0.75 * 80 = 60)
    for d_iso in ("2026-11-03", "2026-11-10", "2026-11-16"):
        dual_backend_harness.clock.set_local(d_iso, "09:00", "UTC")
        ana.post("/api/log", json={"activity_id": anchor["activity_id"], "category_id": work_cat, "outcome": "done", "idempotency_key": f"anc-{d_iso}"})
        if d_iso != "2026-11-16":
            ana.post("/api/log", json={"activity_id": target_act["activity_id"], "category_id": work_cat, "minutes": 80, "idempotency_key": f"ess-{d_iso}"})

    plan_before = ana.get("/api/plan?period=today").json()
    sugg = next(
        s for s in plan_before["goldilocks_suggestions"] if s["activity_id"] == target_act["activity_id"]
    )
    assert sugg["rule"] == "scale_down"
    assert sugg["suggested_target"] == 60

    # Apply resize sending ONLY core fields (omitting all cue/stack fields -> None preserves)
    resize_res = ana.post(
        "/api/plan/activities",
        json={
            "activity_id": target_act["activity_id"],
            "title": target_act["title"],
            "category_id": work_cat,
            "kind": "duration",
            "daily_target": sugg["suggested_target"],
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    )
    assert resize_res.status_code == 200, resize_res.text
    saved = resize_res.json()["activity"]
    assert saved["daily_target"] == 60
    assert saved["minimum_version"] == "5-min outline"
    assert saved["identity_label"] == "Daily writer"
    assert saved["cue_time"] == "07:15"
    assert saved["cue_location"] == "Quiet study desk"
    assert saved["stack_after_activity_id"] == anchor["activity_id"]
    assert saved["stack_after_text"] == "After espresso"
    assert saved["reward_bundle"] == "Lo-fi playlist"


def test_ah_t3_06_bidirectional_household_cheers_export_and_batch_safe_account_deletion(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-15", "10:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    eri = dual_backend_harness.onboard_household_member(
        ana,
        email="eri@example.com",
        name="Eri",
        household_name="Casa Santos",
    )
    assert eri.post("/api/me/settings", json={"timezone": "UTC"}).status_code == 200
    ana_id = ana.user["user_id"]
    eri_id = eri.user["user_id"]

    for d_iso, code_a, code_e in (
        ("2026-11-15", "streak", "consistency"),
        ("2026-11-16", "milestone", "keep_going"),
    ):
        dual_backend_harness.clock.set_local(d_iso, "10:00", "UTC")
        assert ana.post("/api/family/cheers", json={"recipient_user_id": eri_id, "cheer_code": code_a}).status_code == 200
        assert eri.post("/api/family/cheers", json={"recipient_user_id": ana_id, "cheer_code": code_e}).status_code == 200

    ana_exp = ana.get("/api/me/export").json()
    eri_exp = eri.get("/api/me/export").json()
    assert len(ana_exp["sent_household_cheers"]) == 2
    assert len(ana_exp["received_household_cheers"]) == 2
    assert len(eri_exp["sent_household_cheers"]) == 2
    assert len(eri_exp["received_household_cheers"]) == 2

    # Delete Eri (both sender & recipient of cheers), then delete Ana (emptying household)
    # Exercises FakeWriteBatch duplicate-path guard on FirestoreRepository!
    del_1 = eri.post("/api/me/delete-account", json={"confirm": "DELETE"})
    assert del_1.status_code == 200, del_1.text

    del_2 = ana.post("/api/me/delete-account", json={"confirm": "DELETE"})
    assert del_2.status_code == 200, del_2.text


def test_ah_t3_07_offline_outbox_idempotent_replay_preserves_atomic_feedback_on_all_return_paths(
    dual_backend_harness: E2EHarness,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    cat_id = ana.category_map()["Self-improvement"]["category_id"]

    anchor = ana.post(
        "/api/plan/activities",
        json={"title": "Anchor Run", "category_id": cat_id, "kind": "duration", "daily_target": 30, "quick_increments": [15, 30]},
    ).json()["activity"]
    follower = ana.post(
        "/api/plan/activities",
        json={
            "title": "Foam Roll",
            "category_id": cat_id,
            "kind": "duration",
            "daily_target": 10,
            "quick_increments": [10],
            "minimum_version": "2-min calves",
            "stack_after_activity_id": anchor["activity_id"],
        },
    ).json()["activity"]
    avoid_act = ana.post(
        "/api/plan/activities",
        json={"title": "No Espresso After 2pm", "category_id": cat_id, "kind": "avoid", "daily_target": 1},
    ).json()["activity"]
    ana.post(
        "/api/goals",
        json={
            "title": "Recovery & Sleep",
            "linked_activity_ids": [anchor["activity_id"], avoid_act["activity_id"]],
            "identity_statement": "Rested athlete",
        },
    )

    payload_1 = {
        "activity_id": anchor["activity_id"],
        "category_id": cat_id,
        "minutes": 15,
        "idempotency_key": "outbox-ah-1",
    }
    first = ana.post("/api/log", json=payload_1).json()
    assert first["deduplicated"] is False
    assert first["identity_vote"]["votes_total"] == 1
    assert first["next_stacked_activity"]["activity_id"] == follower["activity_id"]

    replay = ana.post("/api/log", json=payload_1).json()
    assert replay["deduplicated"] is True
    assert replay["points_awarded"] == 0
    assert replay["identity_vote"]["votes_total"] == 1
    assert replay["next_stacked_activity"]["activity_id"] == follower["activity_id"]

    # Daily avoid "kept" deduplication alias binding + replay of alias key
    avd_1 = ana.post(
        "/api/log",
        json={"activity_id": avoid_act["activity_id"], "category_id": cat_id, "outcome": "kept", "idempotency_key": "outbox-avd-1"},
    ).json()
    assert avd_1["deduplicated"] is False
    assert avd_1["identity_vote"]["votes_total"] == 2

    avd_alias = ana.post(
        "/api/log",
        json={"activity_id": avoid_act["activity_id"], "category_id": cat_id, "outcome": "kept", "idempotency_key": "outbox-avd-alias-2"},
    ).json()
    assert avd_alias["deduplicated"] is True
    assert avd_alias["points_awarded"] == 0
    assert avd_alias["identity_vote"]["votes_total"] == 2

    avd_alias_replay = ana.post(
        "/api/log",
        json={"activity_id": avoid_act["activity_id"], "category_id": cat_id, "outcome": "kept", "idempotency_key": "outbox-avd-alias-2"},
    ).json()
    assert avd_alias_replay["deduplicated"] is True
    assert avd_alias_replay["points_awarded"] == 0
    assert avd_alias_replay["identity_vote"]["votes_total"] == 2


def test_ah_t3_08_help_playbook_video_chapters_vtt_and_pwa_v3_cross_sync(
    anon_client: StrideE2EClient,
) -> None:
    cues = parse_webvtt_cues(VTT_PATH.read_text(encoding="utf-8"))
    cue_starts = [c["start"] for c in cues]

    res = run_node_esm(
        r"""
        const helpMod = await import("./data/help_articles.js");
        const helpViewMod = await import("./views/help.js");
        const { renderHelpTip } = await import("./ui/tooltip.js");

        const playbook = helpMod.HELP_ARTICLES.find((a) => a.id === "habit-playbook");
        const chapterStarts = helpMod.HELP_VIDEO_CHAPTERS.map((c) => Number(c.startSeconds));

        const doc = createTrackedMemoryDocument();
        const openedArticles = [];
        for (const topicId of ["cue-stack-and-swap", "identity-and-plateau"]) {
          const tip = renderHelpTip(topicId, { onOpenArticle: (aid) => openedArticles.push(aid) }, doc);
          doc.body.appendChild(tip);
          tip.querySelector(".help-tip-btn").click();
          tip.querySelector(".help-popover__link").click();
        }

        const helpRoot = doc.createElement("div");
        invokeRenderHelpView(helpViewMod, helpRoot, { articleId: "habit-playbook" }, doc);
        const playbookDetails = helpRoot.querySelector("#help-article-habit-playbook");

        const vmSw = evaluateServiceWorkerInVm();
        let installWait = null;
        vmSw.listeners.get("install")({ waitUntil(p) { installWait = p; } });
        await installWait;
        const v3Keys = Array.from(vmSw.cacheBuckets.get("stride-pwa-v3").keys());

        let mp4Responded = false;
        vmSw.listeners.get("fetch")({
          request: {
            method: "GET",
            url: "https://stride.example/static/media/stride-overview-30s.mp4",
            headers: { get: (k) => (k.toLowerCase() === "range" ? "bytes=0-1023" : null) },
          },
          respondWith() { mp4Responded = true; },
        });

        emitResult({
          hasPlaybook: Boolean(playbook),
          playbookChapterSec: playbook ? Number(playbook.videoChapterSeconds) : -1,
          chapterStarts,
          openedArticles,
          playbookExpanded: Boolean(playbookDetails && playbookDetails.open === true),
          hasVttCached: v3Keys.includes("/static/media/stride-overview-30s.vtt"),
          hasPosterCached: v3Keys.includes("/static/media/stride-overview-poster.png"),
          hasMp4Cached: v3Keys.some((k) => k.endsWith(".mp4")),
          mp4Bypassed: !mp4Responded,
        });
        """
    )

    assert res["hasPlaybook"] is True
    assert res["playbookChapterSec"] in res["chapterStarts"]
    assert any(abs(cs - res["playbookChapterSec"]) <= 0.25 for cs in cue_starts)
    assert res["openedArticles"] == ["habit-playbook", "habit-playbook"]
    assert res["playbookExpanded"] is True
    assert res["hasVttCached"] is True
    assert res["hasPosterCached"] is True
    assert res["hasMp4Cached"] is False
    assert res["mp4Bypassed"] is True

    vtt_http = anon_client.get("/static/media/stride-overview-30s.vtt")
    assert vtt_http.status_code == 200
    assert vtt_http.headers["content-type"].lower().startswith("text/vtt")


# ===========================================================================
# Tier 4 — Longitudinal 14-to-45-Day Realistic Journeys (4 Scenarios x 2 DBs)
# ===========================================================================


@pytest.mark.parametrize("backend_name", ["sqlite", "firestore"])
def test_ah_t4_01_45_day_full_history_identity_votes_avoid_ratio_and_30d_rolling_chain(
    backend_name: str,
    make_harness: Callable[..., E2EHarness],
) -> None:
    harness = make_harness(
        backend_name=backend_name,
        initial_utc=datetime(2026, 10, 1, 9, 0, 0, tzinfo=UTC),
    )
    ana = harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    self_cat = ana.category_map()["Self-improvement"]["category_id"]

    gym = ana.post(
        "/api/plan/activities",
        json={
            "title": "Gym",
            "category_id": self_cat,
            "kind": "duration",
            "daily_target": 60,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "minimum_version": "5-min mobility",
            "cue_time": "07:30",
        },
    ).json()["activity"]
    no_caffeine = ana.post(
        "/api/plan/activities",
        json={
            "title": "No late caffeine",
            "category_id": self_cat,
            "kind": "avoid",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "friction_plan": "Swap afternoon espresso for decaf rooibos",
        },
    ).json()["activity"]
    goal = ana.post(
        "/api/goals",
        json={
            "title": "Rested & Strong",
            "linked_activity_ids": [gym["activity_id"], no_caffeine["activity_id"]],
            "identity_statement": "I am an athlete who protects sleep and recovery",
        },
    ).json()["goal"]

    # 45 days: 2026-10-01 (idx 0) .. 2026-11-14 (idx 44)
    # Gym: 7 missed days (3 in idx 0..14, 4 in idx 15..44) -> 38 positive-effort days (12 early + 26 in trailing 30d)
    gym_miss_indices = {2, 7, 12, 18, 24, 31, 39}
    # No late caffeine: 2 slip days (idx 4, 20) + 2 missed days (idx 9, 28) -> 41 kept days (13 early + 28 in trailing 30d)
    caffeine_slip_indices = {4, 20}
    caffeine_miss_indices = {9, 28}

    day45_kept_entry_id = ""
    last_log_json: dict[str, Any] = {}

    for idx in range(45):
        d_iso = (date(2026, 10, 1) + timedelta(days=idx)).isoformat()
        harness.clock.set_local(d_iso, "18:00", "UTC")

        if idx not in gym_miss_indices:
            if idx % 7 == 0:
                ana.post(
                    "/api/log",
                    json={
                        "activity_id": gym["activity_id"],
                        "category_id": self_cat,
                        "minutes": 2,
                        "outcome": "minimum",
                        "idempotency_key": f"t4-01-gym-{idx}",
                    },
                )
            elif idx % 5 == 0:
                ana.post(
                    "/api/log",
                    json={
                        "activity_id": gym["activity_id"],
                        "category_id": self_cat,
                        "minutes": 20,
                        "idempotency_key": f"t4-01-gym-{idx}",
                    },
                )
            else:
                ana.post(
                    "/api/log",
                    json={
                        "activity_id": gym["activity_id"],
                        "category_id": self_cat,
                        "minutes": 60,
                        "idempotency_key": f"t4-01-gym-{idx}",
                    },
                )

        if idx in caffeine_slip_indices:
            ana.post(
                "/api/log",
                json={
                    "activity_id": no_caffeine["activity_id"],
                    "category_id": self_cat,
                    "outcome": "slip",
                    "idempotency_key": f"t4-01-caf-{idx}",
                },
            )
        elif idx not in caffeine_miss_indices:
            res = ana.post(
                "/api/log",
                json={
                    "activity_id": no_caffeine["activity_id"],
                    "category_id": self_cat,
                    "outcome": "kept",
                    "idempotency_key": f"t4-01-caf-{idx}",
                },
            )
            assert res.status_code == 200, res.text
            last_log_json = res.json()
            if idx == 44:
                day45_kept_entry_id = last_log_json["entry"]["entry_id"]

    # Day 45 assertions: 38 + 41 == 79 full-history votes (> 54 trailing 30d votes!)
    assert last_log_json["identity_vote"]["goal_id"] == goal["goal_id"]
    assert last_log_json["identity_vote"]["votes_30d"] == 54
    assert last_log_json["identity_vote"]["votes_total"] == 79
    assert last_log_json["identity_vote"]["votes_total"] > last_log_json["identity_vote"]["votes_30d"]

    goal_view = ana.get(f"/api/goals/{goal['goal_id']}").json()
    assert goal_view["identity_votes_30d"] == 54
    assert goal_view["identity_votes_total"] == 79

    today_cards = _activity_cards_by_id(ana.get("/api/today").json())
    assert today_cards[no_caffeine["activity_id"]]["avoid_days_kept"] == 41
    assert today_cards[no_caffeine["activity_id"]]["avoid_days_due"] == 45

    me_before_undo = ana.get("/api/me").json()
    assert len(me_before_undo["chain_30d"]) == 30
    assert me_before_undo["chain_30d"][0]["local_date"] == "2026-10-16"
    assert me_before_undo["chain_30d"][-1]["local_date"] == "2026-11-14"
    assert me_before_undo["total_points"] == me_before_undo["score_events_total_check"]

    # Undo Day 45 kept entry -> immediate full-history reversal to 78 votes and 40/45 kept
    undo_res = ana.post(f"/api/log/{day45_kept_entry_id}/undo", json={})
    assert undo_res.status_code == 200, undo_res.text

    goal_after = ana.get(f"/api/goals/{goal['goal_id']}").json()
    assert goal_after["identity_votes_total"] == 78
    assert goal_after["identity_votes_30d"] == 53

    cards_after = _activity_cards_by_id(ana.get("/api/today").json())
    assert cards_after[no_caffeine["activity_id"]]["avoid_days_kept"] == 40
    assert cards_after[no_caffeine["activity_id"]]["avoid_days_due"] == 45


@pytest.mark.parametrize("backend_name", ["sqlite", "firestore"])
def test_ah_t4_02_21_day_goal_momentum_five_state_progression_journey(
    backend_name: str,
    make_harness: Callable[..., E2EHarness],
) -> None:
    harness = make_harness(
        backend_name=backend_name,
        initial_utc=datetime(2026, 11, 1, 9, 0, 0, tzinfo=UTC),
    )
    ana = harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    self_cat = ana.category_map()["Self-improvement"]["category_id"]

    run_act = ana.post(
        "/api/plan/activities",
        json={
            "title": "Tempo Run",
            "category_id": self_cat,
            "kind": "duration",
            "daily_target": 40,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "cue_time": "07:00",
        },
    ).json()["activity"]
    goal = ana.post(
        "/api/goals",
        json={
            "title": "Run Faster & Leaner",
            "linked_activity_ids": [run_act["activity_id"]],
            "identity_statement": "I am an endurance runner",
        },
    ).json()["goal"]
    metric = ana.post(
        f"/api/goals/{goal['goal_id']}/metrics",
        json={
            "name": "Body Weight",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 80.0,
            "target": 72.0,
            "cadence": "weekly",
        },
    ).json()["metric"]
    ana.post(f"/api/metrics/{metric['metric_id']}/measurements", json={"value": 80.0})

    for day_num in range(1, 22):
        d_iso = (date(2026, 11, 1) + timedelta(days=day_num - 1)).isoformat()
        harness.clock.set_local(d_iso, "09:30", "UTC")

        # Days 1-5: log only Day 1 (1/5 = 20% on Day 5; Days 6-8 reach 2/6..4/8 <= 50% < 60% -> effort_gap)
        # Days 6-21: log every single day so trailing 14d [Day 3..16] reaches 11/14 = 79% >= 75% on Day 16
        if day_num == 1 or day_num >= 6:
            ana.post(
                "/api/log",
                json={
                    "activity_id": run_act["activity_id"],
                    "category_id": self_cat,
                    "minutes": 40,
                    "idempotency_key": f"t4-02-run-{day_num}",
                },
            )

        if day_num == 5:
            ana.post(f"/api/metrics/{metric['metric_id']}/measurements", json={"value": 79.2})
        elif day_num == 18:
            # 40% progress ((80 - 76.8) / 8.0 = 40%) with >= 75% effort -> compounding
            ana.post(f"/api/metrics/{metric['metric_id']}/measurements", json={"value": 76.8})
        elif day_num == 21:
            # 100% progress (72.0 kg) -> achieved
            ana.post(f"/api/metrics/{metric['metric_id']}/measurements", json={"value": 72.0})

        state = ana.get(f"/api/goals/{goal['goal_id']}").json()["momentum_signal"]["state"]
        if day_num <= 4:
            assert state == "getting_started", f"Day {day_num}: expected getting_started, got {state}"
        elif 5 <= day_num <= 8:
            assert state == "effort_gap", f"Day {day_num}: expected effort_gap, got {state}"
        elif day_num == 16:
            assert state == "plateau_stay_course", f"Day 16: expected plateau_stay_course, got {state}"
        elif day_num == 18:
            assert state == "compounding", f"Day 18: expected compounding, got {state}"
        elif day_num == 21:
            assert state == "achieved", f"Day 21: expected achieved, got {state}"


@pytest.mark.parametrize("backend_name", ["sqlite", "firestore"])
def test_ah_t4_03_14_day_goldilocks_calibration_never_miss_twice_and_sunday_review_journey(
    backend_name: str,
    make_harness: Callable[..., E2EHarness],
) -> None:
    harness = make_harness(
        backend_name=backend_name,
        initial_utc=datetime(2026, 11, 2, 8, 30, 0, tzinfo=UTC),
    )
    ana = harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    cats = ana.category_map()
    work_cat = cats["Core work"]["category_id"]
    self_cat = cats["Self-improvement"]["category_id"]
    house_cat = cats["Housekeeping"]["category_id"]
    other_cat = cats["Other"]["category_id"]

    coding = ana.post(
        "/api/plan/activities",
        json={
            "title": "Ambition Coding",
            "category_id": work_cat,
            "kind": "duration",
            "daily_target": 120,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "minimum_version": "5-min pseudocode",
            "cue_time": "08:00",
            "cue_location": "Standing desk",
        },
    ).json()["activity"]
    guitar = ana.post(
        "/api/plan/activities",
        json={
            "title": "Guitar Practice",
            "category_id": self_cat,
            "kind": "duration",
            "daily_target": 30,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "minimum_version": "",
            "cue_time": "18:30",
        },
    ).json()["activity"]
    mobility = ana.post(
        "/api/plan/activities",
        json={
            "title": "Morning Mobility",
            "category_id": self_cat,
            "kind": "duration",
            "daily_target": 20,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "minimum_version": "2-min thoracic opener",
            "cue_time": "07:15",
        },
    ).json()["activity"]

    # Step Mon Nov 2 (idx 0) .. Sun Nov 15 (idx 13):
    # - coding: met on idx {0, 1, 2, 9} (4/14 = 29% < 50% -> scale_down 120 -> 90), plus 2 minimum rescues in last 7d (idx 8 after missed 7, idx 11 after missed 10)!
    # - guitar: met on idx {0, 1, 2, 3, 4, 5, 13} (7/14 = 50%, < 65%, minimum_version="" -> add_minimum!)
    # - mobility: met 14/14 (100% >= 90%, 0 misses in last 5 -> level_up 20 -> 25!)
    coding_met_days = {0, 1, 2, 9}
    coding_rescue_days = {8, 11}
    guitar_met_days = {0, 1, 2, 3, 4, 5, 13}

    for idx in range(14):
        d_iso = (date(2026, 11, 2) + timedelta(days=idx)).isoformat()
        harness.clock.set_local(d_iso, "10:00", "UTC")

        ana.post(
            "/api/log",
            json={
                "activity_id": mobility["activity_id"],
                "category_id": self_cat,
                "minutes": 20,
                "idempotency_key": f"t4-03-mob-{idx}",
            },
        )
        if idx in coding_met_days:
            ana.post(
                "/api/log",
                json={
                    "activity_id": coding["activity_id"],
                    "category_id": work_cat,
                    "minutes": 120,
                    "idempotency_key": f"t4-03-cod-{idx}",
                },
            )
        elif idx in coding_rescue_days:
            card_pre = _activity_cards_by_id(ana.get("/api/today").json())[coding["activity_id"]]
            assert card_pre["at_risk_of_miss_twice"] is True
            ana.post(
                "/api/log",
                json={
                    "activity_id": coding["activity_id"],
                    "category_id": work_cat,
                    "minutes": 2,
                    "outcome": "minimum",
                    "idempotency_key": f"t4-03-cod-min-{idx}",
                },
            )
            card_post = _activity_cards_by_id(ana.get("/api/today").json())[coding["activity_id"]]
            assert card_post["rescued_miss_twice_today"] is True

        if idx in guitar_met_days:
            ana.post(
                "/api/log",
                json={
                    "activity_id": guitar["activity_id"],
                    "category_id": self_cat,
                    "minutes": 30,
                    "idempotency_key": f"t4-03-gtr-{idx}",
                },
            )

    # 3 postponements in trailing 7d: low_energy x2, distracted x1
    harness.clock.set_local("2026-11-13", "15:00", "UTC")
    t_post = ana.post(
        "/api/tasks",
        json={"title": "Clean garage", "category_id": house_cat, "planned_date": "2026-11-13", "estimated_minutes": 45},
    ).json()["task"]
    ana.post(f"/api/tasks/{t_post['task_id']}/postpone", json={"to_date": "2026-11-14", "reason_code": "low_energy"})

    harness.clock.set_local("2026-11-14", "15:00", "UTC")
    ana.post(f"/api/tasks/{t_post['task_id']}/postpone", json={"to_date": "2026-11-15", "reason_code": "low_energy"})
    t_post2 = ana.post(
        "/api/tasks",
        json={"title": "Sort receipts", "category_id": other_cat, "planned_date": "2026-11-14", "estimated_minutes": 20},
    ).json()["task"]
    ana.post(f"/api/tasks/{t_post2['task_id']}/postpone", json={"to_date": "2026-11-15", "reason_code": "distracted"})

    # Sunday Day 14 (2026-11-15): verify digest + 3 Goldilocks rules, apply all 3, and submit WeeklyReview
    harness.clock.set_local("2026-11-15", "19:00", "UTC")
    plan = ana.get("/api/plan?period=this_week").json()
    digest = plan["review_digest"]
    assert digest["chains_rescued_7d"] >= 2
    assert digest["identity_votes_7d"] >= 11
    assert digest["top_postpone_reason"] == "low_energy"

    by_rule = {s["rule"]: s for s in plan["goldilocks_suggestions"]}
    assert by_rule["scale_down"]["activity_id"] == coding["activity_id"]
    assert by_rule["scale_down"]["suggested_target"] == 90
    assert by_rule["add_minimum"]["activity_id"] == guitar["activity_id"]
    assert by_rule["add_minimum"]["suggested_minimum_version"] == "2-min starter: Guitar Practice"
    assert by_rule["level_up"]["activity_id"] == mobility["activity_id"]
    assert by_rule["level_up"]["suggested_target"] == 25

    assert (
        ana.post(
            "/api/plan/activities",
            json={
                "activity_id": coding["activity_id"],
                "title": coding["title"],
                "category_id": work_cat,
                "kind": "duration",
                "daily_target": 90,
            },
        ).status_code
        == 200
    )
    assert (
        ana.post(
            "/api/plan/activities",
            json={
                "activity_id": guitar["activity_id"],
                "title": guitar["title"],
                "category_id": self_cat,
                "kind": "duration",
                "daily_target": 30,
                "minimum_version": by_rule["add_minimum"]["suggested_minimum_version"],
            },
        ).status_code
        == 200
    )
    assert (
        ana.post(
            "/api/plan/activities",
            json={
                "activity_id": mobility["activity_id"],
                "title": mobility["title"],
                "category_id": self_cat,
                "kind": "duration",
                "daily_target": 25,
            },
        ).status_code
        == 200
    )

    plan_after = _plan_activities_by_id(ana.get("/api/plan?period=this_week").json())
    assert plan_after[coding["activity_id"]]["daily_target"] == 90
    assert plan_after[coding["activity_id"]]["cue_time"] == "08:00"
    assert plan_after[coding["activity_id"]]["cue_location"] == "Standing desk"
    assert plan_after[guitar["activity_id"]]["minimum_version"] == "2-min starter: Guitar Practice"
    assert plan_after[mobility["activity_id"]]["daily_target"] == 25

    rev = ana.post(
        "/api/plan/weekly-review",
        json={
            "week_start_date": "2026-11-09",
            "wins_note": "Rescued two coding chains with 5-min pseudocode",
            "misses_note": "Evening low-energy postponements",
            "adjustment_note": "Applied Goldilocks 90m coding + 25m mobility targets",
            "next_week_allocations": [
                {"category_id": work_cat, "percent": 40.0},
                {"category_id": house_cat, "percent": 30.0},
                {"category_id": self_cat, "percent": 20.0},
                {"category_id": other_cat, "percent": 10.0},
            ],
        },
    )
    assert rev.status_code == 200, rev.text


@pytest.mark.parametrize("backend_name", ["sqlite", "firestore"])
def test_ah_t4_04_14_day_household_stacks_cheers_privacy_toggle_and_erasure_journey(
    backend_name: str,
    make_harness: Callable[..., E2EHarness],
) -> None:
    harness = make_harness(
        backend_name=backend_name,
        initial_utc=datetime(2026, 11, 2, 16, 0, 0, tzinfo=UTC),
    )
    ana = harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="America/Los_Angeles",
    )
    eri = harness.onboard_household_member(
        ana,
        email="eri@example.com",
        name="Eri",
        household_name="Casa Santos",
    )
    assert eri.post("/api/me/settings", json={"timezone": "America/Los_Angeles"}).status_code == 200

    ana_id = ana.user["user_id"]
    eri_id = eri.user["user_id"]
    ana_cats = ana.category_map()
    eri_cats = eri.category_map()

    ana_coffee = ana.post(
        "/api/plan/activities",
        json={
            "title": "Morning Espresso",
            "category_id": ana_cats["Housekeeping"]["category_id"],
            "kind": "yes_no",
            "daily_target": 1,
            "cue_time": "07:30",
        },
    ).json()["activity"]
    ana_focus = ana.post(
        "/api/plan/activities",
        json={
            "title": "Deep Work Block",
            "category_id": ana_cats["Core work"]["category_id"],
            "kind": "duration",
            "daily_target": 90,
            "stack_after_activity_id": ana_coffee["activity_id"],
            "minimum_version": "10-min outline",
            "identity_label": "Focused builder",
        },
    ).json()["activity"]
    eri_run = eri.post(
        "/api/plan/activities",
        json={
            "title": "Park Run",
            "category_id": eri_cats["Self-improvement"]["category_id"],
            "kind": "duration",
            "daily_target": 30,
            "cue_time": "07:00",
            "identity_label": "Steady runner",
        },
    ).json()["activity"]

    # Send & accept a household TaskRequest on Day 1
    req = ana.post(
        "/api/family/requests",
        json={
            "recipient_user_id": eri_id,
            "title": "Pick up groceries",
            "estimated_minutes": 30,
            "suggested_category_id": eri_cats["Housekeeping"]["category_id"],
            "suggested_date": "2026-11-02",
        },
    ).json()["task_request"]
    dec = eri.post(
        f"/api/family/requests/{req['request_id']}/decide",
        json={
            "decision": "accept",
            "category_id": eri_cats["Housekeeping"]["category_id"],
            "planned_date": "2026-11-02",
        },
    ).json()
    assert eri.post(f"/api/tasks/{dec['spawned_task']['task_id']}/complete", json={"idempotency_key": "eri-groc"}).status_code == 200

    active_tz = "America/Los_Angeles"
    for day_num in range(1, 15):
        d_iso = (date(2026, 11, 2) + timedelta(days=day_num - 1)).isoformat()
        if day_num == 7:
            # Mid-journey travel: America/Los_Angeles -> Europe/Lisbon
            active_tz = "Europe/Lisbon"
            assert ana.post("/api/me/settings", json={"timezone": active_tz}).status_code == 200
            assert eri.post("/api/me/settings", json={"timezone": active_tz}).status_code == 200

        harness.clock.set_local(d_iso, "10:00", active_tz)

        c_log = ana.post(
            "/api/log",
            json={
                "activity_id": ana_coffee["activity_id"],
                "category_id": ana_cats["Housekeeping"]["category_id"],
                "outcome": "done",
                "idempotency_key": f"t4-04-ac-{day_num}",
            },
        ).json()
        assert c_log["next_stacked_activity"]["activity_id"] == ana_focus["activity_id"]
        ana.post(
            "/api/log",
            json={
                "activity_id": ana_focus["activity_id"],
                "category_id": ana_cats["Core work"]["category_id"],
                "minutes": 90,
                "idempotency_key": f"t4-04-af-{day_num}",
            },
        )
        eri.post(
            "/api/log",
            json={
                "activity_id": eri_run["activity_id"],
                "category_id": eri_cats["Self-improvement"]["category_id"],
                "minutes": 30,
                "idempotency_key": f"t4-04-er-{day_num}",
            },
        )

        if day_num == 10:
            # Eri locks down summary sharing on Day 10
            assert (
                eri.update_sharing(
                    share_points=False,
                    share_streaks=False,
                    share_plan_vs_actual=False,
                ).status_code
                == 200
            )
            fam_locked = ana.get("/api/family").json()
            eri_card = _member_card_for(fam_locked, eri_id)
            assert "can_cheer" not in eri_card
            assert "cheered_today" not in eri_card
            assert (
                ana.post(
                    "/api/family/cheers",
                    json={"recipient_user_id": eri_id, "cheer_code": "streak"},
                ).status_code
                == 403
            )
            assert eri.get("/api/today").json()["recent_cheers"] == []
        elif day_num == 12:
            # Eri re-enables share_streaks on Day 12 -> cheering resumes
            assert eri.update_sharing(share_streaks=True).status_code == 200

        if day_num not in (10, 11):
            code = ALL_CHEER_CODES[(day_num - 1) % len(ALL_CHEER_CODES)]
            r_a = ana.post("/api/family/cheers", json={"recipient_user_id": eri_id, "cheer_code": code})
            assert r_a.status_code == 200 and r_a.json()["deduplicated"] is False
            if day_num == 1:
                r_dup = ana.post("/api/family/cheers", json={"recipient_user_id": eri_id, "cheer_code": "keep_going"})
                assert r_dup.status_code == 200 and r_dup.json()["deduplicated"] is True

        r_e = eri.post("/api/family/cheers", json={"recipient_user_id": ana_id, "cheer_code": "consistency"})
        assert r_e.status_code == 200 and r_e.json()["deduplicated"] is False

    # Day 14 audit: export bundles, feed caps, and batch-safe full household teardown
    ana_fam_end = ana.get("/api/family").json()
    ana_today_end = ana.get("/api/today").json()
    assert len(ana_fam_end["recent_cheers"]) == 5
    assert len(ana_today_end["recent_cheers"]) == 3

    ana_export = ana.get("/api/me/export").json()
    eri_export = eri.get("/api/me/export").json()
    assert len(ana_export["sent_household_cheers"]) == 12
    assert len(ana_export["received_household_cheers"]) == 14
    assert len(eri_export["sent_household_cheers"]) == 14
    assert len(eri_export["received_household_cheers"]) == 12

    assert eri.post("/api/me/delete-account", json={"confirm": "DELETE"}).status_code == 200
    assert ana.post("/api/me/delete-account", json={"confirm": "DELETE"}).status_code == 200


# ===========================================================================
# Tier 5 — Real Chromium 375x812 Layout, Touch Targets, Parity & DSP White-Box
# ===========================================================================


def test_ah_t5_01_chromium_375x812_mobile_bounding_boxes_and_touch_targets_live_and_prototype(
    dual_backend_harness: E2EHarness,
    tmp_path: Path,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-02", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    eri = dual_backend_harness.onboard_household_member(
        ana,
        email="eri@example.com",
        name="Eri",
        household_name="Casa Santos",
    )
    cats = ana.category_map()
    work_cat = cats["Core work"]["category_id"]
    self_cat = cats["Self-improvement"]["category_id"]

    long_95 = (
        "Evening Gratitude Journal And Tomorrow Top Three Strategic Priority "
        "Architecture Review Session"
    )
    long_66 = "Deep Architecture Sprint With Long Title For Stress Viewport Check"
    long_53 = "Stacked Post-Sprint Mobility & Posture Reset Sequence"
    unbroken_160 = "M" * 160

    anchor = ana.post(
        "/api/plan/activities",
        json={
            "title": "Morning Espresso Anchor",
            "category_id": self_cat,
            "kind": "duration",
            "daily_target": 30,
            "cue_time": "07:00",
            "quick_increments": [15, 30],
            "minimum_version": "Pour warm water",
        },
    ).json()["activity"]
    follower = ana.post(
        "/api/plan/activities",
        json={
            "title": long_95,
            "category_id": work_cat,
            "kind": "duration",
            "daily_target": 30,
            "stack_after_activity_id": anchor["activity_id"],
            "minimum_version": "Write one gratitude line",
        },
    ).json()["activity"]
    sprint = ana.post(
        "/api/plan/activities",
        json={
            "title": long_66,
            "category_id": work_cat,
            "kind": "count",
            "daily_target": 5,
            "quick_increments": [1, 2],
            "cue_time": "08:15",
        },
    ).json()["activity"]
    unbroken = ana.post(
        "/api/plan/activities",
        json={
            "title": long_53,
            "category_id": self_cat,
            "kind": "duration",
            "daily_target": 25,
            "minimum_version": unbroken_160,
        },
    ).json()["activity"]
    ana.post(
        "/api/plan/activities",
        json={
            "title": "No Late Sugar Or Doomscrolling",
            "category_id": self_cat,
            "kind": "avoid",
            "daily_target": 1,
            "friction_plan": "Keep herbal tea on counter and charge phone in hallway",
        },
    )
    goal = ana.post(
        "/api/goals",
        json={
            "title": "Sustained Architecture & Mobility",
            "why": "Compound daily focus without burnout",
            "target_date": "2027-03-01",
            "identity_statement": (
                "I am a disciplined builder who protects deep focus and daily recovery"
            ),
            "linked_activity_ids": [
                anchor["activity_id"],
                follower["activity_id"],
                sprint["activity_id"],
                unbroken["activity_id"],
            ],
        },
    ).json()["goal"]
    ana.post(
        f"/api/goals/{goal['goal_id']}/metrics",
        json={
            "name": "10K Time",
            "unit": "min",
            "direction": "decrease",
            "baseline": 56.0,
            "target": 50.0,
            "cadence": "weekly",
        },
    )

    dual_backend_harness.clock.set_local("2026-11-16", "10:00", "UTC")
    eri.post(
        "/api/family/cheers",
        json={"recipient_user_id": ana.user["user_id"], "cheer_code": "streak"},
    )

    with live_stride_http_bridge(ana) as bridge_url:
        audit = run_node_esm(
            r"""
            import { spawn } from "node:child_process";
            import os from "node:os";

            async function findChromium() {
              if (process.env.CHROMIUM_BIN && fs.existsSync(process.env.CHROMIUM_BIN)) {
                return process.env.CHROMIUM_BIN;
              }
              const roots = [];
              if (process.env.PLAYWRIGHT_BROWSERS_PATH) {
                roots.push(process.env.PLAYWRIGHT_BROWSERS_PATH);
              }
              const homes = new Set([os.homedir()]);
              try {
                if (os.userInfo().homedir) homes.add(os.userInfo().homedir);
              } catch {}
              for (const h of homes) {
                if (h) roots.push(path.join(h, ".cache", "ms-playwright"));
              }
              for (const root of roots) {
                const entries = await fs.promises.readdir(root).catch(() => []);
                for (const prefix of ["chromium_headless_shell-", "chromium-"]) {
                  const dirs = entries.filter((e) => e.startsWith(prefix)).sort().reverse();
                  for (const d of dirs) {
                    for (const sub of [
                      ["chrome-headless-shell-linux64", "chrome-headless-shell"],
                      ["chrome-linux64", "chrome"],
                    ]) {
                      const bin = path.join(root, d, ...sub);
                      if (fs.existsSync(bin)) return bin;
                    }
                  }
                }
              }
              for (const sysBin of [
                "/usr/bin/chromium",
                "/usr/bin/chromium-browser",
                "/usr/bin/google-chrome",
              ]) {
                if (fs.existsSync(sysBin)) return sysBin;
              }
              throw new Error("Could not locate headless Chromium for 375x812 E2E test");
            }

            function connectCdp(wsUrl) {
              return new Promise((resolve, reject) => {
                const ws = new WebSocket(wsUrl);
                let seq = 1;
                const pending = new Map();
                const events = new Map();
                ws.addEventListener("message", (ev) => {
                  const msg = JSON.parse(String(ev.data));
                  if (msg.id && pending.has(msg.id)) {
                    const p = pending.get(msg.id);
                    pending.delete(msg.id);
                    if (msg.error) p.reject(new Error(JSON.stringify(msg.error)));
                    else p.resolve(msg.result);
                  } else if (msg.method && events.has(msg.method)) {
                    for (const fn of [...events.get(msg.method)]) fn(msg);
                  }
                });
                ws.addEventListener("error", (err) => reject(err));
                ws.addEventListener("open", () => {
                  resolve({
                    send(method, params = {}, sessionId = undefined) {
                      const id = seq++;
                      return new Promise((res, rej) => {
                        pending.set(id, { resolve: res, reject: rej });
                        ws.send(
                          JSON.stringify(
                            sessionId ? { id, method, params, sessionId } : { id, method, params }
                          )
                        );
                      });
                    },
                    once(method) {
                      return new Promise((res) => {
                        const list = events.get(method) || [];
                        const handler = (m) => {
                          const idx = list.indexOf(handler);
                          if (idx >= 0) list.splice(idx, 1);
                          res(m);
                        };
                        list.push(handler);
                        events.set(method, list);
                      });
                    },
                    close() {
                      try { ws.close(); } catch {}
                    },
                  });
                });
              });
            }

            async function runPageSuiteInBrowser(cfg) {
              const BOX_SEL = [
                "button", "summary", ".btn-link", ".pill-btn", ".icon-pill-btn",
                ".pill-chip", ".nav-tab", ".nav-plus-btn", ".task-check-btn",
                ".day-circle", ".switch-btn", ".help-tip-btn", ".help-popover__link",
                ".help-back-btn", ".help-chapter-chip", ".help-category-chip",
                ".toast-banner", ".badge-chip", ".stat-pill", ".discipline-pill",
                ".momentum-banner", ".switch-row", ".goldilocks-row", ".cheer-strip-card",
                ".card"
              ].join(",");
              const TAP_SEL = [
                "button", "summary", ".btn-link", ".pill-btn", ".icon-pill-btn",
                ".pill-chip", ".nav-tab", ".nav-plus-btn", ".task-check-btn",
                ".day-circle", ".switch-btn", ".help-tip-btn", ".help-popover__link",
                ".help-back-btn", ".help-chapter-chip", ".help-category-chip"
              ].join(",");

              function isVisible(node) {
                if (
                  !node ||
                  node.classList?.contains("skip-link") ||
                  node.classList?.contains("visually-hidden")
                ) {
                  return false;
                }
                for (let cur = node; cur && cur.nodeType === 1; cur = cur.parentElement) {
                  if (cur.hidden || cur.hasAttribute("hidden")) return false;
                  if (cur.tagName === "DIALOG" && !cur.open && !cur.hasAttribute("open")) {
                    return false;
                  }
                  if (
                    cur.parentElement &&
                    cur.parentElement.tagName === "DETAILS" &&
                    cur.tagName !== "SUMMARY" &&
                    !cur.parentElement.open
                  ) {
                    return false;
                  }
                  const cs = getComputedStyle(cur);
                  if (cs.display === "none" || cs.visibility === "hidden") return false;
                }
                const r = node.getBoundingClientRect();
                return r.width > 0 && r.height > 0;
              }

              function auditState(stateLabel) {
                void document.body.offsetHeight;
                const overflowIssues = [];
                const tapIssues = [];
                const bodySW = document.body.scrollWidth;
                const docSW = document.documentElement.scrollWidth;
                if (bodySW > 375 || docSW > 375) {
                  overflowIssues.push({ stateLabel, kind: "scrollWidth", bodySW, docSW });
                }
                let boxChecked = 0;
                for (const node of document.querySelectorAll(BOX_SEL)) {
                  if (!isVisible(node)) continue;
                  boxChecked += 1;
                  const r = node.getBoundingClientRect();
                  if (r.left < 0 || r.right > 375) {
                    overflowIssues.push({
                      stateLabel,
                      tag: node.tagName,
                      cls: node.className,
                      text: (node.textContent || "").trim().slice(0, 60),
                      left: Number(r.left.toFixed(2)),
                      right: Number(r.right.toFixed(2)),
                      width: Number(r.width.toFixed(2)),
                    });
                  }
                }
                let tapChecked = 0;
                for (const node of document.querySelectorAll(TAP_SEL)) {
                  if (!isVisible(node)) continue;
                  tapChecked += 1;
                  const r = node.getBoundingClientRect();
                  if (r.width < 44 || r.height < 44) {
                    tapIssues.push({
                      stateLabel,
                      tag: node.tagName,
                      cls: node.className,
                      text: (node.textContent || "").trim().slice(0, 60),
                      width: Number(r.width.toFixed(2)),
                      height: Number(r.height.toFixed(2)),
                    });
                  }
                }
                return { stateLabel, boxChecked, tapChecked, overflowIssues, tapIssues };
              }

              if (cfg.mode === "live") {
                const deadline = Date.now() + 8000;
                while (
                  Date.now() < deadline &&
                  document.querySelectorAll(".activity-card").length < 4
                ) {
                  await new Promise((r) => setTimeout(r, 25));
                }
                const reports = [];
                reports.push(auditState("live:today"));

                document.getElementById("open-log-sheet-btn").click();
                await new Promise((r) => setTimeout(r, 60));
                const unbrokenChip = Array.from(
                  document.querySelectorAll("#quick-log-sheet .pill-row")[0]?.querySelectorAll("button") || []
                ).find((b) => b.textContent.includes("Mobility"));
                if (unbrokenChip) unbrokenChip.click();
                await new Promise((r) => setTimeout(r, 40));
                reports.push(auditState("live:quick-log-sheet"));
                const closeSheetBtn = document.querySelector("#quick-log-sheet .sheet-header button");
                if (closeSheetBtn) closeSheetBtn.click();
                await new Promise((r) => setTimeout(r, 40));

                const anchorCard = Array.from(document.querySelectorAll(".activity-card")).find(
                  (c) => c.textContent.includes("Morning Espresso Anchor")
                );
                const plus15 =
                  anchorCard &&
                  Array.from(anchorCard.querySelectorAll("button")).find(
                    (b) => b.textContent.trim() === "+15 min"
                  );
                if (plus15) {
                  plus15.click();
                  const tDeadline = Date.now() + 5000;
                  while (
                    Date.now() < tDeadline &&
                    !document.querySelector("#toast-region .toast-banner")
                  ) {
                    await new Promise((r) => setTimeout(r, 20));
                  }
                }
                const toastBtnTexts = Array.from(
                  document.querySelectorAll("#toast-region button")
                ).map((b) => b.textContent.trim());
                reports.push({ ...auditState("live:toast"), toastBtnTexts });
                for (const b of document.querySelectorAll("#toast-region .icon-pill-btn")) b.click();

                for (const tab of ["plan", "goals", "family", "me"]) {
                  document.querySelector('[data-tab="' + tab + '"]').click();
                  await new Promise((r) => setTimeout(r, 120));
                  if (tab === "plan") {
                    const drawer = document.querySelector("details.cue-drawer");
                    if (drawer) drawer.open = true;
                  }
                  reports.push(auditState("live:" + tab));
                }
                document.getElementById("help-open-btn").click();
                await new Promise((r) => setTimeout(r, 100));
                for (const d of document.querySelectorAll("details.help-article-card")) {
                  d.open = true;
                }
                const helpLead =
                  document.querySelector(".help-toolbar__lead")?.textContent || "";
                reports.push({ ...auditState("live:help"), helpLead });
                return reports;
              }

              const deadline = Date.now() + 8000;
              while (
                Date.now() < deadline &&
                document.documentElement.getAttribute("data-proto-booted") !== "true"
              ) {
                await new Promise((r) => setTimeout(r, 25));
              }
              const reports = [];
              document.querySelector('[data-tab="plan"]').click();
              await new Promise((r) => setTimeout(r, 60));
              const drawer = document.querySelector("details.cue-drawer");
              if (drawer) drawer.open = true;
              reports.push(auditState("proto:plan"));

              const setVal = (sel, val) => {
                const n = document.querySelector(sel);
                if (n) {
                  n.value = val;
                  n.dispatchEvent(new Event("change", { bubbles: true }));
                }
              };
              setVal("#plan-activity-title", cfg.long95);
              setVal("#plan-activity-min-version", cfg.unbroken160);
              setVal("#plan-activity-stack-after-id", "act_gym");
              document.querySelectorAll("#panel-plan form")[1].requestSubmit();
              await new Promise((r) => setTimeout(r, 40));

              setVal("#plan-activity-title", cfg.long66);
              setVal("#plan-activity-kind", "count");
              document.querySelectorAll("#panel-plan form")[1].requestSubmit();
              await new Promise((r) => setTimeout(r, 40));

              document.querySelector('[data-tab="goals"]').click();
              await new Promise((r) => setTimeout(r, 60));
              setVal("#goals-create-title", "Architecture & Endurance");
              setVal("#goals-create-why", "Steady daily execution");
              setVal("#goals-create-identity", "I am a builder who ships calmly every morning");
              for (const sw of document.querySelectorAll('#panel-goals button[role="switch"]')) {
                sw.click();
              }
              document.querySelector("#goals-create-title").closest("form").requestSubmit();
              await new Promise((r) => setTimeout(r, 60));
              reports.push(auditState("proto:goals"));
              for (const b of document.querySelectorAll("#toast-region .icon-pill-btn")) b.click();

              document.querySelector('[data-tab="today"]').click();
              await new Promise((r) => setTimeout(r, 60));
              reports.push(auditState("proto:today"));

              const stretchCard = Array.from(
                document.querySelectorAll("#panel-today .activity-card")
              ).find((c) => c.textContent.includes("post-gym stretch"));
              const stretchDone =
                stretchCard &&
                Array.from(stretchCard.querySelectorAll("button")).find(
                  (b) => b.textContent.trim() === "Done"
                );
              if (stretchDone) stretchDone.click();
              await new Promise((r) => setTimeout(r, 40));
              for (const b of document.querySelectorAll("#toast-region .icon-pill-btn")) b.click();

              const gymCard = Array.from(
                document.querySelectorAll("#panel-today .activity-card")
              ).find((c) => c.textContent.includes("Gym"));
              const gymPlus =
                gymCard &&
                Array.from(gymCard.querySelectorAll("button")).find(
                  (b) => b.textContent.trim() === "+15 min"
                );
              if (gymPlus) gymPlus.click();
              await new Promise((r) => setTimeout(r, 60));
              const toastBtnTexts = Array.from(
                document.querySelectorAll("#toast-region button")
              ).map((b) => b.textContent.trim());
              reports.push({ ...auditState("proto:toast"), toastBtnTexts });
              for (const b of document.querySelectorAll("#toast-region .icon-pill-btn")) b.click();

              for (const tab of ["family", "me"]) {
                document.querySelector('[data-tab="' + tab + '"]').click();
                await new Promise((r) => setTimeout(r, 60));
                reports.push(auditState("proto:" + tab));
              }
              document.getElementById("help-open-btn").click();
              await new Promise((r) => setTimeout(r, 60));
              for (const d of document.querySelectorAll("#panel-help details.help-article-card")) {
                d.open = true;
              }
              const helpLead =
                document.querySelector("#panel-help .help-toolbar__lead")?.textContent || "";
              reports.push({ ...auditState("proto:help"), helpLead });
              return reports;
            }

            const chromiumBin = await findChromium();
            const isHeadlessShell = path.basename(chromiumBin).includes("headless-shell");
            const userDataDir = path.join(PAYLOAD.tmpDir, "cdp-prof");
            const homeDir = path.join(PAYLOAD.tmpDir, "cdp-home");
            fs.mkdirSync(userDataDir, { recursive: true });
            fs.mkdirSync(homeDir, { recursive: true });

            const chromeProc = spawn(
              chromiumBin,
              [
                ...(isHeadlessShell ? [] : ["--headless=new"]),
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-gpu",
                "--disable-dev-shm-usage",
                "--hide-scrollbars",
                "--window-size=375,812",
                "--remote-debugging-port=0",
                `--user-data-dir=${userDataDir}`,
                "about:blank",
              ],
              {
                env: {
                  ...process.env,
                  HOME: homeDir,
                  XDG_CONFIG_HOME: homeDir,
                  XDG_CACHE_HOME: homeDir,
                  XDG_RUNTIME_DIR: homeDir,
                },
                stdio: ["ignore", "pipe", "pipe"],
              }
            );

            let cdp = null;
            try {
              const wsUrl = await new Promise((resolve, reject) => {
                let buf = "";
                const timer = setTimeout(
                  () => reject(new Error("Timed out launching Chromium: " + buf)),
                  12000
                );
                chromeProc.stderr.on("data", (chunk) => {
                  buf += chunk.toString("utf8");
                  const m = /DevTools listening on (ws:\/\/[^\s]+)/.exec(buf);
                  if (m) {
                    clearTimeout(timer);
                    resolve(m[1]);
                  }
                });
                chromeProc.on("exit", (code) => {
                  clearTimeout(timer);
                  reject(new Error(`Chromium exited early (${code}): ${buf}`));
                });
              });

              cdp = await connectCdp(wsUrl);
              const { targetId } = await cdp.send("Target.createTarget", { url: "about:blank" });
              const { sessionId } = await cdp.send("Target.attachToTarget", {
                targetId,
                flatten: true,
              });
              await cdp.send("Page.enable", {}, sessionId);
              await cdp.send("Runtime.enable", {}, sessionId);
              await cdp.send(
                "Page.addScriptToEvaluateOnNewDocument",
                {
                  source:
                    'Object.defineProperty(navigator, "onLine", { get: () => true, configurable: true });',
                },
                sessionId
              );
              await cdp.send(
                "Emulation.setDeviceMetricsOverride",
                { width: 375, height: 812, deviceScaleFactor: 2, mobile: true },
                sessionId
              );

              const loadedLive = cdp.once("Page.loadEventFired");
              await cdp.send("Page.navigate", { url: `${PAYLOAD.baseUrl}/` }, sessionId);
              await loadedLive;
              const liveEv = await cdp.send(
                "Runtime.evaluate",
                {
                  awaitPromise: true,
                  returnByValue: true,
                  expression: `(${runPageSuiteInBrowser.toString()})(${JSON.stringify({ mode: "live" })})`,
                },
                sessionId
              );

              const loadedProto = cdp.once("Page.loadEventFired");
              await cdp.send(
                "Page.navigate",
                { url: `${PAYLOAD.baseUrl}/prototype.html` },
                sessionId
              );
              await loadedProto;
              const protoEv = await cdp.send(
                "Runtime.evaluate",
                {
                  awaitPromise: true,
                  returnByValue: true,
                  expression: `(${runPageSuiteInBrowser.toString()})(${JSON.stringify({
                    mode: "proto",
                    long95: PAYLOAD.long95,
                    long66: PAYLOAD.long66,
                    unbroken160: PAYLOAD.unbroken160,
                  })})`,
                },
                sessionId
              );

              emitResult({ live: liveEv.result.value, proto: protoEv.result.value });
            } finally {
              if (cdp) cdp.close();
              try {
                chromeProc.kill("SIGKILL");
              } catch {}
              await new Promise((resolve) => {
                if (chromeProc.exitCode !== null || chromeProc.signalCode !== null) {
                  resolve();
                } else {
                  chromeProc.once("close", () => resolve());
                  setTimeout(resolve, 2000);
                }
              });
            }
            """,
            payload={
                "baseUrl": bridge_url,
                "tmpDir": str(tmp_path),
                "long95": long_95,
                "long66": long_66,
                "unbroken160": unbroken_160,
            },
            timeout=45,
        )

    all_reports = [*audit["live"], *audit["proto"]]
    total_tap_targets = sum(int(r["tapChecked"]) for r in all_reports)
    assert total_tap_targets >= 650

    live_toast = next(r for r in audit["live"] if r["stateLabel"] == "live:toast")
    proto_toast = next(r for r in audit["proto"] if r["stateLabel"] == "proto:toast")
    for toast_rep in (live_toast, proto_toast):
        assert "Undo" in toast_rep["toastBtnTexts"], toast_rep
        assert f"Next: {long_95}" in toast_rep["toastBtnTexts"], toast_rep

    for help_rep in (
        next(r for r in audit["live"] if r["stateLabel"] == "live:help"),
        next(r for r in audit["proto"] if r["stateLabel"] == "proto:help"),
    ):
        assert "all 9 guides" in help_rep["helpLead"], help_rep
        assert "all 8 guides" not in help_rep["helpLead"], help_rep

    for rep in all_reports:
        assert rep["overflowIssues"] == [], (
            f"375px mobile overflow in {rep['stateLabel']}: {rep['overflowIssues']}"
        )
        assert rep["tapIssues"] == [], (
            f"<44x44px touch target in {rep['stateLabel']}: {rep['tapIssues']}"
        )


def test_ah_t5_02_live_vs_prototype_behavioral_parity_count_minimum_slip_sort_and_votes(
    dual_backend_harness: E2EHarness,
    node_test_runner: NodeTestRunner,
) -> None:
    dual_backend_harness.clock.set_local("2026-11-15", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    self_cat = ana.category_map()["Self-improvement"]["category_id"]

    cnt = ana.post(
        "/api/plan/activities",
        json={
            "title": "Hydration",
            "category_id": self_cat,
            "kind": "count",
            "daily_target": 5,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]
    yn = ana.post(
        "/api/plan/activities",
        json={
            "title": "Journal",
            "category_id": self_cat,
            "kind": "yes_no",
            "daily_target": 1,
            "minimum_version": "Write 1 line",
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]
    avd = ana.post(
        "/api/plan/activities",
        json={
            "title": "No Caffeine",
            "category_id": self_cat,
            "kind": "avoid",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]

    # Miss all three on 2026-11-15 -> all three start at_risk_of_miss_twice on 2026-11-16
    dual_backend_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    live_cnt_pts: list[int] = []
    live_cnt_rescued: list[bool] = []
    for step in range(1, 7):
        r_log = ana.post(
            "/api/log",
            json={
                "activity_id": cnt["activity_id"],
                "category_id": self_cat,
                "count_value": 1,
                "outcome": "done",
                "idempotency_key": f"t5-cnt-{step}",
            },
        ).json()
        live_cnt_pts.append(int(r_log["points_awarded"]))
        card = _activity_cards_by_id(ana.get("/api/today").json())[cnt["activity_id"]]
        live_cnt_rescued.append(bool(card["rescued_miss_twice_today"]))

    assert live_cnt_pts == [0, 0, 0, 0, 15, 0]
    assert live_cnt_rescued == [False, False, False, False, True, True]

    min_res = ana.post(
        "/api/log",
        json={
            "activity_id": yn["activity_id"],
            "category_id": self_cat,
            "minutes": 2,
            "outcome": "minimum",
            "idempotency_key": "t5-yn-min",
        },
    ).json()
    done_res = ana.post(
        "/api/log",
        json={
            "activity_id": yn["activity_id"],
            "category_id": self_cat,
            "count_value": 1,
            "outcome": "done",
            "idempotency_key": "t5-yn-done",
        },
    ).json()
    assert (min_res["points_awarded"], done_res["points_awarded"]) == (2, 13)

    slip_res = ana.post(
        "/api/log",
        json={
            "activity_id": avd["activity_id"],
            "category_id": self_cat,
            "outcome": "slip",
            "idempotency_key": "t5-avd-slip",
        },
    ).json()
    avd_card = _activity_cards_by_id(ana.get("/api/today").json())[avd["activity_id"]]
    assert slip_res["points_awarded"] == 0
    assert avd_card["at_risk_of_miss_twice"] is False
    assert avd_card["rescued_miss_twice_today"] is False

    # 4. Same-kind daily_target resize parity (Goldilocks 60 -> 45m, 45 -> 60m, bonus, and cross-activity reconciliation)
    dual_backend_harness.clock.set_local("2026-11-02", "09:00", "UTC")
    bob = dual_backend_harness.onboard_household_member(
        ana,
        email="bob@example.com",
        name="Bob",
    )
    assert bob.post("/api/me/settings", json={"timezone": "UTC"}).status_code == 200
    bob_self = bob.category_map()["Self-improvement"]["category_id"]
    bob_gym = bob.post(
        "/api/plan/activities",
        json={
            "title": "Gym",
            "category_id": bob_self,
            "kind": "duration",
            "daily_target": 60,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "quick_increments": [15, 30],
            "minimum_version": "10 air squats",
            "cue_time": "07:30",
            "cue_location": "Garage rack",
            "stack_after_text": "Morning coffee",
            "reward_bundle": "Upbeat playlist",
            "identity_label": "Healthy runner",
        },
    ).json()["activity"]
    bob_stretch = bob.post(
        "/api/plan/activities",
        json={
            "title": "Stretch",
            "category_id": bob_self,
            "kind": "duration",
            "daily_target": 5,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "quick_increments": [5],
        },
    ).json()["activity"]

    for day_offset in range(14):
        day_dt = date(2026, 11, 2) + timedelta(days=day_offset)
        day_iso = day_dt.isoformat()
        dual_backend_harness.clock.set_local(day_iso, "09:00", "UTC")
        bob.post(
            "/api/log",
            json={
                "activity_id": bob_stretch["activity_id"],
                "category_id": bob_self,
                "minutes": 5,
                "outcome": "done",
                "idempotency_key": f"t5-bob-str-{day_iso}",
            },
        )
        if day_offset in (0, 2, 4):
            bob.post(
                "/api/log",
                json={
                    "activity_id": bob_gym["activity_id"],
                    "category_id": bob_self,
                    "minutes": 60,
                    "outcome": "done",
                    "idempotency_key": f"t5-bob-gym-{day_iso}",
                },
            )

    dual_backend_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    plan_before = bob.get("/api/plan").json()
    gym_sugg = next(
        s
        for s in plan_before["goldilocks_suggestions"]
        if s["activity_id"] == bob_gym["activity_id"]
    )
    assert gym_sugg["rule"] == "scale_down"
    assert (gym_sugg["current_target"], gym_sugg["suggested_target"]) == (60, 45)

    gym_partial = bob.post(
        "/api/log",
        json={
            "activity_id": bob_gym["activity_id"],
            "category_id": bob_self,
            "minutes": 45,
            "outcome": "logged",
            "idempotency_key": "t5-bob-gym-45",
        },
    ).json()
    assert gym_partial["points_awarded"] == 45
    today_before = bob.get("/api/today").json()
    pts_before_resize = int(today_before["total_points"])
    gym_card_before = _activity_cards_by_id(today_before)[bob_gym["activity_id"]]
    assert gym_card_before["is_met_today"] is False
    assert gym_card_before["at_risk_of_miss_twice"] is True
    assert gym_card_before["rescued_miss_twice_today"] is False

    # Send exact plan.js Goldilocks resize payload (omitting optional cue fields)
    resize_down_res = bob.post(
        "/api/plan/activities",
        json={
            "activity_id": bob_gym["activity_id"],
            "title": "Gym",
            "category_id": bob_self,
            "kind": "duration",
            "daily_target": 45,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "quick_increments": [15, 30],
        },
    )
    assert resize_down_res.status_code == 200, resize_down_res.text
    today_after_down = bob.get("/api/today").json()
    assert int(today_after_down["total_points"]) == pts_before_resize
    gym_after_down = _activity_cards_by_id(today_after_down)[bob_gym["activity_id"]]
    assert gym_after_down["daily_target"] == 45
    assert gym_after_down["is_met_today"] is True
    assert gym_after_down["at_risk_of_miss_twice"] is False
    assert gym_after_down["rescued_miss_twice_today"] is True
    assert gym_after_down["cue_time"] == "07:30"
    assert gym_after_down["cue_location"] == "Garage rack"
    assert gym_after_down["minimum_version"] == "10 air squats"
    assert gym_after_down["identity_label"] == "Healthy runner"
    gym_sugg_after = next(
        s
        for s in bob.get("/api/plan").json()["goldilocks_suggestions"]
        if s["activity_id"] == bob_gym["activity_id"]
    )
    assert gym_sugg_after["rule"] == "scale_down"
    assert (gym_sugg_after["current_target"], gym_sugg_after["suggested_target"]) == (45, 35)

    # Reverse resize 45 -> 60 reverts back to at_risk_of_miss_twice
    assert (
        bob.post(
            "/api/plan/activities",
            json={
                "activity_id": bob_gym["activity_id"],
                "title": "Gym",
                "category_id": bob_self,
                "kind": "duration",
                "daily_target": 60,
                "schedule_days": [0, 1, 2, 3, 4, 5, 6],
                "quick_increments": [15, 30],
            },
        ).status_code
        == 200
    )
    today_after_up = bob.get("/api/today").json()
    assert int(today_after_up["total_points"]) == pts_before_resize
    gym_after_up = _activity_cards_by_id(today_after_up)[bob_gym["activity_id"]]
    assert gym_after_up["is_met_today"] is False
    assert gym_after_up["at_risk_of_miss_twice"] is True
    assert gym_after_up["rescued_miss_twice_today"] is False

    # Resize down 60 -> 45 again and complete Stretch for +20 all_due_met_bonus
    assert (
        bob.post(
            "/api/plan/activities",
            json={
                "activity_id": bob_gym["activity_id"],
                "title": "Gym",
                "category_id": bob_self,
                "kind": "duration",
                "daily_target": 45,
                "schedule_days": [0, 1, 2, 3, 4, 5, 6],
                "quick_increments": [15, 30],
            },
        ).status_code
        == 200
    )
    assert int(bob.get("/api/today").json()["total_points"]) == pts_before_resize
    stretch_done = bob.post(
        "/api/log",
        json={
            "activity_id": bob_stretch["activity_id"],
            "category_id": bob_self,
            "minutes": 5,
            "outcome": "done",
            "idempotency_key": "t5-bob-str-today",
        },
    ).json()
    assert stretch_done["points_awarded"] == 25
    assert int(bob.get("/api/today").json()["total_points"]) == pts_before_resize + 25

    # Cross-activity reconciliation on over-cap duration shrink (45 -> 30m) and count shrink (5 -> 3)
    bob_note = bob.post(
        "/api/plan/activities",
        json={
            "title": "Study Note",
            "category_id": bob_self,
            "kind": "duration",
            "daily_target": 10,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "quick_increments": [5],
        },
    ).json()["activity"]
    bob_count = bob.post(
        "/api/plan/activities",
        json={
            "title": "Water",
            "category_id": bob_self,
            "kind": "count",
            "daily_target": 5,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]

    bob.post(
        "/api/log",
        json={
            "activity_id": bob_count["activity_id"],
            "category_id": bob_self,
            "count_value": 3,
            "outcome": "done",
            "idempotency_key": "t5-bob-cnt-3",
        },
    )
    assert int(bob.get("/api/today").json()["total_points"]) == pts_before_resize + 5

    # Shrink bob_gym 45 -> 30m (45m already logged -> -15 pts reconciled on next bob_note log)
    assert (
        bob.post(
            "/api/plan/activities",
            json={
                "activity_id": bob_gym["activity_id"],
                "title": "Gym",
                "category_id": bob_self,
                "kind": "duration",
                "daily_target": 30,
                "schedule_days": [0, 1, 2, 3, 4, 5, 6],
                "quick_increments": [15, 30],
            },
        ).status_code
        == 200
    )
    assert int(bob.get("/api/today").json()["total_points"]) == pts_before_resize + 5
    note_log_1 = bob.post(
        "/api/log",
        json={
            "activity_id": bob_note["activity_id"],
            "category_id": bob_self,
            "minutes": 5,
            "outcome": "logged",
            "idempotency_key": "t5-bob-note-1",
        },
    ).json()
    assert note_log_1["points_awarded"] == 5
    assert int(bob.get("/api/today").json()["total_points"]) == pts_before_resize - 5

    # Shrink bob_count 5 -> 3 (3 already logged -> +15 pts + +20 all_due_met_bonus reconciled on next bob_note log)
    assert (
        bob.post(
            "/api/plan/activities",
            json={
                "activity_id": bob_count["activity_id"],
                "title": "Water",
                "category_id": bob_self,
                "kind": "count",
                "daily_target": 3,
                "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            },
        ).status_code
        == 200
    )
    assert int(bob.get("/api/today").json()["total_points"]) == pts_before_resize - 5
    note_log_2 = bob.post(
        "/api/log",
        json={
            "activity_id": bob_note["activity_id"],
            "category_id": bob_self,
            "minutes": 5,
            "outcome": "logged",
            "idempotency_key": "t5-bob-note-2",
        },
    ).json()
    assert note_log_2["points_awarded"] == 40
    assert int(bob.get("/api/today").json()["total_points"]) == pts_before_resize + 35
    undo_note_2 = bob.post(
        f"/api/log/{note_log_2['entry']['entry_id']}/undo",
        json={},
    )
    assert undo_note_2.status_code == 200, undo_note_2.text
    # bob_note (+5) and all_due_met_bonus (+20) reverse, while bob_count (3/3) stays met (+15)
    assert int(bob.get("/api/today").json()["total_points"]) == pts_before_resize + 10

    node_proc = node_test_runner.run_files(
        str(STRIDE_ROOT / "static" / "js" / "tests" / "atomic_habits.test.mjs")
    )
    assert node_proc.returncode == 0, f"{node_proc.stdout}\n{node_proc.stderr}"


def test_ah_t5_03_soundtrack_shaker_stem_whitebox_and_bit_exact_sha256() -> None:
    import importlib.util
    import io

    spec = importlib.util.spec_from_file_location(
        "stride_synth_t5", SOUNDTRACK_SCRIPT_PATH
    )
    assert spec is not None and spec.loader is not None
    synth = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(synth)

    expected_len = round(0.135 * synth.MIX_SAMPLE_RATE)
    stem_zero = synth._build_shaker_stem(synth.MIX_SAMPLE_RATE, 0, 0.032)
    stem_acc = synth._build_shaker_stem(synth.MIX_SAMPLE_RATE, 0x53545244, 0.032)
    stem_gho = synth._build_shaker_stem(synth.MIX_SAMPLE_RATE, 0x43414C4D, 0.022)

    for stem in (stem_zero, stem_acc, stem_gho):
        assert len(stem) == expected_len == 2977
        assert all(math.isfinite(x) for x in stem)
        assert 0.0 <= max(abs(x) for x in stem) < 1.0
        assert abs(stem[-1]) < 1e-12

    assert max(abs(x) for x in stem_acc) > 0.35
    assert max(abs(x) for x in stem_gho) > 0.30
    assert len({round(x, 6) for x in stem_acc}) > 2500
    assert abs(sum(stem_acc) / len(stem_acc)) < 0.01
    assert stem_acc != stem_gho
    assert synth._build_shaker_stem(synth.MIX_SAMPLE_RATE, 0x53545244, 0.032) == stem_acc

    pcm = synth.synthesize_pcm_frames()
    wav_buf = io.BytesIO()
    with wave.open(wav_buf, "wb") as wf:
        wf.setnchannels(synth.NUM_CHANNELS)
        wf.setsampwidth(synth.SAMPLE_WIDTH_BYTES)
        wf.setframerate(synth.SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())
    wav_bytes = wav_buf.getvalue()
    assert len(wav_bytes) == 5_292_044
    assert (
        hashlib.sha256(wav_bytes).hexdigest()
        == "9c276fe9c98fb28e6d1934a450699f2ab4579d481696560aaba2e226ebc29c0b"
    )


def test_ah_t5_04_live_bff_consistency_7d_due_today_and_kind_change_parity(
    dual_backend_harness: E2EHarness,
) -> None:
    # Mon 2026-11-16 .. Sun 2026-11-22: 5 Mon-Fri hits, 1 Sat miss -> week_strip[6] is Sunday
    dual_backend_harness.clock.set_local("2026-11-16", "09:00", "UTC")
    ana = dual_backend_harness.create_authenticated_actor(
        email="ana@example.com",
        name="Ana",
        timezone_name="UTC",
    )
    self_cat = ana.category_map()["Self-improvement"]["category_id"]

    gym = ana.post(
        "/api/plan/activities",
        json={
            "title": "Gym",
            "category_id": self_cat,
            "kind": "duration",
            "daily_target": 60,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "quick_increments": [15, 30],
        },
    ).json()["activity"]
    water = ana.post(
        "/api/plan/activities",
        json={
            "title": "Water",
            "category_id": self_cat,
            "kind": "count",
            "daily_target": 3,
            "minimum_version": "One glass",
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            "quick_increments": [1],
        },
    ).json()["activity"]
    sugar = ana.post(
        "/api/plan/activities",
        json={
            "title": "No sugar",
            "category_id": self_cat,
            "kind": "avoid",
            "daily_target": 1,
            "schedule_days": [0, 1, 2, 3, 4, 5, 6],
        },
    ).json()["activity"]

    for day_offset in range(5):
        day_iso = (date(2026, 11, 16) + timedelta(days=day_offset)).isoformat()
        dual_backend_harness.clock.set_local(day_iso, "09:00", "UTC")
        assert (
            ana.post(
                "/api/log",
                json={
                    "activity_id": gym["activity_id"],
                    "category_id": self_cat,
                    "minutes": 60,
                    "outcome": "logged",
                    "idempotency_key": f"t5-04-gym-{day_iso}",
                },
            ).status_code
            == 200
        )
        assert (
            ana.post(
                "/api/log",
                json={
                    "activity_id": water["activity_id"],
                    "category_id": self_cat,
                    "count_value": 3,
                    "outcome": "done",
                    "idempotency_key": f"t5-04-water-{day_iso}",
                },
            ).status_code
            == 200
        )
        assert (
            ana.post(
                "/api/log",
                json={
                    "activity_id": sugar["activity_id"],
                    "category_id": self_cat,
                    "minutes": 0,
                    "outcome": "kept",
                    "idempotency_key": f"t5-04-sugar-{day_iso}",
                },
            ).status_code
            == 200
        )

    # Sunday 2026-11-22: log 45/60 on gym (unmet) -> 5 of 7 days (71%), pending
    dual_backend_harness.clock.set_local("2026-11-22", "09:00", "UTC")
    assert (
        ana.post(
            "/api/log",
            json={
                "activity_id": gym["activity_id"],
                "category_id": self_cat,
                "minutes": 45,
                "outcome": "logged",
                "idempotency_key": "t5-04-sun-45",
            },
        ).status_code
        == 200
    )
    c7_init = _activity_cards_by_id(ana.get("/api/today").json())[gym["activity_id"]]["consistency_7d"]
    assert (c7_init["days_met"], c7_init["days_due"], c7_init["pct"]) == (5, 7, 71)
    assert c7_init["week_strip"][6]["status"] == "pending"

    # P2a: uncheck Sun -> 5 of 6 days (83%), not_due; logging 60m on rest day keeps 5 of 6 (83%, not_due)
    assert (
        ana.post(
            "/api/plan/activities",
            json={
                "activity_id": gym["activity_id"],
                "title": "Gym",
                "category_id": self_cat,
                "kind": "duration",
                "daily_target": 60,
                "schedule_days": [0, 1, 2, 3, 4, 5],
            },
        ).status_code
        == 200
    )
    c7_not_due = _activity_cards_by_id(ana.get("/api/today").json())[gym["activity_id"]]["consistency_7d"]
    assert (c7_not_due["days_met"], c7_not_due["days_due"], c7_not_due["pct"]) == (5, 6, 83)
    assert c7_not_due["week_strip"][6]["status"] == "not_due"

    assert (
        ana.post(
            "/api/log",
            json={
                "activity_id": gym["activity_id"],
                "category_id": self_cat,
                "minutes": 60,
                "outcome": "logged",
                "idempotency_key": "t5-04-sun-rest-60",
            },
        ).status_code
        == 200
    )
    c7_after_rest = _activity_cards_by_id(ana.get("/api/today").json())[gym["activity_id"]]["consistency_7d"]
    assert (c7_after_rest["days_met"], c7_after_rest["days_due"], c7_after_rest["pct"]) == (5, 6, 83)
    assert c7_after_rest["week_strip"][6]["status"] == "not_due"

    # Re-check Sun -> 6 of 7 days (86%), met
    assert (
        ana.post(
            "/api/plan/activities",
            json={
                "activity_id": gym["activity_id"],
                "title": "Gym",
                "category_id": self_cat,
                "kind": "duration",
                "daily_target": 60,
                "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            },
        ).status_code
        == 200
    )
    c7_restored = _activity_cards_by_id(ana.get("/api/today").json())[gym["activity_id"]]["consistency_7d"]
    assert (c7_restored["days_met"], c7_restored["days_due"], c7_restored["pct"]) == (6, 7, 86)
    assert c7_restored["week_strip"][6]["status"] == "met"

    # P2d: uncheck Sun after met -> decrements both days_met and days_due to 5 of 6 days (83%), not_due
    assert (
        ana.post(
            "/api/plan/activities",
            json={
                "activity_id": gym["activity_id"],
                "title": "Gym",
                "category_id": self_cat,
                "kind": "duration",
                "daily_target": 60,
                "schedule_days": [0, 1, 2, 3, 4, 5],
            },
        ).status_code
        == 200
    )
    c7_p2d = _activity_cards_by_id(ana.get("/api/today").json())[gym["activity_id"]]["consistency_7d"]
    assert (c7_p2d["days_met"], c7_p2d["days_due"], c7_p2d["pct"]) == (5, 6, 83)
    assert c7_p2d["week_strip"][6]["status"] == "not_due"

    # P3a: restore Sun (6/7 met), switch gym duration -> count (target=3).
    # Historical Mon-Fri TimeEntry rows have outcome="logged", count_value=0,
    # so live BFF re-evaluates Mon-Sun under count to 0/7 (0%, pending), 3/3 -> 1/7 (14%, met), Undo -> 0/7 (0%, pending).
    assert (
        ana.post(
            "/api/plan/activities",
            json={
                "activity_id": gym["activity_id"],
                "title": "Gym",
                "category_id": self_cat,
                "kind": "duration",
                "daily_target": 60,
                "schedule_days": [0, 1, 2, 3, 4, 5, 6],
            },
        ).status_code
        == 200
    )
    assert (
        ana.post(
            "/api/plan/activities",
            json={
                "activity_id": gym["activity_id"],
                "title": "Gym",
                "category_id": self_cat,
                "kind": "count",
                "daily_target": 3,
                "schedule_days": [0, 1, 2, 3, 4, 5, 6],
                "quick_increments": [1],
            },
        ).status_code
        == 200
    )
    c7_cnt_reset = _activity_cards_by_id(ana.get("/api/today").json())[gym["activity_id"]]["consistency_7d"]
    assert (c7_cnt_reset["days_met"], c7_cnt_reset["days_due"], c7_cnt_reset["pct"]) == (0, 7, 0)
    assert c7_cnt_reset["week_strip"][6]["status"] == "pending"

    last_gym_cnt_entry_id = ""
    for step in range(1, 4):
        log_cnt = ana.post(
            "/api/log",
            json={
                "activity_id": gym["activity_id"],
                "category_id": self_cat,
                "count_value": 1,
                "outcome": "done",
                "idempotency_key": f"t5-04-gym-cnt-{step}",
            },
        )
        assert log_cnt.status_code == 200
        last_gym_cnt_entry_id = log_cnt.json()["entry"]["entry_id"]

    c7_cnt_met = _activity_cards_by_id(ana.get("/api/today").json())[gym["activity_id"]]["consistency_7d"]
    assert (c7_cnt_met["days_met"], c7_cnt_met["days_due"], c7_cnt_met["pct"]) == (1, 7, 14)
    assert c7_cnt_met["week_strip"][6]["status"] == "met"

    assert ana.post(f"/api/log/{last_gym_cnt_entry_id}/undo", json={}).status_code == 200
    c7_cnt_undone = _activity_cards_by_id(ana.get("/api/today").json())[gym["activity_id"]]["consistency_7d"]
    assert (c7_cnt_undone["days_met"], c7_cnt_undone["days_due"], c7_cnt_undone["pct"]) == (0, 7, 0)
    assert c7_cnt_undone["week_strip"][6]["status"] == "pending"

    # P3b: native count (water) 5/7 (71%) -> minimum (strip="met", days_met=5) -> Undo -> 3/3 -> 6/7 (86%, met) -> Undo -> 5/7 (71%, pending)
    min_water = ana.post(
        "/api/log",
        json={
            "activity_id": water["activity_id"],
            "category_id": self_cat,
            "minutes": 2,
            "outcome": "minimum",
            "idempotency_key": "t5-04-water-min",
        },
    )
    assert min_water.status_code == 200
    c7_w_min = _activity_cards_by_id(ana.get("/api/today").json())[water["activity_id"]]["consistency_7d"]
    assert (c7_w_min["days_met"], c7_w_min["days_due"], c7_w_min["pct"]) == (5, 7, 71)
    assert c7_w_min["week_strip"][6]["status"] == "met"
    assert ana.post(f"/api/log/{min_water.json()['entry']['entry_id']}/undo", json={}).status_code == 200

    last_water_id = ""
    for step in range(1, 4):
        w_res = ana.post(
            "/api/log",
            json={
                "activity_id": water["activity_id"],
                "category_id": self_cat,
                "count_value": 1,
                "outcome": "done",
                "idempotency_key": f"t5-04-water-sun-{step}",
            },
        )
        assert w_res.status_code == 200
        last_water_id = w_res.json()["entry"]["entry_id"]

    c7_w_met = _activity_cards_by_id(ana.get("/api/today").json())[water["activity_id"]]["consistency_7d"]
    assert (c7_w_met["days_met"], c7_w_met["days_due"], c7_w_met["pct"]) == (6, 7, 86)
    assert c7_w_met["week_strip"][6]["status"] == "met"

    assert ana.post(f"/api/log/{last_water_id}/undo", json={}).status_code == 200
    c7_w_undone = _activity_cards_by_id(ana.get("/api/today").json())[water["activity_id"]]["consistency_7d"]
    assert (c7_w_undone["days_met"], c7_w_undone["days_due"], c7_w_undone["pct"]) == (5, 7, 71)
    assert c7_w_undone["week_strip"][6]["status"] == "pending"

    # P3c: avoid (sugar) Kept -> 6/7 (86%, met) -> Slip -> 5/7 (71%, missed) -> Undo -> 6/7 (86%, met)
    assert (
        ana.post(
            "/api/log",
            json={
                "activity_id": sugar["activity_id"],
                "category_id": self_cat,
                "minutes": 0,
                "outcome": "kept",
                "idempotency_key": "t5-04-sugar-kept",
            },
        ).status_code
        == 200
    )
    c7_s_kept = _activity_cards_by_id(ana.get("/api/today").json())[sugar["activity_id"]]["consistency_7d"]
    assert (c7_s_kept["days_met"], c7_s_kept["days_due"], c7_s_kept["pct"]) == (6, 7, 86)
    assert c7_s_kept["week_strip"][6]["status"] == "met"

    slip_res = ana.post(
        "/api/log",
        json={
            "activity_id": sugar["activity_id"],
            "category_id": self_cat,
            "minutes": 0,
            "outcome": "slip",
            "idempotency_key": "t5-04-sugar-slip",
        },
    )
    assert slip_res.status_code == 200
    c7_s_slip = _activity_cards_by_id(ana.get("/api/today").json())[sugar["activity_id"]]["consistency_7d"]
    assert (c7_s_slip["days_met"], c7_s_slip["days_due"], c7_s_slip["pct"]) == (5, 7, 71)
    assert c7_s_slip["week_strip"][6]["status"] == "missed"

    assert ana.post(f"/api/log/{slip_res.json()['entry']['entry_id']}/undo", json={}).status_code == 200
    c7_s_undone = _activity_cards_by_id(ana.get("/api/today").json())[sugar["activity_id"]]["consistency_7d"]
    assert (c7_s_undone["days_met"], c7_s_undone["days_due"], c7_s_undone["pct"]) == (6, 7, 86)
    assert c7_s_undone["week_strip"][6]["status"] == "met"
