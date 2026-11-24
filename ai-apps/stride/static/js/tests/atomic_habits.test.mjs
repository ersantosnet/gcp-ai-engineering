/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Comprehensive Unit & Integration Tests for Habit-Building Frontend & Offline Prototype (F12-F15) */

import assert from "node:assert/strict";
import test from "node:test";

import { createApiClient } from "../api.js";
import { HELP_ARTICLES } from "../data/help_articles.js";
import { bootStrideApp } from "../main.js";
import { bootPrototype } from "../prototype.js";
import { TAB_IDS } from "../router.js";
import { appStore } from "../store.js";
import {
  computeChainGrid30dGeometry,
  renderChainGrid30d,
  VALID_CHAIN_STATUSES,
} from "../ui/charts.js";
import { createMemoryDocument, el } from "../ui/dom.js";
import { dismissAllToasts, showToast } from "../ui/toast.js";
import { renderFamilyView } from "../views/family.js";
import { renderGoalsView } from "../views/goals.js";
import { renderHelpView } from "../views/help.js";
import { renderMeView } from "../views/me.js";
import { renderPlanView } from "../views/plan.js";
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

function buildPrototypeShell(doc) {
  const helpOpenBtn = el(
    "button",
    {
      id: "help-open-btn",
      type: "button",
      className: "icon-pill-btn",
      ariaLabel: "Open Help and 30-second video guide",
      text: "?",
    },
    [],
    doc
  );
  const plusBtn = el("button", { id: "open-log-sheet-btn", type: "button", text: "+" }, [], doc);
  const navTabs = TAB_IDS.map((t) =>
    el("button", { className: "nav-tab", dataset: { tab: t }, text: t }, [], doc)
  );
  const panels = [
    ...TAB_IDS.map((t) => el("section", { id: `panel-${t}`, hidden: t !== "today" }, [], doc)),
    el("section", { id: "panel-help", hidden: true }, [], doc),
  ];

  doc.body.appendChild(
    el(
      "header",
      { id: "app-topbar" },
      [
        el("p", { id: "proto-greeting", text: "Hi, Ana" }, [], doc),
        el("span", { id: "proto-discipline-pill", text: "Score 84 / 100" }, [], doc),
        el("span", { id: "proto-streak-pill", text: "Streak 12d" }, [], doc),
        el("span", { id: "proto-points-pill", text: "1,480 pts" }, [], doc),
        helpOpenBtn,
        el("button", { id: "proto-tone-btn", type: "button", text: "Balanced" }, [], doc),
        el("button", { id: "proto-theme-btn", type: "button", text: "Dark" }, [], doc),
      ],
      doc
    )
  );
  doc.body.appendChild(
    el(
      "main",
      { id: "main-content" },
      [el("h1", { id: "page-heading", text: "Today" }, [], doc), ...panels],
      doc
    )
  );
  doc.body.appendChild(el("div", { id: "toast-region" }, [], doc));
  doc.body.appendChild(el("nav", { id: "primary-nav" }, [...navTabs, plusBtn], doc));
  doc.body.appendChild(el("dialog", { id: "quick-log-sheet" }, [], doc));
  doc.body.appendChild(el("dialog", { id: "action-modal" }, [], doc));
}

test("today_view_cues_miss_twice_rescue_avoid_swap_mobile_2min_cheers_and_calendar_start", () => {
  const doc = createMemoryDocument();
  const root = el("section", { id: "today-panel" }, [], doc);
  doc.body.appendChild(root);

  const calendarCalls = [];
  const quickLogs = [];

  const todayPayload = {
    local_date: "2026-11-24",
    discipline_score: 86,
    pace: {
      categories: [{ category_id: "cat_health", name: "Health", color: "#2D7A4F", percent: 30 }],
      expected_minutes: 180,
      logged_minutes: 150,
      unlogged_minutes: 30,
    },
    activities: [
      {
        activity_id: "act_run",
        category_id: "cat_health",
        category_color: "#2D7A4F",
        title: "Morning Run",
        kind: "duration",
        daily_target: 45,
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
      },
      {
        activity_id: "act_focus",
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
    state: {},
    actions: {
      onQuickLog: (payload) => quickLogs.push(payload),
      onOpenCalendar: (payload) => calendarCalls.push(payload),
    },
    doc,
  });

  assertZeroInlineCss(root);
  /* Zero new ? popovers added to Today (remains exact 4) and only the single add-task form */
  assert.equal(root.querySelectorAll(".help-tip-anchor").length, 4);
  assert.equal(root.querySelectorAll("form").length, 1);

  const cueLines = root.querySelectorAll(".activity-cue").map((n) => n.textContent);
  assert.equal(
    cueLines[0],
    "Cue 07:15 \u00B7 Front door \u00B7 After Pouring coffee \u00B7 Pair: Listen to sci-fi audiobook \u00B7 Identity: I am an endurance runner"
  );
  assert.equal(cueLines[1], "After Closing laptop");
  assert.equal(
    cueLines[2],
    "Swap: Keep berries at eye level; no cookies in pantry"
  );

  /* Never miss twice warning + Chain rescued success badges + avoid kept ratio */
  const badgeTexts = root.querySelectorAll(".badge-chip").map((b) => b.textContent);
  assert.equal(badgeTexts.includes("Never miss twice"), true);
  assert.equal(badgeTexts.includes("Chain rescued"), true);
  assert.equal(badgeTexts.includes("6/7 kept"), true);

  /* Clicking mobile-visible 2-min button on unmet duration card logs minimum outcome */
  const twoMinDurationBtn = root
    .querySelectorAll("button")
    .find((b) => b.textContent === "2-min: Lace up shoes + 2 min walk");
  assert.ok(twoMinDurationBtn);
  twoMinDurationBtn.click();
  assert.equal(quickLogs.length, 1);
  assert.equal(quickLogs[0].activity_id, "act_run");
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

  /* Praise message stays verbatim in .toast-banner__text while badge renders alongside */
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

  /* Primary Undo button also guards against double-click */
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

test("plan_view_starter_chips_cue_drawer_identity_label_review_digest_and_goldilocks_resize", () => {
  const doc = createMemoryDocument();
  const root = el("section", { id: "plan-panel" }, [], doc);
  doc.body.appendChild(root);

  const savedPayloads = [];
  const planData = {
    selected_period: "week",
    categories: [
      { category_id: "cat_work", name: "Core work", color: "#2F66D0", archived: false },
      { category_id: "cat_health", name: "Health", color: "#2D7A4F", archived: false },
    ],
    budget: {
      tracked_hours_per_day: 10,
      allocations: [
        { category_id: "cat_work", percent: 60 },
        { category_id: "cat_health", percent: 40 },
      ],
    },
    capacity_strip: [
      { date: "2026-11-16", weekday: "Mon", committed_minutes: 300, budget_minutes: 600, overloaded: false },
    ],
    plan_vs_actual: {
      total_budget_minutes: 600,
      total_logged_minutes: 240,
      unlogged_minutes: 360,
      categories: [],
    },
    activities: [
      {
        activity_id: "act_coffee",
        category_id: "cat_health",
        title: "Morning Mobility",
        kind: "yes_no",
        daily_target: 1,
        minimum_version: "2 shoulder rolls",
        schedule_days: [0, 1, 2, 3, 4, 5, 6],
        cue_time: "07:05",
        cue_location: "Living room mat",
        stack_after_activity_id: null,
        stack_after_text: "Waking up",
        reward_bundle: "Warm espresso",
        identity_label: "Supple mover",
        friction_plan: "",
      },
      {
        activity_id: "act_write",
        category_id: "cat_work",
        title: "Deep Writing",
        kind: "duration",
        daily_target: 60,
        minimum_version: "Open draft + 2 sentences",
        schedule_days: [0, 1, 2, 3, 4],
        cue_time: "08:30",
        cue_location: "Study desk",
        stack_after_activity_id: "act_coffee",
        stack_after_text: "",
        reward_bundle: "Lo-fi playlist",
        identity_label: "Daily author",
        friction_plan: "",
      },
      {
        activity_id: "act_scroll",
        category_id: "cat_health",
        title: "No Doomscrolling",
        kind: "avoid",
        daily_target: 1,
        minimum_version: "",
        schedule_days: [0, 1, 2, 3, 4, 5, 6],
        cue_time: "",
        cue_location: "",
        stack_after_activity_id: null,
        stack_after_text: "",
        reward_bundle: "",
        identity_label: "",
        friction_plan: "Charge phone in kitchen overnight",
      },
    ],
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
      {
        activity_id: "act_coffee",
        title: "Morning Mobility",
        kind: "yes_no",
        rule: "add_minimum",
        days_due_14d: 7,
        consistency_14d_pct: 57,
        current_target: 1,
        suggested_target: 1,
        suggested_minimum_version: "2-min starter: Morning Mobility",
        summary: "Add a 2-minute bad-day version to protect your streak.",
      },
    ],
  };

  renderPlanView(root, {
    data: planData,
    state: {},
    actions: {
      onSaveActivity: (payload) => savedPayloads.push(payload),
    },
    doc,
  });

  assertZeroInlineCss(root);
  /* Exact 3 <form> elements preserved on Plan */
  assert.equal(root.querySelectorAll("form").length, 3);

  /* Cue drawer starts collapsed and contains zero <button> or .help-tip-anchor inside <summary> */
  const cueDrawer = root.querySelector(".cue-drawer");
  assert.ok(cueDrawer);
  assert.equal(cueDrawer.open, false);
  const summaryEl = cueDrawer.querySelector("summary");
  assert.equal(summaryEl.querySelectorAll("button").length, 0);
  assert.equal(summaryEl.querySelectorAll(".help-tip-anchor").length, 0);

  /* Every new control has an explicit <label for> matching aria-label character-for-character */
  const requiredLabeledIds = [
    "plan-activity-min-version",
    "plan-activity-cue-time",
    "plan-activity-cue-location",
    "plan-activity-stack-after-id",
    "plan-activity-stack-after-text",
    "plan-activity-reward-bundle",
    "plan-activity-identity-label",
    "plan-activity-friction-plan",
  ];
  for (const fieldId of requiredLabeledIds) {
    const inputNode = root.querySelector(`#${fieldId}`);
    const labelNode = root.querySelector(`[for="${fieldId}"]`);
    assert.ok(inputNode, `Missing input #${fieldId}`);
    assert.ok(labelNode, `Missing label[for="${fieldId}"]`);
    assert.equal(labelNode.textContent, inputNode.getAttribute("aria-label"));
  }

  /* Starter chips populate #plan-activity-min-version on one tap */
  const starterChips = root.querySelector(".starter-chip-row").querySelectorAll(".pill-chip");
  assert.equal(starterChips.length, 4);
  starterChips[1].click();
  assert.equal(root.querySelector("#plan-activity-min-version").value, "Open notebook");
  starterChips[2].click();
  assert.equal(root.querySelector("#plan-activity-min-version").value, "Fill water bottle");

  /* Kind-filtered fields: avoid shows friction_plan & hides build cues */
  const kindSelect = root.querySelector("#plan-activity-kind");
  kindSelect.value = "avoid";
  kindSelect.dispatchEvent({ type: "change" });
  assert.equal(root.querySelector("#plan-activity-friction-plan").parentNode.parentNode.hidden, false);
  assert.equal(root.querySelector("#plan-activity-cue-time").parentNode.parentNode.parentNode.hidden, true);

  /* Edit button hydrates identity_label and excludes self from stack-after <select> */
  const editBtns = root.querySelectorAll("button").filter((b) => b.textContent === "Edit");
  assert.equal(editBtns.length, 3);
  editBtns[1].click(); /* Edit Deep Writing (act_write) */
  assert.equal(cueDrawer.open, true);
  assert.equal(root.querySelector("#plan-activity-identity-label").value, "Daily author");
  assert.equal(root.querySelector("#plan-activity-cue-time").value, "08:30");
  assert.equal(root.querySelector("#plan-activity-stack-after-id").value, "act_coffee");
  const optionValues = root
    .querySelector("#plan-activity-stack-after-id")
    .querySelectorAll("option")
    .map((o) => o.value);
  assert.equal(optionValues.includes("act_write"), false);

  /* Submitting the edited build habit sends identity_label (per PROJECT.md §1 contract) */
  root.querySelector("#plan-activity-identity-label").value = "Focused author";
  const activityForm = root.querySelectorAll("form")[1];
  activityForm.dispatchEvent({ type: "submit", preventDefault() {} });
  assert.equal(savedPayloads.length, 1);
  assert.equal(savedPayloads[0].activity_id, "act_write");
  assert.equal(savedPayloads[0].identity_label, "Focused author");
  assert.equal(Object.hasOwn(savedPayloads[0], "identity_statement"), false);

  /* Review digest renders 4 summary tiles and Goldilocks resize preserves existing cue fields via None omission */
  assert.equal(root.querySelector(".review-digest-grid").querySelectorAll(".stat-tile").length, 4);
  const goldilocksRows = root.querySelectorAll(".goldilocks-row");
  assert.equal(goldilocksRows.length, 2);
  goldilocksRows[0].querySelector("button").click();
  assert.equal(savedPayloads.length, 2);
  assert.equal(savedPayloads[1].activity_id, "act_write");
  assert.equal(savedPayloads[1].daily_target, 45);
  assert.equal(Object.hasOwn(savedPayloads[1], "minimum_version"), false);
  assert.equal(Object.hasOwn(savedPayloads[1], "identity_label"), false);

  goldilocksRows[1].querySelector("button").click();
  assert.equal(savedPayloads.length, 3);
  assert.equal(savedPayloads[2].activity_id, "act_coffee");
  assert.equal(savedPayloads[2].minimum_version, "2-min starter: Morning Mobility");
});

test("goals_view_identity_statement_vote_counters_five_momentum_states_and_single_tooltip_mount", () => {
  const doc = createMemoryDocument();
  const root = el("section", { id: "goals-panel" }, [], doc);
  doc.body.appendChild(root);

  const createdGoals = [];

  /* Empty state mounts outcome-metrics then identity-and-plateau in exact DOM order */
  renderGoalsView(root, {
    data: { local_date: "2026-11-24", goals: [], available_activities: [] },
    state: {},
    actions: { onSaveGoal: (p) => createdGoals.push(p) },
    doc,
  });
  assert.deepEqual(
    root.querySelectorAll(".help-tip-anchor").map((a) => a.getAttribute("data-help-topic")),
    ["outcome-metrics", "identity-and-plateau"]
  );

  const identityInput = root.querySelector("#goals-create-identity");
  const identityLabel = root.querySelector('[for="goals-create-identity"]');
  assert.ok(identityInput);
  assert.ok(identityLabel);
  assert.equal(identityLabel.textContent, identityInput.getAttribute("aria-label"));

  root.querySelector("#goals-create-title").value = "Run 10K";
  root.querySelector("#goals-create-why").value = "Cardio longevity";
  identityInput.value = "I am a morning runner";
  root.querySelector("form").dispatchEvent({ type: "submit", preventDefault() {} });
  assert.equal(createdGoals.length, 1);
  assert.equal(createdGoals[0].identity_statement, "I am a morning runner");

  /* Populated state with 1 goal and 1 metric preserves exact 3 forms */
  const states = [
    "achieved",
    "compounding",
    "plateau_stay_course",
    "effort_gap",
    "getting_started",
  ];
  renderGoalsView(root, {
    data: {
      local_date: "2026-11-24",
      available_activities: [{ activity_id: "a1", title: "Run" }],
      goals: [
        {
          goal: {
            goal_id: "g_1",
            title: "Sub-50 10K",
            why: "Feel light on hills",
            target_date: "2027-03-01",
            identity_statement: "I am an athlete who trains consistently",
          },
          identity_votes_30d: 18,
          identity_votes_total: 42,
          momentum_signal: {
            state: "plateau_stay_course",
            label: "Plateau — stay the course",
            summary: "86% 14d effort banked; body composition lags daily effort.",
          },
          linked_activities: [
            { activity_id: "a1", title: "Run", kind: "duration", consistency_7d_pct: 86, consistency_30d_pct: 86, current_streak: 6 },
          ],
          metrics: [
            {
              metric: {
                metric_id: "m_1",
                name: "10K Time",
                unit: "min",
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
    actions: {},
    doc,
  });

  assertZeroInlineCss(root);
  assert.equal(root.querySelectorAll("form").length, 3);
  assert.deepEqual(
    root.querySelectorAll(".help-tip-anchor").map((a) => a.getAttribute("data-help-topic")),
    ["outcome-metrics", "identity-and-plateau"]
  );
  assert.equal(
    root.querySelector(".goal-identity-copy").textContent,
    "I am an athlete who trains consistently"
  );
  assert.equal(root.textContent.includes("18 votes (30d) \u00B7 42 total"), true);
  assert.equal(
    root.querySelector(".momentum-banner").getAttribute("data-momentum-state"),
    "plateau_stay_course"
  );

  /* Verify all 5 momentum states render cleanly across 5 goals without duplicating ? mount */
  renderGoalsView(root, {
    data: {
      local_date: "2026-11-24",
      available_activities: [],
      goals: states.map((st, idx) => ({
        goal: { goal_id: `g_${idx}`, title: `Goal ${idx}`, why: "Why", target_date: "2027-03-01" },
        identity_votes_30d: idx,
        identity_votes_total: idx * 2,
        momentum_signal: { state: st, label: `Label ${st}`, summary: `Summary ${st}` },
        linked_activities: [],
        metrics: [],
      })),
    },
    state: {},
    actions: {},
    doc,
  });
  assert.deepEqual(
    root.querySelectorAll(".momentum-banner").map((n) => n.getAttribute("data-momentum-state")),
    states
  );
  assert.deepEqual(
    root.querySelectorAll(".help-tip-anchor").map((a) => a.getAttribute("data-help-topic")),
    ["outcome-metrics", "identity-and-plateau"]
  );
});

test("family_me_charts_and_api_send_cheer_privacy_delta_badges_and_30d_chain_svg", async () => {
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
    cheer_code: "streak",
  });
  assert.equal(cheerRes.deduplicated, false);
  assert.equal(fetchCalls.length, 1);
  assert.equal(fetchCalls[0].url, "/api/family/cheers");
  assert.equal(fetchCalls[0].method, "POST");
  assert.deepEqual(fetchCalls[0].body, {
    recipient_user_id: "user_eri",
    cheer_code: "streak",
  });

  /* 2. Family view: strict member.can_cheer === true gating + 2 forms preserved for admin */
  const famRoot = el("section", {}, [], doc);
  const sentCheers = [];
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
      inbox_requests: [],
      sent_requests: [],
    },
    state: {},
    actions: { onSendCheer: (p) => sentCheers.push(p) },
    doc,
  });
  assertZeroInlineCss(famRoot);
  assert.equal(famRoot.querySelectorAll("form").length, 2);

  const memberCards = famRoot.querySelector(".member-grid").children;
  assert.equal(memberCards.length, 4);
  /* Self (card 0) and locked-down member (card 1) render zero cheer buttons */
  assert.equal(memberCards[0].querySelectorAll("[data-cheer-code]").length, 0);
  assert.equal(memberCards[1].querySelectorAll("[data-cheer-code]").length, 0);
  /* Eri (can_cheer: true, cheered_today: false) renders all 4 preset cheer pills */
  const eriCheerBtns = memberCards[2].querySelectorAll("[data-cheer-code]");
  assert.deepEqual(
    eriCheerBtns.map((b) => b.getAttribute("data-cheer-code")),
    ["streak", "consistency", "milestone", "keep_going"]
  );
  eriCheerBtns[2].click();
  assert.deepEqual(sentCheers, [
    { recipient_user_id: "u_eri", cheer_code: "milestone", recipient_name: "Eri" },
  ]);
  /* Lia (cheered_today: true) shows Cheered today badge and disables buttons */
  assert.equal(memberCards[3].textContent.includes("Cheered today"), true);
  assert.equal(
    memberCards[3].querySelectorAll("[data-cheer-code]").every((b) => b.disabled === true),
    true
  );

  /* 3. Chain grid geometry + SVG rendering + Me view delta badge safety */
  assert.equal(VALID_CHAIN_STATUSES.length, 6);
  const sampleChain = Array.from({ length: 30 }, (_, idx) => ({
    local_date: `2026-11-${String((idx % 28) + 1).padStart(2, "0")}`,
    status: VALID_CHAIN_STATUSES[idx % VALID_CHAIN_STATUSES.length],
  }));
  const geom = computeChainGrid30dGeometry(sampleChain);
  assert.equal(geom.cells.length, 30);
  assert.equal(geom.counts.met, 5);
  assert.equal(geom.counts.minimum, 5);
  const svg = renderChainGrid30d(sampleChain, {}, doc);
  assertZeroInlineCss(svg);
  assert.equal(svg.querySelectorAll("rect").length, 30);

  const meRoot = el("section", {}, [], doc);
  renderMeView(meRoot, {
    data: {
      user: { name: "Ana", tone: "balanced", timezone: "UTC" },
      points_balance: 320,
      freezes_available: 1,
      consistency_7d_delta_pct: -4,
      chain_30d: sampleChain,
      categories: [],
      sharing: {},
    },
    state: {},
    actions: {},
    doc,
  });
  assertZeroInlineCss(meRoot);
  assert.equal(meRoot.querySelectorAll("form").length, 2);
  assert.equal(meRoot.textContent.includes("9 guides \u00B7 30s video"), true);
  assert.equal(meRoot.textContent.includes("-4% vs prior 7d"), true);
  /* Negative consistency delta uses neutral .badge-chip, preserving zero .badge-chip--warning on Me */
  assert.equal(meRoot.querySelectorAll(".badge-chip--warning").length, 0);
  assert.ok(meRoot.querySelector(".chain-grid-svg"));
});

test("prototype_offline_end_to_end_rescue_vote_stack_toast_undo_goldilocks_and_cheer_idempotency", async () => {
  const doc = createMemoryDocument();
  buildPrototypeShell(doc);

  const origFetch = globalThis.fetch;
  globalThis.fetch = () => {
    throw new Error("Offline prototype must never invoke network fetch");
  };
  try {
    bootPrototype(doc, {
      innerWidth: 390,
      innerHeight: 844,
      matchMedia: () => ({ matches: false }),
      addEventListener() {},
    });

    const todayPanel = doc.getElementById("panel-today");
    assertZeroInlineCss(todayPanel);
    /* Gym starts at_risk_of_miss_twice -> shows Never miss twice */
    assert.equal(todayPanel.textContent.includes("Never miss twice"), true);

    /* Switch to Goals and capture initial 30d vote count (48) */
    doc.querySelector('[data-tab="goals"]').click();
    const goalsBefore = doc.getElementById("panel-goals").textContent;
    assert.equal(goalsBefore.includes("48 votes (30d) \u00B7 48 total"), true);

    /* Return to Today: Gym already has 45m today, so +15 min rescues chain & keeps same-day Vote #48 + Next: 5-min post-gym stretch */
    doc.querySelector('[data-tab="today"]').click();
    const gymCard = todayPanel
      .querySelectorAll(".activity-card")
      .find((c) => c.textContent.includes("Gym"));
    assert.ok(gymCard);
    gymCard
      .querySelectorAll("button")
      .find((b) => b.textContent === "+15 min")
      .click();

    assert.equal(todayPanel.textContent.includes("Chain rescued"), true);
    const toastRegion = doc.getElementById("toast-region");
    assert.equal(toastRegion.textContent.includes("Vote #48"), true);
    const nextStackBtn = toastRegion
      .querySelectorAll("button")
      .find((b) => b.textContent === "Next: 5-min post-gym stretch");
    assert.ok(nextStackBtn);

    /* Undo restores Never miss twice */
    await toastRegion.querySelectorAll("button").find((b) => b.textContent === "Undo").click();
    assert.equal(todayPanel.textContent.includes("Never miss twice"), true);
    dismissAllToasts(doc);

    /* Logging Kept on No refined sugar (0 prior entries today) casts Vote #49, and Undo reverses back to 48 */
    const sugarCard = todayPanel
      .querySelectorAll(".activity-card")
      .find((c) => c.textContent.includes("No refined sugar"));
    assert.ok(sugarCard);
    sugarCard
      .querySelectorAll("button")
      .find((b) => b.textContent === "Kept")
      .click();
    assert.equal(toastRegion.textContent.includes("Vote #49"), true);
    await toastRegion.querySelectorAll("button").find((b) => b.textContent === "Undo").click();
    doc.querySelector('[data-tab="goals"]').click();
    assert.equal(
      doc.getElementById("panel-goals").textContent.includes("48 votes (30d) \u00B7 48 total"),
      true
    );

    /* Plan tab: 1-tap Goldilocks resize updates Gym daily_target from 60 to 45 and clears suggestion */
    doc.querySelector('[data-tab="plan"]').click();
    const planPanel = doc.getElementById("panel-plan");
    const resizeBtn = planPanel.querySelector(".goldilocks-row").querySelector("button");
    assert.ok(resizeBtn);
    resizeBtn.click();
    assert.equal(planPanel.querySelectorAll(".goldilocks-row").length, 0);
    doc.querySelector('[data-tab="today"]').click();
    const resizedGymCard = todayPanel
      .querySelectorAll(".activity-card")
      .find((c) => c.textContent.includes("Gym"));
    assert.ok(resizedGymCard);
    assert.equal(resizedGymCard.textContent.includes("45 min / 45 min"), true);
    assert.equal(resizedGymCard.textContent.includes("100%"), true);
    assert.equal(resizedGymCard.textContent.includes("Chain rescued"), true);
    assert.equal(resizedGymCard.textContent.includes("Never miss twice"), false);
    assert.equal(doc.getElementById("proto-points-pill").textContent, "1,480 pts");

    /* Family tab: Ana (is_self) omits can_cheer/cheered_today; Eri has 4 active cheer pills -> transitions to Cheered today */
    doc.querySelector('[data-tab="family"]').click();
    const famPanel = doc.getElementById("panel-family");
    const memberCards = famPanel.querySelector(".member-grid").children;
    assert.equal(memberCards[0].querySelectorAll("[data-cheer-code]").length, 0);
    const eriCheerBtns = memberCards[1].querySelectorAll("[data-cheer-code]");
    assert.equal(eriCheerBtns.length, 4);
    assert.equal(eriCheerBtns[0].disabled, false);
    eriCheerBtns[0].click();
    assert.equal(famPanel.textContent.includes("Cheered today"), true);
    assert.equal(
      famPanel
        .querySelector(".member-grid")
        .children[1].querySelectorAll("[data-cheer-code]")
        .every((b) => b.disabled === true),
      true
    );
  } finally {
    dismissAllToasts(doc);
    globalThis.fetch = origFetch;
  }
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
          points_balance: 50,
          freezes_available: 1,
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
          pace: { categories: [], expected_minutes: 60, logged_minutes: 30, unlogged_minutes: 30 },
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

test("help_view_toolbar_lead_matches_all_9_guides_in_standalone_live_and_prototype", () => {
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

  const protoDoc = createMemoryDocument();
  buildPrototypeShell(protoDoc);
  bootPrototype(protoDoc, {
    innerWidth: 375,
    innerHeight: 812,
    matchMedia: () => ({ matches: false }),
    addEventListener() {},
  });
  protoDoc.getElementById("help-open-btn").click();
  const protoHelp = protoDoc.getElementById("panel-help");
  assert.equal(
    (protoHelp.querySelector(".help-toolbar__lead")?.textContent || "").includes("all 9 guides"),
    true
  );
  assert.equal(protoHelp.querySelectorAll(".help-article-card").length, 9);
});

test("plan_view_kind_switching_adapts_or_hides_increments_without_stale_duration_defaults", () => {
  const doc = createMemoryDocument();
  const root = el("section", { id: "plan-kind-panel" }, [], doc);
  doc.body.appendChild(root);

  const savedPayloads = [];
  renderPlanView(root, {
    data: {
      categories: [{ category_id: "cat_self", name: "Health", color: "#6C9E78", archived: false }],
      budget: { tracked_hours_per_day: 10, allocations: [{ category_id: "cat_self", percent: 100 }] },
      capacity_strip: [],
      activities: [],
    },
    state: {},
    actions: { onSaveActivity: (payload) => savedPayloads.push(payload) },
    doc,
  });

  const kindSelect = root.querySelector("#plan-activity-kind");
  const titleInput = root.querySelector("#plan-activity-title");
  const targetInput = root.querySelector("#plan-activity-target");
  const incrementsInput = root.querySelector("#plan-activity-increments");
  const incrementsLabel = root.querySelector('[for="plan-activity-increments"]');
  const incrementsGroup = incrementsInput.parentNode;
  const activityForm = root.querySelectorAll("form")[1];

  assert.equal(incrementsGroup.hidden, false);
  assert.equal(incrementsInput.value, "15, 30, 60");

  kindSelect.value = "yes_no";
  kindSelect.dispatchEvent({ type: "change" });
  assert.equal(incrementsGroup.hidden, true);

  kindSelect.value = "avoid";
  kindSelect.dispatchEvent({ type: "change" });
  assert.equal(incrementsGroup.hidden, true);

  kindSelect.value = "duration";
  kindSelect.dispatchEvent({ type: "change" });
  assert.equal(incrementsGroup.hidden, false);

  kindSelect.value = "count";
  kindSelect.dispatchEvent({ type: "change" });
  if (!incrementsGroup.hidden) {
    assert.notEqual(incrementsInput.value, "15, 30, 60");
    assert.equal(incrementsLabel.textContent.includes("(minutes)"), false);
    assert.equal(incrementsLabel.textContent, incrementsInput.getAttribute("aria-label"));
  }

  titleInput.value = "Hydration Glasses";
  targetInput.value = "5";
  activityForm.dispatchEvent({ type: "submit", preventDefault() {} });

  assert.equal(savedPayloads.length, 1);
  assert.equal(savedPayloads[0].kind, "count");
  assert.equal(savedPayloads[0].daily_target, 5);
  assert.equal(savedPayloads[0].quick_increments.includes(15), false);
  assert.equal(savedPayloads[0].quick_increments.includes(30), false);
  assert.equal(savedPayloads[0].quick_increments.includes(60), false);
  assert.equal(savedPayloads[0].quick_increments[0], 1);

  assert.equal(kindSelect.value, "duration");
  assert.equal(incrementsGroup.hidden, false);
  titleInput.value = "Morning Run";
  activityForm.dispatchEvent({ type: "submit", preventDefault() {} });
  assert.deepEqual(savedPayloads[1].quick_increments, [15, 30, 60]);
});

test("prototype_parity_count_partial_points_minimum_upgrade_avoid_slip_topological_sort_and_identity_votes", async () => {
  const origFetch = globalThis.fetch;
  globalThis.fetch = () => {
    throw new Error("Offline prototype must never invoke network fetch");
  };
  const winMock = {
    innerWidth: 375,
    innerHeight: 812,
    matchMedia: () => ({ matches: false }),
    addEventListener() {},
  };

  const doc = createMemoryDocument();
  buildPrototypeShell(doc);
  const docSlip = createMemoryDocument();
  buildPrototypeShell(docSlip);

  try {
    bootPrototype(doc, winMock);

    const todayPanel = doc.getElementById("panel-today");
    const planPanel = doc.getElementById("panel-plan");
    const goalsPanel = doc.getElementById("panel-goals");
    const toastRegion = doc.getElementById("toast-region");
    const pointsPill = doc.getElementById("proto-points-pill");
    assert.equal(pointsPill.textContent, "1,480 pts");

    /* 1. Topological (cue_time, stack_after_activity_id) ordering + anchor rename */
    doc.querySelector('[data-tab="plan"]').click();
    planPanel.querySelector("#plan-activity-title").value = "Sunrise Meditation";
    planPanel.querySelector("#plan-activity-cue-time").value = "06:30";
    planPanel.querySelectorAll("form")[1].dispatchEvent({ type: "submit", preventDefault() {} });
    await new Promise((r) => setTimeout(r, 3));

    const sunriseOpt = planPanel
      .querySelector("#plan-activity-stack-after-id")
      .querySelectorAll("option")
      .find((o) => o.textContent === "Sunrise Meditation");
    assert.ok(sunriseOpt);
    planPanel.querySelector("#plan-activity-title").value = "Breathwork Reset";
    planPanel.querySelector("#plan-activity-stack-after-id").value = sunriseOpt.value;
    planPanel.querySelectorAll("form")[1].dispatchEvent({ type: "submit", preventDefault() {} });
    await new Promise((r) => setTimeout(r, 3));

    doc.querySelector('[data-tab="today"]').click();
    const orderedTitles = todayPanel
      .querySelectorAll(".activity-card")
      .map((c) => c.querySelector(".activity-title").textContent);
    assert.equal(orderedTitles[0].startsWith("Sunrise Meditation"), true);
    assert.equal(orderedTitles[1].startsWith("Breathwork Reset"), true);
    assert.equal(orderedTitles[2].startsWith("Gym"), true);
    assert.equal(orderedTitles[3].startsWith("5-min post-gym stretch"), true);
    assert.equal(orderedTitles[4], "No refined sugar");
    assert.equal(
      todayPanel.querySelectorAll(".activity-card")[1].textContent.includes("After Sunrise Meditation"),
      true
    );

    doc.querySelector('[data-tab="plan"]').click();
    const editGymBtn = planPanel
      .querySelectorAll("button")
      .find((b) => b.getAttribute("aria-label") === "Edit Gym");
    assert.ok(editGymBtn);
    editGymBtn.click();
    planPanel.querySelector("#plan-activity-title").value = "Morning Kettlebell";
    planPanel.querySelectorAll("form")[1].dispatchEvent({ type: "submit", preventDefault() {} });
    doc.querySelector('[data-tab="today"]').click();
    const stretchCard = todayPanel
      .querySelectorAll(".activity-card")
      .find((c) => c.textContent.includes("5-min post-gym stretch"));
    assert.equal(stretchCard.textContent.includes("After Morning Kettlebell"), true);

    /* 2. Count (target = 5) partial +1 taps: 0 pts & Never miss twice preserved until 5/5 (+15 pts & Chain rescued), 6/5 -> 0 pts */
    doc.querySelector('[data-tab="plan"]').click();
    const editKettleBtn = planPanel
      .querySelectorAll("button")
      .find((b) => b.getAttribute("aria-label") === "Edit Morning Kettlebell");
    assert.ok(editKettleBtn);
    editKettleBtn.click();
    const kindSel = planPanel.querySelector("#plan-activity-kind");
    kindSel.value = "count";
    kindSel.dispatchEvent({ type: "change" });
    planPanel.querySelector("#plan-activity-target").value = "5";
    planPanel.querySelectorAll("form")[1].dispatchEvent({ type: "submit", preventDefault() {} });

    doc.querySelector('[data-tab="today"]').click();
    const tapPlusOne = () => {
      const card = todayPanel
        .querySelectorAll(".activity-card")
        .find((c) => c.textContent.includes("Morning Kettlebell"));
      card.querySelectorAll("button").find((b) => b.textContent === "+1").click();
      return todayPanel
        .querySelectorAll(".activity-card")
        .find((c) => c.textContent.includes("Morning Kettlebell"));
    };

    for (let step = 1; step <= 4; step += 1) {
      const updated = tapPlusOne();
      assert.equal(updated.textContent.includes(`${step} / 5`), true);
      assert.equal(pointsPill.textContent, "1,480 pts");
      assert.equal(updated.textContent.includes("Never miss twice"), true);
      assert.equal(updated.textContent.includes("Chain rescued"), false);
    }
    const metCard = tapPlusOne();
    assert.equal(metCard.textContent.includes("5 / 5"), true);
    assert.equal(pointsPill.textContent, "1,495 pts");
    assert.equal(metCard.textContent.includes("Chain rescued"), true);
    assert.equal(metCard.textContent.includes("Never miss twice"), false);

    const overCard = tapPlusOne();
    assert.equal(overCard.textContent.includes("6 / 5"), true);
    assert.equal(pointsPill.textContent, "1,495 pts");
    dismissAllToasts(doc);

    /* 3. 2-min: (+2 pts) upgraded to Done (+13 pts, total 15 pts cap) + Undo reversal */
    doc.querySelector('[data-tab="plan"]').click();
    await new Promise((r) => setTimeout(r, 3));
    const kindSel2 = planPanel.querySelector("#plan-activity-kind");
    kindSel2.value = "yes_no";
    kindSel2.dispatchEvent({ type: "change" });
    planPanel.querySelector("#plan-activity-title").value = "Evening Journal";
    planPanel.querySelector("#plan-activity-min-version").value = "Write 1 line";
    planPanel.querySelectorAll("form")[1].dispatchEvent({ type: "submit", preventDefault() {} });

    doc.querySelector('[data-tab="today"]').click();
    const findJournal = () =>
      todayPanel.querySelectorAll(".activity-card").find((c) => c.textContent.includes("Evening Journal"));
    findJournal()
      .querySelectorAll("button")
      .find((b) => b.textContent === "2-min: Write 1 line")
      .click();
    assert.equal(pointsPill.textContent, "1,497 pts");
    dismissAllToasts(doc);

    findJournal()
      .querySelectorAll("button")
      .find((b) => b.textContent === "Done")
      .click();
    assert.equal(pointsPill.textContent, "1,510 pts");
    await toastRegion.querySelectorAll("button").find((b) => b.textContent === "Undo").click();
    assert.equal(pointsPill.textContent, "1,497 pts");
    dismissAllToasts(doc);

    findJournal()
      .querySelectorAll("button")
      .find((b) => b.textContent === "Done")
      .click();
    assert.equal(pointsPill.textContent, "1,510 pts");
    findJournal()
      .querySelectorAll("button")
      .find((b) => b.textContent === "Done")
      .click();
    assert.equal(pointsPill.textContent, "1,510 pts");
    dismissAllToasts(doc);

    /* 4. Standalone identity_label Vote #1 -> Vote #2 across distinct dates + multi-goal non-empty identity_statement preference */
    doc.querySelector('[data-tab="plan"]').click();
    await new Promise((r) => setTimeout(r, 3));
    planPanel.querySelector("#plan-activity-title").value = "Solo Sketching";
    planPanel.querySelector("#plan-activity-identity-label").value = "Daily sketcher";
    planPanel.querySelectorAll("form")[1].dispatchEvent({ type: "submit", preventDefault() {} });

    doc.getElementById("open-log-sheet-btn").click();
    const logSheet = doc.getElementById("quick-log-sheet");
    logSheet
      .querySelectorAll("button")
      .find((b) => b.textContent === "Solo Sketching")
      .click();
    logSheet
      .querySelectorAll("button")
      .find((b) => b.textContent === "Yesterday (late)")
      .click();
    logSheet
      .querySelectorAll("button")
      .find((b) => b.textContent === "+15 min")
      .click();
    await new Promise((r) => setTimeout(r, 5));
    assert.equal(toastRegion.textContent.includes("Vote #1 \u00B7 Daily sketcher"), true);
    dismissAllToasts(doc);

    doc.querySelector('[data-tab="today"]').click();
    const sketchCard = () =>
      todayPanel.querySelectorAll(".activity-card").find((c) => c.textContent.includes("Solo Sketching"));
    sketchCard()
      .querySelectorAll("button")
      .find((b) => b.textContent === "+15 min")
      .click();
    assert.equal(toastRegion.textContent.includes("Vote #2 \u00B7 Daily sketcher"), true);
    dismissAllToasts(doc);

    sketchCard()
      .querySelectorAll("button")
      .find((b) => b.textContent === "+15 min")
      .click();
    assert.equal(toastRegion.textContent.includes("Vote #2 \u00B7 Daily sketcher"), true);
    dismissAllToasts(doc);

    /* Note: MemElement requires single-token [role="switch"] and #goals-create-title.parentNode for the Create-Goal form */
    doc.querySelector('[data-tab="plan"]').click();
    await new Promise((r) => setTimeout(r, 3));
    planPanel.querySelector("#plan-activity-title").value = "Systems Study";
    planPanel.querySelector("#plan-activity-identity-label").value = "Fallback reader";
    planPanel.querySelectorAll("form")[1].dispatchEvent({ type: "submit", preventDefault() {} });

    doc.querySelector('[data-tab="goals"]').click();
    const getCreateGoalForm = () => goalsPanel.querySelector("#goals-create-title").parentNode;
    goalsPanel.querySelector("#goals-create-title").value = "Goal Without Identity";
    goalsPanel.querySelector("#goals-create-why").value = "Baseline";
    goalsPanel.querySelector("#goals-create-identity").value = "";
    goalsPanel
      .querySelectorAll('[role="switch"]')
      .find((b) => b.textContent === "Systems Study")
      .click();
    getCreateGoalForm().dispatchEvent({ type: "submit", preventDefault() {} });
    await new Promise((r) => setTimeout(r, 3));

    goalsPanel.querySelector("#goals-create-title").value = "Goal With Identity";
    goalsPanel.querySelector("#goals-create-why").value = "Mastery";
    goalsPanel.querySelector("#goals-create-identity").value = "I am a calm systems architect";
    goalsPanel
      .querySelectorAll('[role="switch"]')
      .find((b) => b.textContent === "Systems Study")
      .click();
    getCreateGoalForm().dispatchEvent({ type: "submit", preventDefault() {} });

    doc.querySelector('[data-tab="today"]').click();
    todayPanel
      .querySelectorAll(".activity-card")
      .find((c) => c.textContent.includes("Systems Study"))
      .querySelectorAll("button")
      .find((b) => b.textContent === "+15 min")
      .click();
    assert.equal(
      toastRegion.textContent.includes("Vote #1 \u00B7 I am a calm systems architect"),
      true
    );
    dismissAllToasts(doc);

    /* 5. Avoid slip clears at_risk_of_miss_twice without setting rescued_miss_twice_today */
    bootPrototype(docSlip, winMock);
    docSlip.querySelector('[data-tab="plan"]').click();
    const slipPlan = docSlip.getElementById("panel-plan");
    slipPlan
      .querySelectorAll("button")
      .find((b) => b.getAttribute("aria-label") === "Edit Gym")
      .click();
    const slipKind = slipPlan.querySelector("#plan-activity-kind");
    slipKind.value = "avoid";
    slipKind.dispatchEvent({ type: "change" });
    slipPlan.querySelector("#plan-activity-title").value = "No Late Caffeine";
    slipPlan.querySelector("#plan-activity-friction-plan").value = "Rooibos tea";
    slipPlan.querySelectorAll("form")[1].dispatchEvent({ type: "submit", preventDefault() {} });

    docSlip.querySelector('[data-tab="today"]').click();
    const slipToday = docSlip.getElementById("panel-today");
    const cafBefore = slipToday
      .querySelectorAll(".activity-card")
      .find((c) => c.textContent.includes("No Late Caffeine"));
    assert.equal(cafBefore.textContent.includes("Never miss twice"), true);

    cafBefore
      .querySelectorAll("button")
      .find((b) => b.textContent === "Log slip")
      .click();
    const cafAfter = slipToday
      .querySelectorAll(".activity-card")
      .find((c) => c.textContent.includes("No Late Caffeine"));
    assert.equal(cafAfter.textContent.includes("Never miss twice"), false);
    assert.equal(cafAfter.textContent.includes("Chain rescued"), false);
    assert.equal(cafAfter.textContent.includes("Slip logged"), true);
    assert.equal(docSlip.getElementById("proto-points-pill").textContent, "1,480 pts");

    await docSlip
      .getElementById("toast-region")
      .querySelectorAll("button")
      .find((b) => b.textContent === "Undo")
      .click();
    const cafRestored = slipToday
      .querySelectorAll(".activity-card")
      .find((c) => c.textContent.includes("No Late Caffeine"));
    assert.equal(cafRestored.textContent.includes("Never miss twice"), true);
  } finally {
    dismissAllToasts(doc);
    dismissAllToasts(docSlip);
    globalThis.fetch = origFetch;
  }
});

test("prototype_parity_same_kind_daily_target_resize_goldilocks_miss_twice_and_points", async () => {
  const origFetch = globalThis.fetch;
  globalThis.fetch = () => {
    throw new Error("Offline prototype must never invoke network fetch");
  };
  const winMock = {
    innerWidth: 375,
    innerHeight: 812,
    matchMedia: () => ({ matches: false }),
    addEventListener() {},
  };

  const doc = createMemoryDocument();
  buildPrototypeShell(doc);
  const docDur = createMemoryDocument();
  buildPrototypeShell(docDur);
  const docCount = createMemoryDocument();
  buildPrototypeShell(docCount);

  const expectedGymCue =
    "Cue 07:30 \u00B7 Garage rack \u00B7 After Morning coffee \u00B7 Pair: Espresso & upbeat playlist \u00B7 Identity: I am a runner who protects morning energy";

  try {
    /* 1. Goldilocks 1-tap scale_down (60 -> 45m), reverse resize (45 -> 60m), and all_due_met_bonus */
    bootPrototype(doc, winMock);
    const todayPanel = doc.getElementById("panel-today");
    const planPanel = doc.getElementById("panel-plan");
    const toastRegion = doc.getElementById("toast-region");
    const pointsPill = doc.getElementById("proto-points-pill");

    const findCard = (panel, titleFragment) =>
      panel.querySelectorAll(".activity-card").find((c) => c.textContent.includes(titleFragment));

    assert.equal(pointsPill.textContent, "1,480 pts");
    const gymInitial = findCard(todayPanel, "Gym");
    assert.ok(gymInitial);
    assert.equal(gymInitial.textContent.includes("Gym \u2014 45 min / 60 min"), true);
    assert.equal(gymInitial.textContent.includes("75%"), true);
    assert.equal(gymInitial.textContent.includes("Never miss twice"), true);
    assert.equal(gymInitial.textContent.includes("Chain rescued"), false);
    assert.equal(gymInitial.querySelector(".activity-cue").textContent, expectedGymCue);
    assert.equal(todayPanel.textContent.includes("Gym: 5 of 7 days"), true);
    assert.equal(
      doc.getElementById("sunday-consistency-circle").className.includes("day-circle--met"),
      false
    );

    doc.querySelector('[data-tab="plan"]').click();
    const scaleDownBtn = planPanel
      .querySelectorAll("button")
      .find(
        (b) =>
          b.dataset?.goldilocksActivity === "act_gym" &&
          b.dataset?.goldilocksRule === "scale_down"
      );
    assert.ok(scaleDownBtn);
    assert.equal(scaleDownBtn.textContent, "Apply resize");
    scaleDownBtn.click();
    assert.equal(planPanel.querySelectorAll(".goldilocks-row").length, 0);
    assert.equal(pointsPill.textContent, "1,480 pts");

    doc.querySelector('[data-tab="today"]').click();
    const gymScaled = findCard(todayPanel, "Gym");
    assert.ok(gymScaled);
    assert.equal(gymScaled.textContent.includes("Gym \u2014 45 min / 45 min"), true);
    assert.equal(gymScaled.textContent.includes("100%"), true);
    assert.equal(gymScaled.textContent.includes("Chain rescued"), true);
    assert.equal(gymScaled.textContent.includes("Never miss twice"), false);
    assert.equal(gymScaled.querySelector(".activity-cue").textContent, expectedGymCue);
    assert.equal(todayPanel.textContent.includes("Gym: 6 of 7 days"), true);
    assert.equal(
      doc.getElementById("sunday-consistency-circle").className.includes("day-circle--met"),
      true
    );

    const editGymTarget = (rootDoc, nextTarget) => {
      rootDoc.querySelector('[data-tab="plan"]').click();
      const pp = rootDoc.getElementById("panel-plan");
      const editBtn = pp
        .querySelectorAll("button")
        .find((b) => b.getAttribute("aria-label") === "Edit Gym");
      assert.ok(editBtn);
      editBtn.click();
      pp.querySelector("#plan-activity-target").value = String(nextTarget);
      pp.querySelectorAll("form")[1].dispatchEvent({ type: "submit", preventDefault() {} });
    };

    /* Reverse resize (45 -> 60m) reverts Today back to Never miss twice and 5 of 7 days */
    editGymTarget(doc, 60);
    assert.equal(pointsPill.textContent, "1,480 pts");
    doc.querySelector('[data-tab="today"]').click();
    const gymReverted = findCard(todayPanel, "Gym");
    assert.equal(gymReverted.textContent.includes("Gym \u2014 45 min / 60 min"), true);
    assert.equal(gymReverted.textContent.includes("75%"), true);
    assert.equal(gymReverted.textContent.includes("Never miss twice"), true);
    assert.equal(gymReverted.textContent.includes("Chain rescued"), false);
    assert.equal(todayPanel.textContent.includes("Gym: 5 of 7 days"), true);
    assert.equal(
      doc.getElementById("sunday-consistency-circle").className.includes("day-circle--met"),
      false
    );

    /* Resize down (60 -> 45m) + complete remaining due habits (+20 all_due_met_bonus) + Undo + resize up + +15m */
    editGymTarget(doc, 45);
    assert.equal(pointsPill.textContent, "1,480 pts");
    doc.querySelector('[data-tab="today"]').click();
    findCard(todayPanel, "5-min post-gym stretch")
      .querySelectorAll("button")
      .find((b) => b.textContent === "+5 min")
      .click();
    assert.equal(pointsPill.textContent, "1,485 pts");
    dismissAllToasts(doc);

    findCard(todayPanel, "No refined sugar")
      .querySelectorAll("button")
      .find((b) => b.textContent === "Kept")
      .click();
    assert.equal(pointsPill.textContent, "1,520 pts");
    await toastRegion.querySelectorAll("button").find((b) => b.textContent === "Undo").click();
    assert.equal(pointsPill.textContent, "1,485 pts");
    dismissAllToasts(doc);

    findCard(todayPanel, "No refined sugar")
      .querySelectorAll("button")
      .find((b) => b.textContent === "Kept")
      .click();
    assert.equal(pointsPill.textContent, "1,520 pts");
    dismissAllToasts(doc);

    editGymTarget(doc, 60);
    assert.equal(pointsPill.textContent, "1,520 pts");
    doc.querySelector('[data-tab="today"]').click();
    findCard(todayPanel, "Gym")
      .querySelectorAll("button")
      .find((b) => b.textContent === "+15 min")
      .click();
    assert.equal(pointsPill.textContent, "1,535 pts");
    assert.equal(todayPanel.textContent.includes("Gym: 6 of 7 days"), true);
    assert.equal(todayPanel.textContent.includes("Gym: 7 of 7 days"), false);

    /* 2. Duration shrink below logged (60m logged -> 60 -> 45m / 30m): cross-activity reconciliation & Undo */
    bootPrototype(docDur, winMock);
    const durToday = docDur.getElementById("panel-today");
    const durPoints = docDur.getElementById("proto-points-pill");
    const durToast = docDur.getElementById("toast-region");
    findCard(durToday, "Gym")
      .querySelectorAll("button")
      .find((b) => b.textContent === "+15 min")
      .click();
    assert.equal(durPoints.textContent, "1,495 pts");
    dismissAllToasts(docDur);

    editGymTarget(docDur, 45);
    assert.equal(durPoints.textContent, "1,495 pts");
    docDur.querySelector('[data-tab="today"]').click();
    findCard(durToday, "5-min post-gym stretch")
      .querySelectorAll("button")
      .find((b) => b.textContent === "+5 min")
      .click();
    assert.equal(durPoints.textContent, "1,485 pts");
    await durToast.querySelectorAll("button").find((b) => b.textContent === "Undo").click();
    assert.equal(durPoints.textContent, "1,495 pts");
    dismissAllToasts(docDur);

    editGymTarget(docDur, 30);
    assert.equal(durPoints.textContent, "1,495 pts");
    docDur.querySelector('[data-tab="today"]').click();
    findCard(durToday, "5-min post-gym stretch")
      .querySelectorAll("button")
      .find((b) => b.textContent === "+5 min")
      .click();
    assert.equal(durPoints.textContent, "1,470 pts");
    await durToast.querySelectorAll("button").find((b) => b.textContent === "Undo").click();
    assert.equal(durPoints.textContent, "1,495 pts");

    /* 3. Count resize (5 -> 3 -> 5) miss-twice toggle & cross-activity +15 pts reconciliation + Undo */
    bootPrototype(docCount, winMock);
    const cntToday = docCount.getElementById("panel-today");
    const cntPlan = docCount.getElementById("panel-plan");
    const cntPoints = docCount.getElementById("proto-points-pill");
    const cntToast = docCount.getElementById("toast-region");

    docCount.querySelector('[data-tab="plan"]').click();
    cntPlan
      .querySelectorAll("button")
      .find((b) => b.getAttribute("aria-label") === "Edit Gym")
      .click();
    const cntKind = cntPlan.querySelector("#plan-activity-kind");
    cntKind.value = "count";
    cntKind.dispatchEvent({ type: "change" });
    cntPlan.querySelector("#plan-activity-target").value = "5";
    cntPlan.querySelectorAll("form")[1].dispatchEvent({ type: "submit", preventDefault() {} });

    docCount.querySelector('[data-tab="today"]').click();
    for (let i = 0; i < 3; i += 1) {
      findCard(cntToday, "Gym")
        .querySelectorAll("button")
        .find((b) => b.textContent === "+1")
        .click();
    }
    assert.equal(findCard(cntToday, "Gym").textContent.includes("3 / 5"), true);
    assert.equal(findCard(cntToday, "Gym").textContent.includes("Never miss twice"), true);
    assert.equal(cntPoints.textContent, "1,480 pts");
    dismissAllToasts(docCount);

    editGymTarget(docCount, 3);
    assert.equal(cntPoints.textContent, "1,480 pts");
    docCount.querySelector('[data-tab="today"]').click();
    const cntRescued = findCard(cntToday, "Gym");
    assert.equal(cntRescued.textContent.includes("3 / 3"), true);
    assert.equal(cntRescued.textContent.includes("Done"), true);
    assert.equal(cntRescued.textContent.includes("Chain rescued"), true);
    assert.equal(cntRescued.textContent.includes("Never miss twice"), false);

    editGymTarget(docCount, 5);
    assert.equal(cntPoints.textContent, "1,480 pts");
    docCount.querySelector('[data-tab="today"]').click();
    const cntRisk = findCard(cntToday, "Gym");
    assert.equal(cntRisk.textContent.includes("3 / 5"), true);
    assert.equal(cntRisk.textContent.includes("60%"), true);
    assert.equal(cntRisk.textContent.includes("Never miss twice"), true);
    assert.equal(cntRisk.textContent.includes("Chain rescued"), false);

    editGymTarget(docCount, 3);
    assert.equal(cntPoints.textContent, "1,480 pts");
    docCount.querySelector('[data-tab="today"]').click();
    findCard(cntToday, "5-min post-gym stretch")
      .querySelectorAll("button")
      .find((b) => b.textContent === "+5 min")
      .click();
    assert.equal(cntPoints.textContent, "1,500 pts");
    await cntToast.querySelectorAll("button").find((b) => b.textContent === "Undo").click();
    assert.equal(cntPoints.textContent, "1,480 pts");
  } finally {
    dismissAllToasts(doc);
    dismissAllToasts(docDur);
    dismissAllToasts(docCount);
    globalThis.fetch = origFetch;
  }
});

function toggleGymSundaySwitch(rootDoc, expectedChecked) {
  rootDoc.querySelector('[data-tab="plan"]').click();
  const planPanel = rootDoc.getElementById("panel-plan");
  const editGymBtn = planPanel
    .querySelectorAll("button")
    .find((b) => b.getAttribute("aria-label") === "Edit Gym");
  assert.ok(editGymBtn);
  editGymBtn.click();

  const sunSwitch = planPanel
    .querySelectorAll('[role="switch"]')
    .find((b) => b.textContent === "Sun");
  assert.ok(sunSwitch);
  sunSwitch.click();
  assert.equal(sunSwitch.getAttribute("aria-checked"), expectedChecked ? "true" : "false");

  planPanel.querySelectorAll("form")[1].dispatchEvent({ type: "submit", preventDefault() {} });
}

function findGymConsistencyCard(todayPanel) {
  return todayPanel
    .querySelectorAll(".card")
    .find((c) => c.querySelector(".card-title")?.textContent?.startsWith("Gym:"));
}

test("prototype_parity_p2a_due_today_false_consistency_days_due", async () => {
  const origFetch = globalThis.fetch;
  globalThis.fetch = () => {
    throw new Error("Offline prototype must never invoke network fetch");
  };
  const winMock = {
    innerWidth: 375,
    innerHeight: 812,
    matchMedia: () => ({ matches: false }),
    addEventListener() {},
  };

  const doc = createMemoryDocument();
  buildPrototypeShell(doc);

  try {
    bootPrototype(doc, winMock);
    const todayPanel = doc.getElementById("panel-today");
    const goalsPanel = doc.getElementById("panel-goals");

    assert.equal(findGymConsistencyCard(todayPanel)?.querySelector(".card-title")?.textContent, "Gym: 5 of 7 days");
    assert.equal(doc.getElementById("sunday-consistency-circle").className.includes("day-circle--pending"), true);

    /* 1. Uncheck Sun on unmet act_gym (45/60) -> 5 of 6 days, 83%, day-circle--not-due */
    toggleGymSundaySwitch(doc, false);
    dismissAllToasts(doc);

    doc.querySelector('[data-tab="today"]').click();
    assert.equal(findGymConsistencyCard(todayPanel)?.querySelector(".card-title")?.textContent, "Gym: 5 of 6 days");
    const sunNotDue = doc.getElementById("sunday-consistency-circle");
    assert.equal(sunNotDue.className.includes("day-circle--not-due"), true);
    assert.equal(sunNotDue.className.includes("day-circle--met"), false);
    assert.equal(sunNotDue.className.includes("day-circle--pending"), false);

    doc.querySelector('[data-tab="goals"]').click();
    assert.equal(goalsPanel.textContent.includes("7d 83%"), true);

    /* 2. Log 60m while due_today === false -> must NOT inflate days_met or flip not-due to met */
    doc.querySelector('[data-tab="today"]').click();
    doc.getElementById("open-log-sheet-btn").click();
    const logSheet = doc.getElementById("quick-log-sheet");
    const gymChip = logSheet.querySelectorAll("button").find((b) => b.textContent === "Gym");
    assert.ok(gymChip);
    gymChip.click();
    const customInput = logSheet.querySelector("#qlog-custom-minutes");
    assert.ok(customInput);
    customInput.value = "60";
    logSheet.querySelector("form").dispatchEvent({ type: "submit", preventDefault() {} });
    await new Promise((r) => setTimeout(r, 5));

    const gymRestCard = todayPanel
      .querySelectorAll(".activity-card")
      .find((c) => c.textContent.includes("Gym"));
    assert.equal(gymRestCard.textContent.includes("105 min / 60 min"), true);
    assert.equal(findGymConsistencyCard(todayPanel)?.querySelector(".card-title")?.textContent, "Gym: 5 of 6 days");
    const sunAfterRestLog = doc.getElementById("sunday-consistency-circle");
    assert.equal(sunAfterRestLog.className.includes("day-circle--not-due"), true);
    assert.equal(sunAfterRestLog.className.includes("day-circle--met"), false);

    doc.querySelector('[data-tab="goals"]').click();
    assert.equal(goalsPanel.textContent.includes("7d 83%"), true);
    dismissAllToasts(doc);

    /* 3. Re-check Sun -> restores 6 of 7 days, 86%, day-circle--met */
    toggleGymSundaySwitch(doc, true);
    dismissAllToasts(doc);

    doc.querySelector('[data-tab="today"]').click();
    assert.equal(findGymConsistencyCard(todayPanel)?.querySelector(".card-title")?.textContent, "Gym: 6 of 7 days");
    const sunRestored = doc.getElementById("sunday-consistency-circle");
    assert.equal(sunRestored.className.includes("day-circle--met"), true);
    assert.equal(sunRestored.className.includes("day-circle--not-due"), false);

    doc.querySelector('[data-tab="goals"]').click();
    assert.equal(goalsPanel.textContent.includes("7d 86%"), true);
  } finally {
    dismissAllToasts(doc);
    globalThis.fetch = origFetch;
  }
});

test("prototype_parity_p2d_due_today_false_after_met_updates_days_met_and_days_due", () => {
  const origFetch = globalThis.fetch;
  globalThis.fetch = () => {
    throw new Error("Offline prototype must never invoke network fetch");
  };
  const winMock = {
    innerWidth: 375,
    innerHeight: 812,
    matchMedia: () => ({ matches: false }),
    addEventListener() {},
  };

  const doc = createMemoryDocument();
  buildPrototypeShell(doc);

  try {
    bootPrototype(doc, winMock);
    const todayPanel = doc.getElementById("panel-today");
    const goalsPanel = doc.getElementById("panel-goals");

    /* 1. Meet act_gym (45 -> 60/60) -> Gym: 6 of 7 days, 86%, day-circle--met */
    todayPanel
      .querySelectorAll(".activity-card")
      .find((c) => c.textContent.includes("Gym"))
      .querySelectorAll("button")
      .find((b) => b.textContent === "+15 min")
      .click();
    assert.equal(findGymConsistencyCard(todayPanel)?.querySelector(".card-title")?.textContent, "Gym: 6 of 7 days");
    assert.equal(doc.getElementById("sunday-consistency-circle").className.includes("day-circle--met"), true);

    doc.querySelector('[data-tab="goals"]').click();
    assert.equal(goalsPanel.textContent.includes("7d 86%"), true);
    dismissAllToasts(doc);

    /* 2. Uncheck Sun (due_today -> false) -> decrements both days_met and days_due to 5 of 6 days, 83%, day-circle--not-due */
    toggleGymSundaySwitch(doc, false);
    dismissAllToasts(doc);

    doc.querySelector('[data-tab="today"]').click();
    assert.equal(findGymConsistencyCard(todayPanel)?.querySelector(".card-title")?.textContent, "Gym: 5 of 6 days");
    const sunNotDue = doc.getElementById("sunday-consistency-circle");
    assert.equal(sunNotDue.className.includes("day-circle--not-due"), true);
    assert.equal(sunNotDue.className.includes("day-circle--met"), false);
    assert.equal(sunNotDue.className.includes("day-circle--pending"), false);

    doc.querySelector('[data-tab="goals"]').click();
    assert.equal(goalsPanel.textContent.includes("7d 83%"), true);
  } finally {
    dismissAllToasts(doc);
    globalThis.fetch = origFetch;
  }
});

test("prototype_parity_p3_kind_change_reset_and_consistency_7d_sync_for_count", async () => {
  const origFetch = globalThis.fetch;
  globalThis.fetch = () => {
    throw new Error("Offline prototype must never invoke network fetch");
  };
  const winMock = {
    innerWidth: 375,
    innerHeight: 812,
    matchMedia: () => ({ matches: false }),
    addEventListener() {},
  };

  const doc = createMemoryDocument();
  buildPrototypeShell(doc);

  try {
    bootPrototype(doc, winMock);
    const todayPanel = doc.getElementById("panel-today");
    const planPanel = doc.getElementById("panel-plan");
    const toastRegion = doc.getElementById("toast-region");

    /* 1. Meet act_gym as duration first -> Gym: 6 of 7 days, day-circle--met */
    todayPanel
      .querySelectorAll(".activity-card")
      .find((c) => c.textContent.includes("Gym"))
      .querySelectorAll("button")
      .find((b) => b.textContent === "+15 min")
      .click();
    assert.equal(findGymConsistencyCard(todayPanel)?.querySelector(".card-title")?.textContent, "Gym: 6 of 7 days");
    assert.equal(doc.getElementById("sunday-consistency-circle").className.includes("day-circle--met"), true);
    dismissAllToasts(doc);

    /* 2. Change act_gym from duration to count (target=3) -> resets Sunday circle to pending ("Gym: 5 of 7 days", "71%") */
    doc.querySelector('[data-tab="plan"]').click();
    planPanel
      .querySelectorAll("button")
      .find((b) => b.getAttribute("aria-label") === "Edit Gym")
      .click();
    const kindSel = planPanel.querySelector("#plan-activity-kind");
    kindSel.value = "count";
    kindSel.dispatchEvent({ type: "change" });
    planPanel.querySelector("#plan-activity-target").value = "3";
    planPanel.querySelectorAll("form")[1].dispatchEvent({ type: "submit", preventDefault() {} });
    dismissAllToasts(doc);

    doc.querySelector('[data-tab="today"]').click();
    const gymCountReset = todayPanel
      .querySelectorAll(".activity-card")
      .find((c) => c.textContent.includes("Gym"));
    assert.equal(gymCountReset.textContent.includes("Gym \u2014 0 / 3"), true);
    const cardAfterReset = findGymConsistencyCard(todayPanel);
    assert.equal(cardAfterReset?.querySelector(".card-title")?.textContent, "Gym: 5 of 7 days");
    assert.equal(cardAfterReset?.querySelector(".card-subtitle")?.textContent, "71%");
    const sunReset = doc.getElementById("sunday-consistency-circle");
    assert.equal(sunReset.className.includes("day-circle--pending"), true);
    assert.equal(sunReset.className.includes("day-circle--met"), false);

    /* 2b. Standalone minimum sets Sunday circle to met while keeping days_met at 5 (71%), and Undo restores pending */
    gymCountReset
      .querySelectorAll("button")
      .find((b) => b.textContent.startsWith("2-min:"))
      .click();
    const cardAfterMin = findGymConsistencyCard(todayPanel);
    assert.equal(cardAfterMin?.querySelector(".card-title")?.textContent, "Gym: 5 of 7 days");
    assert.equal(cardAfterMin?.querySelector(".card-subtitle")?.textContent, "71%");
    assert.equal(doc.getElementById("sunday-consistency-circle").className.includes("day-circle--met"), true);
    await toastRegion.querySelectorAll("button").find((b) => b.textContent === "Undo").click();
    assert.equal(doc.getElementById("sunday-consistency-circle").className.includes("day-circle--pending"), true);
    assert.equal(doc.getElementById("sunday-consistency-circle").className.includes("day-circle--met"), false);
    dismissAllToasts(doc);

    /* 3. Log 3/3 -> updates to "Gym: 6 of 7 days" ("86%", day-circle--met) */
    for (let step = 1; step <= 2; step += 1) {
      todayPanel
        .querySelectorAll(".activity-card")
        .find((c) => c.textContent.includes("Gym"))
        .querySelectorAll("button")
        .find((b) => b.textContent === "+1")
        .click();
      dismissAllToasts(doc);
    }
    todayPanel
      .querySelectorAll(".activity-card")
      .find((c) => c.textContent.includes("Gym"))
      .querySelectorAll("button")
      .find((b) => b.textContent === "+1")
      .click();

    const gymCountMet = todayPanel
      .querySelectorAll(".activity-card")
      .find((c) => c.textContent.includes("Gym"));
    assert.equal(gymCountMet.textContent.includes("Gym \u2014 3 / 3"), true);
    assert.equal(gymCountMet.textContent.includes("Done"), true);
    const cardWhenMet = findGymConsistencyCard(todayPanel);
    assert.equal(cardWhenMet?.querySelector(".card-title")?.textContent, "Gym: 6 of 7 days");
    assert.equal(cardWhenMet?.querySelector(".card-subtitle")?.textContent, "86%");
    const sunMet = doc.getElementById("sunday-consistency-circle");
    assert.equal(sunMet.className.includes("day-circle--met"), true);
    assert.equal(sunMet.className.includes("day-circle--pending"), false);

    /* 4. Undo reverts back to "Gym: 5 of 7 days" ("71%", day-circle--pending) */
    const undoBtn = toastRegion.querySelectorAll("button").find((b) => b.textContent === "Undo");
    assert.ok(undoBtn);
    await undoBtn.click();

    const gymCountUndone = todayPanel
      .querySelectorAll(".activity-card")
      .find((c) => c.textContent.includes("Gym"));
    assert.equal(gymCountUndone.textContent.includes("Gym \u2014 2 / 3"), true);
    const cardAfterUndo = findGymConsistencyCard(todayPanel);
    assert.equal(cardAfterUndo?.querySelector(".card-title")?.textContent, "Gym: 5 of 7 days");
    assert.equal(cardAfterUndo?.querySelector(".card-subtitle")?.textContent, "71%");
    const sunUndone = doc.getElementById("sunday-consistency-circle");
    assert.equal(sunUndone.className.includes("day-circle--pending"), true);
    assert.equal(sunUndone.className.includes("day-circle--met"), false);
    dismissAllToasts(doc);

    /* 5. Switch act_gym to avoid -> Kept (6 of 7, 86%, met) -> Log slip (5 of 7, 71%, missed/pending) -> Undo (6 of 7, 86%, met) */
    doc.querySelector('[data-tab="plan"]').click();
    planPanel
      .querySelectorAll("button")
      .find((b) => b.getAttribute("aria-label") === "Edit Gym")
      .click();
    const avoidKind = planPanel.querySelector("#plan-activity-kind");
    avoidKind.value = "avoid";
    avoidKind.dispatchEvent({ type: "change" });
    planPanel.querySelectorAll("form")[1].dispatchEvent({ type: "submit", preventDefault() {} });
    dismissAllToasts(doc);

    doc.querySelector('[data-tab="today"]').click();
    todayPanel
      .querySelectorAll(".activity-card")
      .find((c) => c.textContent.includes("Gym"))
      .querySelectorAll("button")
      .find((b) => b.textContent === "Kept")
      .click();
    assert.equal(findGymConsistencyCard(todayPanel)?.querySelector(".card-title")?.textContent, "Gym: 6 of 7 days");
    assert.equal(findGymConsistencyCard(todayPanel)?.querySelector(".card-subtitle")?.textContent, "86%");
    assert.equal(doc.getElementById("sunday-consistency-circle").className.includes("day-circle--met"), true);
    dismissAllToasts(doc);

    todayPanel
      .querySelectorAll(".activity-card")
      .find((c) => c.textContent.includes("Gym"))
      .querySelectorAll("button")
      .find((b) => b.textContent === "Log slip")
      .click();
    assert.equal(findGymConsistencyCard(todayPanel)?.querySelector(".card-title")?.textContent, "Gym: 5 of 7 days");
    assert.equal(findGymConsistencyCard(todayPanel)?.querySelector(".card-subtitle")?.textContent, "71%");
    const sunSlip = doc.getElementById("sunday-consistency-circle");
    assert.equal(sunSlip.className.includes("day-circle--met"), false);
    assert.equal(sunSlip.getAttribute("aria-label").includes("missed"), true);

    await toastRegion.querySelectorAll("button").find((b) => b.textContent === "Undo").click();
    assert.equal(findGymConsistencyCard(todayPanel)?.querySelector(".card-title")?.textContent, "Gym: 6 of 7 days");
    assert.equal(findGymConsistencyCard(todayPanel)?.querySelector(".card-subtitle")?.textContent, "86%");
    assert.equal(doc.getElementById("sunday-consistency-circle").className.includes("day-circle--met"), true);
  } finally {
    dismissAllToasts(doc);
    globalThis.fetch = origFetch;
  }
});
