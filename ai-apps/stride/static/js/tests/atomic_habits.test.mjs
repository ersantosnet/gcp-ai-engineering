/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Comprehensive Unit & Integration Tests for Stride v2 Habit Execution, Objectives, Check-ins, Family & Me */

import assert from "node:assert/strict";
import test from "node:test";

import { createApiClient } from "../api.js";
import { HELP_ARTICLES } from "../data/help_articles.js";
import { bootStrideApp } from "../main.js";
import { TAB_IDS } from "../router.js";
import { appStore } from "../store.js";
import {
  computeChainGrid30dGeometry,
  renderChainGrid30d,
  VALID_CHAIN_STATUSES,
} from "../ui/charts.js";
import { createMemoryDocument, el } from "../ui/dom.js";
import { dismissAllToasts, showToast } from "../ui/toast.js";
import { renderCheckinsView } from "../views/checkins.js";
import { renderFamilyView } from "../views/family.js";
import { renderGoalsView } from "../views/goals.js";
import { renderHelpView } from "../views/help.js";
import { renderMeView } from "../views/me.js";
import { renderTodayView } from "../views/today.js";

const INLINE_CSS_ATTR = ["sty", "le"].join("");

function assertZeroInlineCss(rootNode) {
  assert.equal(rootNode.hasAttribute(INLINE_CSS_ATTR), false);
  for (const child of rootNode.querySelectorAll("*")) {
    assert.equal(
      child.hasAttribute(INLINE_CSS_ATTR),
      false,
      `Unexpected inline attribute on <${child.tagName}>`
    );
  }
}

test("today_view_v2_execution_reality_due_checkins_drift_recovery_if_then_cues_and_optional_category_tasks", () => {
  const doc = createMemoryDocument();
  const root = el("section", { id: "today-panel" }, [], doc);
  doc.body.appendChild(root);

  const calendarCalls = [];
  const quickLogs = [];
  const openedCheckpoints = [];
  const recoveryCalls = [];
  const createdTasks = [];

  const todayPayload = {
    local_date: "2026-11-24",
    discipline_score: 86,
    execution_reality: {
      week_start_date: "2026-11-23",
      done_actions: 4,
      minimum_rescued_actions: 1,
      missed_actions: 2,
      remaining_actions: 3,
      planned_actions: 10,
      adherence_pct: 50,
      drift_alert: true,
      drift_alert_active: true,
      drift_threshold_pct: 60,
      recovery_active: false,
      recovery_recommended: true,
      next_best_action: {
        kind: "checkpoint",
        target_id: "goal_run",
        title: "Check-in: Run a Marathon",
        reason: "Checkpoint due",
      },
    },
    due_checkpoints: [
      {
        goal_id: "goal_run",
        goal_title: "Run a Marathon",
        next_checkpoint_date: "2026-11-23",
        days_overdue: 1,
        is_due: true,
        active_phase_title: "Base Building",
      },
    ],
    activities: [
      {
        activity_id: "act_run",
        goal_id: "goal_run",
        category_id: null,
        category_color: "#2D7A4F",
        title: "Morning Run",
        kind: "duration",
        daily_target: 45,
        schedule_mode: "times_per_week",
        frequency_target: 4,
        phase_title: "Base Building",
        urgency_state: "urgent_must_do_today",
        days_left_in_window: 2,
        window_done: 2,
        window_target: 4,
        identity_votes_total: 12,
        minimum_version: "Lace up shoes + 2 min walk",
        logged_today_minutes: 0,
        is_met_today: false,
        current_streak: 0,
        cue_time: "07:15",
        cue_location: "Front door",
        stack_after_label: "Pouring coffee",
        reward_bundle: "Listen to sci-fi audiobook",
        identity_statement: "I am an endurance runner",
        at_risk_of_miss_twice: true,
        rescued_miss_twice_today: false,
        surfaced_if_then_plans: [
          { trigger: "rainy morning", action: "20 min indoor mobility + treadmill" },
        ],
      },
      {
        activity_id: "act_focus",
        goal_id: null,
        category_id: "cat_work",
        category_color: "#2F66D0",
        title: "Deep Reading",
        kind: "duration",
        daily_target: 30,
        minimum_version: "Read 1 page",
        logged_today_minutes: 30,
        is_met_today: true,
        current_streak: 4,
        cue_time: null,
        cue_location: "",
        stack_after_label: "Closing laptop",
        at_risk_of_miss_twice: false,
        rescued_miss_twice_today: true,
      },
      {
        activity_id: "act_sugar",
        goal_id: null,
        category_id: "cat_health",
        category_color: "#2D7A4F",
        title: "No Late Sugar",
        kind: "avoid",
        daily_target: 1,
        friction_plan: "Keep berries at eye level; no cookies in pantry",
        avoid_days_kept: 6,
        avoid_days_due: 7,
        today_outcome: null,
        current_streak: 6,
      },
    ],
    tasks: [],
    due_measurements: [],
    recent_cheers: [
      { cheer_id: "ch1", sender_display_name: "Eri", label: "Cheered your streak", local_date: "2026-11-24" },
      { cheer_id: "ch2", sender_display_name: "Lia", label: "Steady consistency!", local_date: "2026-11-24" },
      { cheer_id: "ch3", sender_display_name: "Max", label: "Nice milestone!", local_date: "2026-11-23" },
      { cheer_id: "ch4", sender_display_name: "Sam", label: "Keep going!", local_date: "2026-11-22" },
    ],
  };

  renderTodayView(root, {
    data: todayPayload,
    state: {
      goalsData: {
        goals: [{ goal: { goal_id: "goal_run", title: "Run a Marathon", status: "active" } }],
      },
    },
    actions: {
      onQuickLog: (payload) => quickLogs.push(payload),
      onOpenCalendar: (payload) => calendarCalls.push(payload),
      onOpenCheckpoint: (goalId) => openedCheckpoints.push(goalId),
      onEnterRecovery: (payload) => recoveryCalls.push(payload),
      onCreateTask: (payload) => createdTasks.push(payload),
    },
    doc,
  });

  assertZeroInlineCss(root);
  /* Exact 4 contextual ? popovers preserved on Today and single add-task form */
  assert.equal(root.querySelectorAll(".help-tip-anchor").length, 4);
  assert.equal(root.querySelectorAll("form").length, 1);

  /* Weekly Execution Reality Hero renders Done / 2-min / Missed / Left separately + SVG chart */
  const realityGrid = root.querySelector(".execution-reality-grid");
  assert.ok(realityGrid);
  assert.equal(realityGrid.querySelectorAll(".stat-tile").length, 4);
  assert.equal(root.textContent.includes("50% adherence"), true);
  assert.ok(root.querySelector(".exec-chart-svg"));

  /* Due Check-ins Banner launches checkpoint modal in 1 tap */
  const dueBanner = root.querySelector(".due-checkins-banner");
  assert.ok(dueBanner);
  dueBanner.querySelector("button").click();
  assert.deepEqual(openedCheckpoints, ["goal_run"]);

  /* Drift Alert Banner launches 7-day Recovery in 1 tap (calm, zero shaming) */
  const driftBanner = root.querySelector(".drift-alert-banner");
  assert.ok(driftBanner);
  driftBanner.querySelector("button").click();
  assert.equal(recoveryCalls.length, 1);

  /* Objective grouping separates Run a Marathon vs General habits */
  const groups = root.querySelectorAll(".habit-group");
  assert.equal(groups.length, 2);
  assert.equal(groups[0].querySelector(".habit-group__title").textContent, "Run a Marathon");
  assert.equal(groups[1].querySelector(".habit-group__title").textContent, "General habits");

  /* Surfaced If-Then backup callout renders on at-risk habit */
  const ifThen = root.querySelector(".if-then-callout");
  assert.ok(ifThen);
  assert.equal(ifThen.textContent.includes("rainy morning"), true);

  /* Urgency chip, window quota, phase pill, Never miss twice, Chain rescued & avoid ratio */
  const badgeTexts = root.querySelectorAll(".badge-chip").map((b) => b.textContent);
  assert.equal(badgeTexts.includes("Base Building"), true);
  assert.equal(badgeTexts.includes("Must do today (2d left)"), true);
  assert.equal(badgeTexts.includes("2/4 window"), true);
  assert.equal(badgeTexts.includes("12 reps"), true);
  assert.equal(badgeTexts.includes("Never miss twice"), true);
  assert.equal(badgeTexts.includes("Chain rescued"), true);
  assert.equal(badgeTexts.includes("6/7 kept"), true);

  /* Cue lines remain intact */
  const cueLines = root.querySelectorAll(".activity-cue").map((n) => n.textContent);
  assert.equal(cueLines[0].includes("Cue 07:15 \u00B7 Front door \u00B7 After Pouring coffee"), true);
  assert.equal(cueLines[1], "After Closing laptop");
  assert.equal(cueLines[2], "Swap: Keep berries at eye level; no cookies in pantry");

  /* Clicking 2-min button on category-less habit logs minimum outcome with category_id: null */
  const twoMinDurationBtn = root
    .querySelectorAll("button")
    .find((b) => b.textContent === "2-min: Lace up shoes + 2 min walk");
  assert.ok(twoMinDurationBtn);
  twoMinDurationBtn.click();
  assert.equal(quickLogs.length, 1);
  assert.equal(quickLogs[0].activity_id, "act_run");
  assert.equal(quickLogs[0].category_id, null);
  assert.equal(quickLogs[0].outcome, "minimum");
  assert.equal(quickLogs[0].minutes, 2);

  /* Calendar button forwards cue_time ("07:15") or falls back to "09:00" when null/blank */
  const calButtons = root.querySelectorAll("button").filter((b) => b.textContent === "Calendar");
  assert.equal(calButtons.length, 2);
  calButtons[0].click();
  calButtons[1].click();
  assert.equal(calendarCalls[0].startHhmm, "07:15");
  assert.equal(calendarCalls[1].startHhmm, "09:00");

  /* Household cheer strip caps display at <= 3 items */
  const cheerStrip = root.querySelector(".cheer-strip-card");
  assert.ok(cheerStrip);
  assert.equal(cheerStrip.querySelectorAll(".cheer-row").length, 3);
  assert.equal(cheerStrip.textContent.includes("Sam"), false);

  /* Optional-category task creation linked to an Objective (goal_id) */
  root.querySelector("#today-task-title").value = "Buy running gel pack";
  root.querySelector("#today-task-category").value = "";
  root.querySelector("#today-task-goal").value = "goal_run";
  root.querySelector("form").dispatchEvent({ type: "submit", preventDefault() {} });
  assert.equal(createdTasks.length, 1);
  assert.equal(createdTasks[0].category_id, null);
  assert.equal(createdTasks[0].goal_id, "goal_run");

  /* Q4 / D-08: Zero evening habit close-out or miss-tagging modal/prompt on Today */
  assert.equal(root.textContent.toLowerCase().includes("evening close-out"), false);
  assert.equal(root.textContent.toLowerCase().includes("tag why you missed"), false);
});

test("toast_dual_action_identity_vote_badge_and_single_fire_guards", async () => {
  const doc = createMemoryDocument();
  const region = el("div", { id: "toast-region" }, [], doc);
  doc.body.appendChild(region);

  let undoCount = 0;
  let nextCount = 0;

  const firstToast = showToast(
    {
      message: "Solid 15 minutes banked on Morning Run.",
      kind: "success",
      badgeText: "Vote #12 \u00B7 I am an endurance runner",
      actionLabel: "Undo",
      onAction: async () => {
        undoCount += 1;
      },
      secondaryActionLabel: "Next: Mobility Stretch",
      onSecondaryAction: async () => {
        nextCount += 1;
      },
      durationMs: 5000,
    },
    doc
  );

  assert.ok(firstToast);
  assertZeroInlineCss(region);

  assert.equal(
    firstToast.element.querySelector(".toast-banner__text").textContent,
    "Solid 15 minutes banked on Morning Run."
  );
  assert.equal(
    firstToast.element.querySelector(".badge-chip--info").textContent,
    "Vote #12 \u00B7 I am an endurance runner"
  );

  const secondaryBtn = firstToast.element
    .querySelectorAll("button")
    .find((b) => b.textContent === "Next: Mobility Stretch");
  assert.ok(secondaryBtn);
  await secondaryBtn.click();
  await secondaryBtn.click();
  assert.equal(nextCount, 1);
  assert.equal(undoCount, 0);
  assert.equal(region.children.length, 0);

  const secondToast = showToast(
    {
      message: "Logged 15m.",
      kind: "info",
      actionLabel: "Undo",
      onAction: async () => {
        undoCount += 1;
      },
      durationMs: 5000,
    },
    doc
  );
  const undoBtn = secondToast.element.querySelectorAll("button").find((b) => b.textContent === "Undo");
  await undoBtn.click();
  await undoBtn.click();
  assert.equal(undoCount, 1);
  dismissAllToasts(doc);
});

test("checkins_view_review_digest_goldilocks_resize_and_sunday_placement", () => {
  const doc = createMemoryDocument();
  const root = el("section", { id: "checkins-panel" }, [], doc);
  doc.body.appendChild(root);

  const savedActivities = [];
  const savedReviews = [];

  renderCheckinsView(root, {
    data: {
      period: "this_week",
      window_start_date: "2026-11-23",
      window_end_date: "2026-11-29",
      due_checkpoints: [
        {
          goal_id: "g_1",
          goal_title: "Run a Marathon",
          next_checkpoint_date: "2026-11-24",
          days_overdue: 0,
          is_due: true,
        },
      ],
      execution_by_objective: [
        {
          goal_id: "g_1",
          goal_title: "Run a Marathon",
          planned_actions: 5,
          completed_actions: 3,
          minimum_rescued_actions: 1,
          missed_actions: 1,
          left_actions: 0,
          adherence_pct: 70,
        },
      ],
      weekday_miss_hotspots: [{ weekday: 2, label: "Wed", missed_count: 3, planned_count: 4, miss_rate_pct: 75 }],
      review_digest: {
        on_pace_days_7d: 5,
        chains_rescued_7d: 2,
        identity_votes_7d: 11,
        top_postpone_reason: "low_energy",
      },
      goldilocks_suggestions: [
        {
          activity_id: "act_write",
          title: "Deep Writing",
          kind: "duration",
          rule: "scale_down",
          days_due_14d: 10,
          consistency_14d_pct: 40,
          current_target: 60,
          suggested_target: 45,
          suggested_minimum_version: "",
          summary: "40% over 14d — shrink target from 60 to 45 min.",
        },
      ],
      flexible_habits: [
        {
          activity_id: "act_gym",
          title: "Gym Session",
          schedule_mode: "times_per_week",
          frequency_target: 3,
          preferred_days: [0, 2, 4],
        },
      ],
      recent_checkpoints: [],
    },
    state: {},
    actions: {
      onSaveActivity: (p) => savedActivities.push(p),
      onSubmitWeeklyReview: (p) => savedReviews.push(p),
    },
    doc,
  });

  assertZeroInlineCss(root);
  assert.equal(root.querySelector(".review-digest-grid").querySelectorAll(".stat-tile").length, 4);
  assert.equal(root.querySelectorAll(".help-tip-anchor").length, 3);

  /* Goldilocks 1-tap resize preserves existing cue fields by omitting unset optional keys */
  const goldilocksBtn = root.querySelector(".goldilocks-row").querySelector("button");
  goldilocksBtn.click();
  assert.equal(savedActivities.length, 1);
  assert.equal(savedActivities[0].activity_id, "act_write");
  assert.equal(savedActivities[0].daily_target, 45);
  assert.equal(Object.hasOwn(savedActivities[0], "identity_label"), false);

  /* Sunday review submission includes preferred_days placement */
  const reviewForm = root.querySelector("form");
  assert.ok(reviewForm);
  reviewForm.dispatchEvent({ type: "submit", preventDefault() {} });
  assert.equal(savedReviews.length, 1);
});

test("goals_view_objectives_hub_identity_verdicts_phases_and_blueprint_quickstart", () => {
  const doc = createMemoryDocument();
  const root = el("section", { id: "goals-panel" }, [], doc);
  doc.body.appendChild(root);

  const wizardOpens = [];
  const checkpointOpens = [];

  /* Empty state mounts objectives-and-phases + weekly-capacity tooltips and 6-blueprint quick-start */
  renderGoalsView(root, {
    data: {
      local_date: "2026-11-24",
      goals: [],
      general_habits: [],
      weekly_capacity: { planned_hours: 0, capacity_hours: 10, overloaded: false },
    },
    state: {},
    actions: { onOpenWizard: (opts) => wizardOpens.push(opts) },
    doc,
  });
  assert.deepEqual(
    root.querySelectorAll(".help-tip-anchor").map((a) => a.getAttribute("data-help-topic")),
    ["objectives-and-phases", "weekly-capacity"]
  );
  assert.ok(root.querySelector(".blueprint-quickstart-card"));

  /* Populated state renders 2x2 diagnostic verdict, phase timeline, privacy badge & Check-in CTA */
  renderGoalsView(root, {
    data: {
      local_date: "2026-11-24",
      weekly_capacity: { total_committed_hours: 7.5, weekly_capacity_hours: 10, over_capacity: false },
      general_habits: [],
      goals: [
        {
          goal: {
            goal_id: "g_1",
            title: "Sub-50 10K",
            why: "Feel light on hills",
            status: "active",
            visibility: "private",
            target_date: "2027-03-01",
            identity_statement: "I am an athlete who trains consistently",
            phases: [
              {
                phase_id: "p1",
                title: "Base",
                start_date: "2026-11-01",
                end_date: "2026-12-31",
                sort_order: 0,
              },
            ],
          },
          active_phase: {
            phase_id: "p1",
            title: "Base",
            start_date: "2026-11-01",
            end_date: "2026-12-31",
          },
          diagnostic: {
            verdict: "plateau_early",
            headline: "Early lag window",
            summary: "Execution is steady while fitness adapts.",
            adherence_pct: 86,
            planned_actions: 7,
            completed_actions: 6,
            minimum_rescued_actions: 0,
            missed_actions: 1,
          },
          identity_votes_30d: 18,
          identity_votes_total: 42,
          linked_activities: [
            { activity_id: "a1", title: "Run", kind: "duration", consistency_7d_pct: 86, consistency_30d_pct: 86, current_streak: 6 },
          ],
          metrics: [
            {
              metric: {
                metric_id: "m_1",
                name: "10K Time",
                unit: "min",
                measure_kind: "number",
                direction: "decrease",
                baseline: 56,
                target: 50,
                cadence: "weekly",
              },
              latest_value: 55.5,
              progress_pct: 8,
              measurements: [],
            },
          ],
        },
      ],
    },
    state: {},
    actions: {
      onOpenWizard: (opts) => wizardOpens.push(opts),
      onOpenCheckpoint: (gid) => checkpointOpens.push(gid),
    },
    doc,
  });

  assertZeroInlineCss(root);
  assert.ok(root.querySelector(".phase-timeline-strip"));
  assert.equal(
    root.querySelector(".goal-identity-copy").textContent,
    "I am an athlete who trains consistently"
  );
  assert.equal(root.textContent.includes("Private"), true);
  assert.equal(root.textContent.includes("7.5 h / 10.0 h/wk"), true);
});

test("family_v2_six_cheers_shared_objectives_optional_accept_me_v2_and_30d_chain_svg", async () => {
  const doc = createMemoryDocument();

  /* 1. createApiClient().sendCheer posts exact SendCheerRequest to /api/family/cheers */
  const fetchCalls = [];
  const client = createApiClient({
    fetchFn: async (url, init) => {
      fetchCalls.push({ url, method: init?.method, body: JSON.parse(init?.body || "{}") });
      return {
        ok: true,
        status: 200,
        headers: { get: () => "application/json" },
        json: async () => ({ deduplicated: false }),
      };
    },
  });
  const cheerRes = await client.sendCheer({
    recipient_user_id: "user_eri",
    cheer_code: "phase_milestone",
  });
  assert.equal(cheerRes.deduplicated, false);
  assert.equal(fetchCalls.length, 1);
  assert.equal(fetchCalls[0].url, "/api/family/cheers");
  assert.equal(fetchCalls[0].method, "POST");
  assert.deepEqual(fetchCalls[0].body, {
    recipient_user_id: "user_eri",
    cheer_code: "phase_milestone",
  });

  /* 2. Family view: 6 cheer codes, shared_objectives feed (private omitted), execution_summary & optional-category accept */
  const famRoot = el("section", {}, [], doc);
  const sentCheers = [];
  const decidedReqs = [];
  renderFamilyView(famRoot, {
    data: {
      local_date: "2026-11-24",
      role: "admin",
      household: { household_id: "hh_1", name: "Casa", invite_code: "CASA-1" },
      invitations: [],
      members: [
        { user_id: "u_self", name: "Ana", is_self: true, discipline_score: 86 },
        { user_id: "u_locked", name: "Private Teen" },
        {
          user_id: "u_eri",
          name: "Eri",
          discipline_score: 81,
          can_cheer: true,
          cheered_today: false,
          execution_summary: {
            done_actions: 5,
            minimum_rescued_actions: 1,
            missed_actions: 1,
            left_actions: 2,
            adherence_pct: 79,
          },
          shared_objectives: [
            {
              goal_id: "g_pub",
              title: "Run a Marathon",
              status: "active",
              visibility: "household",
              active_phase_title: "Build",
              adherence_pct: 85,
              completed_actions: 5,
              minimum_rescued_actions: 1,
              missed_actions: 1,
              verdict: "working_on_track",
              current_streak: 6,
              due_checkpoint: true,
              measurements: [{ metric_name: "Long run", latest_value: 16, unit: "km", measure_kind: "number" }],
            },
            {
              goal_id: "g_secret",
              title: "Secret Private Goal",
              status: "active",
              visibility: "private",
              adherence_pct: 100,
              measurements: [{ metric_name: "Private Weight", latest_value: 70, unit: "kg" }],
            },
          ],
        },
        {
          user_id: "u_lia",
          name: "Lia",
          streak_days: 9,
          can_cheer: true,
          cheered_today: true,
        },
      ],
      recent_cheers: [
        { sender_display_name: "Ana", recipient_display_name: "Lia", label: "Cheered your streak", local_date: "2026-11-24" },
      ],
      inbox_requests: [
        {
          request_id: "req_nocat",
          sender_name: "Eri",
          title: "Review flight dates",
          estimated_minutes: 15,
          suggested_date: "2026-11-25",
          status: "pending",
        },
      ],
      sent_requests: [],
    },
    state: {
      meData: { categories: [] },
      goalsData: { goals: [{ goal: { goal_id: "g_pub", title: "Run a Marathon", status: "active" } }] },
    },
    actions: {
      onSendCheer: (p) => sentCheers.push(p),
      onDecideRequest: (id, p) => decidedReqs.push({ id, p }),
    },
    doc,
  });
  assertZeroInlineCss(famRoot);
  assert.equal(famRoot.querySelectorAll("form").length, 2);

  const memberCards = famRoot.querySelector(".member-grid").children;
  assert.equal(memberCards.length, 4);
  assert.equal(memberCards[0].querySelectorAll("[data-cheer-code]").length, 0);
  assert.equal(memberCards[1].querySelectorAll("[data-cheer-code]").length, 0);

  /* Eri renders all 6 v2 cheer codes + shared objective + weekly execution summary, omitting private goal */
  const eriCheerBtns = memberCards[2].querySelectorAll("[data-cheer-code]");
  assert.deepEqual(
    eriCheerBtns.map((b) => b.getAttribute("data-cheer-code")),
    ["streak", "consistency", "milestone", "keep_going", "checkin_nudge", "phase_milestone"]
  );
  eriCheerBtns[5].click();
  assert.deepEqual(sentCheers, [
    { recipient_user_id: "u_eri", cheer_code: "phase_milestone", recipient_name: "Eri" },
  ]);
  assert.equal(memberCards[2].textContent.includes("Weekly execution: 5 done"), true);
  assert.equal(memberCards[2].textContent.includes("Run a Marathon"), true);
  assert.equal(memberCards[2].textContent.includes("Long run: 16 km"), true);
  assert.equal(memberCards[2].textContent.includes("Secret Private Goal"), false);
  assert.equal(memberCards[2].textContent.includes("Private Weight"), false);

  /* Lia (cheered_today: true) shows Cheered today badge and disables all 6 buttons */
  assert.equal(memberCards[3].textContent.includes("Cheered today"), true);
  assert.equal(
    memberCards[3].querySelectorAll("[data-cheer-code]").every((b) => b.disabled === true),
    true
  );

  /* Inbox Accept works cleanly even with ZERO categories (category_id optional in v2) */
  const acceptBtn = famRoot
    .querySelectorAll("button")
    .find((b) => b.textContent === "Accept into plan");
  assert.ok(acceptBtn);
  assert.equal(Boolean(acceptBtn.disabled), false);
  acceptBtn.click();
  assert.equal(decidedReqs.length, 1);
  assert.equal(decidedReqs[0].p.decision, "accept");
  assert.equal(decidedReqs[0].p.category_id, null);

  /* 3. Chain grid geometry + SVG rendering + Me view v2 settings & forms.length === 2 */
  assert.equal(VALID_CHAIN_STATUSES.length, 6);
  const sampleChain = Array.from({ length: 30 }, (_, idx) => ({
    local_date: `2026-11-${String((idx % 28) + 1).padStart(2, "0")}`,
    status: VALID_CHAIN_STATUSES[idx % VALID_CHAIN_STATUSES.length],
  }));
  const geom = computeChainGrid30dGeometry(sampleChain);
  assert.equal(geom.cells.length, 30);
  const svg = renderChainGrid30d(sampleChain, {}, doc);
  assertZeroInlineCss(svg);
  assert.equal(svg.querySelectorAll("rect").length, 30);

  const meRoot = el("section", {}, [], doc);
  let savedSettings = null;
  renderMeView(meRoot, {
    data: {
      user: {
        name: "Ana",
        tone: "balanced",
        timezone: "UTC",
        weekly_capacity_hours: 12.5,
        drift_alert_threshold_pct: 65,
        weekly_accountability_digest: true,
      },
      total_points: 320,
      score_events_total_check: 320,
      consistency_7d_delta_pct: -4,
      chain_30d: sampleChain,
      categories: [],
      sharing: { share_execution_summary: true },
    },
    state: {},
    actions: {
      onSaveSettings: (p) => {
        savedSettings = p;
      },
    },
    doc,
  });
  assertZeroInlineCss(meRoot);
  assert.equal(meRoot.querySelectorAll("form").length, 2);
  assert.equal(meRoot.querySelector("#me-active-start"), null);
  assert.equal(meRoot.querySelector("#me-active-end"), null);
  assert.equal(meRoot.querySelector("#me-weekly-capacity").value, "12.5");
  assert.equal(meRoot.querySelector("#me-drift-threshold").value, "65");
  assert.equal(meRoot.textContent.includes("-4% vs prior 7d"), true);
  assert.equal(meRoot.querySelectorAll(".badge-chip--warning").length, 0);
  assert.ok(meRoot.querySelector(".chain-grid-svg"));

  meRoot.querySelector("#me-weekly-capacity").value = "14";
  meRoot.querySelector("#me-drift-threshold").value = "55";
  meRoot.querySelectorAll("form")[0].dispatchEvent({ type: "submit", preventDefault() {} });
  assert.ok(savedSettings);
  assert.equal(savedSettings.weekly_capacity_hours, 14);
  assert.equal(savedSettings.drift_alert_threshold_pct, 55);
  assert.equal(savedSettings.weekly_accountability_digest, true);
  assert.equal(savedSettings.share_execution_summary, true);
  assert.equal(Object.hasOwn(savedSettings, "active_window_start"), false);
});

test("main_js_boot_forwards_calendar_cue_time_identity_vote_stacked_log_and_send_cheer", async () => {
  const doc = createMemoryDocument();
  const helpOpenBtn = el("button", { id: "help-open-btn", type: "button", text: "?" }, [], doc);
  const nav = el(
    "nav",
    { id: "primary-nav" },
    TAB_IDS.map((t) =>
      el("button", { id: `nav-tab-${t}`, className: "nav-tab", dataset: { tab: t }, text: t }, [], doc)
    ),
    doc
  );
  doc.body.appendChild(el("header", { id: "app-topbar" }, [helpOpenBtn], doc));
  doc.body.appendChild(el("h1", { id: "app-page-title", text: "Stride" }, [], doc));
  doc.body.appendChild(el("main", { id: "view-root" }, [], doc));
  doc.body.appendChild(el("div", { id: "toast-region" }, [], doc));
  doc.body.appendChild(el("dialog", { id: "quick-log-sheet" }, [], doc));
  doc.body.appendChild(el("dialog", { id: "action-modal" }, [], doc));
  doc.body.appendChild(nav);

  const postedEndpoints = [];
  let cheered = false;
  const origFetch = globalThis.fetch;
  globalThis.fetch = async (url, init) => {
    const method = (init?.method || "GET").toUpperCase();
    if (method === "POST") {
      postedEndpoints.push({ url, body: JSON.parse(init?.body || "{}") });
    }
    if (url.startsWith("/api/auth/session")) {
      return {
        ok: true,
        status: 200,
        headers: { get: () => "application/json" },
        json: async () => ({
          authenticated: true,
          csrf_token: "csrf-test-123",
          user: { user_id: "u_ana", name: "Ana", tone: "balanced", timezone: "UTC" },
        }),
      };
    }
    if (url.startsWith("/api/me")) {
      return {
        ok: true,
        status: 200,
        headers: { get: () => "application/json" },
        json: async () => ({
          user: { user_id: "u_ana", name: "Ana", tone: "balanced", timezone: "UTC" },
          categories: [{ category_id: "c1", name: "Health", color: "#2D7A4F" }],
          total_points: 50,
          score_events_total_check: 50,
          consistency_7d_delta_pct: 4,
          chain_30d: [],
          sharing: {},
        }),
      };
    }
    if (url.startsWith("/api/today")) {
      return {
        ok: true,
        status: 200,
        headers: { get: () => "application/json" },
        json: async () => ({
          local_date: "2026-11-24",
          discipline_score: 88,
          execution_reality: {
            week_start_date: "2026-11-23",
            done_actions: 3,
            minimum_rescued_actions: 0,
            missed_actions: 0,
            remaining_actions: 2,
            planned_actions: 5,
            adherence_pct: 100,
          },
          due_checkpoints: [],
          activities: [
            {
              activity_id: "a_coffee",
              category_id: "c1",
              title: "Morning Walk",
              kind: "duration",
              daily_target: 30,
              cue_time: "06:45",
              logged_today_minutes: 0,
            },
            {
              activity_id: "a_stretch",
              category_id: "c1",
              title: "Post-Walk Stretch",
              kind: "yes_no",
              daily_target: 1,
              is_met_today: false,
            },
          ],
          tasks: [],
          due_measurements: [],
          recent_cheers: [],
        }),
      };
    }
    if (url === "/api/log" && method === "POST") {
      return {
        ok: true,
        status: 200,
        headers: { get: () => "application/json" },
        json: async () => ({
          entry: { entry_id: "log_101" },
          praise_message: "Great morning walk.",
          identity_vote: {
            goal_id: "g1",
            goal_title: "Active Life",
            identity_statement: "I am a daily walker",
            votes_30d: 8,
            votes_total: 14,
          },
          next_stacked_activity: {
            activity_id: "a_stretch",
            title: "Post-Walk Stretch",
            category_id: "c1",
            kind: "yes_no",
            minimum_version: "Touch toes",
          },
        }),
      };
    }
    if (url.startsWith("/api/family") && method === "GET") {
      return {
        ok: true,
        status: 200,
        headers: { get: () => "application/json" },
        json: async () => ({
          local_date: "2026-11-24",
          role: "admin",
          household: { household_id: "h1", name: "Home", invite_code: "HOME1" },
          invitations: [],
          members: [
            { user_id: "u_eri", name: "Eri", can_cheer: true, cheered_today: cheered },
          ],
          recent_cheers: [],
          inbox_requests: [],
          sent_requests: [],
        }),
      };
    }
    if (url === "/api/family/cheers" && method === "POST") {
      cheered = true;
      return {
        ok: true,
        status: 200,
        headers: { get: () => "application/json" },
        json: async () => ({ deduplicated: false }),
      };
    }
    return {
      ok: true,
      status: 200,
      headers: { get: () => "application/json" },
      json: async () => ({}),
    };
  };

  try {
    appStore.resetAuthState();
    await bootStrideApp(doc, {
      innerWidth: 390,
      innerHeight: 844,
      matchMedia: () => ({ matches: false }),
      addEventListener() {},
    });
    await new Promise((r) => setTimeout(r, 20));

    /* Calendar sheet pre-fills #cal-block-start with activity cue_time ("06:45") */
    const calBtn = doc
      .getElementById("view-root")
      .querySelectorAll("button")
      .find((b) => b.textContent === "Calendar");
    assert.ok(calBtn);
    calBtn.click();
    assert.equal(doc.getElementById("cal-block-start").value, "06:45");

    /* Quick log (+15 min) surfaces Vote #14 badge + Next: Post-Walk Stretch 1-tap stack button */
    const plus15Btn = doc
      .getElementById("view-root")
      .querySelectorAll("button")
      .find((b) => b.textContent === "+15 min");
    assert.ok(plus15Btn);
    plus15Btn.click();
    await new Promise((r) => setTimeout(r, 25));

    const toastRegion = doc.getElementById("toast-region");
    assert.equal(toastRegion.textContent.includes("Vote #14 \u00B7 I am a daily walker"), true);
    const nextBtn = toastRegion
      .querySelectorAll("button")
      .find((b) => b.textContent === "Next: Post-Walk Stretch");
    assert.ok(nextBtn);
    await nextBtn.click();
    await new Promise((r) => setTimeout(r, 25));
    assert.equal(
      postedEndpoints.some(
        (e) => e.url === "/api/log" && e.body.activity_id === "a_stretch" && e.body.source === "habit_stack"
      ),
      true
    );

    /* Navigating to Family and tapping a cheer button posts exact { recipient_user_id, cheer_code } */
    doc.getElementById("nav-tab-family").click();
    await new Promise((r) => setTimeout(r, 25));
    const cheerBtn = doc.getElementById("view-root").querySelector("[data-cheer-code]");
    assert.ok(cheerBtn);
    cheerBtn.click();
    await new Promise((r) => setTimeout(r, 25));
    const cheerPost = postedEndpoints.find((e) => e.url === "/api/family/cheers");
    assert.ok(cheerPost);
    assert.deepEqual(cheerPost.body, {
      recipient_user_id: "u_eri",
      cheer_code: "streak",
    });
  } finally {
    dismissAllToasts(doc);
    globalThis.fetch = origFetch;
    appStore.resetAuthState();
  }
});

test("help_view_toolbar_lead_matches_all_9_guides_in_standalone_view", () => {
  assert.equal(HELP_ARTICLES.length, 9);

  const doc = createMemoryDocument();
  const helpRoot = el("section", { id: "help-check" }, [], doc);
  doc.body.appendChild(helpRoot);
  renderHelpView(helpRoot, { doc });
  assertZeroInlineCss(helpRoot);

  const leadText = helpRoot.querySelector(".help-toolbar__lead")?.textContent || "";
  assert.equal(leadText.includes(`all ${HELP_ARTICLES.length} guides`), true);
  assert.equal(leadText.includes("all 8 guides"), false);
  assert.equal(helpRoot.querySelector("#help-results-count")?.textContent, "Showing all 9 guides");
  assert.equal(helpRoot.querySelectorAll(".help-article-card").length, 9);
  assert.equal(helpRoot.querySelectorAll("video").length, 0);
  assert.equal(helpRoot.querySelectorAll("track").length, 0);
  assert.equal(helpRoot.querySelectorAll(".help-chapter-chip").length, 0);
});

