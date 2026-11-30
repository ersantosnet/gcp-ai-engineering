# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Shared opaque-box E2E helpers for Stride v2 Help Center, '?' popovers, and PWA shell."""

from __future__ import annotations

import contextlib
import http.server
import json
import os
import struct
import subprocess
import threading
import zlib
from collections.abc import Iterable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from e2e_tests.conftest import (
    REPO_ROOT,
    STRIDE_ROOT,
    StrideE2EClient,
    strip_js_comments,
)

STATIC_DIR = STRIDE_ROOT / "static"
JS_DIR = STATIC_DIR / "js"
CSS_DIR = STATIC_DIR / "css"

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JSON_SENTINEL = "__STRIDE_E2E_JSON__:"
STRIDE_BUILD_START_TS = datetime(2026, 11, 22, 12, 58, 0, tzinfo=UTC).timestamp()

EXPECTED_APACHE_COPYRIGHT = (
    "# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)"
)
FORBIDDEN_BOUNDARY_NEEDLES: tuple[str, ...] = (
    "@" + "google" + ".com",
    "battle" + "-" + "overlays",
    "/." + "gemini/" + "jetski/",
    "file:" + "//",
)

EXPECTED_HELP_CATEGORIES: tuple[tuple[str, str], ...] = (
    ("all", "All guides"),
    ("objectives", "Objectives & phases"),
    ("daily-flow", "Today & logging"),
    ("checkins", "Check-ins & diagnosis"),
    ("scoring", "Recovery & score"),
    ("family-pwa", "Family & PWA"),
)

EXPECTED_ARTICLE_IDS: tuple[str, ...] = (
    "objectives-and-phases",
    "flexible-frequencies-and-urgency",
    "checkins-and-diagnosis",
    "if-then-and-recovery",
    "weekly-capacity-and-life-areas",
    "family-and-privacy",
    "quick-logging-and-honesty",
    "discipline-score-and-hard-task",
    "pwa-offline-and-security",
)

EXPECTED_TOOLTIP_MAP: dict[str, str] = {
    "execution-reality": "flexible-frequencies-and-urgency",
    "discipline-score": "discipline-score-and-hard-task",
    "hard-task-timer": "discipline-score-and-hard-task",
    "quick-logging": "quick-logging-and-honesty",
    "objectives-and-phases": "objectives-and-phases",
    "weekly-capacity": "weekly-capacity-and-life-areas",
    "checkpoints-and-diagnosis": "checkins-and-diagnosis",
    "if-then-and-recovery": "if-then-and-recovery",
    "sunday-weekly-review": "checkins-and-diagnosis",
    "task-requests": "family-and-privacy",
    "points-freezes-sharing": "family-and-privacy",
}

EXPECTED_SW_CACHE_NAME = "stride-pwa-v4"
EXPECTED_SW_PRECACHE_COUNT = 31

NODE_MEMORY_PRELUDE_JS = r"""
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { clearChildren, createMemoryDocument, el, svgEl } from "./ui/dom.js";

const PAYLOAD = process.env.STRIDE_NODE_PAYLOAD
  ? JSON.parse(process.env.STRIDE_NODE_PAYLOAD)
  : {};

function emitResult(data) {
  console.log("__STRIDE_E2E_JSON__:" + JSON.stringify(data));
}

function normalizeHelpTooltips(helpMod) {
  const raw = helpMod.HELP_TOOLTIPS;
  let list = [];
  const byTopicId = {};
  if (Array.isArray(raw)) {
    list = raw;
    for (const item of raw) {
      if (item && item.topicId) byTopicId[item.topicId] = item;
    }
  } else if (raw && typeof raw === "object") {
    list = Array.isArray(helpMod.HELP_TOOLTIP_LIST)
      ? helpMod.HELP_TOOLTIP_LIST
      : Object.values(raw);
    for (const [k, v] of Object.entries(raw)) {
      if (v && typeof v === "object") {
        byTopicId[v.topicId || k] = v;
      }
    }
  }
  return { raw, list, byTopicId };
}

function createTrackedMemoryDocument() {
  const doc = createMemoryDocument();
  doc.activeElement = doc.body;
  const origCreate = doc.createElement.bind(doc);
  const origCreateNS = doc.createElementNS.bind(doc);

  function instrumentNode(node) {
    const origSetAttr = node.setAttribute.bind(node);
    const origRemAttr = node.removeAttribute.bind(node);
    node.setAttribute = (k, v) => {
      origSetAttr(k, v);
      if (String(k).toLowerCase() === "hidden") {
        node._hiddenFlag = true;
      }
      if (String(k).toLowerCase() === "open") {
        node.open = true;
      }
    };
    node.removeAttribute = (k) => {
      origRemAttr(k);
      if (String(k).toLowerCase() === "hidden") {
        node._hiddenFlag = false;
      }
      if (String(k).toLowerCase() === "open") {
        node.open = false;
      }
    };
    Object.defineProperty(node, "hidden", {
      configurable: true,
      enumerable: true,
      get() {
        return node.hasAttribute("hidden");
      },
      set(val) {
        if (val) {
          origSetAttr("hidden", "");
          node._hiddenFlag = true;
        } else {
          origRemAttr("hidden");
          node._hiddenFlag = false;
        }
      },
    });
    node.focus = () => {
      doc.activeElement = node;
    };
    return node;
  }

  instrumentNode(doc.documentElement);
  instrumentNode(doc.head);
  instrumentNode(doc.body);

  doc.createElement = (tag) => instrumentNode(origCreate(tag));
  doc.createElementNS = (ns, tag) => instrumentNode(origCreateNS(ns, tag));
  return doc;
}

function isElementHidden(node) {
  if (!node) return true;
  let cur = node;
  while (cur && cur.nodeType === 1) {
    if (cur.hasAttribute("hidden")) return true;
    cur = cur.parentNode;
  }
  return false;
}

function getVisibleDetails(root) {
  if (!root) return [];
  return root.querySelectorAll("details").filter((d) => !isElementHidden(d));
}

function decodeHtmlEntities(str) {
  return String(str)
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&rarr;/g, "→")
    .replace(/&larr;/g, "←")
    .replace(/&mdash;/g, "—")
    .replace(/&ndash;/g, "–")
    .replace(/&times;/g, "×");
}

function hydrateHtmlFromString(htmlText) {
  const doc = createTrackedMemoryDocument();
  const voidTags = new Set([
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
  ]);
  const cleaned = htmlText
    .replace(/<!DOCTYPE[^>]*>/gi, "")
    .replace(/<!--[\s\S]*?-->/g, "");

  const tokenRe = /<\/?([a-zA-Z][a-zA-Z0-9:-]*)(\s[^>]*)?>|([^<]+)/g;
  const stack = [];
  let inSvg = false;
  let m;

  while ((m = tokenRe.exec(cleaned)) !== null) {
    const full = m[0];
    if (m[3] !== undefined) {
      const txt = m[3];
      if (stack.length > 0 && txt.trim().length > 0) {
        const parent = stack[stack.length - 1];
        parent.appendChild(doc.createTextNode(decodeHtmlEntities(txt.replace(/\s+/g, " ").trim())));
      }
      continue;
    }
    const rawTag = m[1];
    const tagLower = rawTag.toLowerCase();
    const attrChunk = m[2] || "";
    const isClosing = full.startsWith("</");
    const isSelfClosing = full.endsWith("/>") || voidTags.has(tagLower);

    if (isClosing) {
      if (tagLower === "svg") inSvg = false;
      for (let i = stack.length - 1; i >= 0; i -= 1) {
        if (stack[i].tagName.toLowerCase() === tagLower) {
          stack.length = i;
          break;
        }
      }
      continue;
    }

    let node;
    if (tagLower === "html") {
      node = doc.documentElement;
    } else if (tagLower === "head") {
      node = doc.head;
    } else if (tagLower === "body") {
      node = doc.body;
    } else {
      if (tagLower === "svg") inSvg = true;
      node = inSvg
        ? doc.createElementNS("http://www.w3.org/2000/svg", rawTag)
        : doc.createElement(tagLower);
      const parent = stack.length > 0 ? stack[stack.length - 1] : doc.body;
      parent.appendChild(node);
    }

    const attrRe = /([a-zA-Z_:][a-zA-Z0-9_.:-]*)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?/g;
    let am;
    const strippedAttr = attrChunk.replace(/\/\s*$/, "");
    while ((am = attrRe.exec(strippedAttr)) !== null) {
      const aName = am[1];
      const aVal =
        am[2] !== undefined
          ? decodeHtmlEntities(am[2])
          : am[3] !== undefined
            ? decodeHtmlEntities(am[3])
            : am[4] !== undefined
              ? decodeHtmlEntities(am[4])
              : "";
      node.setAttribute(aName, aVal);
    }

    if (!isSelfClosing) {
      stack.push(node);
      if (tagLower === "svg" && full.endsWith("/>")) {
        inSvg = false;
        stack.pop();
      }
    }
  }
  return doc;
}

function hydrateHtmlShell(relHtmlPath) {
  const htmlText = fs.readFileSync(relHtmlPath, "utf8");
  return hydrateHtmlFromString(htmlText);
}

function createMockWindow({ width = 375, height = 812, dark = false } = {}) {
  const winListeners = new Map();
  const win = {
    innerWidth: width,
    innerHeight: height,
    matchMedia: (q) => ({
      matches: Boolean(dark && String(q).includes("dark")),
      media: q,
      addEventListener() {},
      removeEventListener() {},
    }),
    addEventListener(type, fn) {
      if (!winListeners.has(type)) winListeners.set(type, []);
      winListeners.get(type).push(fn);
    },
    removeEventListener(type, fn) {
      const list = winListeners.get(type);
      if (!list) return;
      const idx = list.indexOf(fn);
      if (idx >= 0) list.splice(idx, 1);
    },
    dispatchEvent(evt) {
      const list = winListeners.get(evt.type) || [];
      for (const fn of [...list]) fn(evt);
    },
    navigator: { onLine: true },
  };
  return win;
}

let _inFlightFetches = 0;

function installApiSnapshotFetch(snapshot, extraHandlers = {}) {
  const stateCopy = structuredClone(snapshot);
  globalThis.fetch = async (urlPath, init = {}) => {
    _inFlightFetches += 1;
    try {
      const u = new URL(urlPath, "http://127.0.0.1:8086");
      const route = u.pathname;
      const method = (init.method || "GET").toUpperCase();
      const key = `${method} ${route}`;
      if (extraHandlers[key]) {
        const custom = await extraHandlers[key](u, init, stateCopy);
        return {
          ok: (custom.status || 200) < 400,
          status: custom.status || 200,
          headers: { get: (k) => (k.toLowerCase() === "content-type" ? "application/json" : null) },
          json: async () => custom.body,
          text: async () => JSON.stringify(custom.body),
        };
      }
      let payloadData = null;
      if (method === "GET" && route === "/api/auth/session") payloadData = stateCopy.session;
      else if (method === "GET" && route === "/api/today") payloadData = stateCopy.today;
      else if (method === "GET" && route === "/api/checkins") payloadData = stateCopy.checkins;
      else if (method === "GET" && route === "/api/goals") payloadData = stateCopy.goals;
      else if (method === "GET" && route === "/api/blueprints") payloadData = stateCopy.blueprints || { blueprints: [] };
      else if (method === "GET" && route === "/api/family") payloadData = stateCopy.family;
      else if (method === "GET" && route === "/api/me") payloadData = stateCopy.me;
      else if (method === "POST" && route === "/api/me/settings") {
        const patch = init.body ? JSON.parse(init.body) : {};
        stateCopy.me.user = { ...(stateCopy.me.user || {}), ...patch };
        stateCopy.today.user = { ...(stateCopy.today.user || {}), ...patch };
        payloadData = { user: stateCopy.me.user };
      } else {
        payloadData = { ok: true };
      }
      return {
        ok: true,
        status: 200,
        headers: { get: (k) => (k.toLowerCase() === "content-type" ? "application/json" : null) },
        json: async () => structuredClone(payloadData),
        text: async () => JSON.stringify(payloadData),
      };
    } finally {
      _inFlightFetches -= 1;
    }
  };
}

function installBridgeFetch(baseUrl) {
  const realFetch = globalThis.fetch;
  globalThis.fetch = async (input, init = {}) => {
    _inFlightFetches += 1;
    try {
      const target =
        typeof input === "string" && input.startsWith("/")
          ? `${baseUrl}${input}`
          : input;
      return await realFetch(target, init);
    } finally {
      _inFlightFetches -= 1;
    }
  };
}

async function flushAsync(cycles = 4) {
  for (let i = 0; i < 200; i += 1) {
    await new Promise((r) => setTimeout(r, 5));
    if (_inFlightFetches === 0 && i >= cycles) {
      break;
    }
  }
}

function dispatchOutsideTap(doc, outsideEl) {
  for (const type of ["pointerdown", "mousedown", "click"]) {
    doc.dispatchEvent({ type, target: outsideEl, preventDefault() {} });
  }
}

function dispatchEscapeKey(doc, targetEl = null) {
  const evt = { type: "keydown", key: "Escape", code: "Escape", preventDefault() {} };
  if (targetEl && typeof targetEl.dispatchEvent === "function") {
    targetEl.dispatchEvent(evt);
  }
  doc.dispatchEvent(evt);
}

function invokeRenderHelpView(
  helpMod,
  container,
  { articleId = null, previousTab = "today", onBack = () => {} } = {},
  doc
) {
  return helpMod.renderHelpView(container, {
    activeHelpArticleId: articleId,
    activeArticleId: articleId,
    articleId,
    previousTab,
    onBack,
    onNavigate: () => onBack(),
    state: {
      activeTab: "help",
      previousTab,
      activeHelpArticleId: articleId,
    },
    actions: {
      onBack,
      onCloseHelp: onBack,
      onOpenHelp: () => {},
      onNavigate: () => onBack(),
    },
    doc,
  });
}

function evaluateServiceWorkerInVm({ swRelPath = "../sw.js", swSource = null } = {}) {
  const swCode = swSource !== null ? swSource : fs.readFileSync(swRelPath, "utf8");
  const listeners = new Map();
  const cacheBuckets = new Map();
  let skipWaitingCalled = false;
  let claimCalled = false;
  let simulatedFetchImpl = async () => ({
    ok: true,
    status: 200,
    clone() {
      return this;
    },
  });

  const fakeCaches = {
    async open(name) {
      if (!cacheBuckets.has(name)) {
        cacheBuckets.set(name, new Map());
      }
      const bucket = cacheBuckets.get(name);
      return {
        async addAll(urls) {
          for (const u of urls) {
            bucket.set(u, { status: 200, ok: true, url: u });
          }
        },
        async put(req, res) {
          const key = typeof req === "string" ? req : req.url;
          bucket.set(key, res);
        },
      };
    },
    async keys() {
      return Array.from(cacheBuckets.keys());
    },
    async delete(name) {
      return cacheBuckets.delete(name);
    },
    async match(req) {
      const key = typeof req === "string" ? req : req.url;
      for (const bucket of cacheBuckets.values()) {
        if (bucket.has(key)) return bucket.get(key);
        const pathOnly = key.startsWith("https://stride.example")
          ? key.slice("https://stride.example".length) || "/"
          : key;
        if (bucket.has(pathOnly)) return bucket.get(pathOnly);
      }
      return undefined;
    },
  };

  class FakeResponse {
    constructor(body, init = {}) {
      this.body = body;
      this.status = init.status || 200;
      this.ok = this.status >= 200 && this.status < 300;
    }
    clone() {
      return new FakeResponse(this.body, { status: this.status });
    }
  }

  const selfObj = {
    location: new URL("https://stride.example/sw.js"),
    addEventListener(type, fn) {
      listeners.set(type, fn);
    },
    skipWaiting: async () => {
      skipWaitingCalled = true;
    },
    clients: {
      claim: async () => {
        claimCalled = true;
      },
      matchAll: async () => [],
      openWindow: async () => {},
    },
    registration: {
      showNotification: async () => {},
    },
  };

  const context = vm.createContext({
    self: selfObj,
    caches: fakeCaches,
    fetch: (req) => simulatedFetchImpl(req),
    URL,
    Response: FakeResponse,
    Promise,
  });
  vm.runInContext(swCode, context);

  return {
    listeners,
    cacheBuckets,
    FakeResponse,
    getSkipWaiting: () => skipWaitingCalled,
    getClaim: () => claimCalled,
    setSimulatedFetch: (fn) => {
      simulatedFetchImpl = fn;
    },
  };
}
"""


def run_node_esm(
    body_js: str,
    payload: dict[str, Any] | None = None,
    *,
    with_dom_prelude: bool = True,
    timeout: int = 30,
) -> dict[str, Any]:
    """Executes an ES-module script in Node v22 (`cwd=static/js`) and parses sentinel JSON."""
    assert JS_DIR.is_dir(), f"Missing Stride static/js directory: {JS_DIR}"
    full_js = f"{NODE_MEMORY_PRELUDE_JS}\n{body_js}" if with_dom_prelude else body_js
    env = {
        **os.environ,
        "STRIDE_NODE_PAYLOAD": json.dumps(payload or {}),
    }
    proc = subprocess.run(
        ["node", "--input-type=module", "-"],
        input=full_js,
        cwd=str(JS_DIR),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    assert proc.returncode == 0, (
        f"Node ESM probe failed (rc={proc.returncode}):\n"
        f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    sentinel_lines = [
        line[len(JSON_SENTINEL) :]
        for line in proc.stdout.splitlines()
        if line.startswith(JSON_SENTINEL)
    ]
    assert sentinel_lines, (
        f"Node ESM probe emitted no {JSON_SENTINEL} payload:\n"
        f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    parsed = json.loads(sentinel_lines[-1])
    assert isinstance(parsed, dict), f"Expected JSON object from Node probe, got {type(parsed)}"
    return parsed


@contextlib.contextmanager
def live_stride_http_bridge(client: StrideE2EClient) -> Iterator[str]:
    """Bridges Node v22 `fetch` over ephemeral 127.0.0.1 HTTP to an in-process StrideE2EClient."""
    lock = threading.Lock()
    hop_by_hop = {"connection", "keep-alive", "transfer-encoding", "content-length", "host"}

    class _BridgeHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _forward(self, method: str) -> None:
            content_len = int(self.headers.get("Content-Length") or "0")
            raw_body = self.rfile.read(content_len) if content_len > 0 else None
            fwd_headers: dict[str, str] = {}
            for k, v in self.headers.items():
                if k.lower() in ("x-csrf-token", "range", "accept", "content-type"):
                    fwd_headers[k] = v

            with lock:
                resp = client.http.request(
                    method,
                    self.path,
                    content=raw_body,
                    headers=fwd_headers,
                )
                status = resp.status_code
                resp_headers = list(resp.headers.items())
                resp_bytes = resp.content

            self.send_response(status)
            for hk, hv in resp_headers:
                if hk.lower() not in hop_by_hop and hk.lower() != "set-cookie":
                    self.send_header(hk, hv)
            self.send_header("Content-Length", str(len(resp_bytes)))
            self.end_headers()
            if resp_bytes:
                self.wfile.write(resp_bytes)

        def do_GET(self) -> None:
            self._forward("GET")

        def do_POST(self) -> None:
            self._forward("POST")

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _BridgeHandler)
    server.daemon_threads = True
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def capture_live_api_snapshot(auth_client: StrideE2EClient) -> dict[str, Any]:
    """Captures live authenticated FastAPI BFF JSON responses for Node MemoryDocument hydration."""
    endpoints = {
        "session": "/api/auth/session",
        "today": "/api/today",
        "checkins": "/api/checkins?period=this_week",
        "goals": "/api/goals",
        "blueprints": "/api/blueprints",
        "family": "/api/family",
        "me": "/api/me",
    }
    snapshot: dict[str, Any] = {}
    for key, path in endpoints.items():
        res = auth_client.get(path)
        assert res.status_code == 200, f"GET {path} failed ({res.status_code}): {res.text}"
        snapshot[key] = res.json()
    return snapshot


def build_minimal_png_bytes(*, width: int, height: int, color_type: int) -> bytes:
    """Builds a minimal valid RFC 2083 PNG buffer for `color_type` 2 (RGB) or 6 (RGBA)."""
    channels = 4 if color_type == 6 else 3
    row = b"\x00" + (b"\xf7\xf6\xf2\xff"[:channels] * width)
    raw = row * height
    compressed = zlib.compress(raw, level=1)

    def _chunk(ctype: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        return struct.pack(">I4s", len(payload), ctype) + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)
    return PNG_SIGNATURE + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", compressed) + _chunk(b"IEND", b"")


def inspect_rgba_png(
    png_path: Path,
    *,
    expected_size: tuple[int, int] | None = None,
) -> dict[str, Any]:
    """Validates RFC 2083 8-bit RGBA (`color_type=6`) PNG signature, CRCs, and distinct colors."""
    assert png_path.is_file(), f"Missing PNG deliverable: {png_path}"
    data = png_path.read_bytes()
    errors: list[str] = []
    if len(data) < 33 or data[:8] != PNG_SIGNATURE:
        return {"valid": False, "errors": ["Invalid PNG signature"]}

    pos = 8
    chunk_types: list[bytes] = []
    idat_buf = bytearray()
    width = height = bit_depth = color_type = interlace = -1

    while pos < len(data):
        if pos + 8 > len(data):
            errors.append(f"Truncated PNG chunk header at {pos}")
            break
        length, ctype = struct.unpack(">I4s", data[pos : pos + 8])
        end_payload = pos + 8 + length
        if end_payload + 4 > len(data):
            errors.append(f"Truncated PNG chunk payload for {ctype!r}")
            break
        payload = data[pos + 8 : end_payload]
        (expected_crc,) = struct.unpack(">I", data[end_payload : end_payload + 4])
        actual_crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        if actual_crc != expected_crc:
            errors.append(f"CRC32 mismatch in {ctype!r}")
        chunk_types.append(ctype)
        if ctype == b"IHDR":
            if length != 13:
                errors.append(f"Invalid IHDR length {length}")
            else:
                width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(
                    ">IIBBBBB", payload
                )
                if comp != 0 or filt != 0 or interlace not in (0, 1):
                    errors.append("Invalid IHDR compression/filter/interlace")
        elif ctype == b"IDAT":
            idat_buf.extend(payload)
        pos = end_payload + 4

    if not chunk_types or chunk_types[0] != b"IHDR":
        errors.append("First chunk must be IHDR")
    if not chunk_types or chunk_types[-1] != b"IEND":
        errors.append("Last chunk must be IEND")
    if bit_depth != 8 or color_type != 6:
        errors.append(f"Expected bit_depth=8, color_type=6; got {bit_depth}, {color_type}")
    if expected_size is not None and (width, height) != expected_size:
        errors.append(f"Expected dimensions {expected_size}, got {(width, height)}")

    raw_scanline_bytes = 0
    distinct_sampled_colors = 0
    if not idat_buf:
        errors.append("Missing IDAT data")
    else:
        decompressed = zlib.decompress(bytes(idat_buf))
        raw_scanline_bytes = len(decompressed)
        expected_raw = height * (1 + width * 4)
        if interlace == 0 and raw_scanline_bytes != expected_raw:
            errors.append(f"Expected {expected_raw} scanline bytes, got {raw_scanline_bytes}")
        if width > 0 and height > 0 and raw_scanline_bytes == expected_raw:
            stride = 1 + width * 4
            sampled: set[tuple[int, int, int, int]] = set()
            # Reconstruct Sub/Up/None unfiltering on filter=0 rows or sample raw byte quadruples
            prev_row = bytearray(width * 4)
            cur_row = bytearray(width * 4)
            for row_idx in range(height):
                row_off = row_idx * stride
                ftype = decompressed[row_off]
                raw_row = decompressed[row_off + 1 : row_off + stride]
                for i in range(width * 4):
                    x = raw_row[i]
                    a = cur_row[i - 4] if i >= 4 else 0
                    b = prev_row[i]
                    c = prev_row[i - 4] if i >= 4 else 0
                    if ftype == 0:
                        val = x
                    elif ftype == 1:
                        val = (x + a) & 0xFF
                    elif ftype == 2:
                        val = (x + b) & 0xFF
                    elif ftype == 3:
                        val = (x + ((a + b) >> 1)) & 0xFF
                    elif ftype == 4:
                        p = a + b - c
                        pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                        pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                        val = (x + pr) & 0xFF
                    else:
                        val = x
                    cur_row[i] = val
                if row_idx % 24 == 0:
                    for col_idx in range(0, width, 24):
                        px = col_idx * 4
                        sampled.add(
                            (cur_row[px], cur_row[px + 1], cur_row[px + 2], cur_row[px + 3])
                        )
                prev_row[:] = cur_row
            distinct_sampled_colors = len(sampled)

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "width": width,
        "height": height,
        "bit_depth": bit_depth,
        "color_type": color_type,
        "raw_scanline_bytes": raw_scanline_bytes,
        "distinct_sampled_colors": distinct_sampled_colors,
    }


def parse_csp_directives(csp_header: str) -> dict[str, list[str]]:
    """Parses a Content-Security-Policy header into `{directive: [tokens...]}`."""
    assert csp_header and csp_header.strip(), "Empty Content-Security-Policy header"
    assert "," not in csp_header, f"Multiple comma-joined CSP headers forbidden: {csp_header!r}"
    directives: dict[str, list[str]] = {}
    for raw_part in csp_header.split(";"):
        part = raw_part.strip()
        if not part:
            continue
        tokens = part.split()
        name = tokens[0].lower()
        assert name not in directives, f"Duplicate CSP directive {name!r}"
        directives[name] = tokens[1:]
    return directives


def assert_stride_hygiene(target_paths: Iterable[Path] | None = None) -> None:
    """Asserts 14-line Eri Santos Apache-2.0 headers on `.py` files and zero boundary leaks."""
    paths = (
        sorted(target_paths)
        if target_paths is not None
        else sorted(STRIDE_ROOT.rglob("*"))
    )
    checked = 0
    for path in paths:
        if not path.is_file() or ".venv" in path.parts or "__pycache__" in path.parts:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        checked += 1
        if path.suffix == ".py":
            lines = text.splitlines()
            assert len(lines) >= 14, f"Short header (<14 lines) in {path}"
            assert lines[0].strip() == EXPECTED_APACHE_COPYRIGHT, f"Header mismatch in {path}"
            assert "SPDX-License-Identifier: Apache-2.0" in lines[1], f"Missing SPDX in {path}"
        for needle in FORBIDDEN_BOUNDARY_NEEDLES:
            hay = text.lower() if "@" in needle else text
            assert needle not in hay, f"Forbidden boundary token found in {path}"
    assert checked > 0, "Expected at least 1 UTF-8 file checked for hygiene"


def assert_demo_directory_untouched() -> None:
    """Asserts `demos/personal-ai-coach-todo/` had zero source edits since Stride started."""
    demo_dir = REPO_ROOT / "demos" / "personal-ai-coach-todo"
    assert demo_dir.is_dir(), f"Missing reference demo directory: {demo_dir}"
    git_proc = subprocess.run(
        ["git", "status", "--porcelain", "--", "demos/personal-ai-coach-todo/"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    if git_proc.stdout.strip():
        for src in demo_dir.rglob("*"):
            if not src.is_file():
                continue
            if any(part in src.parts for part in (".venv", "__pycache__", ".pytest_cache", "data")):
                continue
            assert src.stat().st_mtime < STRIDE_BUILD_START_TS, (
                f"demos/personal-ai-coach-todo file modified during Stride work: {src}"
            )


__all__ = [
    "CSS_DIR",
    "EXPECTED_APACHE_COPYRIGHT",
    "EXPECTED_ARTICLE_IDS",
    "EXPECTED_HELP_CATEGORIES",
    "EXPECTED_SW_CACHE_NAME",
    "EXPECTED_SW_PRECACHE_COUNT",
    "EXPECTED_TOOLTIP_MAP",
    "FORBIDDEN_BOUNDARY_NEEDLES",
    "JSON_SENTINEL",
    "JS_DIR",
    "NODE_MEMORY_PRELUDE_JS",
    "PNG_SIGNATURE",
    "STATIC_DIR",
    "STRIDE_BUILD_START_TS",
    "assert_demo_directory_untouched",
    "assert_stride_hygiene",
    "build_minimal_png_bytes",
    "capture_live_api_snapshot",
    "inspect_rgba_png",
    "live_stride_http_bridge",
    "parse_csp_directives",
    "run_node_esm",
    "strip_js_comments",
]
