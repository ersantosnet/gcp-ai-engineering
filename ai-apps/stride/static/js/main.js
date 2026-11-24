/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Stride Live PWA Entrypoint (main.js): Auth Hydration, Service Worker, Offline Outbox Sync & 5-Tab Views */

import { createApiClient } from "./api.js";
import { createOutbox } from "./outbox.js";
import { TAB_IDS, createRouter, syncShellChrome } from "./router.js";
import { appStore, applyMotionPreference, applyTheme, resolveEffectiveTheme } from "./store.js";
import { setSafeAttr } from "./ui/dom.js";
import { celebrate } from "./ui/celebrate.js";
import { formatLogPraise } from "./ui/format.js";
import {
  closeActiveSheet,
  openCalendarSheet,
  openDeleteAccountDialog,
  openQuickLogSheet,
  openReasonSheet,
} from "./ui/sheet.js";
import { showToast } from "./ui/toast.js";
import { closeActiveHelpPopover } from "./ui/tooltip.js";
import { renderFamilyView } from "./views/family.js";
import { renderGoalsView } from "./views/goals.js";
import { renderHelpView } from "./views/help.js";
import { renderMeView } from "./views/me.js";
import { renderPlanView } from "./views/plan.js";
import { renderSignInView } from "./views/signin.js";
import { renderTodayView } from "./views/today.js";

function urlBase64ToUint8Array(base64String) {
  const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
  const rawData = globalThis.atob(base64);
  const outputArray = new Uint8Array(rawData.length);
  for (let i = 0; i < rawData.length; i += 1) {
    outputArray[i] = rawData.charCodeAt(i);
  }
  return outputArray;
}

export function resolveUserPrefs(st = {}) {
  if (!st || typeof st !== "object") {
    return {};
  }
  return {
    ...(st.todayData?.user || {}),
    ...(st.meData?.user || {}),
    ...(st.user || {}),
  };
}

export async function bootStrideApp(
  doc = globalThis.document,
  win = globalThis.window
) {
  if (!doc || !win) {
    return;
  }
  if (doc.documentElement?.getAttribute("data-stride-booted") === "true") {
    return;
  }
  doc.documentElement?.setAttribute("data-stride-booted", "true");

  const outbox = createOutbox();
  const viewRoot = doc.getElementById("view-root");

  const api = createApiClient({
    store: appStore,
    outbox,
    onUnauthorized: () => {
      renderCurrentScreen();
      showToast({ message: "Session expired. Please sign in.", kind: "warning" }, doc);
    },
  });

  function currentUserPrefs() {
    return resolveUserPrefs(appStore.getState());
  }

  function handleActionError(err) {
    const msg = err && err.message ? err.message : "Action could not be completed.";
    showToast({ message: msg, kind: "error" }, doc);
  }

  async function refreshTabData(tabId) {
    const st = appStore.getState();
    if (!st.authenticated) {
      return;
    }
    try {
      if (tabId === "today") {
        const todayData = await api.getToday();
        const cur = appStore.getState();
        const patch = { todayData };
        if (todayData?.user) {
          patch.user = { ...(cur.user || {}), ...todayData.user };
          applyTheme(patch.user.theme || "light", doc, win);
          applyMotionPreference(patch.user.motion_enabled !== false, doc);
        }
        appStore.setState(patch);
      } else if (tabId === "plan") {
        const planData = await api.getPlan(st.selectedPlanPeriod || "today");
        appStore.setState({ planData });
      } else if (tabId === "goals") {
        const needsActivities =
          !st.planData?.activities?.length && !st.todayData?.activities?.length;
        const [goalsData, auxPlanOrToday] = await Promise.all([
          api.getGoals(),
          needsActivities
            ? api
                .getPlan(st.selectedPlanPeriod || "today")
                .then((d) => ({ kind: "plan", data: d }))
                .catch(() =>
                  !st.todayData
                    ? api
                        .getToday()
                        .then((d) => ({ kind: "today", data: d }))
                        .catch(() => null)
                    : null
                )
            : Promise.resolve(null),
        ]);
        const patch = { goalsData };
        if (auxPlanOrToday?.kind === "plan" && auxPlanOrToday.data) {
          patch.planData = auxPlanOrToday.data;
        } else if (auxPlanOrToday?.kind === "today" && auxPlanOrToday.data) {
          patch.todayData = auxPlanOrToday.data;
        }
        appStore.setState(patch);
      } else if (tabId === "family") {
        const needsCategories =
          !st.meData?.categories?.length && !st.planData?.categories?.length;
        const [familyData, meData] = await Promise.all([
          api.getFamily(),
          needsCategories ? api.getMe().catch(() => null) : Promise.resolve(null),
        ]);
        const cur = appStore.getState();
        const patch = { familyData };
        if (meData) {
          patch.meData = meData;
          if (meData.user) {
            patch.user = { ...(meData.user || {}), ...(cur.user || {}) };
          }
        }
        if (cur.todayData && Array.isArray(familyData?.inbox_requests)) {
          const pendingCount = familyData.inbox_requests.filter(
            (r) => r.status === "pending"
          ).length;
          patch.todayData = { ...cur.todayData, inbox_pending_count: pendingCount };
        }
        appStore.setState(patch);
      } else if (tabId === "me") {
        const meData = await api.getMe();
        const cur = appStore.getState();
        const patch = { meData };
        if (meData?.user) {
          patch.user = { ...(cur.user || {}), ...meData.user };
          if (cur.todayData) {
            patch.todayData = {
              ...cur.todayData,
              user: { ...(cur.todayData.user || {}), ...meData.user },
            };
          }
        }
        appStore.setState(patch);
      }
    } catch (err) {
      handleActionError(err);
    }
  }

  let router = null;

  const actions = {
    onDevLogin: async ({ user_id, name }) => {
      try {
        const res = await api.devLogin({ user_id, name });
        appStore.setState({
          authenticated: Boolean(res.authenticated),
          user: res.user || null,
          csrfToken: res.csrf_token || null,
          activeTab: "today",
          previousTab: "today",
          activeHelpArticleId: null,
          activeActivityTimers: {},
          todayData: null,
          planData: null,
          goalsData: null,
          goalDetail: null,
          familyData: null,
          meData: null,
        });
        if (res.user) {
          applyTheme(res.user.theme || "light", doc, win);
          applyMotionPreference(res.user.motion_enabled !== false, doc);
        }
        await api.syncQueueCount();
        await api.flushOfflineOutbox();
        await refreshTabData("today");
        renderCurrentScreen();
      } catch (err) {
        handleActionError(err);
      }
    },

    onQuickLog: async (payload) => {
      try {
        const title = payload.title || "Activity";
        const wirePayload = { ...payload };
        delete wirePayload.title;
        const res = await api.submitLog(wirePayload);

        if (res.queued_offline) {
          showToast(
            {
              message: `Offline: queued ${title} for automatic replay on reconnect.`,
              kind: "warning",
            },
            doc
          );
          renderCurrentScreen();
          return;
        }

        const prefs = currentUserPrefs();
        celebrate({ userPrefs: prefs, outcome: wirePayload.outcome }, doc, win);

        const praise =
          res.praise_message ||
          formatLogPraise(
            {
              title,
              minutes: wirePayload.minutes,
              outcome: wirePayload.outcome,
              points_awarded: res.points_awarded,
              total_points: res.total_points,
            },
            prefs.tone || "balanced"
          );

        const entryId = res.entry?.entry_id;
        const iv = res.identity_vote || null;
        const nsa = res.next_stacked_activity || null;
        const badgeText = iv
          ? `Vote #${iv.votes_total}${iv.identity_statement ? " \u00B7 " + iv.identity_statement : ""}`
          : null;

        showToast(
          {
            message: praise,
            kind: wirePayload.outcome === "slip" ? "warning" : "success",
            badgeText,
            actionLabel: entryId ? "Undo" : null,
            onAction: entryId
              ? async () => {
                  try {
                    await api.undoLog(entryId);
                    showToast({ message: "Entry undone and totals restored.", kind: "info" }, doc);
                    await refreshTabData("today");
                    if (appStore.getState().activeTab !== "today") {
                      await refreshTabData(appStore.getState().activeTab);
                    }
                    renderCurrentScreen();
                  } catch (undoErr) {
                    handleActionError(undoErr);
                  }
                }
              : null,
            secondaryActionLabel: nsa ? `Next: ${nsa.title}` : null,
            onSecondaryAction: nsa
              ? async () => {
                  const nextKind = nsa.kind || "duration";
                  if (nextKind === "avoid") {
                    await actions.onQuickLog({
                      activity_id: nsa.activity_id,
                      category_id: nsa.category_id,
                      minutes: 0,
                      outcome: "kept",
                      local_date: wirePayload.local_date,
                      source: "habit_stack",
                      title: nsa.title,
                    });
                  } else if (nextKind === "count" || nextKind === "yes_no") {
                    await actions.onQuickLog({
                      activity_id: nsa.activity_id,
                      category_id: nsa.category_id,
                      minutes: 0,
                      count_value: 1,
                      outcome: "done",
                      local_date: wirePayload.local_date,
                      source: "habit_stack",
                      title: nsa.title,
                    });
                  } else {
                    await actions.onQuickLog({
                      activity_id: nsa.activity_id,
                      category_id: nsa.category_id,
                      minutes: Math.max(1, Number(nsa.suggested_minutes) || 15),
                      outcome: "logged",
                      local_date: wirePayload.local_date,
                      source: "habit_stack",
                      title: nsa.title,
                    });
                  }
                }
              : null,
          },
          doc
        );

        await refreshTabData("today");
        if (appStore.getState().activeTab !== "today") {
          await refreshTabData(appStore.getState().activeTab);
        }
        renderCurrentScreen();
      } catch (err) {
        handleActionError(err);
      }
    },

    onStartActivityTimer: (activityId) => {
      const st = appStore.getState();
      appStore.setState({
        activeActivityTimers: {
          ...st.activeActivityTimers,
          [activityId]: new Date().toISOString(),
        },
      });
      showToast({ message: "Timestamp timer started (safe across background sleep).", kind: "info" }, doc);
      renderCurrentScreen();
    },

    onStopActivityTimer: async (act, startedAtIso, minutes, localDate) => {
      const st = appStore.getState();
      const nextTimers = { ...st.activeActivityTimers };
      delete nextTimers[act.activity_id];
      appStore.setState({ activeActivityTimers: nextTimers });

      await actions.onQuickLog({
        activity_id: act.activity_id,
        category_id: act.category_id,
        minutes,
        outcome: "logged",
        local_date: localDate,
        started_at: startedAtIso,
        source: "timer",
        title: act.title,
      });
    },

    onHardTimer: async (taskId, action) => {
      try {
        const res = await api.hardTimer(taskId, { action });
        if (action === "start") {
          showToast({ message: "10-minute focus sprint started.", kind: "info" }, doc);
        } else {
          if (res.timer_completed) {
            celebrate({ userPrefs: currentUserPrefs() }, doc, win);
            showToast(
              {
                message: `10-minute sprint complete (+${res.points_awarded || 0} pts)!`,
                kind: "success",
              },
              doc
            );
          } else {
            showToast(
              {
                message: `Elapsed ${Math.round(res.elapsed_seconds || 0)}s — reach 10:00 for sprint bonus.`,
                kind: "warning",
              },
              doc
            );
          }
        }
        await refreshTabData("today");
        renderCurrentScreen();
      } catch (err) {
        handleActionError(err);
      }
    },

    onCreateTask: async (payload) => {
      try {
        await api.createTask(payload);
        showToast({ message: "Task added to your plan.", kind: "success" }, doc);
        await refreshTabData("today");
        renderCurrentScreen();
      } catch (err) {
        handleActionError(err);
      }
    },

    onCompleteTask: async (taskId, { actual_minutes, title } = {}) => {
      try {
        const res = await api.completeTask(taskId, { actual_minutes });
        const prefs = currentUserPrefs();
        celebrate({ userPrefs: prefs }, doc, win);
        showToast(
          {
            message:
              res.praise_message ||
              `Completed ${title || "task"} (+${res.points_awarded || 10} pts).`,
            kind: "success",
          },
          doc
        );
        await refreshTabData("today");
        renderCurrentScreen();
      } catch (err) {
        handleActionError(err);
      }
    },

    onPromptPostponeTask: (task, defaultToDate, triggerEl) => {
      openReasonSheet(
        {
          heading: `Postpone: ${task.title}`,
          subtitle: "Select a reason so postpone patterns stay visible in your breakdown.",
          includeDatePicker: true,
          defaultToDate,
          triggerEl,
          onSelectReason: async ({ reason_code, to_date }) => {
            try {
              await api.postponeTask(task.task_id, { to_date, reason_code });
              showToast({ message: `Moved to ${to_date}.`, kind: "info" }, doc);
              await refreshTabData("today");
              renderCurrentScreen();
            } catch (err) {
              handleActionError(err);
            }
          },
        },
        doc
      );
    },

    onOpenCalendar: ({ title, date, startHhmm = "09:00", minutes, taskId, activityId, triggerEl }) => {
      openCalendarSheet(
        {
          title,
          date,
          startHhmm,
          minutes,
          taskId,
          activityId,
          triggerEl,
          fetchCalendarLink: (params) => api.getCalendarLink(params),
        },
        doc
      );
    },

    onSelectPeriod: async (period) => {
      appStore.setState({ selectedPlanPeriod: period });
      await refreshTabData("plan");
      renderCurrentScreen();
    },

    onSaveBudget: async (payload) => {
      try {
        await api.saveBudget(payload);
        showToast({ message: "Daily 100% time budget saved.", kind: "success" }, doc);
        await refreshTabData("plan");
        renderCurrentScreen();
      } catch (err) {
        handleActionError(err);
      }
    },

    onSaveActivity: async (payload) => {
      try {
        await api.saveActivity(payload);
        showToast({ message: "Activity saved.", kind: "success" }, doc);
        await refreshTabData("plan");
        renderCurrentScreen();
      } catch (err) {
        handleActionError(err);
      }
    },

    onSaveWeeklyReview: async (payload) => {
      try {
        await api.saveWeeklyReview(payload);
        celebrate({ userPrefs: currentUserPrefs() }, doc, win);
        showToast({ message: "Weekly review saved and next week pre-filled.", kind: "success" }, doc);
        await refreshTabData("plan");
        renderCurrentScreen();
      } catch (err) {
        handleActionError(err);
      }
    },

    onSaveGoal: async (payload) => {
      try {
        await api.saveGoal(payload);
        showToast({ message: "Goal created.", kind: "success" }, doc);
        await refreshTabData("goals");
        renderCurrentScreen();
      } catch (err) {
        handleActionError(err);
      }
    },

    onCreateMetric: async (goalId, payload) => {
      try {
        await api.createMetric(goalId, payload);
        showToast({ message: "Metric attached to goal.", kind: "success" }, doc);
        await refreshTabData("goals");
        renderCurrentScreen();
      } catch (err) {
        handleActionError(err);
      }
    },

    onLogMeasurement: async (metricId, payload) => {
      try {
        const res = await api.logMeasurement(metricId, payload);
        celebrate({ userPrefs: currentUserPrefs() }, doc, win);
        showToast(
          { message: `Measurement recorded (${res.progress_pct ?? 0}% toward target).`, kind: "success" },
          doc
        );
        await refreshTabData(appStore.getState().activeTab);
        renderCurrentScreen();
      } catch (err) {
        handleActionError(err);
      }
    },

    onCreateHousehold: async (payload) => {
      try {
        await api.createHousehold(payload);
        showToast({ message: "Household created.", kind: "success" }, doc);
        await refreshTabData("family");
        renderCurrentScreen();
      } catch (err) {
        handleActionError(err);
      }
    },

    onInviteMember: async (payload) => {
      try {
        await api.inviteMember(payload);
        showToast({ message: "Household invitation recorded.", kind: "success" }, doc);
        await refreshTabData("family");
        renderCurrentScreen();
      } catch (err) {
        handleActionError(err);
      }
    },

    onSendRequest: async (payload) => {
      try {
        await api.sendTaskRequest(payload);
        showToast({ message: "Task request sent.", kind: "success" }, doc);
        await refreshTabData("family");
        renderCurrentScreen();
      } catch (err) {
        handleActionError(err);
      }
    },

    onDecideRequest: async (requestId, payload) => {
      try {
        await api.decideTaskRequest(requestId, payload);
        showToast({ message: `Request ${payload.decision.replace("_", "-")}.`, kind: "success" }, doc);
        await refreshTabData("family");
        renderCurrentScreen();
      } catch (err) {
        handleActionError(err);
      }
    },

    onPromptDeclineRequest: (requestId, title, triggerEl) => {
      openReasonSheet(
        {
          heading: `Decline: ${title}`,
          subtitle: "Choose a decline reason.",
          includeDatePicker: false,
          triggerEl,
          onSelectReason: async ({ reason_code }) => {
            await actions.onDecideRequest(requestId, {
              decision: "decline",
              decline_reason: reason_code,
            });
          },
        },
        doc
      );
    },

    onSendCheer: async ({
      recipient_user_id,
      cheer_code = "consistency",
      recipient_name = "",
    }) => {
      try {
        const res = await api.sendCheer({ recipient_user_id, cheer_code });
        const targetName =
          recipient_name || res?.cheer?.recipient_display_name || "household member";
        showToast(
          {
            message: res?.deduplicated
              ? `Already cheered ${targetName} today.`
              : `Cheer sent to ${targetName}!`,
            kind: "success",
          },
          doc
        );
        await refreshTabData("family");
        if (appStore.getState().todayData) {
          await refreshTabData("today");
        }
        renderCurrentScreen();
      } catch (err) {
        handleActionError(err);
      }
    },

    onSaveSettings: async (payload) => {
      try {
        const res = await api.saveSettings(payload);
        const prev = appStore.getState();
        const { sharing: payloadSharing, ...userFields } = payload || {};
        const nextUser = {
          ...(prev.todayData?.user || {}),
          ...(prev.meData?.user || {}),
          ...(prev.user || {}),
          ...userFields,
          ...(res?.user || {}),
        };
        const patch = { user: nextUser };
        if (prev.todayData) {
          patch.todayData = {
            ...prev.todayData,
            user: { ...(prev.todayData.user || {}), ...nextUser },
          };
        }
        if (prev.meData) {
          patch.meData = {
            ...prev.meData,
            user: { ...(prev.meData.user || {}), ...nextUser },
            sharing: res?.sharing || payloadSharing || prev.meData.sharing,
          };
        }
        appStore.setState(patch);
        applyTheme(nextUser.theme || "light", doc, win);
        applyMotionPreference(nextUser.motion_enabled !== false, doc);
        showToast({ message: "Preferences and privacy settings saved.", kind: "success" }, doc);
        await refreshTabData("me");
        renderCurrentScreen();
      } catch (err) {
        handleActionError(err);
      }
    },

    onSaveCategory: async (payload) => {
      try {
        await api.saveCategory(payload);
        showToast({ message: "Category saved.", kind: "success" }, doc);
        await refreshTabData("me");
        renderCurrentScreen();
      } catch (err) {
        handleActionError(err);
      }
    },

    onEnablePush: async () => {
      try {
        if (!win.navigator || !("serviceWorker" in win.navigator) || !("PushManager" in win)) {
          showToast(
            { message: "Web Push requires an installed Home Screen PWA on HTTPS.", kind: "warning" },
            doc
          );
          return;
        }
        const perm = await win.Notification.requestPermission();
        if (perm !== "granted") {
          showToast({ message: "Notification permission was not granted.", kind: "warning" }, doc);
          return;
        }
        const reg = await win.navigator.serviceWorker.ready;
        const vapidMeta = doc.querySelector('meta[name="vapid-public-key"]');
        const subOpts = { userVisibleOnly: true };
        if (vapidMeta && vapidMeta.getAttribute("content")) {
          subOpts.applicationServerKey = urlBase64ToUint8Array(
            vapidMeta.getAttribute("content")
          );
        }
        const sub = await reg.pushManager.subscribe(subOpts);
        const json = sub.toJSON();
        await api.savePushSubscription({
          endpoint: json.endpoint,
          keys: {
            p256dh: json.keys?.p256dh || "",
            auth: json.keys?.auth || "",
          },
        });
        showToast({ message: "Web Push reminders enabled.", kind: "success" }, doc);
      } catch (err) {
        handleActionError(err);
      }
    },

    onExportData: async () => {
      try {
        const bundle = await api.exportUserData();
        const blob = new Blob([JSON.stringify(bundle, null, 2)], {
          type: "application/json",
        });
        const blobUrl = win.URL.createObjectURL(blob);
        const link = doc.createElement("a");
        const dateTag = appStore.getState().todayData?.local_date || "export";
        setSafeAttr(link, "href", blobUrl);
        setSafeAttr(link, "download", `stride-export-${dateTag}.json`);
        doc.body.appendChild(link);
        link.click();
        link.remove();
        win.URL.revokeObjectURL(blobUrl);
        showToast({ message: "Exported your full JSON data bundle.", kind: "success" }, doc);
      } catch (err) {
        handleActionError(err);
      }
    },

    onLogout: async () => {
      try {
        await api.logout();
        showToast({ message: "Signed out cleanly.", kind: "info" }, doc);
        renderCurrentScreen();
      } catch (err) {
        handleActionError(err);
      }
    },

    onPromptDeleteAccount: (triggerEl) => {
      openDeleteAccountDialog(
        {
          triggerEl,
          onDeleteConfirmed: async (typed) => {
            try {
              await api.deleteAccount(typed);
              showToast({ message: "Your account and data have been deleted.", kind: "info" }, doc);
              renderCurrentScreen();
            } catch (err) {
              handleActionError(err);
            }
          },
        },
        doc
      );
    },

    onOpenHelp: async (articleId = null) => {
      closeActiveHelpPopover(doc, { restoreFocus: false });
      closeActiveSheet(doc);
      if (router) {
        await router.navigate("help", {
          focusHeading: true,
          articleId: typeof articleId === "string" && articleId ? articleId : null,
        });
      }
    },

    onCloseHelp: async () => {
      closeActiveHelpPopover(doc, { restoreFocus: false });
      const rawPrev = appStore.getState().previousTab;
      const targetTab = TAB_IDS.includes(rawPrev) ? rawPrev : "today";
      if (router) {
        await router.navigate(targetTab, { focusHeading: true });
      }
    },

    onBack: async () => {
      await actions.onCloseHelp();
    },
  };

  function renderCurrentScreen() {
    const st = appStore.getState();
    closeActiveHelpPopover(doc, { restoreFocus: false });
    if (st.activeTab !== "help") {
      const mediaEl = doc?.getElementById?.("stride-help-video") || null;
      if (mediaEl && typeof mediaEl.pause === "function") {
        try {
          mediaEl.pause();
        } catch (_err) {
          /* Ignore media pause errors in synthetic DOMs */
        }
      }
    }
    syncShellChrome(
      st,
      { onNavigate: (tab) => router && router.navigate(tab, { focusHeading: true }) },
      doc
    );

    if (st.activeTab === "help") {
      renderHelpView(viewRoot, {
        articleId: st.activeHelpArticleId,
        activeArticleId: st.activeHelpArticleId,
        previousTab: TAB_IDS.includes(st.previousTab) ? st.previousTab : "today",
        onBack: () => actions.onCloseHelp(),
        state: st,
        actions,
        doc,
      });
      return;
    }

    if (!st.authenticated) {
      renderSignInView(viewRoot, { state: st, actions, doc });
      return;
    }

    if (st.activeTab === "today") {
      renderTodayView(viewRoot, {
        data: st.todayData,
        state: st,
        onOpenHelp: actions.onOpenHelp,
        actions,
        doc,
      });
    } else if (st.activeTab === "plan") {
      renderPlanView(viewRoot, {
        data: st.planData,
        state: st,
        onOpenHelp: actions.onOpenHelp,
        actions,
        doc,
      });
    } else if (st.activeTab === "goals") {
      renderGoalsView(viewRoot, {
        data: st.goalsData,
        state: st,
        onOpenHelp: actions.onOpenHelp,
        actions,
        doc,
      });
    } else if (st.activeTab === "family") {
      renderFamilyView(viewRoot, {
        data: st.familyData,
        state: st,
        onOpenHelp: actions.onOpenHelp,
        actions,
        doc,
      });
    } else if (st.activeTab === "me") {
      renderMeView(viewRoot, {
        data: st.meData,
        state: st,
        onOpenHelp: actions.onOpenHelp,
        actions,
        doc,
      });
    }
  }

  router = createRouter({
    store: appStore,
    doc,
    renderTab: async (tabId) => {
      await refreshTabData(tabId);
      renderCurrentScreen();
    },
  });

  const helpBtn = doc.getElementById("help-open-btn");
  if (helpBtn) {
    helpBtn.addEventListener("click", () => {
      actions.onOpenHelp(null);
    });
  }

  const themeBtn = doc.getElementById("theme-toggle-btn");
  if (themeBtn) {
    themeBtn.addEventListener("click", async () => {
      const currentTheme = doc.documentElement.getAttribute("data-theme") || "light";
      const effective = resolveEffectiveTheme(currentTheme, win);
      const nextTheme = effective === "dark" ? "light" : "dark";
      applyTheme(nextTheme, doc, win);

      const prev = appStore.getState();
      const optimisticPatch = {
        user: { ...(prev.user || {}), theme: nextTheme },
      };
      if (prev.todayData) {
        optimisticPatch.todayData = {
          ...prev.todayData,
          user: { ...(prev.todayData.user || {}), theme: nextTheme },
        };
      }
      if (prev.meData) {
        optimisticPatch.meData = {
          ...prev.meData,
          user: { ...(prev.meData.user || {}), theme: nextTheme },
        };
      }
      appStore.setState(optimisticPatch);

      if (prev.authenticated) {
        try {
          const res = await api.saveSettings({ theme: nextTheme });
          if (res?.user) {
            const cur = appStore.getState();
            const merged = { ...(cur.user || {}), ...res.user };
            const serverPatch = { user: merged };
            if (cur.todayData) {
              serverPatch.todayData = {
                ...cur.todayData,
                user: { ...(cur.todayData.user || {}), ...merged },
              };
            }
            if (cur.meData) {
              serverPatch.meData = {
                ...cur.meData,
                user: { ...(cur.meData.user || {}), ...merged },
              };
            }
            appStore.setState(serverPatch);
          }
        } catch (_err) {
          /* keep theme active in session even when offline */
        }
      }
    });
  }

  const plusBtn = doc.getElementById("open-log-sheet-btn");
  if (plusBtn) {
    plusBtn.addEventListener("click", async () => {
      let st = appStore.getState();
      if (!st.todayData) {
        await refreshTabData("today");
        st = appStore.getState();
      }
      const rawCategories =
        (st.meData?.categories?.length ? st.meData.categories : null) ||
        (st.planData?.categories?.length ? st.planData.categories : null) ||
        (st.todayData?.pace?.categories?.length
          ? st.todayData.pace.categories.map((c) => ({
              category_id: c.category_id,
              name: c.name,
              color: c.color,
              archived: Boolean(c.archived),
            }))
          : []);
      const categories = rawCategories.filter((c) => c && c.category_id && !c.archived);

      openQuickLogSheet(
        {
          activities: st.todayData?.activities || [],
          categories,
          localDate: st.todayData?.local_date || "2026-11-22",
          triggerEl: plusBtn,
          onSubmitLog: (payload) => actions.onQuickLog(payload),
          onOpenHelp: (articleId) => actions.onOpenHelp(articleId),
        },
        doc
      );
    });
  }

  async function syncOutboxAndRefresh() {
    if (!appStore.getState().authenticated) {
      return;
    }
    try {
      const summary = await api.flushOfflineOutbox();
      if (summary.flushed > 0) {
        showToast(
          {
            message: `Synced ${summary.flushed} offline log${summary.flushed > 1 ? "s" : ""}.`,
            kind: "success",
          },
          doc
        );
        await refreshTabData(appStore.getState().activeTab);
        renderCurrentScreen();
      }
    } catch (_err) {
      /* remains queued for next reconnect */
    }
  }

  if (typeof win.addEventListener === "function") {
    win.addEventListener("online", () => {
      syncOutboxAndRefresh();
    });
  }

  if (typeof doc.addEventListener === "function") {
    doc.addEventListener("visibilitychange", () => {
      if (doc.visibilityState === "visible") {
        syncOutboxAndRefresh();
        if (appStore.getState().authenticated) {
          renderCurrentScreen();
        }
      }
    });
  }

  if (win.navigator && "serviceWorker" in win.navigator) {
    win.navigator.serviceWorker
      .register("/sw.js", { scope: "/" })
      .catch(() => {});
  }

  await api.syncQueueCount();
  try {
    const sess = await api.getSession();
    appStore.setState({
      authenticated: Boolean(sess.authenticated),
      user: sess.user || null,
      csrfToken: sess.csrf_token || null,
      localDevAuth: Boolean(sess.local_dev_auth),
      personas: Array.isArray(sess.personas) ? sess.personas : [],
    });
    await api.syncQueueCount();
    if (sess.user) {
      applyTheme(sess.user.theme || "light", doc, win);
      applyMotionPreference(sess.user.motion_enabled !== false, doc);
    } else {
      applyMotionPreference(true, doc);
    }
    if (sess.authenticated) {
      await syncOutboxAndRefresh();
      await refreshTabData("today");
    }
  } catch (_err) {
    appStore.setState({ authenticated: false });
    applyMotionPreference(true, doc);
  }

  renderCurrentScreen();
}

if (typeof document !== "undefined" && typeof window !== "undefined") {
  bootStrideApp(document, window);
}
