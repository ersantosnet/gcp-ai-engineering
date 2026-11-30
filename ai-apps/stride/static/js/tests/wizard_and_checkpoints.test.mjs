/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Node v22 Unit Tests: 5-Step Objective Wizard, 4-Step Checkpoint Modal, Objectives Hub, Check-ins Hub, v2 API/Store & Security Gates */

import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { ApiError, createApiClient, makeIdempotencyKey } from "../api.js";
import { createStore } from "../store.js";
import { createMemoryDocument, el } from "../ui/dom.js";
import { renderCheckinsView } from "../views/checkins.js";
import { CHECKPOINT_ADJUSTMENT_CATALOG, openCheckpointModal } from "../views/checkpoint.js";
import { renderGoalsView } from "../views/goals.js";
import {
  AI_DRAFT_PRIVACY_DISCLOSURE,
  HEALTH_DISCLAIMER,
  STARTER_BLUEPRINT_CATALOG,
  computeWizardWeeklyPreview,
  openObjectiveWizard,
} from "../views/wizard.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const JS_ROOT = path.resolve(__dirname, "..");

function assertAccessibleFormControls(root, contextLabel) {
  const idNodes = root.querySelectorAll("[id]");
  const seenIds = new Set();
  for (const node of idNodes) {
    const idVal = node.getAttribute("id");
    assert.equal(seenIds.has(idVal), false, `Duplicate id="${idVal}" in ${contextLabel}`);
    seenIds.add(idVal);
  }

  const labels = root.querySelectorAll("label");
  const labelMap = new Map();
  for (const lbl of labels) {
    const forId = lbl.getAttribute("for");
    assert.ok(forId, `<label "${lbl.textContent}"> missing for="" in ${contextLabel}`);
    const target = root.querySelector(`#${forId}`);
    assert.ok(target, `<label for="${forId}"> has no matching #${forId} in ${contextLabel}`);
    labelMap.set(forId, lbl.textContent.trim());
  }

  const controls = [
    ...root.querySelectorAll("input"),
    ...root.querySelectorAll("select"),
    ...root.querySelectorAll("textarea"),
  ];
  for (const ctrl of controls) {
    const aria = (ctrl.getAttribute("aria-label") || "").trim();
    const ctrlId = ctrl.getAttribute("id") || "";
    const linked = ctrlId ? labelMap.get(ctrlId) || "" : "";
    assert.ok(
      aria.length > 0 || linked.length > 0,
      `Unlabeled <${ctrl.tagName.toLowerCase()} id="${ctrlId}"> in ${contextLabel}`
    );
    if (aria.length > 0 && linked.length > 0) {
      assert.equal(aria, linked, `Mismatched aria-label vs <label> on #${ctrlId} in ${contextLabel}`);
    }
  }

  for (const summaryNode of root.querySelectorAll("summary")) {
    assert.equal(
      summaryNode.querySelectorAll("button").length,
      0,
      `Found forbidden <button> inside <summary> in ${contextLabel}`
    );
    assert.equal(
      summaryNode.querySelectorAll(".help-tip-anchor").length,
      0,
      `Found forbidden .help-tip-anchor inside <summary> in ${contextLabel}`
    );
    assert.equal(
      summaryNode.querySelectorAll(".help-tip-btn").length,
      0,
      `Found forbidden .help-tip-btn inside <summary> in ${contextLabel}`
    );
  }
}

test("api.js exposes all Stride v2 routes, strips retired /api/plan/* endpoints, and preserves CSRF + 503 fallback payload", async () => {
  const store = createStore({
    authenticated: true,
    csrfToken: "csrf-v2-token",
    user: { user_id: "u_ana" },
  });
  const calls = [];
  const api = createApiClient({
    store,
    fetchFn: async (url, init) => {
      calls.push({ url, method: init.method, headers: init.headers, body: init.body });
      if (url === "/api/goals/ai-draft") {
        return {
          ok: false,
          status: 503,
          headers: { get: () => "application/json" },
          json: async () => ({
            detail: "AI planner disabled",
            fallback_blueprints: [{ blueprint_id: "run_marathon", title: "Run Marathon" }],
          }),
        };
      }
      return {
        ok: true,
        status: 200,
        headers: { get: () => "application/json" },
        json: async () => ({ ok: true }),
      };
    },
  });

  assert.equal("getPlan" in api, false);
  assert.equal("saveBudget" in api, false);

  await api.getToday();
  await api.getGoals();
  await api.getGoal("g_1");
  await api.upsertGoal({ title: "Lose 6 kg" });
  await api.createObjectivePlan({ title: "Run Half-Marathon", metrics: [] });
  await api.createMetric("g_1", { name: "Weight" });
  await api.updateMetric("g_1", "m_1", { target: 68 });
  await api.recordMeasurement("m_1", { value: 72 });
  await api.extendGoalPhase("g_1", { phase_id: "p_1", extra_days: 7 });
  await api.getCheckpointPreview("g_1");
  await api.submitCheckpoint("g_1", { idempotency_key: makeIdempotencyKey("chk") });
  await api.listGoalCheckpoints("g_1");
  await api.listBlueprints();
  await api.customizeBlueprint("run_marathon", { target_weeks: 16 });
  await api.upsertActivity({ title: "Easy Run" });
  await api.getCheckins("last_14_days", "2026-11-16");
  await api.submitWeeklyReview({ week_start_date: "2026-11-16" });
  await api.updateWeeklyCapacity({ weekly_capacity_hours: 14 });

  assert.equal(api.getCalendarIcsUrl({ title: "Run", date: "2026-11-22" }), "/api/calendar/ics?title=Run&date=2026-11-22");

  const paths = calls.map((c) => `${c.method} ${c.url}`);
  assert.ok(paths.includes("GET /api/today"));
  assert.ok(paths.includes("GET /api/goals"));
  assert.ok(paths.includes("GET /api/goals/g_1"));
  assert.ok(paths.includes("POST /api/goals"));
  assert.ok(paths.includes("POST /api/goals/plan"));
  assert.ok(paths.includes("POST /api/goals/g_1/metrics"));
  assert.ok(paths.includes("POST /api/goals/g_1/metrics/m_1"));
  assert.ok(paths.includes("POST /api/metrics/m_1/measurements"));
  assert.ok(paths.includes("POST /api/goals/g_1/phases/extend"));
  assert.ok(paths.includes("GET /api/goals/g_1/checkpoint-preview"));
  assert.ok(paths.includes("POST /api/goals/g_1/checkpoints"));
  assert.ok(paths.includes("GET /api/goals/g_1/checkpoints"));
  assert.ok(paths.includes("GET /api/blueprints"));
  assert.ok(paths.includes("POST /api/blueprints/run_marathon/customize"));
  assert.ok(paths.includes("POST /api/activities"));
  assert.ok(paths.includes("GET /api/checkins?period=last_14_days&week_start=2026-11-16"));
  assert.ok(paths.includes("POST /api/checkins/weekly-review"));
  assert.ok(paths.includes("POST /api/me/capacity"));

  for (const c of calls) {
    if (c.method === "POST") {
      assert.equal(c.headers["X-CSRF-Token"], "csrf-v2-token");
    }
  }

  await assert.rejects(
    () => api.draftObjectiveWithAi({ user_goal: "Run marathon" }),
    (err) =>
      err instanceof ApiError &&
      err.status === 503 &&
      Array.isArray(err.payload?.fallback_blueprints) &&
      err.payload.fallback_blueprints[0].blueprint_id === "run_marathon"
  );

  /* Store replaces retired plan slice with checkins + blueprints */
  const st = store.getState();
  assert.equal("planData" in st, false);
  assert.equal("selectedPlanPeriod" in st, false);
  assert.equal(st.checkins, null);
  assert.equal(st.checkinsPeriod, "this_week");
  assert.equal(st.blueprints, null);
});

test("wizard.js renders all 6 blueprints with health disclaimers and gates AI Draft strictly on aiPlannerEnabled", async () => {
  const doc = createMemoryDocument();
  const dialog = el("dialog", { id: "action-modal" }, [], doc);
  const opener = el("button", { id: "open-wiz-btn", text: "+ New Objective" }, [], doc);
  let openerFocused = false;
  opener.focus = () => {
    openerFocused = true;
  };
  doc.body.appendChild(opener);
  doc.body.appendChild(dialog);

  /* 0. Verify canonical backend blueprint IDs & titles verbatim */
  assert.deepEqual(
    STARTER_BLUEPRINT_CATALOG.map((bp) => [bp.blueprint_id, bp.title]),
    [
      ["weight_loss", "Lose Weight Sustainably"],
      ["eat_better", "Eat Better Every Week"],
      ["gym_habit", "Build a Gym Habit"],
      ["run_marathon", "Run a Marathon"],
      ["new_profession", "Learn a New Profession"],
      ["new_language", "Learn a New Language"],
    ]
  );

  /* 1. Default aiPlannerEnabled=false hides AI draft section */
  const wOff = openObjectiveWizard(doc, {
    dialog,
    triggerEl: opener,
    aiPlannerEnabled: false,
  });
  assert.equal(dialog.open, true);
  assert.equal(dialog.querySelectorAll("[data-blueprint-card]").length, 6);
  const disclaimers = dialog.querySelectorAll(".wizard-disclaimer");
  assert.equal(disclaimers.length, 4);
  for (const d of disclaimers) {
    assert.ok(d.textContent.includes("General educational guidance — not medical advice"));
  }
  assert.equal(dialog.querySelector('[data-wizard-ai-section="true"]'), null);
  assertAccessibleFormControls(dialog, "wizard-start-ai-off");

  /* Escape closes wizard and restores focus to opener */
  dialog.dispatchEvent({ type: "keydown", key: "Escape" });
  assert.equal(dialog.open, false);
  assert.equal(openerFocused, true);
  wOff.close();

  /* 2. aiPlannerEnabled=true shows AI draft button + explicit privacy disclosure and handles 503 fallback */
  openObjectiveWizard(doc, {
    dialog,
    triggerEl: opener,
    aiPlannerEnabled: true,
    onDraftWithAi: async () => {
      throw new ApiError(503, "AI planner disabled", "AI planner disabled", {
        fallback_blueprints: [{ blueprint_id: "run_marathon", title: "Run Marathon" }],
      });
    },
  });
  assert.ok(dialog.querySelector('[data-wizard-ai-section="true"]'));
  assert.ok(dialog.textContent.includes(AI_DRAFT_PRIVACY_DISCLOSURE));
  const aiInput = dialog.querySelector("#wiz-ai-goal-text");
  aiInput.value = "Run a half marathon in 16 weeks";
  aiInput.dispatchEvent({ type: "input" });
  dialog.querySelector("#wiz-ai-draft-btn").click();
  await new Promise((r) => setTimeout(r, 10));
  assert.ok(dialog.textContent.includes("Use Run Marathon"));
  assertAccessibleFormControls(dialog, "wizard-start-ai-503");
});

test("wizard.js full 5-step flow enforces private default, live weekly rate, phases, 4-mode habits, If-Then plans & non-blocking capacity warning", async () => {
  const doc = createMemoryDocument();
  const dialog = el("dialog", { id: "action-modal" }, [], doc);
  doc.body.appendChild(dialog);

  let committedPayload = null;
  const ctrl = openObjectiveWizard(doc, {
    dialog,
    localDate: "2026-11-01",
    existingWeeklyMinutes: 780, // 13.0 h already committed
    weeklyCapacityHours: 14.0,  // 14.0 h cap -> adding 2.5h triggers non-blocking soft warning
    onCustomizeBlueprint: async (bpId, params) => {
      assert.equal(bpId, "run_marathon");
      assert.equal(params.target_weeks, 12);
      return {
        disclaimer: HEALTH_DISCLAIMER,
        scaling_notes: ["Scaled 4 phases proportionally across 12 weeks."],
        draft: {
          title: "Run Half-Marathon",
          why: "Build aerobic endurance",
          identity_statement: "I am a steady runner",
          start_date: "2026-11-01",
          target_date: "2027-01-24",
          blueprint_id: "run_marathon",
          visibility: "private",
          share_measurements_with_household: false,
          checkpoint_cadence: "weekly",
          checkpoint_weekday: 6,
          metrics: [
            {
              name: "5K Pace",
              unit: "sec",
              measure_kind: "duration_sec",
              direction: "decrease",
              baseline: 1680,
              target: 1440,
            },
          ],
          phases: [
            { title: "Base", start_date: "2026-11-01", end_date: "2026-12-12", sort_order: 0 },
            { title: "Build", start_date: "2026-12-13", end_date: "2027-01-24", sort_order: 1 },
          ],
          habits: [
            {
              title: "Easy Run",
              kind: "duration",
              daily_target: 50,
              schedule_mode: "times_per_week",
              frequency_target: 3,
              schedule_days: [1, 3, 5],
              minimum_version: "10-min jog",
              if_then_plans: [{ trigger: "If it rains", action: "Run on treadmill" }],
            },
          ],
          tasks: [{ title: "Register for race", due_date: "2026-11-05", estimated_minutes: 30 }],
        },
      };
    },
    onCommitPlan: async (payload) => {
      committedPayload = payload;
    },
  });

  /* Click Use Run Marathon -> jumps to Step 1 */
  dialog.querySelector('[data-blueprint-select="run_marathon"]').click();
  await new Promise((r) => setTimeout(r, 10));

  /* Step 1: default visibility === "private" and measurements checkbox hidden */
  assert.ok(dialog.querySelector('[data-wizard-step="objective"]'));
  assert.equal(dialog.querySelector("#wiz-visibility").value, "private");
  assert.equal(dialog.querySelector("#wiz-share-measurements"), null);
  assertAccessibleFormControls(dialog, "wizard-step1-private");

  /* Toggle to household -> measurements checkbox appears defaulting false */
  const visSel = dialog.querySelector("#wiz-visibility");
  visSel.value = "household";
  visSel.dispatchEvent({ type: "change" });
  const shareMs = dialog.querySelector("#wiz-share-measurements");
  assert.ok(shareMs);
  assert.equal(Boolean(shareMs.checked), false);
  assertAccessibleFormControls(dialog, "wizard-step1-household");

  /* Switch back to private to verify default privacy reset */
  visSel.value = "private";
  visSel.dispatchEvent({ type: "change" });
  assert.equal(dialog.querySelector("#wiz-share-measurements"), null);

  /* Step 2: duration_sec mm:ss inputs + live required_weekly_rate preview */
  ctrl.goToStep(2);
  assert.ok(dialog.querySelector('[data-wizard-step="metrics"]'));
  assert.equal(dialog.querySelector("#wiz-m-0-base").value, "28:00");
  assert.equal(dialog.querySelector("#wiz-m-0-target").value, "24:00");
  const ratePanel = dialog.querySelector('[data-preview="weekly-rate"]');
  assert.ok(ratePanel.textContent.includes("5K Pace: 0:20 / week"));
  assertAccessibleFormControls(dialog, "wizard-step2-metrics");

  /* Step 3: cadence & weekday */
  ctrl.goToStep(3);
  assert.ok(dialog.querySelector('[data-wizard-step="cadence"]'));
  assert.equal(dialog.querySelector("#wiz-checkpoint-weekday").value, "6");
  assertAccessibleFormControls(dialog, "wizard-step3-cadence");

  /* Step 4: phases, habits & tasks */
  ctrl.goToStep(4);
  assert.ok(dialog.querySelector('[data-wizard-step="plan"]'));
  assert.equal(dialog.querySelectorAll("[data-phase-index]").length, 2);
  assert.equal(dialog.querySelectorAll("[data-habit-index]").length, 1);
  assert.equal(dialog.querySelectorAll("[data-task-index]").length, 1);
  assertAccessibleFormControls(dialog, "wizard-step4-plan");

  /* Step 5: Safeguards, scaling notes & live non-blocking weekly capacity soft warning */
  ctrl.goToStep(5);
  assert.ok(dialog.querySelector('[data-wizard-step="safeguards"]'));
  assert.ok(dialog.textContent.includes("Scaled 4 phases proportionally across 12 weeks."));
  const capCard = dialog.querySelector('[data-preview="weekly-capacity"]');
  assert.equal(capCard.getAttribute("data-over-capacity"), "true");
  assert.ok(capCard.textContent.includes("non-blocking warning"));
  assertAccessibleFormControls(dialog, "wizard-step5-safeguards");

  /* Pure preview helper matches DOM calculation */
  const previewCalc = computeWizardWeeklyPreview(ctrl.getDraft(), 780, 14.0);
  assert.equal(previewCalc.overCapacity, true);
  assert.equal(previewCalc.totalMinutes, 960);

  /* Submit stays enabled despite over-capacity warning and commits exact GoalDraftPlan */
  const commitBtn = dialog.querySelector("#wiz-commit-btn");
  assert.equal(commitBtn.disabled, false);
  commitBtn.click();
  await new Promise((r) => setTimeout(r, 10));

  assert.ok(committedPayload);
  assert.equal(committedPayload.title, "Run Half-Marathon");
  assert.equal(committedPayload.visibility, "private");
  assert.equal(committedPayload.share_measurements_with_household, false);
  assert.equal(committedPayload.metrics[0].measure_kind, "duration_sec");
  assert.equal(committedPayload.metrics[0].baseline, 1680);
  assert.equal(committedPayload.metrics[0].target, 1440);
  assert.equal(committedPayload.phases.length, 2);
  assert.equal(committedPayload.habits[0].if_then_plans[0].trigger, "If it rains");
  assert.equal(dialog.open, false);
});

test("checkpoint.js executes all 4 steps, applies Extend Current Phase & 7-Day Recovery, preserves stable idempotency_key, and restores focus on Escape", async () => {
  assert.deepEqual(
    CHECKPOINT_ADJUSTMENT_CATALOG.map((item) => item.action),
    [
      "keep_plan",
      "shrink_targets",
      "adjust_frequency",
      "enter_7d_recovery",
      "extend_phase",
      "add_if_then",
      "add_corrective_task",
      "extend_target_date",
      "graduate_maintenance",
    ]
  );
  const doc = createMemoryDocument();
  const dialog = el("dialog", { id: "action-modal" }, [], doc);
  const triggerBtn = el("button", { id: "run-chk-btn", text: "Run Check-in" }, [], doc);
  let focusRestored = false;
  triggerBtn.focus = () => {
    focusRestored = true;
  };
  doc.body.appendChild(triggerBtn);
  doc.body.appendChild(dialog);

  const submittedPayloads = [];
  let failOnce = true;

  const modal = openCheckpointModal(doc, {
    dialog,
    triggerEl: triggerBtn,
    localDate: "2026-11-22",
    tone: "balanced",
    preview: {
      goal_id: "goal_es",
      goal_title: "Conversational Spanish B1",
      window_start_date: "2026-11-15",
      window_end_date: "2026-11-22",
      planned_actions: 7,
      completed_actions: 2,
      minimum_rescued_actions: 1,
      missed_actions: 3,
      adherence_pct: 41.7,
      phase_transition_warning: true,
      active_phase: {
        phase_id: "phs_a1",
        title: "A1 Core",
        start_date: "2026-11-01",
        end_date: "2026-11-25",
      },
      weekday_miss_hotspots: [
        { weekday: 3, weekday_label: "Thu", planned: 2, missed: 2, miss_rate_pct: 100 },
      ],
      suggested_adjustments: ["extend_phase", "enter_7d_recovery"],
      diagnostic: {
        verdict: "execution_gap",
        label: "Execution gap",
        summary: "Adherence is 42% (2 done, 1 minimum rescue, 3 missed).",
        left_actions: 1,
        projected_completion_date: "2027-04-01",
      },
    },
    goalView: {
      goal: {
        goal_id: "goal_es",
        title: "Conversational Spanish B1",
        start_date: "2026-11-01",
        target_date: "2027-02-20",
        phases: [
          { phase_id: "phs_a1", title: "A1 Core", start_date: "2026-11-01", end_date: "2026-11-25", sort_order: 0 },
        ],
      },
      metrics: [
        {
          metric: {
            metric_id: "met_cefr",
            name: "CEFR Level",
            unit: "level",
            measure_kind: "ordinal",
            direction: "increase",
            baseline: 0,
            target: 2,
            ordinal_labels: ["A1", "A2", "B1", "B2"],
          },
          latest_value: 1,
          measurements: [{ value: 0, local_date: "2026-11-01" }, { value: 1, local_date: "2026-11-15" }],
        },
        {
          metric: {
            metric_id: "met_hours",
            name: "Study hours",
            unit: "h",
            measure_kind: "cumulative",
            direction: "increase",
            baseline: 0,
            target: 100,
            source_activity_ids: ["act_es"],
            cumulative_source_field: "hours",
          },
          latest_value: 12.5,
          measurements: [],
        },
      ],
      linked_activities: [
        { activity_id: "act_es", title: "Spanish listening", consistency_7d_pct: 42, current_streak: 1 },
      ],
      linked_tasks: [
        { task_id: "t1", title: "Book tutor", due_date: "2026-11-18", status: "todo" },
      ],
    },
    onSubmitCheckpoint: async (goalId, payload) => {
      submittedPayloads.push({ goalId, payload });
      if (failOnce) {
        failOnce = false;
        throw new Error("Transient network error");
      }
    },
  });

  /* Step 1: ordinal select + auto-summed cumulative read-only badge */
  assert.ok(dialog.querySelector('[data-checkpoint-step="measures"]'));
  assert.equal(dialog.querySelector("#chk-m-0-val").value, "1");
  assert.ok(dialog.textContent.includes("Auto-summed from linked habits"));
  assertAccessibleFormControls(dialog, "checkpoint-step1");

  /* Step 2: Done / 2-min / Missed / Left + Hotspots + SVG chart */
  modal.goToStep(2);
  assert.ok(dialog.querySelector('[data-checkpoint-step="audit"]'));
  assert.ok(dialog.textContent.includes("Done"));
  assert.ok(dialog.textContent.includes("2-min"));
  assert.ok(dialog.textContent.includes("Missed"));
  assert.ok(dialog.textContent.includes("Left"));
  assert.ok(dialog.textContent.includes("Thu: 100% missed"));
  assert.ok(dialog.querySelector("svg"));
  assertAccessibleFormControls(dialog, "checkpoint-step2");

  /* Step 3: 2x2 Verdict + phase_transition_warning + measurement chart */
  modal.goToStep(3);
  assert.ok(dialog.querySelector('[data-checkpoint-step="diagnosis"]'));
  assert.ok(dialog.querySelector('[data-phase-transition-warning="true"]'));
  assert.ok(dialog.textContent.includes("Projected ETA: 2027-04-01"));
  assert.ok(dialog.querySelector("svg"));
  assertAccessibleFormControls(dialog, "checkpoint-step3");

  /* Step 4: toggle enter_7d_recovery alongside pre-selected extend_phase, retry after failure -> same idempotency_key */
  modal.goToStep(4);
  assert.ok(dialog.querySelector('[data-checkpoint-step="adjustments"]'));
  dialog.querySelector('[data-adjustment-action="enter_7d_recovery"]').click();
  const extendDaysSel = dialog.querySelector("#chk-extend-days");
  extendDaysSel.value = "14";
  extendDaysSel.dispatchEvent({ type: "change" });
  assertAccessibleFormControls(dialog, "checkpoint-step4");

  /* First submit fails transiently, modal stays open for retry */
  dialog.querySelector("#chk-submit-btn").click();
  await new Promise((r) => setTimeout(r, 10));
  assert.equal(dialog.open, true);
  assert.equal(submittedPayloads.length, 1);

  /* Second submit succeeds with the EXACT same session idempotency_key */
  dialog.querySelector("#chk-submit-btn").click();
  await new Promise((r) => setTimeout(r, 10));
  assert.equal(submittedPayloads.length, 2);
  assert.equal(
    submittedPayloads[0].payload.idempotency_key,
    submittedPayloads[1].payload.idempotency_key
  );
  assert.equal(submittedPayloads[1].payload.idempotency_key, modal.idempotencyKey);
  const actionsSent = submittedPayloads[1].payload.adjustments.map((a) => a.action);
  assert.ok(actionsSent.includes("extend_phase"));
  assert.ok(actionsSent.includes("enter_7d_recovery"));
  assert.equal(
    submittedPayloads[1].payload.adjustments.find((a) => a.action === "extend_phase").extra_days,
    14
  );
  assert.equal(dialog.open, false);
  assert.equal(focusRestored, true);

  /* Also verify Escape key restores focus */
  focusRestored = false;
  openCheckpointModal(doc, { dialog, triggerEl: triggerBtn, preview: { goal_id: "g2", goal_title: "Test" } });
  assert.equal(dialog.open, true);
  dialog.dispatchEvent({ type: "keydown", key: "Escape" });
  assert.equal(dialog.open, false);
  assert.equal(focusRestored, true);
});

test("goals.js (Objectives hub) renders blueprint quick-start (< 2 active), weekly commitment bar, privacy pills, phase extend CTA & General Habits", () => {
  const doc = createMemoryDocument();
  const root = el("div", {}, [], doc);
  let pickedBlueprint = null;
  let extendedPhase = null;
  let updatedMetric = null;

  const oneGoalData = {
    weekly_capacity: {
      week_start_date: "2026-11-16",
      total_committed_hours: 17.5,
      weekly_capacity_hours: 15.0,
      over_capacity: true,
      warning_message: "Planned 17.5 h exceeds 15.0 h/wk capacity.",
    },
    ai_planner_enabled: false,
    goals: [
      {
        goal: {
          goal_id: "goal_eri_marathon",
          title: "Run Half-Marathon",
          why: "Finish strong",
          visibility: "household",
          share_measurements_with_household: true,
          status: "active",
          start_date: "2026-11-01",
          target_date: "2027-02-20",
          phases: [
            { phase_id: "phs_base", title: "Base", start_date: "2026-11-01", end_date: "2026-12-01", sort_order: 0 },
            { phase_id: "phs_build", title: "Build", start_date: "2026-12-02", end_date: "2027-01-15", sort_order: 1 },
          ],
        },
        active_phase: { phase_id: "phs_base", title: "Base", start_date: "2026-11-01", end_date: "2026-12-01" },
        diagnostic: {
          verdict: "execution_gap",
          label: "Execution gap",
          summary: "Adherence 55%",
          adherence_pct: 55,
          phase_transition_warning: true,
        },
        metrics: [
          {
            metric: {
              metric_id: "met_5k",
              name: "5K Pace",
              unit: "sec",
              measure_kind: "duration_sec",
              direction: "decrease",
              baseline: 1680,
              target: 1440,
              cadence: "weekly",
            },
            progress_pct: 50,
            latest_value: 1560,
            is_due: true,
            measurements: [{ value: 1680, local_date: "2026-11-01" }, { value: 1560, local_date: "2026-11-15" }],
          },
        ],
        linked_activities: [
          { activity_id: "act_run", title: "Easy Run", kind: "duration", consistency_7d_pct: 66, consistency_30d_pct: 60, current_streak: 2 },
        ],
        linked_tasks: [
          { task_id: "tsk_1", title: "Buy running shoes", phase_label: "Base", due_date: "2026-11-25", status: "todo" },
        ],
      },
    ],
  };

  renderGoalsView(root, {
    data: oneGoalData,
    state: {
      todayData: {
        local_date: "2026-11-22",
        activities: [
          { activity_id: "act_tidy", title: "Evening tidy", goal_id: null, kind: "yes_no", schedule_mode: "fixed_days", schedule_days: [0, 1, 2, 3, 4, 5, 6] },
        ],
        tasks: [],
      },
    },
    actions: {
      onOpenWizard: ({ blueprintId }) => {
        pickedBlueprint = blueprintId;
      },
      onExtendPhase: (gid, payload) => {
        extendedPhase = { gid, payload };
      },
      onUpdateMetric: (gid, mid, payload) => {
        updatedMetric = { gid, mid, payload };
      },
    },
    doc,
  });

  assert.ok(root.querySelector('[data-blueprint-quickstart="true"]'));
  assert.equal(root.querySelectorAll("[data-blueprint-chip]").length, 6);
  assert.equal(root.querySelector('[data-weekly-capacity-bar="true"]').getAttribute("data-over-capacity"), "true");
  assert.equal(root.querySelector('[data-visibility-pill="household"]').textContent, "Shared with Family");
  assert.ok(root.querySelector('[data-general-habits-section="true"]'));
  assert.ok(root.textContent.includes("Evening tidy"));
  assertAccessibleFormControls(root, "goals-view-1-active");

  /* Quick-start chip opens wizard with blueprint ID */
  root.querySelector('[data-blueprint-chip="gym_habit"]').click();
  assert.equal(pickedBlueprint, "gym_habit");

  /* 1-tap Extend Current Phase (+1 wk) */
  root.querySelector('[data-action="extend-phase"]').click();
  assert.equal(extendedPhase.gid, "goal_eri_marathon");
  assert.equal(extendedPhase.payload.extra_days, 7);

  /* Inline Edit Metric submits updated duration_sec target */
  root.querySelector('[data-action="edit-metric"]').click();
  const editForm = root.querySelector('[data-edit-metric-form="met_5k"]');
  assert.equal(editForm.hidden, false);
  const editTarget = editForm.querySelectorAll("input")[2];
  editTarget.value = "23:30";
  editForm.dispatchEvent({ type: "submit" });
  assert.equal(updatedMetric.mid, "met_5k");
  assert.equal(updatedMetric.payload.target, 1410);

  /* When >= 2 active objectives exist, quick-start chips disappear */
  renderGoalsView(root, {
    data: {
      goals: [
        oneGoalData.goals[0],
        {
          ...oneGoalData.goals[0],
          goal: { ...oneGoalData.goals[0].goal, goal_id: "goal_2", title: "Lose 6 kg", visibility: "private" },
        },
      ],
    },
    state: { todayData: { local_date: "2026-11-22", activities: [] } },
    actions: {},
    doc,
  });
  assert.equal(root.querySelector('[data-blueprint-quickstart="true"]'), null);
  assert.ok(root.querySelector('[data-visibility-pill="private"]'));
  assertAccessibleFormControls(root, "goals-view-2-active");
});

test("checkins.js renders due queue, 4 periods, hotspots, upgraded Goldilocks, Sunday day-placement & checkpoint history", () => {
  const doc = createMemoryDocument();
  const root = el("div", {}, [], doc);
  let selectedPeriod = null;
  let startedGoalId = null;
  let extendedCall = null;
  let recoveryCall = null;
  let submittedReview = null;

  renderCheckinsView(root, {
    data: {
      period: "this_week",
      week_start_date: "2026-11-16",
      due_checkpoints: [
        {
          goal_id: "goal_weight",
          goal_title: "Lose 6 kg",
          next_checkpoint_date: "2026-11-20",
          days_overdue: 2,
          is_due: true,
          active_phase_title: "Steady Cut",
        },
      ],
      upcoming_checkpoints: [
        {
          goal_id: "goal_run",
          goal_title: "Run Half-Marathon",
          next_checkpoint_date: "2026-11-29",
          days_overdue: 0,
          is_due: false,
          active_phase_title: "Build",
        },
      ],
      objective_execution: [
        {
          goal_id: "goal_weight",
          goal_title: "Lose 6 kg",
          planned_actions: 10,
          completed_actions: 7,
          minimum_rescued_actions: 1,
          missed_actions: 1,
          left_actions: 1,
          adherence_pct: 83.3,
          verdict: "working_on_track",
        },
      ],
      weekday_miss_hotspots: [
        { weekday: 4, weekday_label: "Fri", planned: 4, missed: 2, miss_rate_pct: 50 },
      ],
      review_digest: {
        on_pace_days_7d: 5,
        chains_rescued_7d: 2,
        identity_votes_7d: 11,
        top_postpone_reason: "low_energy",
      },
      goldilocks_suggestions: [
        {
          activity_id: "act_run",
          title: "Long run",
          kind: "duration",
          rule: "extend_phase",
          current_target: 60,
          suggested_target: 60,
          summary: "Entering Build below 70% — extend current phase by 1 week.",
          goal_id: "goal_run",
          phase_id: "phs_base",
        },
        {
          activity_id: "act_es",
          title: "Spanish study",
          kind: "duration",
          rule: "enter_recovery",
          current_target: 30,
          suggested_target: 30,
          summary: "Adherence dropped below 60% — try a 7-day recovery reset.",
          goal_id: "goal_es",
        },
      ],
      flexible_habits: [
        {
          activity_id: "act_run",
          title: "Easy Run",
          kind: "duration",
          daily_target: 45,
          schedule_mode: "times_per_week",
          frequency_target: 3,
          planned_week_days: [1, 3, 5],
        },
      ],
      latest_weekly_review: {
        week_start_date: "2026-11-16",
        wins_note: "Hit 3 runs",
        misses_note: "Skipped Friday study",
        adjustment_note: "Study right after breakfast",
      },
      recent_checkpoints: [
        {
          checkpoint_id: "chk_1",
          goal_id: "goal_weight",
          local_date: "2026-11-15",
          completed_actions: 6,
          minimum_rescued_actions: 1,
          missed_actions: 0,
          adherence_pct: 92.9,
          verdict: "working_on_track",
          reflection_note: "Energy felt high.",
          adjustments_applied: ["keep_plan"],
        },
      ],
    },
    state: { todayData: { local_date: "2026-11-22" } },
    actions: {
      onSelectCheckinsPeriod: (p) => {
        selectedPeriod = p;
      },
      onOpenCheckpoint: (gid) => {
        startedGoalId = gid;
      },
      onExtendPhase: (gid, payload) => {
        extendedCall = { gid, payload };
      },
      onSaveActivity: (payload) => {
        recoveryCall = payload;
      },
      onSaveWeeklyReview: (payload) => {
        submittedReview = payload;
      },
    },
    doc,
  });

  assertAccessibleFormControls(root, "checkins-view");
  assert.ok(root.querySelector("svg"));
  assert.ok(root.textContent.includes("2d overdue"));
  assert.ok(root.textContent.includes("Fri"));
  assert.ok(root.textContent.includes("50% missed"));
  assert.ok(root.textContent.includes("Low energy"));
  assert.ok(root.textContent.includes("Energy felt high."));

  /* Switch period tab */
  root.querySelector('[data-checkins-period="last_30_days"]').click();
  assert.equal(selectedPeriod, "last_30_days");

  /* Start due check-in */
  root.querySelector('[data-action="start-checkin"]').click();
  assert.equal(startedGoalId, "goal_weight");

  /* Upgraded Goldilocks buttons: extend_phase & enter_recovery */
  root.querySelector('[data-goldilocks-rule="extend_phase"]').click();
  assert.equal(extendedCall.gid, "goal_run");
  assert.equal(extendedCall.payload.phase_id, "phs_base");

  root.querySelector('[data-goldilocks-rule="enter_recovery"]').click();
  assert.equal(recoveryCall.activity_id, "act_es");
  assert.equal(recoveryCall.recovery_until_date, "2026-11-28");

  /* Toggle Sunday day-placement (add Mon=0, remove Sat=5) & submit weekly review */
  const monSwitch = root.querySelectorAll('[data-placement-activity="act_run"]').find(
    (b) => b.getAttribute("data-weekday") === "0"
  );
  const satSwitch = root.querySelectorAll('[data-placement-activity="act_run"]').find(
    (b) => b.getAttribute("data-weekday") === "5"
  );
  monSwitch.click();
  satSwitch.click();
  root.querySelector("form").dispatchEvent({ type: "submit" });

  assert.equal(submittedReview.week_start_date, "2026-11-16");
  assert.deepEqual(submittedReview.planned_week_days_by_activity, {
    act_run: [0, 1, 3],
  });
});

test("Phase 6A source files obey all Stride static security, copyright, plan.js deletion, and book-name hygiene invariants", () => {
  /* 1. Retired views/plan.js is deleted */
  assert.equal(fs.existsSync(path.join(JS_ROOT, "views", "plan.js")), false);

  const phase6aFiles = [
    "api.js",
    "store.js",
    "ui/format.js",
    "ui/charts.js",
    "views/wizard.js",
    "views/checkpoint.js",
    "views/goals.js",
    "views/checkins.js",
  ];

  const expectedHeader =
    "/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */";

  const forbiddenSinks = [
    new RegExp(["inner", "HTML"].join("")),
    new RegExp(["outer", "HTML"].join("")),
    new RegExp(["insertAdjacent", "HTML"].join("")),
    new RegExp(["\\bdocu", "ment\\s*\\.\\s*wri", "te"].join("")),
    new RegExp(["\\bDOM", "Parser\\b"].join("")),
    new RegExp(["\\bcreateContextual", "Fragment\\b"].join("")),
    new RegExp(["\\.(?:\\s*)sty", "le\\b"].join("")),
    new RegExp(["\\[\\s*['\"`]sty", "le['\"`]\\s*\\]"].join("")),
    new RegExp(["\\.css", "Text\\b"].join("")),
    new RegExp(["setAttribute\\(\\s*['\"`]sty", "le['\"`]"].join(""), "i"),
    new RegExp(["\\blocal", "Storage\\b"].join("")),
    new RegExp(["\\bsession", "Storage\\b"].join("")),
    new RegExp(["\\bnavigator\\s*\\.\\s*vib", "rate\\b"].join("")),
    new RegExp(["(?<![\\w$.])\\bev", "al\\b"].join("")),
    new RegExp(["\\.cons", "tructor\\b"].join("")),
    new RegExp(["(?<![\\w$.])\\bFunc", "tion\\b"].join("")),
  ];

  const bannedBookRegexes = [
    /atomic[\s_-]*habits?/i,
    /james\s+clear/i,
    /plateau\s+of\s+latent\s+potential/i,
  ];

  const bareDialogRe = new RegExp(
    ["(?<![\\w$.])\\b(?:al", "ert|con", "firm|pro", "mpt)\\b(?!\\s*:)"].join("")
  );

  for (const rel of phase6aFiles) {
    const abs = path.join(JS_ROOT, rel);
    const src = fs.readFileSync(abs, "utf8");
    const firstLine = src.split("\n", 1)[0];
    assert.equal(firstLine, expectedHeader, `Missing canonical Eri Santos header in ${rel}`);

    for (const rx of forbiddenSinks) {
      assert.equal(rx.test(src), false, `Forbidden sink ${rx} matched in ${rel}`);
    }
    for (const rx of bannedBookRegexes) {
      assert.equal(rx.test(src), false, `Banned third-party book reference ${rx} matched in ${rel}`);
    }

    /* Strip strings & comments to verify zero bare dialog identifiers (mirrors test_static_scan.py:241) */
    const noComments = src
      .replace(/\/\*[\s\S]*?\*\//g, " ")
      .replace(/\/\/[^\n]*/g, " ");
    const noStrings = noComments
      .replace(/"(?:\\.|[^"\\])*"/g, '""')
      .replace(/'(?:\\.|[^'\\])*'/g, "''")
      .replace(/`(?:\\.|[^`\\])*`/g, "``");
    assert.equal(
      bareDialogRe.test(noStrings),
      false,
      `Forbidden bare dialog identifier matched in ${rel}`
    );
  }
});
