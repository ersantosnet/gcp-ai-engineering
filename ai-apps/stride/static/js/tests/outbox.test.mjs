/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Node v22 Unit Tests: IndexedDB Offline Outbox FIFO Replay, Double-Replay Idempotency & Mutex */

import assert from "node:assert/strict";
import test from "node:test";

import { createApiClient } from "../api.js";
import {
  OUTBOX_DB_NAME,
  OUTBOX_STORE_NAME,
  createIndexedDbOutboxAdapter,
  createMemoryOutboxAdapter,
  createOutbox,
} from "../outbox.js";
import { createStore } from "../store.js";

function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function createFakeIdempotentServer(userId = "user_ana") {
  const entries = [];
  const seenKeys = new Map();

  return {
    entries,
    async handlePostLog(payload) {
      assert.ok(payload.idempotency_key, "Server requires idempotency_key");
      const dedupeKey = `${userId}:${payload.idempotency_key}`;
      if (seenKeys.has(dedupeKey)) {
        return {
          entry: seenKeys.get(dedupeKey),
          deduplicated: true,
          points_awarded: 0,
        };
      }
      const created = {
        entry_id: `entry_${entries.length + 1}`,
        user_id: userId,
        ...structuredClone(payload),
      };
      entries.push(created);
      seenKeys.set(dedupeKey, created);
      return {
        entry: created,
        deduplicated: false,
        points_awarded: payload.minutes || 10,
      };
    },
  };
}

test("three offline-queued logs replay strictly in FIFO order despite descending network latency", async () => {
  const outbox = createOutbox({ adapter: createMemoryOutboxAdapter() });

  const r1 = await outbox.enqueueLog({
    activity_id: "act_gym",
    category_id: "cat_self",
    minutes: 15,
    outcome: "logged",
  });
  const r2 = await outbox.enqueueLog({
    task_id: "task_1",
    category_id: "cat_work",
    minutes: 30,
    outcome: "done",
  });
  const r3 = await outbox.enqueueLog({
    activity_id: "act_nosugar",
    category_id: "cat_other",
    minutes: 0,
    outcome: "kept",
  });

  assert.deepEqual([r1.seq, r2.seq, r3.seq], [1, 2, 3]);
  assert.equal(await outbox.getPendingCount(), 3);

  const arrivalOrder = [];
  const delays = [25, 5, 1];
  let idx = 0;

  const summary = await outbox.flushOutbox(async (payload) => {
    const d = delays[idx] || 1;
    idx += 1;
    await delay(d);
    arrivalOrder.push(payload.activity_id || payload.task_id);
    return { ok: true };
  });

  assert.deepEqual(arrivalOrder, ["act_gym", "task_1", "act_nosugar"]);
  assert.equal(summary.flushed, 3);
  assert.equal(summary.remaining, 0);
  assert.equal(await outbox.getPendingCount(), 0);
});

test("replaying three queued logs twice creates three server entries rather than six", async () => {
  const server = createFakeIdempotentServer("user_ana");

  /* Scenario A: Mid-batch network drop after item 2 commits on server, then full reconnect replay */
  const outboxA = createOutbox({ adapter: createMemoryOutboxAdapter() });
  const q1 = await outboxA.enqueueLog({ activity_id: "act_gym", category_id: "cat_self", minutes: 15 });
  const q2 = await outboxA.enqueueLog({ activity_id: "act_read", category_id: "cat_self", minutes: 30 });
  const q3 = await outboxA.enqueueLog({ activity_id: "act_nosugar", category_id: "cat_other", minutes: 0, outcome: "kept" });

  let callCount = 0;
  const pass1 = await outboxA.flushOutbox(async (payload) => {
    callCount += 1;
    /* Server commits item 1 and item 2, then connection drops before client receives item 2 ack */
    const committed = await server.handlePostLog(payload);
    if (callCount === 2) {
      throw new TypeError("Network ack lost after server commit");
    }
    return committed;
  });

  assert.equal(pass1.flushed, 1);
  assert.equal(pass1.remaining, 2);
  assert.equal(server.entries.length, 2);

  /* Pass 2: Reconnect replays remaining items (including item 2 with identical idempotency_key) */
  const pass2 = await outboxA.flushOutbox(async (payload) => server.handlePostLog(payload));
  assert.equal(pass2.flushed, 2);
  assert.equal(pass2.remaining, 0);
  assert.equal(server.entries.length, 3);

  /* Scenario B: Replaying the exact 3 queued items a second full time (lost final batch ack / duplicate replay) */
  for (const item of [q1, q2, q3]) {
    await outboxA.enqueueLog(item.payload);
  }
  const pass3 = await outboxA.flushOutbox(async (payload) => server.handlePostLog(payload));
  assert.equal(pass3.flushed, 3);
  assert.equal(server.entries.length, 3, "Double replay must keep 3 entries rather than 6");
  assert.deepEqual(
    server.entries.map((e) => e.activity_id),
    ["act_gym", "act_read", "act_nosugar"]
  );
});

test("concurrent flushOutbox calls share mutex and post-drain flush is a no-op", async () => {
  const server = createFakeIdempotentServer("user_ana");
  const outbox = createOutbox({ adapter: createMemoryOutboxAdapter() });

  await outbox.enqueueLog({ activity_id: "a1", category_id: "cat_work", minutes: 15 });
  await outbox.enqueueLog({ activity_id: "a2", category_id: "cat_work", minutes: 15 });
  await outbox.enqueueLog({ activity_id: "a3", category_id: "cat_work", minutes: 15 });

  let transportCalls = 0;
  const sendFn = async (payload) => {
    transportCalls += 1;
    await delay(10);
    return server.handlePostLog(payload);
  };

  const [resA, resB] = await Promise.all([
    outbox.flushOutbox(sendFn),
    outbox.flushOutbox(sendFn),
  ]);

  assert.equal(transportCalls, 3);
  assert.equal(resA.flushed, 3);
  assert.equal(resB.flushed, 3);
  assert.equal(server.entries.length, 3);

  const postDrain = await outbox.flushOutbox(sendFn);
  assert.deepEqual(
    { attempted: postDrain.attempted, flushed: postDrain.flushed, remaining: postDrain.remaining },
    { attempted: 0, flushed: 0, remaining: 0 }
  );
});

test("enqueueLog preserves caller idempotency_key and strips transient auth/CSRF fields", async () => {
  const outbox = createOutbox({ adapter: createMemoryOutboxAdapter() });

  await outbox.enqueueLog({
    activity_id: "act_gym",
    category_id: "cat_self",
    minutes: 15,
    idempotency_key: "fixed-idem-001",
    csrf_token: "do-not-persist",
    csrfToken: "do-not-persist",
    authorization: "Bearer secret",
    cookie: "stride_session=xyz",
  });

  const pending = await outbox.listPendingLogs();
  assert.equal(pending.length, 1);
  assert.equal(pending[0].idempotency_key, "fixed-idem-001");
  assert.equal(pending[0].payload.idempotency_key, "fixed-idem-001");
  assert.equal(Object.hasOwn(pending[0].payload, "csrf_token"), false);
  assert.equal(Object.hasOwn(pending[0].payload, "csrfToken"), false);
  assert.equal(Object.hasOwn(pending[0].payload, "authorization"), false);
  assert.equal(Object.hasOwn(pending[0].payload, "cookie"), false);
});

test("HTTP 422 validation failure drops invalid item without head-of-line blocking valid FIFO items", async () => {
  const outbox = createOutbox({ adapter: createMemoryOutboxAdapter() });
  await outbox.enqueueLog({ activity_id: "bad_backdated", category_id: "cat_self", minutes: 15, local_date: "2020-01-01" });
  await outbox.enqueueLog({ activity_id: "valid_1", category_id: "cat_self", minutes: 15 });
  await outbox.enqueueLog({ activity_id: "valid_2", category_id: "cat_work", minutes: 30 });

  const summary = await outbox.flushOutbox(async (payload) => {
    if (payload.activity_id === "bad_backdated") {
      throw Object.assign(new Error("Backdated > 2 days"), { status: 422 });
    }
    return { ok: true };
  });

  assert.equal(summary.attempted, 3);
  assert.equal(summary.dropped, 1);
  assert.equal(summary.flushed, 2);
  assert.equal(summary.remaining, 0);
});

test("createIndexedDbOutboxAdapter and createApiClient offline queue + reconnect flush integrate end-to-end", async () => {
  const backingRows = new Map();
  let seqCounter = 1;

  const fakeIdbFactory = {
    open(dbName, version) {
      assert.equal(dbName, OUTBOX_DB_NAME);
      assert.equal(version, 1);
      const openReq = {};
      const storeNames = new Set();

      const fakeDb = {
        objectStoreNames: {
          contains: (n) => storeNames.has(n),
        },
        createObjectStore(name) {
          assert.equal(name, OUTBOX_STORE_NAME);
          storeNames.add(name);
        },
        transaction(name) {
          assert.equal(name, OUTBOX_STORE_NAME);
          const tx = {};
          const finishTx = () => queueMicrotask(() => tx.oncomplete && tx.oncomplete());
          return Object.assign(tx, {
            objectStore() {
              return {
                add(val) {
                  const req = {};
                  const seq = seqCounter;
                  seqCounter += 1;
                  backingRows.set(seq, { ...structuredClone(val), seq });
                  queueMicrotask(() => {
                    if (req.onsuccess) req.onsuccess({ target: req });
                    finishTx();
                  });
                  req.result = seq;
                  return req;
                },
                getAll() {
                  const req = { result: Array.from(backingRows.values()) };
                  queueMicrotask(() => req.onsuccess && req.onsuccess());
                  return req;
                },
                delete(seq) {
                  backingRows.delete(seq);
                  finishTx();
                  return {};
                },
                count() {
                  const req = { result: backingRows.size };
                  queueMicrotask(() => req.onsuccess && req.onsuccess());
                  return req;
                },
                clear() {
                  backingRows.clear();
                  finishTx();
                  return {};
                },
              };
            },
          });
        },
      };

      queueMicrotask(() => {
        openReq.result = fakeDb;
        if (openReq.onupgradeneeded) openReq.onupgradeneeded();
        if (openReq.onsuccess) openReq.onsuccess();
      });
      return openReq;
    },
  };

  const idbAdapter = createIndexedDbOutboxAdapter(fakeIdbFactory);
  const outbox = createOutbox({ adapter: idbAdapter });
  const store = createStore({ authenticated: true, csrfToken: "csrf-mem-token-123" });
  const server = createFakeIdempotentServer("user_ana");

  let networkOnline = false;
  const seenCsrfHeaders = [];

  const api = createApiClient({
    store,
    outbox,
    fetchFn: async (path, init) => {
      if (!networkOnline) {
        throw new TypeError("Failed to fetch");
      }
      assert.equal(path, "/api/log");
      seenCsrfHeaders.push(init.headers["X-CSRF-Token"]);
      const body = JSON.parse(init.body);
      const data = await server.handlePostLog(body);
      return {
        ok: true,
        status: 200,
        headers: { get: () => "application/json" },
        json: async () => data,
      };
    },
  });

  const off1 = await api.submitLog({ activity_id: "act_gym", category_id: "cat_self", minutes: 15 });
  const off2 = await api.submitLog({ activity_id: "act_gym", category_id: "cat_self", minutes: 30 });
  assert.equal(off1.queued_offline, true);
  assert.equal(off2.queued_offline, true);
  assert.equal(store.getState().offlineQueueCount, 2);

  networkOnline = true;
  const syncSummary = await api.flushOfflineOutbox();
  assert.equal(syncSummary.flushed, 2);
  assert.equal(store.getState().offlineQueueCount, 0);
  assert.equal(server.entries.length, 2);
  assert.deepEqual(seenCsrfHeaders, ["csrf-mem-token-123", "csrf-mem-token-123"]);
});

test("mid-flight enqueueLog during active flushOutbox drains newly arrived items and halts cleanly on 503", async () => {
  const outbox = createOutbox({ adapter: createMemoryOutboxAdapter() });
  const server = createFakeIdempotentServer("user_ana");

  await outbox.enqueueLog({ activity_id: "item_1", category_id: "cat_work", minutes: 15 });

  let item1StartedResolve;
  const item1Started = new Promise((r) => {
    item1StartedResolve = r;
  });
  let releaseItem1;
  const item1Gate = new Promise((r) => {
    releaseItem1 = r;
  });

  const sendFn = async (payload) => {
    if (payload.activity_id === "item_1") {
      item1StartedResolve();
      await item1Gate;
    }
    return server.handlePostLog(payload);
  };

  const flush1 = outbox.flushOutbox(sendFn);
  await item1Started;

  await outbox.enqueueLog({ activity_id: "item_2", category_id: "cat_work", minutes: 30 });
  const flush2 = outbox.flushOutbox(sendFn);

  releaseItem1();
  const [res1, res2] = await Promise.all([flush1, flush2]);

  assert.equal(res1.flushed, 2);
  assert.equal(res2.flushed, 2);
  assert.equal(res2.remaining, 0);
  assert.equal(await outbox.getPendingCount(), 0);
  assert.deepEqual(
    server.entries.map((e) => e.activity_id),
    ["item_1", "item_2"]
  );

  /* Verify 503 response halts immediately in 1 attempt without looping */
  await outbox.enqueueLog({ activity_id: "item_503", category_id: "cat_work", minutes: 10 });
  let attempts503 = 0;
  const res503 = await outbox.flushOutbox(async () => {
    attempts503 += 1;
    throw Object.assign(new Error("Service Unavailable"), { status: 503 });
  });
  assert.equal(attempts503, 1);
  assert.equal(res503.flushed, 0);
  assert.equal(res503.remaining, 1);
  assert.equal(res503.results[0].status, "deferred_transient");
});

test("sanitizePayload strips credential keys case-insensitively and enqueueLog rejects non-/api/ endpoints", async () => {
  const outbox = createOutbox({ adapter: createMemoryOutboxAdapter() });
  await outbox.enqueueLog({
    activity_id: "act_gym",
    category_id: "cat_self",
    minutes: 15,
    "X-CSRF-Token": "header-csrf",
    Authorization: "Bearer upper-token",
    Cookie: "stride_session=upper-cookie",
    CSRF_TOKEN: "caps-csrf",
    csrfToken: "camel-csrf",
    "__Host-stride_session": "host-cookie",
  });

  const [stored] = await outbox.listPendingLogs();
  for (const forbidden of [
    "X-CSRF-Token",
    "Authorization",
    "Cookie",
    "CSRF_TOKEN",
    "csrfToken",
    "__Host-stride_session",
  ]) {
    assert.equal(Object.hasOwn(stored.payload, forbidden), false, `Key ${forbidden} must be stripped`);
  }

  for (const badEndpoint of [
    "https://evil.example/api/log",
    "//evil.example/api/log",
    "/api/../secret",
    "/static/main.js",
  ]) {
    await assert.rejects(
      () => outbox.enqueueLog({ activity_id: "a1", category_id: "cat_work", minutes: 5 }, { endpoint: badEndpoint }),
      /Disallowed outbox endpoint/
    );
  }
});

test("persona isolation skips mismatched non-null user_id records across dev-login switches and submitLog queues 502/503/504", async () => {
  const outbox = createOutbox({ adapter: createMemoryOutboxAdapter() });
  const store = createStore({
    authenticated: true,
    user: { user_id: "u_ana", name: "Ana" },
    csrfToken: "csrf-ana",
  });
  const serverPosts = [];
  let simulatedStatus = 503;

  const api = createApiClient({
    store,
    outbox,
    fetchFn: async (_path, init) => {
      if (simulatedStatus !== 200) {
        return {
          ok: false,
          status: simulatedStatus,
          headers: { get: () => "application/json" },
          json: async () => ({ detail: "Gateway Unavailable" }),
        };
      }
      const body = JSON.parse(init.body);
      serverPosts.push({ activeUser: store.getState().user?.user_id, body });
      return {
        ok: true,
        status: 200,
        headers: { get: () => "application/json" },
        json: async () => ({ entry: { entry_id: `e_${serverPosts.length}` }, deduplicated: false }),
      };
    },
  });

  /* HTTP 503 and 502 queue offline under u_ana rather than throwing unqueued */
  const q1 = await api.submitLog({ activity_id: "ana_1", category_id: "cat_self", minutes: 15 });
  simulatedStatus = 502;
  const q2 = await api.submitLog({ activity_id: "ana_2", category_id: "cat_self", minutes: 30 });
  assert.equal(q1.queued_offline, true);
  assert.equal(q2.queued_offline, true);
  assert.equal(store.getState().offlineQueueCount, 2);

  /* Switch dev persona to u_eri while network recovers (200) */
  simulatedStatus = 200;
  store.setState({ user: { user_id: "u_eri", name: "Eri" }, csrfToken: "csrf-eri" });
  const eriFlush = await api.flushOfflineOutbox();
  assert.equal(eriFlush.flushed, 0);
  assert.equal(eriFlush.skipped, 2);
  assert.equal(serverPosts.length, 0);
  assert.equal(store.getState().offlineQueueCount, 0);
  assert.equal((await outbox.listPendingLogs()).length, 2);

  /* Switch back to u_ana -> both logs flush cleanly under Ana */
  store.setState({ user: { user_id: "u_ana", name: "Ana" }, csrfToken: "csrf-ana" });
  const anaFlush = await api.flushOfflineOutbox();
  assert.equal(anaFlush.flushed, 2);
  assert.equal(anaFlush.remaining, 0);
  assert.equal(serverPosts.length, 2);
  assert.deepEqual(
    serverPosts.map((p) => `${p.activeUser}:${p.body.activity_id}`),
    ["u_ana:ana_1", "u_ana:ana_2"]
  );
});
