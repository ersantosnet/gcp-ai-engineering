/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Stride Offline Outbox (outbox.js) — IndexedDB FIFO Queue with Idempotent Replay */

export const OUTBOX_DB_NAME = "stride_offline_db";
export const OUTBOX_DB_VERSION = 1;
export const OUTBOX_STORE_NAME = "log_outbox";

const FORBIDDEN_NORMALIZED_CREDENTIAL_KEYS = new Set([
  "csrf_token",
  "csrftoken",
  "x_csrf_token",
  "xcsrftoken",
  "xsrf_token",
  "x_xsrf_token",
  "authorization",
  "proxy_authorization",
  "session_id",
  "sessionid",
  "session",
  "stride_session",
  "__host_stride_session",
  "cookie",
  "set_cookie",
  "access_token",
  "id_token",
  "refresh_token",
]);

function normalizeCredentialKey(key) {
  return String(key).trim().toLowerCase().replace(/-/g, "_");
}

function validateOutboxEndpoint(endpoint) {
  if (typeof endpoint !== "string") {
    throw new Error("Outbox endpoint must be a relative '/api/...' path.");
  }
  const trimmed = endpoint.trim();
  if (
    !trimmed.startsWith("/api/") ||
    trimmed.startsWith("/api//") ||
    trimmed.includes("://") ||
    trimmed.includes("\\") ||
    trimmed.includes("..")
  ) {
    throw new Error(`Disallowed outbox endpoint "${endpoint}"; must start with "/api/".`);
  }
  return trimmed;
}

export function generateIdempotencyKey() {
  if (globalThis.crypto && typeof globalThis.crypto.randomUUID === "function") {
    return globalThis.crypto.randomUUID();
  }
  const bytes = new Uint8Array(16);
  globalThis.crypto.getRandomValues(bytes);
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

function sanitizePayload(rawPayload) {
  const clean = {};
  for (const [key, value] of Object.entries(rawPayload || {})) {
    if (
      !FORBIDDEN_NORMALIZED_CREDENTIAL_KEYS.has(normalizeCredentialKey(key)) &&
      value !== undefined
    ) {
      clean[key] = structuredClone(value);
    }
  }
  return clean;
}

export function createMemoryOutboxAdapter() {
  const records = new Map();
  let nextSeq = 1;

  return {
    async add(item) {
      const seq = nextSeq;
      nextSeq += 1;
      const stored = structuredClone(item);
      stored.seq = seq;
      records.set(seq, stored);
      return seq;
    },
    async getAll() {
      return Array.from(records.values())
        .sort((a, b) => a.seq - b.seq)
        .map((entry) => structuredClone(entry));
    },
    async remove(seq) {
      records.delete(seq);
    },
    async count() {
      return records.size;
    },
    async clear() {
      records.clear();
    },
  };
}

export function createIndexedDbOutboxAdapter(idbFactory = globalThis.indexedDB) {
  if (!idbFactory || typeof idbFactory.open !== "function") {
    throw new Error("IndexedDB factory is unavailable in current runtime.");
  }

  let dbPromise = null;

  function openDb() {
    if (dbPromise) {
      return dbPromise;
    }
    dbPromise = new Promise((resolve, reject) => {
      const req = idbFactory.open(OUTBOX_DB_NAME, OUTBOX_DB_VERSION);
      req.onupgradeneeded = () => {
        const db = req.result;
        if (!db.objectStoreNames.contains(OUTBOX_STORE_NAME)) {
          db.createObjectStore(OUTBOX_STORE_NAME, {
            keyPath: "seq",
            autoIncrement: true,
          });
        }
      };
      req.onsuccess = () => {
        const db = req.result;
        db.onclose = () => {
          dbPromise = null;
        };
        resolve(db);
      };
      req.onerror = () => {
        dbPromise = null;
        reject(req.error || new Error("Failed to open Stride offline IndexedDB."));
      };
    });
    return dbPromise;
  }

  return {
    async add(item) {
      const db = await openDb();
      return new Promise((resolve, reject) => {
        const tx = db.transaction(OUTBOX_STORE_NAME, "readwrite");
        const store = tx.objectStore(OUTBOX_STORE_NAME);
        const clone = structuredClone(item);
        delete clone.seq;
        const req = store.add(clone);
        let assignedSeq = null;
        req.onsuccess = () => {
          assignedSeq = Number(req.result);
        };
        tx.oncomplete = () => resolve(assignedSeq);
        tx.onerror = () => reject(tx.error || req.error);
        tx.onabort = () => reject(tx.error || new Error("Outbox add aborted."));
      });
    },
    async getAll() {
      const db = await openDb();
      return new Promise((resolve, reject) => {
        const tx = db.transaction(OUTBOX_STORE_NAME, "readonly");
        const store = tx.objectStore(OUTBOX_STORE_NAME);
        const req = store.getAll();
        req.onsuccess = () => {
          const list = Array.isArray(req.result) ? req.result : [];
          list.sort((a, b) => a.seq - b.seq);
          resolve(list.map((entry) => structuredClone(entry)));
        };
        req.onerror = () => reject(req.error);
      });
    },
    async remove(seq) {
      const db = await openDb();
      return new Promise((resolve, reject) => {
        const tx = db.transaction(OUTBOX_STORE_NAME, "readwrite");
        const store = tx.objectStore(OUTBOX_STORE_NAME);
        store.delete(seq);
        tx.oncomplete = () => resolve();
        tx.onerror = () => reject(tx.error);
        tx.onabort = () => reject(tx.error || new Error("Outbox remove aborted."));
      });
    },
    async count() {
      const db = await openDb();
      return new Promise((resolve, reject) => {
        const tx = db.transaction(OUTBOX_STORE_NAME, "readonly");
        const store = tx.objectStore(OUTBOX_STORE_NAME);
        const req = store.count();
        req.onsuccess = () => resolve(Number(req.result || 0));
        req.onerror = () => reject(req.error);
      });
    },
    async clear() {
      const db = await openDb();
      return new Promise((resolve, reject) => {
        const tx = db.transaction(OUTBOX_STORE_NAME, "readwrite");
        const store = tx.objectStore(OUTBOX_STORE_NAME);
        store.clear();
        tx.oncomplete = () => resolve();
        tx.onerror = () => reject(tx.error);
      });
    },
  };
}

function isNonRetryableValidationStatus(status) {
  return status === 400 || status === 404 || status === 422;
}

export function createOutbox({
  adapter = null,
  nowFn = () => Date.now(),
} = {}) {
  const backingAdapter =
    adapter ||
    (typeof globalThis.indexedDB !== "undefined" && globalThis.indexedDB
      ? createIndexedDbOutboxAdapter(globalThis.indexedDB)
      : createMemoryOutboxAdapter());

  let inFlightPromise = null;
  let inFlightUserId = null;

  function normalizeOptionalUserId(val) {
    return typeof val === "string" && val.trim().length > 0 ? val.trim() : null;
  }

  async function enqueueLog(input, options = {}) {
    const rawEndpoint =
      (options && options.endpoint) ||
      (input && typeof input.endpoint === "string" && input.payload
        ? input.endpoint
        : "/api/log");
    const endpoint = validateOutboxEndpoint(rawEndpoint);

    const rawPayload =
      input && typeof input.endpoint === "string" && input.payload
        ? input.payload
        : input;
    const recordUserId = normalizeOptionalUserId(
      options?.userId ??
        options?.user_id ??
        (input && typeof input.endpoint === "string" && input.payload
          ? input.user_id ?? input.userId
          : null)
    );

    const cleanPayload = sanitizePayload(rawPayload);
    const idempotencyKey =
      typeof cleanPayload.idempotency_key === "string" &&
      cleanPayload.idempotency_key.trim().length > 0
        ? cleanPayload.idempotency_key.trim()
        : generateIdempotencyKey();

    cleanPayload.idempotency_key = idempotencyKey;
    if (!cleanPayload.source) {
      cleanPayload.source = "offline_replay";
    }

    const record = {
      endpoint,
      user_id: recordUserId,
      idempotency_key: idempotencyKey,
      payload: cleanPayload,
      queued_at: new Date(nowFn()).toISOString(),
    };

    const seq = await backingAdapter.add(record);
    return { ...structuredClone(record), seq };
  }

  async function listPendingLogs() {
    return backingAdapter.getAll();
  }

  async function getPendingCount(options = {}) {
    const activeUserId = normalizeOptionalUserId(options?.userId ?? options?.user_id);
    if (!activeUserId) {
      return backingAdapter.count();
    }
    const all = await backingAdapter.getAll();
    return all.filter((item) => {
      const owner = normalizeOptionalUserId(item.user_id);
      return owner === null || owner === activeUserId;
    }).length;
  }

  async function clearOutbox() {
    return backingAdapter.clear();
  }

  function isFlushing() {
    return inFlightPromise !== null;
  }

  function flushOutbox(sendFn, options = {}) {
    if (typeof sendFn !== "function") {
      return Promise.reject(new TypeError("flushOutbox requires a sendFn callback."));
    }
    const activeUserId = normalizeOptionalUserId(options?.userId ?? options?.user_id);

    if (inFlightPromise) {
      if (inFlightUserId === activeUserId) {
        return inFlightPromise;
      }
      return inFlightPromise.then(() => flushOutbox(sendFn, options));
    }

    inFlightUserId = activeUserId;
    inFlightPromise = (async () => {
      const results = [];
      const visitedSeqs = new Set();
      let attempted = 0;
      let flushed = 0;
      let dropped = 0;
      let skipped = 0;
      let haltedByTransientError = false;

      while (!haltedByTransientError) {
        const queued = await backingAdapter.getAll();
        const batch = queued.filter((item) => !visitedSeqs.has(item.seq));
        if (batch.length === 0) {
          break;
        }

        for (const item of batch) {
          visitedSeqs.add(item.seq);
          const itemUserId = normalizeOptionalUserId(item.user_id);
          if (activeUserId !== null && itemUserId !== null && itemUserId !== activeUserId) {
            skipped += 1;
            continue;
          }

          let safeEndpoint;
          try {
            safeEndpoint = validateOutboxEndpoint(item.endpoint || "/api/log");
          } catch (_endpointErr) {
            await backingAdapter.remove(item.seq);
            dropped += 1;
            results.push({
              seq: item.seq,
              idempotency_key: item.idempotency_key,
              status: "dropped_invalid",
              httpStatus: 400,
            });
            continue;
          }

          attempted += 1;
          try {
            const itemCopy = structuredClone(item);
            itemCopy.endpoint = safeEndpoint;
            const response = await sendFn(
              structuredClone(item.payload),
              itemCopy
            );
            await backingAdapter.remove(item.seq);
            flushed += 1;
            results.push({
              seq: item.seq,
              idempotency_key: item.idempotency_key,
              status: "flushed",
              response,
            });
          } catch (err) {
            const httpStatus = err && typeof err.status === "number" ? err.status : 0;
            if (isNonRetryableValidationStatus(httpStatus)) {
              await backingAdapter.remove(item.seq);
              dropped += 1;
              results.push({
                seq: item.seq,
                idempotency_key: item.idempotency_key,
                status: "dropped_invalid",
                httpStatus,
              });
              continue;
            }
            results.push({
              seq: item.seq,
              idempotency_key: item.idempotency_key,
              status: "deferred_transient",
              httpStatus,
            });
            haltedByTransientError = true;
            break;
          }
        }
      }

      const remaining = await getPendingCount({ userId: activeUserId });
      return { attempted, flushed, dropped, skipped, remaining, results };
    })();

    return inFlightPromise.finally(() => {
      inFlightPromise = null;
      inFlightUserId = null;
    });
  }

  return {
    enqueueLog,
    enqueue: enqueueLog,
    listPendingLogs,
    getPendingCount,
    flushOutbox,
    flush: flushOutbox,
    clearOutbox,
    isFlushing,
  };
}

const defaultOutbox = createOutbox();

export const enqueueLog = (input, options) => defaultOutbox.enqueueLog(input, options);
export const listPendingLogs = () => defaultOutbox.listPendingLogs();
export const getPendingCount = (options) => defaultOutbox.getPendingCount(options);
export const flushOutbox = (sendFn, options) => defaultOutbox.flushOutbox(sendFn, options);
export const clearOutbox = () => defaultOutbox.clearOutbox();
