/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Node v22 Unit Tests: Formatters, 3-Tone Numeric Invariance, Tick-Free Timers & Safe DOM/SVG Builders */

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
  computeElapsedSeconds,
  formatDisplayDate,
  formatHardTaskPrompt,
  formatHoursAgainstTarget,
  formatLogPraise,
  formatMinutes,
  formatPaceCopy,
  formatPercent,
  formatPoints,
  formatPraiseCopy,
  formatTimerMmSs,
  isHardTimerComplete,
  remainingTimerSeconds,
  shiftIsoDate,
} from "../ui/format.js";
import { bootStrideApp, resolveUserPrefs } from "../main.js";
import { bootPrototype } from "../prototype.js";
import {
  openCalendarSheet,
  openDeleteAccountDialog,
  openQuickLogSheet,
  openReasonSheet,
} from "../ui/sheet.js";
import { renderFamilyView } from "../views/family.js";
import { renderGoalsView } from "../views/goals.js";
import { renderMeView } from "../views/me.js";
import { parseQuickIncrements, renderPlanView } from "../views/plan.js";
import { renderSignInView } from "../views/signin.js";
import { renderTodayView } from "../views/today.js";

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

test("formatPoints and formatPercent apply tabular grouping and nearest-integer rounding", () => {
  assert.equal(formatPoints(1480), "1,480 pts");
  assert.equal(formatPoints(1480, false), "1,480");
  assert.equal(formatPoints(0), "0 pts");

  /* 74.0 down to 71.2 toward 68.0 -> 2.8 / 6.0 = 46.6667% -> 47% */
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

  const onPacePayload = {
    status: "on_pace",
    logged_minutes: 280,
    expected_minutes: 260,
  };
  const onSup = formatPaceCopy(onPacePayload, "supportive");
  const onBal = formatPaceCopy(onPacePayload, "balanced");
  const onDir = formatPaceCopy(onPacePayload, "direct");
  assert.deepEqual(extractNumbers(onSup), ["280", "260"]);
  assert.deepEqual(extractNumbers(onBal), ["280", "260"]);
  assert.deepEqual(extractNumbers(onDir), ["280", "260"]);
});

test("formatPraiseCopy, formatLogPraise, and formatHardTaskPrompt keep numbers identical across all three tones", () => {
  const praiseInput = { pointsAwarded: 30, streakDays: 12, title: "Gym" };
  const pSup = formatPraiseCopy(praiseInput, "supportive");
  const pBal = formatPraiseCopy(praiseInput, "balanced");
  const pDir = formatPraiseCopy(praiseInput, "direct");
  assert.notEqual(pSup, pBal);
  assert.notEqual(pBal, pDir);
  assert.deepEqual(extractNumbers(pSup), ["30", "12"]);
  assert.deepEqual(extractNumbers(pBal), ["30", "12"]);
  assert.deepEqual(extractNumbers(pDir), ["30", "12"]);

  const logEvt = {
    title: "Gym",
    minutes: 15,
    outcome: "logged",
    points_awarded: 15,
    total_points: 1495,
  };
  assert.deepEqual(
    extractNumbers(formatLogPraise(logEvt, "supportive")),
    ["15", "15", "1495"]
  );
  assert.deepEqual(
    extractNumbers(formatLogPraise(logEvt, "balanced")),
    ["15", "15", "1495"]
  );
  assert.deepEqual(
    extractNumbers(formatLogPraise(logEvt, "direct")),
    ["15", "15", "1495"]
  );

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
  assert.equal(computeElapsedSeconds(startedAt, midSprintMs), 270);
  assert.equal(isHardTimerComplete(startedAt, midSprintMs), false);
  assert.equal(remainingTimerSeconds(startedAt, midSprintMs), 330);
  assert.equal(formatTimerMmSs(remainingTimerSeconds(startedAt, midSprintMs)), "05:30");

  const futureSkewMs = Date.parse("2026-11-22T09:59:00.000Z");
  assert.equal(computeElapsedSeconds(startedAt, futureSkewMs), 0);
  assert.equal(isHardTimerComplete(startedAt, futureSkewMs), false);
  assert.equal(computeElapsedSeconds("not-a-timestamp", elevenMinMs), 0);
  assert.equal(isHardTimerComplete(null, elevenMinMs), false);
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

test("two-tap '+' quick-log sheet and privacy-scoped Family view operate cleanly on MemoryDocument", async () => {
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
  const buttons = sheetDialog.querySelectorAll("button");
  const plus15 = buttons.find((b) => b.textContent === "+15 min");
  assert.ok(plus15, "Expected +15 min button pre-selected on sheet open (tap 2)");
  plus15.click();

  assert.equal(sheetDialog.open, false);
  assert.equal(submittedLog.activity_id, "act_gym");
  assert.equal(submittedLog.category_id, "cat_self");
  assert.equal(submittedLog.minutes, 15);
  assert.equal(submittedLog.source, "log_sheet");

  /* Verify Family view omits unshared opt-in fields when absent from server payload */
  const familyRoot = el("div", {}, [], fakeDoc);
  renderFamilyView(familyRoot, {
    data: {
      household: { household_id: "hh_1", name: "Home" },
      role: "member",
      members: [
        {
          user_id: "u_other",
          name: "Eri",
          total_points: 920,
          streak_days: 7,
        },
      ],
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
  assert.ok(!renderedText.includes("Shared measurements"));
  assert.ok(!renderedText.includes("Shared tasks"));
});

test("bootPrototype and renderSignInView execute all 5 tabs, quick-log, undo, tone cycle, and theme toggle end-to-end", async () => {
  const fakeDoc = createMemoryDocument();
  fakeDoc.documentElement.setAttribute("data-theme", "light");

  const metaTheme = el("meta", { id: "meta-theme-color", attrs: { content: "#F7F6F2" } }, [], fakeDoc);
  fakeDoc.head.appendChild(metaTheme);

  const toneBtn = el("button", { id: "proto-tone-btn", text: "Balanced" }, [], fakeDoc);
  const themeBtn = el("button", { id: "proto-theme-btn", text: "Dark" }, [], fakeDoc);
  const pointsPill = el("span", { id: "proto-points-pill", text: "1,480 pts" }, [], fakeDoc);
  const pageHeading = el("h1", { id: "page-heading", text: "Sunday, Nov 22" }, [], fakeDoc);
  const plusBtn = el("button", { id: "open-log-sheet-btn", text: "+" }, [], fakeDoc);

  const navTabs = ["today", "plan", "goals", "family", "me"].map((t) =>
    el("button", { className: "nav-tab", dataset: { tab: t }, text: t }, [], fakeDoc)
  );
  const nav = el("nav", { id: "primary-nav" }, [...navTabs, plusBtn], fakeDoc);

  const panels = ["today", "plan", "goals", "family", "me"].map((t) =>
    el("section", { id: `panel-${t}`, hidden: t !== "today" }, [], fakeDoc)
  );

  fakeDoc.body.appendChild(el("header", {}, [
    el("p", { id: "proto-greeting" }, [], fakeDoc),
    el("span", { id: "proto-discipline-pill" }, [], fakeDoc),
    el("span", { id: "proto-streak-pill" }, [], fakeDoc),
    pointsPill,
    toneBtn,
    themeBtn,
  ], fakeDoc));
  fakeDoc.body.appendChild(el("main", {}, [
    pageHeading,
    el("button", { id: "proto-inbox-chip" }, [], fakeDoc),
    ...panels,
  ], fakeDoc));
  fakeDoc.body.appendChild(nav);
  fakeDoc.body.appendChild(el("dialog", { id: "quick-log-sheet" }, [], fakeDoc));
  fakeDoc.body.appendChild(el("dialog", { id: "action-modal" }, [], fakeDoc));
  fakeDoc.body.appendChild(el("div", { id: "toast-region" }, [], fakeDoc));
  fakeDoc.body.appendChild(el("canvas", { id: "confetti-canvas", hidden: true }, [], fakeDoc));

  const fakeWin = {
    innerWidth: 390,
    innerHeight: 844,
    matchMedia: () => ({ matches: true }),
    addEventListener() {},
  };

  assert.equal(typeof bootStrideApp, "function");
  bootPrototype(fakeDoc, fakeWin);

  /* Switch through all 5 tabs and confirm headings + content hydrate cleanly */
  for (const [idx, expectedHeading] of [
    [1, "Master Plan"],
    [2, "Goals & Results"],
    [3, "Family & Inbox"],
    [4, "Me & Discipline"],
    [0, "Sunday, Nov 22"],
  ]) {
    navTabs[idx].click();
    assert.equal(pageHeading.textContent, expectedHeading);
  }

  /* Cycle copy tone and toggle dark theme */
  toneBtn.click();
  assert.equal(toneBtn.textContent, "Direct");
  themeBtn.click();
  assert.equal(fakeDoc.documentElement.getAttribute("data-theme"), "dark");
  assert.equal(metaTheme.getAttribute("content"), "#121316");

  /* Quick log +15 min -> points increase to 1,495 pts, then Undo restores 1,480 pts */
  const todayButtons = panels[0].querySelectorAll("button");
  const quick15 = todayButtons.find((b) => b.textContent === "+15 min");
  assert.ok(quick15);
  quick15.click();
  assert.equal(pointsPill.textContent, "1,495 pts");

  const undoBtn = fakeDoc
    .getElementById("toast-region")
    .querySelectorAll("button")
    .find((b) => b.textContent === "Undo");
  assert.ok(undoBtn);
  undoBtn.click();
  assert.equal(pointsPill.textContent, "1,480 pts");

  /* Verify renderSignInView renders OAuth link and dev persona buttons */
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
    "?tab=plan",
    "/api/calendar/ics?title=Gym",
    "./css/tokens.css",
    "../icons/icon-192.png",
    "prototype.html",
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

  const rasterPng =
    "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=";
  const imgNode = el("img", { attrs: { src: rasterPng } }, [], fakeDoc);
  assert.equal(imgNode.getAttribute("src"), rasterPng);

  for (const nonSrcAttr of urlAttrs.filter((a) => a !== "src")) {
    assert.throws(() => {
      setSafeAttr(el("a", {}, [], fakeDoc), nonSrcAttr, rasterPng);
    }, /Unsafe URL scheme/);
  }

  const rejectedUrls = [
    ["java", "script:bad()"].join(""),
    ["  \t\n\u0000JaVa", "ScRiPt:bad()"].join(""),
    "vbscript:bad()",
    "data:text/html,<script>bad()</script>",
    "data:image/svg+xml,<svg><script>bad()</script></svg>",
    "data:image/svg+xml;base64,PHN2Zy8+",
    "data:application/xhtml+xml,<html/>",
    "data:text/javascript,bad()",
    ["fi", "le:///etc/passwd"].join(""),
    "//evil.example/x.js",
    "/\\evil.example/x.js",
  ];
  for (const badUrl of rejectedUrls) {
    for (const attr of urlAttrs) {
      assert.throws(() => {
        setSafeAttr(el("a", {}, [], fakeDoc), attr, badUrl);
      }, /Unsafe URL scheme/);
    }
  }

  assert.throws(() => {
    setSafeAttr(
      el("a", {}, [], fakeDoc),
      "ping",
      `https://stride.example/ping ${["java", "script:bad()"].join("")}`
    );
  }, /Unsafe URL scheme/);
});

test("MemElement <select>.value getter and setter match browser HTMLSelectElement semantics", () => {
  const fakeDoc = createMemoryDocument();

  const emptySelect = el("select", {}, [], fakeDoc);
  assert.equal(emptySelect.value, "");

  const firstDefaultSelect = el(
    "select",
    {},
    [
      el("option", { value: "cat_a", text: "Core work" }, [], fakeDoc),
      el("option", { value: "cat_b", text: "Housekeeping" }, [], fakeDoc),
    ],
    fakeDoc
  );
  assert.equal(firstDefaultSelect.value, "cat_a");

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

  preselectedSelect.value = "nonexistent_id";
  assert.equal(preselectedSelect.value, "");

  preselectedSelect.children[1].selected = true;
  assert.equal(preselectedSelect.value, "cat_b");

  const textFallbackSelect = el(
    "select",
    {},
    [el("option", { text: "  Member  " }, [], fakeDoc)],
    fakeDoc
  );
  assert.equal(textFallbackSelect.value, "Member");
});

test("openCalendarSheet() validates https://calendar.google.com origin via setSafeAttr and falls back on unsafe URLs", async () => {
  const fakeDoc = createMemoryDocument();
  const modal = el("dialog", { id: "action-modal" }, [], fakeDoc);
  fakeDoc.body.appendChild(modal);

  for (const unsafeUrl of [
    ["java", "script:bad()"].join(""),
    "https://evil.example/calendar/render?action=TEMPLATE",
    "http://calendar.google.com/calendar/render?action=TEMPLATE",
    "data:image/svg+xml,<svg/>",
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
    assert.ok(
      gcalLink.getAttribute("href").startsWith("https://calendar.google.com/calendar/render?")
    );
    assert.ok(icsLink.getAttribute("href").startsWith("/api/calendar/ics?"));
  }

  const serverUrl =
    "https://calendar.google.com/calendar/render?action=TEMPLATE&text=Gym&dates=20261122T090000/20261122T094500";
  openCalendarSheet(
    {
      title: "Gym",
      date: "2026-11-22",
      fetchCalendarLink: async () => ({ google_calendar_url: serverUrl }),
    },
    fakeDoc
  );
  await new Promise((r) => setTimeout(r, 10));
  const [validGcalLink] = modal.querySelectorAll("a");
  assert.equal(validGcalLink.getAttribute("href"), serverUrl);
});

test("openQuickLogSheet() skips archived categories for default category_id and omits fake cat_self", async () => {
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
  assert.ok(plus15);
  plus15.click();
  await new Promise((r) => setTimeout(r, 5));
  assert.equal(submitted.category_id, "cat_active_1");

  let emptySubmitted = null;
  openQuickLogSheet(
    {
      activities: [],
      categories: [{ category_id: "cat_archived_0", name: "Old", color: "#2F66D0", archived: true }],
      localDate: "2026-11-22",
      onSubmitLog: async (payload) => {
        emptySubmitted = payload;
      },
    },
    fakeDoc
  );
  const emptyPlus15 = sheetDialog.querySelectorAll("button").find((b) => b.textContent === "+15 min");
  emptyPlus15.click();
  await new Promise((r) => setTimeout(r, 5));
  assert.equal(emptySubmitted.category_id, "");
});

test("remainingTimerSeconds() and isHardTimerComplete() stay synchronized on fractional targetSeconds", () => {
  const t0 = "2026-11-22T14:00:00.000Z";
  const t0Ms = Date.parse(t0);

  assert.equal(remainingTimerSeconds(t0, t0Ms + 599_999, 600.5), 1);
  assert.equal(isHardTimerComplete(t0, t0Ms + 599_999, 600.5), false);

  assert.equal(remainingTimerSeconds(t0, t0Ms + 600_000, 600.5), 0);
  assert.equal(isHardTimerComplete(t0, t0Ms + 600_000, 600.5), true);
});

test("every form control and <label> across all 5 views and all 4 dialog sheets has a programmatic accessible name and zero duplicate IDs", () => {
  const fakeDoc = createMemoryDocument();
  fakeDoc.documentElement.setAttribute("data-theme", "light");

  const pointsPill = el("span", { id: "proto-points-pill", text: "1,480 pts" }, [], fakeDoc);
  const plusBtn = el("button", { id: "open-log-sheet-btn", text: "+" }, [], fakeDoc);
  const navTabs = ["today", "plan", "goals", "family", "me"].map((t) =>
    el("button", { className: "nav-tab", dataset: { tab: t }, text: t }, [], fakeDoc)
  );
  const panels = ["today", "plan", "goals", "family", "me"].map((t) =>
    el("section", { id: `panel-${t}`, hidden: t !== "today" }, [], fakeDoc)
  );

  fakeDoc.body.appendChild(
    el("header", {}, [
      el("p", { id: "proto-greeting" }, [], fakeDoc),
      el("span", { id: "proto-discipline-pill" }, [], fakeDoc),
      el("span", { id: "proto-streak-pill" }, [], fakeDoc),
      pointsPill,
      el("button", { id: "proto-tone-btn", text: "Balanced" }, [], fakeDoc),
      el("button", { id: "proto-theme-btn", text: "Dark" }, [], fakeDoc),
    ], fakeDoc)
  );
  fakeDoc.body.appendChild(
    el("main", {}, [
      el("h1", { id: "page-heading", text: "Sunday, Nov 22" }, [], fakeDoc),
      el("button", { id: "proto-inbox-chip" }, [], fakeDoc),
      ...panels,
    ], fakeDoc)
  );
  fakeDoc.body.appendChild(el("nav", { id: "primary-nav" }, [...navTabs, plusBtn], fakeDoc));
  fakeDoc.body.appendChild(el("dialog", { id: "quick-log-sheet" }, [], fakeDoc));
  fakeDoc.body.appendChild(el("dialog", { id: "action-modal" }, [], fakeDoc));
  fakeDoc.body.appendChild(el("div", { id: "toast-region" }, [], fakeDoc));
  fakeDoc.body.appendChild(el("canvas", { id: "confetti-canvas", hidden: true }, [], fakeDoc));

  const fakeWin = {
    innerWidth: 390,
    innerHeight: 844,
    matchMedia: () => ({ matches: true }),
    addEventListener() {},
  };

  bootPrototype(fakeDoc, fakeWin);
  /* Second bootPrototype call must be a no-op via data-proto-booted="true" */
  assert.equal(fakeDoc.documentElement.getAttribute("data-proto-booted"), "true");
  bootPrototype(fakeDoc, fakeWin);

  /* Hydrate all 5 panels simultaneously in the DOM */
  for (const tabBtn of navTabs) {
    tabBtn.click();
  }
  navTabs[0].click();

  /* Verify single click adds 15 pts rather than 30 pts (proving no double event binding) */
  const plus15Today = panels[0].querySelectorAll("button").find((b) => b.textContent === "+15 min");
  plus15Today.click();
  assert.equal(pointsPill.textContent, "1,495 pts");

  /* Open Quick-Log Sheet (#quick-log-sheet) and Calendar Sheet (#action-modal) simultaneously */
  plusBtn.click();
  openCalendarSheet({ title: "Gym", date: "2026-11-22" }, fakeDoc);

  const checkAccessibilityInRoot = (root, labelContext) => {
    const idNodes = root.querySelectorAll("[id]");
    const seenIds = new Set();
    for (const node of idNodes) {
      const idVal = node.getAttribute("id");
      assert.equal(
        seenIds.has(idVal),
        false,
        `Duplicate id="${idVal}" detected in ${labelContext}`
      );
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
        assert.equal(
          aria,
          linkedLabel,
          `Mismatched aria-label="${aria}" vs <label>="${linkedLabel}" on #${ctrlId}`
        );
      }
    }
    return { controlCount: controls.length, labelCount: labels.length };
  };

  const fullTreeCounts = checkAccessibilityInRoot(fakeDoc.documentElement, "5-views + quick-log + calendar");
  assert.ok(fullTreeCounts.controlCount >= 30, `Expected >= 30 controls, saw ${fullTreeCounts.controlCount}`);
  assert.ok(fullTreeCounts.labelCount >= 12, `Expected >= 12 labels, saw ${fullTreeCounts.labelCount}`);

  /* Also verify Reason sheet (with date picker), Delete-Account dialog, and Family no-household card */
  openReasonSheet({ includeDatePicker: true, defaultToDate: "2026-11-23" }, fakeDoc);
  checkAccessibilityInRoot(fakeDoc.documentElement, "reason-sheet");

  openDeleteAccountDialog({}, fakeDoc);
  checkAccessibilityInRoot(fakeDoc.documentElement, "delete-account-dialog");

  const noHouseholdRoot = el("div", {}, [], fakeDoc);
  renderFamilyView(noHouseholdRoot, { data: { household: null }, state: {}, actions: {}, doc: fakeDoc });
  const nhCounts = checkAccessibilityInRoot(noHouseholdRoot, "family-no-household");
  assert.equal(nhCounts.controlCount, 1);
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
        active_window_start: "07:00",
        active_window_end: "22:00",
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

  /* Toggle Email reminders switch ON and submit settings form */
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

test("renderFamilyView uses real tenant categories from todayData.pace fallback, pre-selects valid suggested_category_id, and disables accept when empty", () => {
  const fakeDoc = createMemoryDocument();
  const root = el("div", {}, [], fakeDoc);
  const decisions = [];

  renderFamilyView(root, {
    data: {
      household: { household_id: "hh_1", name: "Home" },
      role: "admin",
      members: [{ user_id: "u_ana", name: "Ana" }],
      inbox_requests: [
        {
          request_id: "req_match",
          sender_user_id: "u_eri",
          sender_name: "Eri",
          recipient_user_id: "u_ana",
          title: "Fix sink",
          estimated_minutes: 30,
          suggested_category_id: "cat_f6e5d4c3b2",
          suggested_date: "2026-11-22",
          status: "pending",
        },
        {
          request_id: "req_foreign",
          sender_user_id: "u_eri",
          sender_name: "Eri",
          recipient_user_id: "u_ana",
          title: "Review taxes",
          estimated_minutes: 20,
          suggested_category_id: "cat_sender_foreign_id",
          suggested_date: "2026-11-22",
          status: "pending",
        },
      ],
      sent_requests: [],
    },
    state: {
      user: { user_id: "u_ana" },
      meData: { categories: [] },
      planData: null,
      todayData: {
        local_date: "2026-11-22",
        pace: {
          categories: [
            { category_id: "cat_a1b2c3d4e5", name: "Core work", color: "#2F66D0" },
            { category_id: "cat_f6e5d4c3b2", name: "Housekeeping", color: "#E09B2D" },
          ],
        },
      },
    },
    actions: {
      onDecideRequest: (reqId, payload) => decisions.push({ reqId, payload }),
    },
    doc: fakeDoc,
  });

  const acceptBtns = root
    .querySelectorAll("button")
    .filter((b) => b.textContent === "Accept into plan");
  assert.equal(acceptBtns.length, 2);
  acceptBtns[0].click();
  acceptBtns[1].click();

  assert.equal(decisions[0].payload.category_id, "cat_f6e5d4c3b2");
  assert.equal(decisions[1].payload.category_id, "cat_a1b2c3d4e5");

  /* When zero active categories exist, Accept into plan is disabled */
  renderFamilyView(root, {
    data: {
      household: { household_id: "hh_1", name: "Home" },
      role: "member",
      members: [{ user_id: "u_ana", name: "Ana" }],
      inbox_requests: [
        {
          request_id: "req_empty",
          title: "Walk dog",
          status: "pending",
        },
      ],
      sent_requests: [],
    },
    state: { user: { user_id: "u_ana" }, meData: null, planData: null, todayData: null },
    actions: {},
    doc: fakeDoc,
  });
  const disabledAccept = root
    .querySelectorAll("button")
    .find((b) => b.textContent === "Accept into plan");
  assert.equal(disabledAccept.disabled, true);
});

test("resolveUserPrefs prioritizes fresh user settings, and Today/Plan/Goals views honor Iteration 2 contracts", () => {
  /* 1. resolveUserPrefs precedence: st.user overrides stale todayData.user */
  const prefs = resolveUserPrefs({
    todayData: { user: { tone: "balanced", sound_enabled: true, motion_enabled: true } },
    meData: { user: { tone: "supportive", sound_enabled: true, motion_enabled: false } },
    user: { tone: "direct", sound_enabled: false },
  });
  assert.equal(prefs.tone, "direct");
  assert.equal(prefs.sound_enabled, false);
  assert.equal(prefs.motion_enabled, false);

  const fakeDoc = createMemoryDocument();
  const root = el("div", {}, [], fakeDoc);

  /* 2. Today view: category catch_up_step omits activity_id, and week_strip derives weekday letters from slot.date */
  let catchUpLog = null;
  renderTodayView(root, {
    data: {
      local_date: "2026-11-18",
      user: { tone: "balanced" },
      pace: {
        status: "behind",
        deficit_minutes: 30,
        logged_minutes: 90,
        expected_minutes: 120,
        categories: [{ category_id: "cat_house", name: "Housekeeping", color: "#E09B2D", percent: 30 }],
        catch_up_step: {
          category_id: "cat_house",
          category_name: "Housekeeping",
          target_type: "category",
          target_id: "cat_house",
          title: "Housekeeping",
          suggested_minutes: 15,
        },
      },
      activities: [
        {
          activity_id: "act_run",
          title: "Run",
          category_id: "cat_house",
          kind: "duration",
          daily_target: 30,
          consistency_7d: {
            days_met: 4,
            days_due: 7,
            pct: 57,
            /* Trailing 7 days ending Wednesday 2026-11-18 (Thu..Wed -> T, F, S, S, M, T, W) */
            week_strip: [
              { date: "2026-11-12", status: "met" },
              { date: "2026-11-13", status: "met" },
              { date: "2026-11-14", status: "not_due" },
              { date: "2026-11-15", status: "not_due" },
              { date: "2026-11-16", status: "met" },
              { date: "2026-11-17", status: "met" },
              { date: "2026-11-18", status: "pending" },
            ],
          },
        },
      ],
    },
    state: { user: { tone: "direct" } },
    actions: {
      onQuickLog: (p) => {
        catchUpLog = p;
      },
    },
    doc: fakeDoc,
  });

  const catchUpBtn = root
    .querySelectorAll("button")
    .find((b) => b.textContent === "+15 min Housekeeping");
  catchUpBtn.click();
  assert.equal(Object.hasOwn(catchUpLog, "activity_id"), false);
  assert.equal(catchUpLog.category_id, "cat_house");

  const stripLetters = root
    .querySelectorAll(".day-circle__disc")
    .map((n) => n.textContent);
  assert.deepEqual(stripLetters, ["T", "F", "S", "S", "M", "T", "W"]);

  /* 3. Plan view: parseQuickIncrements, scheduled week_tasks card, and null next_week_allocations when empty */
  assert.deepEqual(parseQuickIncrements("10, 25, 500, 0, 25, 45", "duration"), [10, 25, 45]);
  assert.deepEqual(parseQuickIncrements("15, 30", "avoid"), []);
  assert.deepEqual(parseQuickIncrements("", "count"), [1]);

  let savedReview = null;
  let savedActivity = null;
  renderPlanView(root, {
    data: {
      period: "today",
      budget: { tracked_hours_per_day: 10, allocations: [] },
      categories: [{ category_id: "cat_work", name: "Core work", color: "#2F66D0", archived: false }],
      activities: [
        {
          activity_id: "act_focus",
          title: "Deep focus",
          category_id: "cat_work",
          kind: "duration",
          daily_target: 90,
          quick_increments: [25, 50],
        },
      ],
      week_tasks: [
        {
          task_id: "wt_1",
          title: "Prepare sprint demo",
          category_id: "cat_work",
          planned_date: "2026-11-19",
          estimated_minutes: 40,
          status: "todo",
        },
      ],
    },
    state: {},
    actions: {
      onSaveActivity: (p) => {
        savedActivity = p;
      },
      onSaveWeeklyReview: (p) => {
        savedReview = p;
      },
    },
    doc: fakeDoc,
  });

  assert.ok(root.textContent.includes("Scheduled week tasks"));
  assert.ok(root.textContent.includes("Prepare sprint demo"));

  /* Click Edit on existing activity, customize increments to "20, 40", and submit */
  const editBtn = root.querySelectorAll("button").find((b) => b.textContent === "Edit");
  editBtn.click();
  const incInput = root.querySelector("#plan-activity-increments");
  assert.equal(incInput.value, "25, 50");
  incInput.value = "20, 40";
  const planForms = root.querySelectorAll("form");
  planForms[1].dispatchEvent({ type: "submit" });
  assert.equal(savedActivity.activity_id, "act_focus");
  assert.deepEqual(savedActivity.quick_increments, [20, 40]);

  planForms[2].dispatchEvent({ type: "submit" });
  assert.equal(savedReview.next_week_allocations, null);

  /* 4. Goals view: empty todayData.activities falls back to planData.activities */
  renderGoalsView(root, {
    data: { goals: [] },
    state: {
      todayData: { local_date: "2026-11-22", activities: [] },
      planData: {
        activities: [
          { activity_id: "act_weekday", title: "Weekday Gym", kind: "duration", archived: false },
          { activity_id: "act_old", title: "Archived Stretch", kind: "duration", archived: true },
        ],
      },
    },
    actions: {},
    doc: fakeDoc,
  });
  assert.ok(root.textContent.includes("Weekday Gym"));
  assert.ok(!root.textContent.includes("Archived Stretch"));
});

