/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Hardened BFF Fetch Client: Same-Origin Cookies, In-Memory X-CSRF-Token & Offline Outbox Integration */

import { createOutbox, generateIdempotencyKey } from "./outbox.js";

export class ApiError extends Error {
  constructor(status, message, detail = null, payload = null) {
    super(message || `HTTP ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.payload = payload;
  }
}

export function makeIdempotencyKey(prefix = "log") {
  return `${prefix}-${generateIdempotencyKey()}`;
}

function extractErrorMessage(status, data) {
  if (data && typeof data === "object") {
    if (typeof data.detail === "string") {
      return data.detail;
    }
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      return data.detail
        .map((item) => {
          const loc = Array.isArray(item.loc) ? item.loc.slice(-1)[0] : "";
          return loc ? `${loc}: ${item.msg}` : item.msg || "Invalid input";
        })
        .join("; ");
    }
    if (typeof data.message === "string") {
      return data.message;
    }
  }
  if (status === 401) return "Your session has expired. Please sign in again.";
  if (status === 403) return "You do not have permission for that action.";
  if (status === 404) return "Requested item was not found.";
  if (status === 422) return "Please check the form values and try again.";
  if (status === 429) return "Too many requests. Please wait a moment.";
  if (status === 502) return "Upstream draft service returned an unexpected response.";
  if (status === 503) return "Optional AI drafting is currently unavailable.";
  return `Request failed (HTTP ${status}).`;
}

function toQueryString(params) {
  if (params instanceof URLSearchParams) {
    return params.toString();
  }
  const qs = new URLSearchParams();
  if (params && typeof params === "object") {
    for (const [key, val] of Object.entries(params)) {
      if (val !== undefined && val !== null && val !== "") {
        qs.set(key, String(val));
      }
    }
  }
  return qs.toString();
}

export function createApiClient({
  store,
  outbox = null,
  fetchFn = globalThis.fetch,
  onUnauthorized = () => {},
} = {}) {
  const activeOutbox = outbox || createOutbox();

  function currentStoreUserId() {
    const uid = store ? store.getState().user?.user_id : null;
    return typeof uid === "string" && uid.trim().length > 0 ? uid.trim() : null;
  }

  async function syncQueueCount() {
    const count = await activeOutbox.getPendingCount({ userId: currentStoreUserId() });
    if (store) {
      store.setState({ offlineQueueCount: count, outboxCount: count });
    }
    return count;
  }

  async function request(method, path, body = undefined) {
    if (method !== "GET" && method !== "POST") {
      throw new Error(`Disallowed HTTP verb "${method}"; Stride BFF permits GET and POST.`);
    }

    const headers = {
      Accept: "application/json",
    };

    const csrfToken = store ? store.getState().csrfToken : null;
    if (method === "POST") {
      headers["Content-Type"] = "application/json";
      if (csrfToken) {
        headers["X-CSRF-Token"] = csrfToken;
      }
    }

    const init = {
      method,
      credentials: "same-origin",
      headers,
    };
    if (method === "POST") {
      init.body = JSON.stringify(body !== undefined ? body : {});
    }

    const res = await fetchFn(path, init);
    const contentType = res.headers?.get?.("content-type") || "";
    const data = contentType.includes("application/json")
      ? await res.json().catch(() => null)
      : await res.text().catch(() => null);

    if (!res.ok) {
      if (res.status === 401 && path !== "/api/auth/session") {
        if (store) {
          store.resetAuthState();
        }
        onUnauthorized();
      }
      throw new ApiError(
        res.status,
        extractErrorMessage(res.status, data),
        data?.detail ?? data,
        data
      );
    }

    return data;
  }

  function get(path) {
    return request("GET", path);
  }

  function post(path, body = {}) {
    return request("POST", path, body);
  }

  async function submitLog(rawPayload = {}) {
    const payload = { ...rawPayload };
    if (!payload.idempotency_key) {
      payload.idempotency_key = generateIdempotencyKey();
    }

    const isNavigatorOffline =
      typeof globalThis.navigator !== "undefined" &&
      globalThis.navigator &&
      globalThis.navigator.onLine === false;

    if (isNavigatorOffline) {
      await activeOutbox.enqueueLog(payload, {
        endpoint: "/api/log",
        user_id: currentStoreUserId(),
      });
      await syncQueueCount();
      return {
        queued_offline: true,
        idempotency_key: payload.idempotency_key,
      };
    }

    try {
      return await post("/api/log", payload);
    } catch (err) {
      if (err instanceof ApiError && ![502, 503, 504].includes(err.status)) {
        throw err;
      }
      await activeOutbox.enqueueLog(payload, {
        endpoint: "/api/log",
        user_id: currentStoreUserId(),
      });
      await syncQueueCount();
      return {
        queued_offline: true,
        idempotency_key: payload.idempotency_key,
      };
    }
  }

  async function flushOfflineOutbox() {
    if (store && !store.getState().authenticated) {
      return {
        attempted: 0,
        flushed: 0,
        dropped: 0,
        skipped: 0,
        remaining: await syncQueueCount(),
        results: [],
      };
    }
    const summary = await activeOutbox.flushOutbox(
      (itemPayload, item) => post(item.endpoint || "/api/log", itemPayload),
      { userId: currentStoreUserId() }
    );
    await syncQueueCount();
    return summary;
  }

  const undoLog = (entryId) => post(`/api/log/${encodeURIComponent(entryId)}/undo`, {});
  const getGoal = (goalId) => get(`/api/goals/${encodeURIComponent(goalId)}`);
  const upsertGoal = (payload) => post("/api/goals", payload);
  const recordMeasurement = (metricId, payload) =>
    post(`/api/metrics/${encodeURIComponent(metricId)}/measurements`, payload);
  const upsertActivity = (payload) => post("/api/activities", payload);
  const submitWeeklyReview = (payload) => post("/api/checkins/weekly-review", payload);
  const updateSettings = (payload) => post("/api/me/settings", payload);
  const upsertCategory = (payload) => post("/api/me/categories", payload);
  const registerPushSubscription = (payload) => post("/api/me/push-subscriptions", payload);
  const exportData = () => get("/api/me/export");

  return {
    get,
    post,
    syncQueueCount,
    flushOfflineOutbox,

    /* 1. Auth & Health */
    getHealth: () => get("/api/health"),
    getSession: () => get("/api/auth/session"),
    devLogin: (payload) => post("/api/auth/dev-login", payload),
    logout: async () => {
      const res = await post("/api/auth/logout", {});
      if (store) {
        store.resetAuthState();
      }
      return res;
    },

    /* 2. Today, Quick Logging & Tasks */
    getToday: () => get("/api/today"),
    submitLog,
    logTimeEntry: submitLog,
    logEntry: submitLog,
    undoLog,
    undoEntry: undoLog,
    createTask: (payload) => post("/api/tasks", payload),
    completeTask: (taskId, payload = {}) =>
      post(`/api/tasks/${encodeURIComponent(taskId)}/complete`, {
        ...payload,
        idempotency_key: payload.idempotency_key || generateIdempotencyKey(),
      }),
    postponeTask: (taskId, payload) =>
      post(`/api/tasks/${encodeURIComponent(taskId)}/postpone`, payload),
    hardTimer: (taskId, payload) =>
      post(`/api/tasks/${encodeURIComponent(taskId)}/hard-timer`, payload),

    /* 3. Objectives, Phases, Metrics, Checkpoints, Blueprints, AI Draft & Activities */
    getGoals: (includeArchived = false) =>
      get(includeArchived ? "/api/goals?include_archived=true" : "/api/goals"),
    getGoal,
    getGoalDetail: getGoal,
    upsertGoal,
    saveGoal: upsertGoal,
    createObjectivePlan: (payload) => post("/api/goals/plan", payload),
    createMetric: (goalId, payload) =>
      post(`/api/goals/${encodeURIComponent(goalId)}/metrics`, payload),
    updateMetric: (goalId, metricId, payload) =>
      post(
        `/api/goals/${encodeURIComponent(goalId)}/metrics/${encodeURIComponent(metricId)}`,
        payload
      ),
    recordMeasurement,
    logMeasurement: recordMeasurement,
    extendGoalPhase: (goalId, payload) =>
      post(`/api/goals/${encodeURIComponent(goalId)}/phases/extend`, payload),
    getCheckpointPreview: (goalId) =>
      get(`/api/goals/${encodeURIComponent(goalId)}/checkpoint-preview`),
    submitCheckpoint: (goalId, payload) =>
      post(`/api/goals/${encodeURIComponent(goalId)}/checkpoints`, payload),
    listGoalCheckpoints: (goalId) =>
      get(`/api/goals/${encodeURIComponent(goalId)}/checkpoints`),
    listBlueprints: () => get("/api/blueprints"),
    customizeBlueprint: (blueprintId, payload = {}) =>
      post(`/api/blueprints/${encodeURIComponent(blueprintId)}/customize`, payload),
    draftObjectiveWithAi: (payload) => post("/api/goals/ai-draft", payload),
    upsertActivity,
    saveActivity: upsertActivity,

    /* 4. Check-ins Hub, Sunday Weekly Review & Optional Weekly Capacity */
    getCheckins: (period = "this_week", weekStart = "") => {
      const qs = new URLSearchParams({ period: period || "this_week" });
      if (weekStart) {
        qs.set("week_start", weekStart);
      }
      return get(`/api/checkins?${qs.toString()}`);
    },
    submitWeeklyReview,
    saveWeeklyReview: submitWeeklyReview,
    updateWeeklyCapacity: (payload) => post("/api/me/capacity", payload),

    /* 5. Family, Households, TaskRequests & Selective Accountability */
    getFamily: () => get("/api/family"),
    createHousehold: (payload) => post("/api/family/households", payload),
    inviteMember: (payload) => post("/api/family/invitations", payload),
    sendTaskRequest: (payload) => post("/api/family/requests", payload),
    decideTaskRequest: (requestId, payload) =>
      post(`/api/family/requests/${encodeURIComponent(requestId)}/decide`, payload),
    sendCheer: (payload) => post("/api/family/cheers", payload),

    /* 6. Me, Settings, Life Areas, Push, Export & Delete */
    getMe: () => get("/api/me"),
    updateSettings,
    saveSettings: updateSettings,
    upsertCategory,
    saveCategory: upsertCategory,
    registerPushSubscription,
    savePushSubscription: registerPushSubscription,
    exportData,
    exportUserData: exportData,
    deleteAccount: async (confirmWord = "DELETE") => {
      const res = await post("/api/me/delete-account", { confirm: confirmWord });
      if (store) {
        store.resetAuthState();
      }
      return res;
    },

    /* 7. Stateless Calendar Link & ICS Export */
    getCalendarLink: (params) => {
      const qs = toQueryString(params);
      return get(qs ? `/api/calendar/link?${qs}` : "/api/calendar/link");
    },
    getCalendarIcsUrl: (params) => {
      const qs = toQueryString(params);
      return qs ? `/api/calendar/ics?${qs}` : "/api/calendar/ics";
    },
  };
}
