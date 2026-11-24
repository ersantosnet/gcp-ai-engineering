/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* 5-Tab Client Router, Single-<h1> Title Synchronizer & Top-Bar Pill Updater */

import { clearChildren, el, renderNavIcon } from "./ui/dom.js";
import { formatDisplayDate, formatPoints } from "./ui/format.js";

export const TAB_IDS = ["today", "plan", "goals", "family", "me"];

const TAB_TITLES = {
  signin: "Sign in to Stride",
  today: "Today",
  plan: "Master Plan",
  goals: "Goals & Results",
  family: "Family & Inbox",
  me: "Me & Discipline",
  help: "Help & 30s Video Guide",
};

export function hydrateNavIcons(doc = globalThis.document) {
  if (!doc) {
    return;
  }
  const nav = doc.getElementById("primary-nav");
  if (!nav) {
    return;
  }
  const buttons = nav.querySelectorAll("[data-tab]");
  for (const btn of buttons) {
    const tab = btn.getAttribute("data-tab");
    if (!tab || btn.querySelector("svg")) {
      continue;
    }
    const icon = renderNavIcon(tab, doc);
    if (btn.firstChild) {
      const existing = [...btn.childNodes];
      btn.replaceChildren(icon, ...existing);
    } else {
      btn.appendChild(icon);
    }
  }
}

export function syncShellChrome(state, { onNavigate = () => {} } = {}, doc = globalThis.document) {
  if (!doc) {
    return;
  }
  const nav = doc.getElementById("primary-nav");
  const greeting = doc.getElementById("topbar-greeting");
  const disciplinePill = doc.getElementById("topbar-discipline-pill");
  const streakPill = doc.getElementById("topbar-streak-pill");
  const pointsPill = doc.getElementById("topbar-points-pill");
  const outboxPill = doc.getElementById("outbox-status-pill");
  const pageTitle = doc.getElementById("app-page-title");
  const titleActions = doc.getElementById("page-title-actions");
  const familyBadge = doc.getElementById("nav-family-badge");

  if (!state.authenticated) {
    if (nav) nav.setAttribute("hidden", "");
    if (greeting) greeting.textContent = "Stride";
    if (disciplinePill) disciplinePill.setAttribute("hidden", "");
    if (streakPill) streakPill.setAttribute("hidden", "");
    if (pointsPill) pointsPill.setAttribute("hidden", "");
    if (outboxPill) outboxPill.setAttribute("hidden", "");
    if (pageTitle) {
      pageTitle.textContent =
        state.activeTab === "help" ? TAB_TITLES.help : TAB_TITLES.signin;
    }
    if (titleActions) clearChildren(titleActions);
    return;
  }

  if (nav) {
    nav.removeAttribute("hidden");
    const buttons = nav.querySelectorAll("[data-tab]");
    for (const btn of buttons) {
      const isCurrent =
        state.activeTab !== "help" && btn.getAttribute("data-tab") === state.activeTab;
      btn.classList.toggle("is-active", isCurrent);
      if (isCurrent) {
        btn.setAttribute("aria-current", "page");
      } else {
        btn.removeAttribute("aria-current");
      }
    }
  }

  const today = state.todayData;
  const me = state.meData;
  const userName = today?.user?.name || state.user?.name || me?.user?.name || "Member";

  if (greeting) {
    greeting.textContent = `Hi, ${userName}`;
  }

  const score = today?.discipline_score ?? me?.discipline_score;
  if (disciplinePill) {
    if (typeof score === "number") {
      disciplinePill.textContent = `Score ${score} / 100`;
      disciplinePill.removeAttribute("hidden");
    } else {
      disciplinePill.setAttribute("hidden", "");
    }
  }

  const streakDays = today?.streak_days;
  if (streakPill) {
    if (typeof streakDays === "number") {
      streakPill.textContent = `Streak ${streakDays}d`;
      streakPill.removeAttribute("hidden");
    } else {
      streakPill.setAttribute("hidden", "");
    }
  }

  const totalPoints = today?.total_points ?? me?.total_points;
  if (pointsPill) {
    if (typeof totalPoints === "number") {
      pointsPill.textContent = formatPoints(totalPoints);
      pointsPill.removeAttribute("hidden");
    } else {
      pointsPill.setAttribute("hidden", "");
    }
  }

  if (outboxPill) {
    if (state.offlineQueueCount > 0) {
      outboxPill.textContent = `${state.offlineQueueCount} queued offline`;
      outboxPill.removeAttribute("hidden");
    } else {
      outboxPill.setAttribute("hidden", "");
    }
  }

  const inboxCount =
    today?.inbox_pending_count ??
    (Array.isArray(state.familyData?.inbox_requests)
      ? state.familyData.inbox_requests.filter((r) => r.status === "pending").length
      : 0);

  if (familyBadge) {
    if (inboxCount > 0) {
      familyBadge.textContent = String(inboxCount);
      familyBadge.removeAttribute("hidden");
    } else {
      familyBadge.setAttribute("hidden", "");
    }
  }

  if (pageTitle) {
    if (state.activeTab === "today" && today?.local_date) {
      pageTitle.textContent = formatDisplayDate(today.local_date);
    } else {
      pageTitle.textContent = TAB_TITLES[state.activeTab] || "Stride";
    }
  }

  if (titleActions) {
    clearChildren(titleActions);
    if (state.activeTab === "today" && inboxCount > 0) {
      titleActions.appendChild(
        el(
          "button",
          {
            type: "button",
            className: "pill-chip tabular-nums",
            text: inboxCount === 1 ? "1 family request" : `${inboxCount} family requests`,
            on: { click: () => onNavigate("family") },
          },
          [],
          doc
        )
      );
    }
  }
}

export function createRouter({
  store,
  renderTab,
  doc = globalThis.document,
} = {}) {
  hydrateNavIcons(doc);

  async function navigate(tabId, { focusHeading = false, articleId = null } = {}) {
    const target =
      tabId === "help" ? "help" : TAB_IDS.includes(tabId) ? tabId : "today";
    const prev =
      store && typeof store.getState === "function" ? store.getState() || {} : {};
    const normalizedArticleId =
      typeof articleId === "string" && articleId.trim().length > 0
        ? articleId.trim()
        : null;

    if (target === "help") {
      const priorTab =
        prev.activeTab !== "help" && TAB_IDS.includes(prev.activeTab)
          ? prev.activeTab
          : TAB_IDS.includes(prev.previousTab)
            ? prev.previousTab
            : "today";
      store.setState({
        activeTab: "help",
        previousTab: priorTab,
        activeHelpArticleId: normalizedArticleId,
      });
    } else {
      store.setState({
        activeTab: target,
        activeHelpArticleId: null,
      });
    }

    if (typeof renderTab === "function") {
      await renderTab(target);
    }
    if (focusHeading && doc) {
      const heading = doc.getElementById("app-page-title");
      if (heading) {
        heading.setAttribute("tabindex", "-1");
        heading.focus();
      }
    }
  }

  if (doc) {
    const nav = doc.getElementById("primary-nav");
    if (nav) {
      const buttons = nav.querySelectorAll("[data-tab]");
      for (const btn of buttons) {
        btn.addEventListener("click", () => {
          const tab = btn.getAttribute("data-tab");
          if (tab) {
            navigate(tab, { focusHeading: true });
          }
        });
      }
    }
  }

  return {
    navigate,
  };
}
