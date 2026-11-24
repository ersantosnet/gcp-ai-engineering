/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Hardened BFF Fetch Client: Same-Origin Cookies, In-Memory X-CSRF-Token & Offline Outbox Integration */

import { createOutbox, generateIdempotencyKey } from "./outbox.js";

export class ApiError extends Error {
  constructor(status, message, detail = null) {
    super(message || `HTTP ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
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
  return `Request failed (HTTP ${status}).`;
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
      store.setState({ offlineQueueCount: count });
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
        data?.detail ?? data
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
    undoLog: (entryId) => post(`/api/log/${encodeURIComponent(entryId)}/undo`, {}),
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

    /* 3. Plan, Budget, Capacity Strip & Weekly Review */
    getPlan: (period = "today", weekStart = "") => {
      const qs = new URLSearchParams({ period });
      if (weekStart) {
        qs.set("week_start", weekStart);
      }
      return get(`/api/plan?${qs.toString()}`);
    },
    saveBudget: (payload) => post("/api/plan/budget", payload),
    saveActivity: (payload) => post("/api/plan/activities", payload),
    saveWeeklyReview: (payload) => post("/api/plan/weekly-review", payload),

    /* 4. Goals & Measurements */
    getGoals: () => get("/api/goals"),
    getGoalDetail: (goalId) => get(`/api/goals/${encodeURIComponent(goalId)}`),
    saveGoal: (payload) => post("/api/goals", payload),
    createMetric: (goalId, payload) =>
      post(`/api/goals/${encodeURIComponent(goalId)}/metrics`, payload),
    logMeasurement: (metricId, payload) =>
      post(`/api/metrics/${encodeURIComponent(metricId)}/measurements`, payload),

    /* 5. Family, Households, TaskRequests & Sharing */
    getFamily: () => get("/api/family"),
    createHousehold: (payload) => post("/api/family/households", payload),
    inviteMember: (payload) => post("/api/family/invitations", payload),
    sendTaskRequest: (payload) => post("/api/family/requests", payload),
    decideTaskRequest: (requestId, payload) =>
      post(`/api/family/requests/${encodeURIComponent(requestId)}/decide`, payload),
    sendCheer: (payload) => post("/api/family/cheers", payload),

    /* 6. Me, Settings, Categories, Push, Export & Delete */
    getMe: () => get("/api/me"),
    saveSettings: (payload) => post("/api/me/settings", payload),
    saveCategory: (payload) => post("/api/me/categories", payload),
    savePushSubscription: (payload) => post("/api/me/push-subscriptions", payload),
    exportUserData: () => get("/api/me/export"),
    deleteAccount: async (confirmWord = "DELETE") => {
      const res = await post("/api/me/delete-account", { confirm: confirmWord });
      if (store) {
        store.resetAuthState();
      }
      return res;
    },

    /* 7. Stateless Calendar Link */
    getCalendarLink: (params) => {
      const qs = params instanceof URLSearchParams ? params : new URLSearchParams(params);
      return get(`/api/calendar/link?${qs.toString()}`);
    },
  };
}
