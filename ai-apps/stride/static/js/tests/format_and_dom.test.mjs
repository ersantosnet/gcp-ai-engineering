/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Node v22 Unit Tests: Formatters, 3-Tone Numeric Invariance, Tick-Free Timers, Safe DOM/SVG Builders & Accessibility */

import assert from "node:assert/strict";
import test from "node:test";

import {
  SVG_NS,
  clearChildren,
  createMemoryDocument,
  el,
  renderCategoryDot,
  renderProgressBar,
  sanitizeHexColor,
  setSafeAttr,
  svgEl,
} from "../ui/dom.js";
import {
  HARD_TIMER_TARGET_SECONDS,
  VALID_URGENCY_STATES,
  VALID_VERDICTS,
  computeElapsedSeconds,
  computeHabitWeeklyMinutes,
  formatDisplayDate,
  formatDurationSecMmSs,
  formatHardTaskPrompt,
  formatHoursAgainstTarget,
  formatLogPraise,
  formatMetricValue,
  formatMinutes,
  formatOrdinalValue,
  formatPaceCopy,
  formatPercent,
  formatPoints,
  formatPraiseCopy,
  formatScheduleSummary,
  formatTimerMmSs,
  formatUrgencyBadge,
  formatVerdictBadge,
  formatWeeklyCapacityRatio,
  isHardTimerComplete,
  parseDurationMmSs,
  parseQuickIncrements,
  remainingTimerSeconds,
  shiftIsoDate,
} from "../ui/format.js";
import {
  openCalendarSheet,
  openDeleteAccountDialog,
  openQuickLogSheet,
  openReasonSheet,
} from "../ui/sheet.js";
import { renderCheckinsView } from "../views/checkins.js";
import { openCheckpointModal } from "../views/checkpoint.js";
import { renderFamilyView } from "../views/family.js";
import { renderGoalsView } from "../views/goals.js";
import { renderMeView } from "../views/me.js";
import { renderSignInView } from "../views/signin.js";
import { renderTodayView } from "../views/today.js";
import { openObjectiveWizard } from "../views/wizard.js";

function extractNumbers(text) {
  return String(text).match(/\d+(?:\.\d+)?/g) || [];
}

test("formatMinutes, formatHoursAgainstTarget, and UTC-pinned date helpers handle boundaries cleanly", () => {
  assert.equal(formatMinutes(0), "0 min");
  assert.equal(formatMinutes(15), "15 min");
  assert.equal(formatMinutes(75), "1h 15m");
  assert.equal(formatMinutes(-20), "0 min");
  assert.equal(formatMinutes(Number.NaN), "0 min");

  assert.equal(formatHoursAgainstTarget(312, 420), "5.2 h / 7.0 h");
  assert.equal(formatHoursAgainstTarget(-5, Number.NaN), "0.0 h / 0.0 h");

  assert.equal(formatDisplayDate("2026-11-22"), "Sunday, Nov 22");
  assert.equal(shiftIsoDate("2026-11-22", -1), "2026-11-21");
  assert.equal(shiftIsoDate("2026-11-22", -2), "2026-11-20");
  assert.equal(shiftIsoDate("2026-11-01", -1), "2026-10-31");
});

test("v2 duration_sec, ordinal, 5-kind metric, 8-verdict, 6-urgency, 4-mode schedule & capacity formatters work across boundaries", () => {
  assert.equal(formatDurationSecMmSs(1470), "24:30");
  assert.equal(formatDurationSecMmSs(65), "1:05");
  assert.equal(formatDurationSecMmSs(0), "0:00");
  assert.equal(formatDurationSecMmSs(-10), "0:00");

  assert.equal(parseDurationMmSs("24:30"), 1470);
  assert.equal(parseDurationMmSs("05:05"), 305);
  assert.equal(parseDurationMmSs("24:60"), null);
  assert.equal(parseDurationMmSs("not-a-time"), null);
  assert.equal(parseDurationMmSs(""), null);

  assert.equal(formatOrdinalValue(0, ["A1", "A2", "B1"]), "A1");
  assert.equal(formatOrdinalValue(2, ["A1", "A2", "B1"]), "B1");
  assert.equal(formatOrdinalValue(9, ["A1", "A2"]), "9");

  assert.equal(formatMetricValue(71.5, { measure_kind: "number", unit: "kg" }), "71.5 kg");
  assert.equal(formatMetricValue(1470, { measure_kind: "duration_sec", unit: "sec" }), "24:30");
  assert.equal(
    formatMetricValue(2, { measure_kind: "ordinal", ordinal_labels: ["A1", "A2", "B1"] }),
    "B1"
  );
  assert.equal(formatMetricValue(3, { measure_kind: "milestone", unit: "projects" }), "3 projects");
  assert.equal(formatMetricValue(12.5, { measure_kind: "cumulative", unit: "h" }), "12.5 h");
  assert.equal(formatMetricValue(null, { measure_kind: "number", unit: "kg" }), "—");

  assert.equal(VALID_VERDICTS.length, 8);
  for (const v of VALID_VERDICTS) {
    const sup = formatVerdictBadge(v, "supportive");
    const bal = formatVerdictBadge(v, "balanced");
    const dir = formatVerdictBadge(v, "direct");
    assert.equal(sup.verdict, v);
    assert.ok(sup.label && bal.label && dir.label);
    assert.ok(bal.badgeClass.startsWith("badge-chip"));
    assert.equal(/atomic[\s_-]*habits?|james\s+clear|plateau of latent potential/i.test(sup.summary + bal.summary + dir.summary), false);
  }

  assert.equal(VALID_URGENCY_STATES.length, 6);
  for (const state of VALID_URGENCY_STATES) {
    const b = formatUrgencyBadge(state, 2, 1);
    assert.equal(b.state, state);
    assert.ok(b.label.length > 0);
    assert.ok(b.badgeClass.startsWith("badge-chip"));
  }
  assert.equal(formatUrgencyBadge("urgent_must_do_today", 1).label, "Must do today");
  assert.equal(formatUrgencyBadge("behind_window", 2, 1).label, "Behind (1 missed)");

  assert.equal(
    formatScheduleSummary({ schedule_mode: "fixed_days", schedule_days: [0, 2, 4], kind: "duration", daily_target: 45 }),
    "Mon, Wed, Fri · 45 min"
  );
  assert.equal(
    formatScheduleSummary({ schedule_mode: "times_per_week", frequency_target: 3, kind: "duration", daily_target: 40 }),
    "3x / week · 40 min"
  );
  assert.equal(
    formatScheduleSummary({ schedule_mode: "every_n_days", frequency_target: 2, kind: "count", daily_target: 20, target_unit: "pages" }),
    "Every 2 days · 20 pages"
  );
  assert.equal(
    formatScheduleSummary({ schedule_mode: "times_per_month", frequency_target: 8, kind: "yes_no" }),
    "8x / month · Check-in"
  );

  assert.equal(formatWeeklyCapacityRatio(12.5, 15), "12.5 h / 15.0 h/wk");
  assert.equal(formatWeeklyCapacityRatio(9.2, null), "9.2 h/wk planned");

  assert.equal(
    computeHabitWeeklyMinutes({ kind: "duration", daily_target: 45, schedule_mode: "times_per_week", frequency_target: 3 }),
    135
  );
  assert.equal(
    computeHabitWeeklyMinutes({ kind: "yes_no", schedule_mode: "fixed_days", schedule_days: [0, 1, 2, 3, 4] }),
    75
  );
  assert.equal(
    computeHabitWeeklyMinutes({ kind: "duration", daily_target: 60, schedule_mode: "fixed_days", habit_state: "paused" }),
    0
  );

  assert.deepEqual(parseQuickIncrements("10, 25, 500, 0, 25, 45", "duration"), [10, 25, 45]);
  assert.deepEqual(parseQuickIncrements("15, 30", "avoid"), []);
  assert.deepEqual(parseQuickIncrements("", "count"), [1]);
});

test("formatPoints and formatPercent apply tabular grouping and nearest-integer rounding", () => {
  assert.equal(formatPoints(1480), "1,480 pts");
  assert.equal(formatPoints(1480, false), "1,480");
  assert.equal(formatPoints(0), "0 pts");

  const progressRaw = ((74.0 - 71.2) / (74.0 - 68.0)) * 100;
  assert.equal(formatPercent(progressRaw), "47%");
  assert.equal(formatPercent(0), "0%");
  assert.equal(formatPercent(100), "100%");
  assert.equal(formatPercent(Number.NaN), "0%");
});

test("formatPaceCopy preserves identical numbers across supportive, balanced, and direct tones", () => {
  const behindPayload = {
    status: "behind",
    categoryName: "Self-improvement",
    deficitMinutes: 35,
    catchUpTitle: "Gym",
    suggestedMinutes: 15,
  };

  const supportive = formatPaceCopy(behindPayload, "supportive");
  const balanced = formatPaceCopy(behindPayload, "balanced");
  const direct = formatPaceCopy(behindPayload, "direct");

  assert.notEqual(supportive, balanced);
  assert.notEqual(balanced, direct);
  assert.notEqual(supportive, direct);

  assert.deepEqual(extractNumbers(supportive), ["35", "15"]);
  assert.deepEqual(extractNumbers(balanced), ["35", "15"]);
  assert.deepEqual(extractNumbers(direct), ["35", "15"]);
});

test("formatPraiseCopy, formatLogPraise, and formatHardTaskPrompt keep numbers identical across all three tones", () => {
  const praiseInput = { pointsAwarded: 30, streakDays: 12, title: "Gym" };
  assert.deepEqual(extractNumbers(formatPraiseCopy(praiseInput, "supportive")), ["30", "12"]);
  assert.deepEqual(extractNumbers(formatPraiseCopy(praiseInput, "balanced")), ["30", "12"]);
  assert.deepEqual(extractNumbers(formatPraiseCopy(praiseInput, "direct")), ["30", "12"]);

  const logEvt = {
    title: "Gym",
    minutes: 15,
    outcome: "logged",
    points_awarded: 15,
    total_points: 1495,
  };
  assert.deepEqual(extractNumbers(formatLogPraise(logEvt, "supportive")), ["15", "15", "1495"]);
  assert.deepEqual(extractNumbers(formatLogPraise(logEvt, "balanced")), ["15", "15", "1495"]);
  assert.deepEqual(extractNumbers(formatLogPraise(logEvt, "direct")), ["15", "15", "1495"]);

  const hardPromptTask = { carry_over_count: 3 };
  assert.deepEqual(extractNumbers(formatHardTaskPrompt(hardPromptTask, "supportive")), ["3", "10"]);
  assert.deepEqual(extractNumbers(formatHardTaskPrompt(hardPromptTask, "balanced")), ["3", "10"]);
  assert.deepEqual(extractNumbers(formatHardTaskPrompt(hardPromptTask, "direct")), ["3", "10"]);
});

test("10-minute start timer computes 600s elapsed directly from stored timestamp with zero intermediate ticks", () => {
  const startedAt = "2026-11-22T10:00:00.000Z";
  const tenMinLaterMs = Date.parse("2026-11-22T10:10:00.000Z");

  assert.equal(HARD_TIMER_TARGET_SECONDS, 600);
  assert.equal(computeElapsedSeconds(startedAt, tenMinLaterMs), 600);
  assert.equal(isHardTimerComplete(startedAt, tenMinLaterMs), true);
  assert.equal(remainingTimerSeconds(startedAt, tenMinLaterMs), 0);
});

test("timestamp timer handles iOS background sleep wakeup, mid-sprint remaining time, and clock-skew guards", () => {
  const startedAt = "2026-11-22T10:00:00.000Z";
  const elevenMinMs = Date.parse("2026-11-22T10:11:00.000Z");
  assert.equal(computeElapsedSeconds(startedAt, elevenMinMs), 660);
  assert.equal(isHardTimerComplete(startedAt, elevenMinMs), true);

  const midSprintMs = Date.parse("2026-11-22T10:04:30.000Z");
  assert.equal(remainingTimerSeconds(startedAt, midSprintMs), 330);
  assert.equal(formatTimerMmSs(remainingTimerSeconds(startedAt, midSprintMs)), "05:30");

  const futureSkewMs = Date.parse("2026-11-22T09:59:00.000Z");
  assert.equal(computeElapsedSeconds(startedAt, futureSkewMs), 0);
  assert.equal(isHardTimerComplete(startedAt, futureSkewMs), false);
});

test("el() safely neutralizes untrusted markup strings as literal textContent", () => {
  const fakeDoc = createMemoryDocument();
  const payload = "<img src=x><script>pwn()</script>";
  const para = el("p", { className: "note", text: payload }, [], fakeDoc);

  assert.equal(para.children.length, 0);
  assert.equal(para.textContent, payload);
  assert.equal(para.getAttribute("class"), "note");

  clearChildren(para);
  assert.equal(para.textContent, "");
});

test("svgEl() enforces SVG namespace and rejects inline style, event handlers, and unsafe URLs", () => {
  const fakeDoc = createMemoryDocument();
  const bar = renderProgressBar({ value: 45, max: 60, color: "#6C9E78" }, fakeDoc);
  assert.equal(bar.namespaceURI, SVG_NS);
  assert.equal(bar.getAttribute("viewBox"), "0 0 320 8");
  assert.equal(bar.children[1].getAttribute("width"), "240");

  const dot = renderCategoryDot("not-hex", 12, fakeDoc);
  assert.equal(dot.children[0].getAttribute("fill"), "#2F66D0");
  assert.equal(sanitizeHexColor("#6c9e78"), "#6c9e78");

  const forbiddenStyleAttr = ["sty", "le"].join("");
  const forbiddenEventAttr = ["on", "click"].join("");
  const forbiddenJsHref = ["java", "script:bad()"].join("");

  assert.throws(() => {
    svgEl("rect", { [forbiddenStyleAttr]: "width:10px" }, [], fakeDoc);
  }, /prohibited/);

  assert.throws(() => {
    el("button", { attrs: { [forbiddenEventAttr]: "run()" } }, [], fakeDoc);
  }, /prohibited/);

  assert.throws(() => {
    el("a", { href: forbiddenJsHref }, [], fakeDoc);
  }, /Unsafe URL scheme/);
});

test("two-tap '+' quick-log sheet, SignIn view, and privacy-scoped Family view operate cleanly on MemoryDocument", async () => {
  const fakeDoc = createMemoryDocument();
  const sheetDialog = el("dialog", { id: "quick-log-sheet" }, [], fakeDoc);
  fakeDoc.body.appendChild(sheetDialog);

  let submittedLog = null;
  openQuickLogSheet(
    {
      activities: [
        {
          activity_id: "act_gym",
          title: "Gym",
          category_id: "cat_self",
          kind: "duration",
          daily_target: 60,
          logged_today_minutes: 45,
          is_met_today: false,
          quick_increments: [15, 30],
        },
      ],
      categories: [{ category_id: "cat_self", name: "Self-improvement", color: "#6C9E78" }],
      localDate: "2026-11-22",
      onSubmitLog: async (payload) => {
        submittedLog = payload;
      },
    },
    fakeDoc
  );

  assert.equal(sheetDialog.open, true);
  const plus15 = sheetDialog.querySelectorAll("button").find((b) => b.textContent === "+15 min");
  assert.ok(plus15);
  plus15.click();

  assert.equal(sheetDialog.open, false);
  assert.equal(submittedLog.activity_id, "act_gym");
  assert.equal(submittedLog.minutes, 15);

  const familyRoot = el("div", {}, [], fakeDoc);
  renderFamilyView(familyRoot, {
    data: {
      household: { household_id: "hh_1", name: "Home" },
      role: "member",
      members: [{ user_id: "u_other", name: "Eri", total_points: 920, streak_days: 7 }],
      inbox_requests: [],
      sent_requests: [],
    },
    state: { user: { user_id: "u_ana" } },
    actions: {},
    doc: fakeDoc,
  });

  const renderedText = familyRoot.textContent;
  assert.ok(renderedText.includes("920 pts"));
  assert.ok(!renderedText.includes("Discipline"));

  const signInRoot = el("div", {}, [], fakeDoc);
  renderSignInView(signInRoot, {
    state: { localDevAuth: true, personas: [{ user_id: "u1", name: "Ana" }] },
    actions: {},
    doc: fakeDoc,
  });
  const oauthLink = signInRoot.querySelector("a");
  assert.equal(oauthLink.getAttribute("href"), "/api/auth/google/start");
});

test("setSafeAttr() blocks srcdoc and enforces strict URL scheme allow-list across all 9 URL attributes", () => {
  const fakeDoc = createMemoryDocument();
  const urlAttrs = [
    "href",
    "src",
    "action",
    "formaction",
    "xlink:href",
    "data",
    "ping",
    "poster",
    "background",
  ];

  for (const badSrcdoc of ["srcdoc", "SRCDOC", "  srcdoc "]) {
    assert.throws(() => {
      el("iframe", { attrs: { [badSrcdoc]: "<p>x</p>" } }, [], fakeDoc);
    }, /prohibited/);
  }

  for (const safeUrl of [
    "#",
    "#today",
    "?tab=checkins",
    "/api/calendar/ics?title=Gym",
    "./css/tokens.css",
    "../icons/icon-192.png",
    "index.html",
    "https://calendar.google.com/calendar/render?action=TEMPLATE",
    "http://127.0.0.1:8086/static/icon.png",
    "mailto:ana@example.org",
    "blob:https://stride.example/550e8400",
  ]) {
    for (const attr of urlAttrs) {
      const node = el("a", { attrs: { [attr]: safeUrl } }, [], fakeDoc);
      assert.equal(node.getAttribute(attr), safeUrl);
    }
  }

  const rejectedUrls = [
    ["java", "script:bad()"].join(""),
    "vbscript:bad()",
    "data:text/html,<script>bad()</script>",
    "data:image/svg+xml,<svg/>",
    ["fi", "le:///etc/passwd"].join(""),
    "//evil.example/x.js",
  ];
  for (const badUrl of rejectedUrls) {
    for (const attr of urlAttrs) {
      assert.throws(() => {
        setSafeAttr(el("a", {}, [], fakeDoc), attr, badUrl);
      }, /Unsafe URL scheme/);
    }
  }
});

test("MemElement <select>.value getter and setter match browser HTMLSelectElement semantics", () => {
  const fakeDoc = createMemoryDocument();

  const emptySelect = el("select", {}, [], fakeDoc);
  assert.equal(emptySelect.value, "");

  const preselectedSelect = el(
    "select",
    {},
    [
      el("option", { value: "cat_a", text: "Core work", selected: false }, [], fakeDoc),
      el("option", { value: "cat_b", text: "Housekeeping", selected: true }, [], fakeDoc),
    ],
    fakeDoc
  );
  assert.equal(preselectedSelect.value, "cat_b");

  preselectedSelect.value = "cat_a";
  assert.equal(preselectedSelect.value, "cat_a");
  assert.equal(preselectedSelect.children[0].selected, true);
  assert.equal(preselectedSelect.children[1].selected, false);
});

test("openCalendarSheet() validates https://calendar.google.com origin via setSafeAttr and falls back on unsafe URLs", async () => {
  const fakeDoc = createMemoryDocument();
  const modal = el("dialog", { id: "action-modal" }, [], fakeDoc);
  fakeDoc.body.appendChild(modal);

  for (const unsafeUrl of [
    ["java", "script:bad()"].join(""),
    "https://evil.example/calendar/render?action=TEMPLATE",
    "http://calendar.google.com/calendar/render?action=TEMPLATE",
  ]) {
    openCalendarSheet(
      {
        title: "Gym",
        date: "2026-11-22",
        startHhmm: "09:00",
        minutes: 30,
        fetchCalendarLink: async () => ({ google_calendar_url: unsafeUrl }),
      },
      fakeDoc
    );
    await new Promise((r) => setTimeout(r, 10));
    const [gcalLink, icsLink] = modal.querySelectorAll("a");
    assert.ok(gcalLink.getAttribute("href").startsWith("https://calendar.google.com/calendar/render?"));
    assert.ok(icsLink.getAttribute("href").startsWith("/api/calendar/ics?"));
  }
});

test("openQuickLogSheet() skips archived categories for default category_id", async () => {
  const fakeDoc = createMemoryDocument();
  const sheetDialog = el("dialog", { id: "quick-log-sheet" }, [], fakeDoc);
  fakeDoc.body.appendChild(sheetDialog);

  let submitted = null;
  openQuickLogSheet(
    {
      activities: [],
      categories: [
        { category_id: "cat_archived_0", name: "Old Archived", color: "#2F66D0", archived: true },
        { category_id: "cat_active_1", name: "Core work", color: "#2F66D0", archived: false },
      ],
      localDate: "2026-11-22",
      onSubmitLog: async (payload) => {
        submitted = payload;
      },
    },
    fakeDoc
  );

  const plus15 = sheetDialog.querySelectorAll("button").find((b) => b.textContent === "+15 min");
  plus15.click();
  await new Promise((r) => setTimeout(r, 5));
  assert.equal(submitted.category_id, "cat_active_1");
});

test("remainingTimerSeconds() and isHardTimerComplete() stay synchronized on fractional targetSeconds", () => {
  const t0 = "2026-11-22T14:00:00.000Z";
  const t0Ms = Date.parse(t0);

  assert.equal(remainingTimerSeconds(t0, t0Ms + 599_999, 600.5), 1);
  assert.equal(isHardTimerComplete(t0, t0Ms + 599_999, 600.5), false);
  assert.equal(remainingTimerSeconds(t0, t0Ms + 600_000, 600.5), 0);
  assert.equal(isHardTimerComplete(t0, t0Ms + 600_000, 600.5), true);
});

test("every form control and <label> across all 5 v2 views and dialog sheets has a programmatic accessible name and zero duplicate IDs", () => {
  const fakeDoc = createMemoryDocument();
  const panels = ["today", "goals", "checkins", "family", "me"].map((t) =>
    el("section", { id: `panel-${t}` }, [], fakeDoc)
  );
  for (const p of panels) fakeDoc.body.appendChild(p);
  fakeDoc.body.appendChild(el("dialog", { id: "quick-log-sheet" }, [], fakeDoc));
  fakeDoc.body.appendChild(el("dialog", { id: "action-modal" }, [], fakeDoc));

  renderTodayView(panels[0], {
    data: {
      local_date: "2026-11-22",
      user: { tone: "balanced" },
      pace: {
        status: "on_pace",
        logged_minutes: 120,
        expected_minutes: 120,
        categories: [{ category_id: "cat_work", name: "Core work", color: "#2F66D0", percent: 100 }],
      },
      activities: [],
      tasks: [],
    },
    state: { user: { tone: "balanced" } },
    actions: {},
    doc: fakeDoc,
  });

  renderGoalsView(panels[1], {
    data: {
      weekly_capacity: { total_committed_hours: 10, weekly_capacity_hours: 15, over_capacity: false },
      goals: [
        {
          goal: { goal_id: "g1", title: "Lose 6 kg", visibility: "private", status: "active", phases: [] },
          metrics: [
            {
              metric: { metric_id: "m1", name: "Weight", unit: "kg", measure_kind: "number", direction: "decrease", baseline: 74, target: 68 },
              latest_value: 72,
              progress_pct: 33,
              measurements: [],
            },
          ],
          linked_activities: [],
          linked_tasks: [],
        },
      ],
    },
    state: { todayData: { local_date: "2026-11-22", activities: [] }, meData: { categories: [] } },
    actions: {},
    doc: fakeDoc,
  });

  renderCheckinsView(panels[2], {
    data: {
      period: "this_week",
      week_start_date: "2026-11-16",
      due_checkpoints: [],
      upcoming_checkpoints: [],
      objective_execution: [],
      weekday_miss_hotspots: [],
      review_digest: { on_pace_days_7d: 5, chains_rescued_7d: 1, identity_votes_7d: 9 },
      goldilocks_suggestions: [],
      flexible_habits: [],
      recent_checkpoints: [],
    },
    state: { todayData: { local_date: "2026-11-22" } },
    actions: {},
    doc: fakeDoc,
  });

  renderFamilyView(panels[3], {
    data: { household: null },
    state: { user: { user_id: "u_ana" } },
    actions: {},
    doc: fakeDoc,
  });

  renderMeView(panels[4], {
    data: {
      user: {
        user_id: "u_ana",
        name: "Ana",
        email_masked: "a***@example.org",
        theme: "light",
        tone: "balanced",
        timezone: "America/Sao_Paulo",
        quiet_hours_start: "22:30",
        quiet_hours_end: "06:30",
        reminder_channels: ["web_push"],
      },
      total_points: 1480,
      level: 6,
      next_level_points: 1750,
      discipline_score: 84,
      personal_records: {},
      categories: [],
    },
    actions: {},
    doc: fakeDoc,
  });

  openQuickLogSheet({ activities: [], categories: [{ category_id: "c1", name: "Work", color: "#2F66D0" }], localDate: "2026-11-22" }, fakeDoc);
  openCalendarSheet({ title: "Gym", date: "2026-11-22" }, fakeDoc);

  const checkAccessibilityInRoot = (root, labelContext) => {
    const idNodes = root.querySelectorAll("[id]");
    const seenIds = new Set();
    for (const node of idNodes) {
      const idVal = node.getAttribute("id");
      assert.equal(seenIds.has(idVal), false, `Duplicate id="${idVal}" detected in ${labelContext}`);
      seenIds.add(idVal);
    }

    const labels = root.querySelectorAll("label");
    const labelMap = new Map();
    for (const lbl of labels) {
      const forId = lbl.getAttribute("for");
      assert.ok(forId, `<label "${lbl.textContent}"> missing for="" in ${labelContext}`);
      const target = root.querySelector(`#${forId}`);
      assert.ok(target, `<label for="${forId}"> has no matching #${forId} in ${labelContext}`);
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
      const linkedLabel = ctrlId ? labelMap.get(ctrlId) || "" : "";
      assert.ok(
        aria.length > 0 || linkedLabel.length > 0,
        `Unlabeled <${ctrl.tagName.toLowerCase()} id="${ctrlId}"> in ${labelContext}`
      );
      if (aria.length > 0 && linkedLabel.length > 0) {
        assert.equal(aria, linkedLabel, `Mismatched aria-label="${aria}" vs <label>="${linkedLabel}" on #${ctrlId}`);
      }
    }
    return { controlCount: controls.length, labelCount: labels.length };
  };

  const fullTreeCounts = checkAccessibilityInRoot(fakeDoc.documentElement, "5-views + quick-log + calendar");
  assert.ok(fullTreeCounts.controlCount >= 25, `Expected >= 25 controls, saw ${fullTreeCounts.controlCount}`);
  assert.ok(fullTreeCounts.labelCount >= 12, `Expected >= 12 labels, saw ${fullTreeCounts.labelCount}`);

  openReasonSheet({ includeDatePicker: true, defaultToDate: "2026-11-23" }, fakeDoc);
  checkAccessibilityInRoot(fakeDoc.documentElement, "reason-sheet");

  openDeleteAccountDialog({}, fakeDoc);
  checkAccessibilityInRoot(fakeDoc.documentElement, "delete-account-dialog");

  openObjectiveWizard(fakeDoc, { aiPlannerEnabled: true });
  checkAccessibilityInRoot(fakeDoc.documentElement, "objective-wizard");

  openCheckpointModal(fakeDoc, { preview: { goal_id: "g1", goal_title: "Lose 6 kg" } });
  checkAccessibilityInRoot(fakeDoc.documentElement, "checkpoint-modal");
});

test("renderMeView renders backend PersonalRecordsSummary keys and submits quiet_hours + reminder_channels", () => {
  const fakeDoc = createMemoryDocument();
  const root = el("div", {}, [], fakeDoc);
  let savedPayload = null;

  renderMeView(root, {
    data: {
      user: {
        user_id: "u_ana",
        name: "Ana",
        email_masked: "a***@example.org",
        theme: "light",
        tone: "balanced",
        timezone: "America/Sao_Paulo",
        quiet_hours_start: "22:30",
        quiet_hours_end: "06:30",
        reminder_channels: ["web_push"],
      },
      total_points: 1480,
      level: 6,
      next_level_points: 1750,
      discipline_score: 84,
      score_events_total_check: 1480,
      personal_records: {
        best_day_points: 165,
        best_week_points: 890,
        longest_activity_streak: 18,
        most_weekly_activity_minutes: 420,
        longest_all_targets_met_run: 9,
        best_discipline_score: 94,
        longest_no_postpone_run: 11,
      },
      categories: [],
    },
    actions: {
      onSaveSettings: (payload) => {
        savedPayload = payload;
      },
    },
    doc: fakeDoc,
  });

  const tileMap = {};
  for (const tile of root.querySelectorAll(".stat-tile")) {
    tileMap[tile.querySelector(".stat-tile__label").textContent] =
      tile.querySelector(".stat-tile__value").textContent;
  }
  assert.equal(tileMap["Most min / week"], "420");
  assert.equal(tileMap["All-due-met run (d)"], "9");

  const emailSwitch = root
    .querySelectorAll("button")
    .find((b) => b.getAttribute("aria-label") === "Email reminders (SMTP fallback)");
  assert.ok(emailSwitch);
  emailSwitch.click();

  const settingsForm = root.querySelectorAll("form")[0];
  settingsForm.dispatchEvent({ type: "submit" });

  assert.equal(savedPayload.quiet_hours_start, "22:30");
  assert.equal(savedPayload.quiet_hours_end, "06:30");
  assert.deepEqual(savedPayload.reminder_channels, ["web_push", "email"]);
});

test("openQuickLogSheet() supports category-less habits (category_id: null) and direct task completion", async () => {
  const fakeDoc = createMemoryDocument();
  const sheetDialog = el("dialog", { id: "quick-log-sheet" }, [], fakeDoc);
  fakeDoc.body.appendChild(sheetDialog);

  const submittedLogs = [];
  const completedTasks = [];
  openQuickLogSheet(
    {
      activities: [
        {
          activity_id: "act_spanish",
          title: "Spanish Speaking",
          category_id: null,
          kind: "duration",
          daily_target: 30,
          logged_today_minutes: 0,
          is_met_today: false,
          quick_increments: [15],
        },
      ],
      tasks: [
        {
          task_id: "tsk_book",
          title: "Book tutor session",
          status: "todo",
          estimated_minutes: 20,
        },
      ],
      categories: [],
      localDate: "2026-11-24",
      onSubmitLog: async (payload) => submittedLogs.push(payload),
      onCompleteTask: async (taskId, opts) => completedTasks.push({ taskId, opts }),
    },
    fakeDoc
  );

  const plus15 = sheetDialog.querySelectorAll("button").find((b) => b.textContent === "+15 min");
  assert.ok(plus15);
  plus15.click();
  assert.equal(submittedLogs.length, 1);
  assert.equal(submittedLogs[0].activity_id, "act_spanish");
  assert.equal(submittedLogs[0].category_id, null);
  assert.equal(submittedLogs[0].minutes, 15);

  /* Re-open with open task only and log Done (20m) backdated to Yesterday with category_id: null */
  openQuickLogSheet(
    {
      activities: [],
      tasks: [
        {
          task_id: "tsk_book",
          title: "Book tutor session",
          status: "todo",
          estimated_minutes: 20,
        },
      ],
      categories: [],
      localDate: "2026-11-24",
      onSubmitLog: async (payload) => submittedLogs.push(payload),
    },
    fakeDoc
  );
  const yesterdayBtn = sheetDialog
    .querySelectorAll("button")
    .find((b) => b.textContent.includes("Yesterday"));
  assert.ok(yesterdayBtn);
  yesterdayBtn.click();
  const doneTaskBtn = sheetDialog
    .querySelectorAll("button")
    .find((b) => b.textContent === "Done (20m)");
  assert.ok(doneTaskBtn);
  doneTaskBtn.click();
  assert.equal(submittedLogs.length, 2);
  assert.equal(submittedLogs[1].task_id, "tsk_book");
  assert.equal(submittedLogs[1].category_id, null);
  assert.equal(submittedLogs[1].minutes, 20);
  assert.equal(submittedLogs[1].outcome, "done");
  assert.equal(submittedLogs[1].local_date, "2026-11-23");
});

