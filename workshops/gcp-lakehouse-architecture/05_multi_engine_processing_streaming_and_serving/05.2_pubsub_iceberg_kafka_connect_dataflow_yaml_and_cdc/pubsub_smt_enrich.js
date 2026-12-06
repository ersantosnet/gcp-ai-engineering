// Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
// SPDX-License-Identifier: Apache-2.0
//
// Lesson 05.2 — Pub/Sub Single-Message Transform (JS UDF).
// Hard Pub/Sub constraints: <= 20 KB code, <= 500 ms execution per message,
// ECMAScript standard built-ins only, zero external network calls or imports.
// Contract: return transformed message, return null to drop/filter, throw Error to NACK/DLQ.

function normalizeOrderCdc(message, metadata) {
  const payload = JSON.parse(message.data);

  // Drop synthetic heartbeat records cleanly without storing them in Bronze Iceberg.
  if (payload.event_kind === "HEARTBEAT") {
    return null;
  }

  // Reject malformed payloads so Pub/Sub retries and routes to the dead-letter topic.
  if (!payload.order_id || typeof payload.total_usd !== "number" || payload.total_usd < 0) {
    throw new Error("Invalid order CDC payload: missing order_id or negative total_usd");
  }

  const rawChange = String(payload.op || "UPSERT").toUpperCase();
  const changeType = rawChange === "DELETE" ? "DELETE" : "UPSERT";

  const normalized = {
    order_id: String(payload.order_id).trim(),
    customer_id: String(payload.customer_id || "UNKNOWN").trim(),
    region: String(payload.region || "us-central1").trim().toLowerCase(),
    status: String(payload.status || "PENDING").trim().toUpperCase(),
    total_usd: Math.round(payload.total_usd * 100) / 100,
    order_date: String(payload.order_date || "2026-06-01").slice(0, 10),
    _CHANGE_TYPE: changeType,
    _CHANGE_SEQUENCE_NUMBER: String(payload.seq_hex || "0000000000000001")
  };

  message.data = JSON.stringify(normalized);
  message.attributes = Object.assign({}, message.attributes || {}, {
    smt_normalized: "true",
    smt_change_type: changeType
  });
  return message;
}
