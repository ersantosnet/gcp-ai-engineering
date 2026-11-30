/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Pure In-Memory Reactive Store (CSRF token and runtime state live strictly in closure memory) */

function defaultState() {
  return {
    authenticated: false,
    csrfToken: null,
    session: null,
    localDevAuth: false,
    personas: [],
    user: null,
    theme: "light",
    motion: true,
    activeTab: "today",
    previousTab: "today",
    activeHelpArticleId: null,
    selectedGoalId: null,
    checkinsPeriod: "this_week",
    outboxCount: 0,
    offlineQueueCount: 0,
    activeActivityTimers: {},
    today: null,
    todayData: null,
    goals: null,
    goalsData: null,
    goalDetail: null,
    blueprints: null,
    checkins: null,
    checkinsData: null,
    family: null,
    familyData: null,
    me: null,
    meData: null,
  };
}

export function createStore(initialPatch = {}) {
  let state = {
    ...defaultState(),
    ...(initialPatch && typeof initialPatch === "object" ? initialPatch : {}),
  };
  const listeners = new Set();

  function notify() {
    for (const fn of [...listeners]) {
      fn(state);
    }
  }

  function getState() {
    return state;
  }

  function setState(patch) {
    const updates = typeof patch === "function" ? patch(state) : patch;
    if (!updates || typeof updates !== "object") {
      return state;
    }
    const synced = { ...updates };
    if ("checkins" in updates && !("checkinsData" in updates)) {
      synced.checkinsData = updates.checkins;
    } else if ("checkinsData" in updates && !("checkins" in updates)) {
      synced.checkins = updates.checkinsData;
    }
    if ("today" in updates && !("todayData" in updates)) {
      synced.todayData = updates.today;
    } else if ("todayData" in updates && !("today" in updates)) {
      synced.today = updates.todayData;
    }
    if ("goals" in updates && !("goalsData" in updates)) {
      synced.goalsData = updates.goals;
    } else if ("goalsData" in updates && !("goals" in updates)) {
      synced.goals = updates.goalsData;
    }
    if ("family" in updates && !("familyData" in updates)) {
      synced.familyData = updates.family;
    } else if ("familyData" in updates && !("family" in updates)) {
      synced.family = updates.familyData;
    }
    if ("me" in updates && !("meData" in updates)) {
      synced.meData = updates.me;
    } else if ("meData" in updates && !("me" in updates)) {
      synced.me = updates.meData;
    }
    if ("outboxCount" in updates && !("offlineQueueCount" in updates)) {
      synced.offlineQueueCount = updates.outboxCount;
    } else if ("offlineQueueCount" in updates && !("outboxCount" in updates)) {
      synced.outboxCount = updates.offlineQueueCount;
    }
    state = { ...state, ...synced };
    notify();
    return state;
  }

  function subscribe(fn) {
    if (typeof fn !== "function") {
      return () => {};
    }
    listeners.add(fn);
    return () => {
      listeners.delete(fn);
    };
  }

  function resetAuthState() {
    const keepDevAuth = state.localDevAuth;
    const keepPersonas = state.personas;
    const keepOffline = state.offlineQueueCount;
    state = {
      ...defaultState(),
      localDevAuth: keepDevAuth,
      personas: keepPersonas,
      offlineQueueCount: keepOffline,
      outboxCount: keepOffline,
    };
    notify();
    return state;
  }

  return {
    getState,
    setState,
    subscribe,
    resetAuthState,
  };
}

export function resolveEffectiveTheme(theme, win = globalThis.window) {
  if (theme === "dark") {
    return "dark";
  }
  if (theme === "system" && win && typeof win.matchMedia === "function") {
    return win.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }
  return "light";
}

export function applyTheme(
  theme = "light",
  doc = globalThis.document,
  win = globalThis.window
) {
  if (!doc || !doc.documentElement) {
    return "light";
  }
  const normalized = ["light", "dark", "system"].includes(theme) ? theme : "light";
  doc.documentElement.setAttribute("data-theme", normalized);
  const effective = resolveEffectiveTheme(normalized, win);

  const metaTheme = doc.getElementById("meta-theme-color");
  if (metaTheme) {
    metaTheme.setAttribute("content", effective === "dark" ? "#121316" : "#F7F6F2");
  }

  for (const btnId of ["theme-toggle-btn"]) {
    const btn = doc.getElementById(btnId);
    if (btn) {
      btn.setAttribute("aria-pressed", effective === "dark" ? "true" : "false");
      btn.setAttribute(
        "aria-label",
        effective === "dark" ? "Switch to light theme" : "Switch to dark theme"
      );
      btn.textContent = effective === "dark" ? "Light" : "Dark";
    }
  }
  return effective;
}

export function applyMotionPreference(motionEnabled = true, doc = globalThis.document) {
  if (!doc || !doc.documentElement) {
    return;
  }
  doc.documentElement.setAttribute(
    "data-motion",
    motionEnabled === false ? "off" : "on"
  );
}

export const appStore = createStore();
