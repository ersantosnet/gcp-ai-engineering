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
"""Shared opaque-box E2E helpers for Stride Help Center, '?' popovers, SW, and HyperFrames media."""

from __future__ import annotations

import contextlib
import http.server
import json
import os
import re
import struct
import subprocess
import sys
import threading
import wave
import zlib
from collections.abc import Iterable, Iterator
from datetime import UTC, datetime
from html.parser import HTMLParser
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
MEDIA_DIR = STATIC_DIR / "media"
VIDEO_DIR = STRIDE_ROOT / "video"

MP4_PATH = MEDIA_DIR / "stride-overview-30s.mp4"
POSTER_PNG_PATH = MEDIA_DIR / "stride-overview-poster.png"
VTT_PATH = MEDIA_DIR / "stride-overview-30s.vtt"

HYPERFRAMES_HTML_PATH = VIDEO_DIR / "stride_explainer_30s.html"
SOUNDTRACK_SCRIPT_PATH = VIDEO_DIR / "synthesize_soundtrack.py"
RENDER_SCRIPT_PATH = VIDEO_DIR / "render_hyperframes.mjs"

FFPROBE_BIN = Path("/usr/bin/ffprobe")
FFMPEG_BIN = Path("/usr/bin/ffmpeg")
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

EXPECTED_ARTICLE_IDS: tuple[str, ...] = (
    "pace-and-core-loop",
    "quick-logging-and-honesty",
    "master-plan-and-capacity",
    "consistency-score-and-points",
    "hard-task-and-reasons",
    "goals-and-measurements",
    "family-and-privacy",
    "iphone-pwa-and-reminders",
    "habit-playbook",
)

EXPECTED_VIDEO_CHAPTERS: tuple[tuple[str, float, float], ...] = (
    ("0:00", 0.0, 4.5),
    ("0:05", 4.5, 9.5),
    ("0:10", 9.5, 16.0),
    ("0:16", 16.0, 21.5),
    ("0:22", 21.5, 26.0),
    ("0:26", 26.0, 30.0),
)

EXPECTED_TOOLTIP_MAP: dict[str, str] = {
    "discipline-score": "consistency-score-and-points",
    "pace-and-catch-up": "pace-and-core-loop",
    "hard-task-timer": "hard-task-and-reasons",
    "quick-logging": "quick-logging-and-honesty",
    "capacity-strip": "master-plan-and-capacity",
    "master-time-budget": "master-plan-and-capacity",
    "sunday-weekly-review": "master-plan-and-capacity",
    "outcome-metrics": "goals-and-measurements",
    "task-requests": "family-and-privacy",
    "points-freezes-sharing": "family-and-privacy",
    "cue-stack-and-swap": "habit-playbook",
    "identity-and-plateau": "habit-playbook",
}

WEBVTT_CUE_TIMING_RE = re.compile(
    r"^(?:(\d{2}):)?(\d{2}):(\d{2}\.\d{3})\s*-->\s*(?:(\d{2}):)?(\d{2}):(\d{2}\.\d{3})(?:\s+.*)?$"
)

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

function getVideoSource(videoEl) {
  if (!videoEl) return null;
  if (videoEl.getAttribute("src")) return videoEl.getAttribute("src");
  const sourceEl = videoEl.querySelector("source");
  return sourceEl ? sourceEl.getAttribute("src") : null;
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
      else if (method === "GET" && route === "/api/plan") payloadData = stateCopy.plan;
      else if (method === "GET" && route === "/api/goals") payloadData = stateCopy.goals;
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
        "plan": "/api/plan?period=today",
        "goals": "/api/goals",
        "family": "/api/family",
        "me": "/api/me",
    }
    snapshot: dict[str, Any] = {}
    for key, path in endpoints.items():
        res = auth_client.get(path)
        assert res.status_code == 200, f"GET {path} failed ({res.status_code}): {res.text}"
        snapshot[key] = res.json()
    return snapshot


def probe_mp4_streams_and_format(mp4_path: Path = MP4_PATH) -> dict[str, Any]:
    """Inspects MP4 video/audio streams and container duration using `/usr/bin/ffprobe`."""
    assert mp4_path.is_file(), f"Missing rendered MP4 deliverable: {mp4_path}"
    assert FFPROBE_BIN.is_file(), f"Missing ffprobe binary at {FFPROBE_BIN}"
    proc = subprocess.run(
        [
            str(FFPROBE_BIN),
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(mp4_path),
        ],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert proc.returncode == 0, f"ffprobe failed on {mp4_path}:\n{proc.stderr}"
    raw = json.loads(proc.stdout)
    streams = raw.get("streams", [])
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    assert video_stream is not None, f"No video stream in {mp4_path}"
    assert audio_stream is not None, f"No audio stream in {mp4_path}"
    fmt = raw.get("format", {})
    return {
        "raw": raw,
        "format": fmt,
        "video_stream": video_stream,
        "audio_stream": audio_stream,
        "duration": float(fmt.get("duration", 0.0)),
        "size_bytes": mp4_path.stat().st_size,
    }


def parse_mp4_top_level_boxes(data: bytes) -> list[tuple[bytes, int, int]]:
    """Walks top-level ISO-BMFF boxes returning `(box_type, offset, box_size)`."""
    boxes: list[tuple[bytes, int, int]] = []
    pos = 0
    total = len(data)
    assert total >= 16, f"ISO-BMFF payload too short ({total} bytes)"
    while pos < total:
        assert pos + 8 <= total, f"Truncated ISO-BMFF box header at offset {pos}"
        size32, box_type = struct.unpack(">I4s", data[pos : pos + 8])
        if size32 == 1:
            assert pos + 16 <= total, f"Truncated 64-bit ISO-BMFF header at offset {pos}"
            (box_size,) = struct.unpack(">Q", data[pos + 8 : pos + 16])
            assert box_size >= 16, f"Invalid 64-bit ISO-BMFF size {box_size} at offset {pos}"
        elif size32 == 0:
            box_size = total - pos
        else:
            assert size32 >= 8, f"Invalid ISO-BMFF box size {size32} at offset {pos}"
            box_size = size32
        assert pos + box_size <= total, (
            f"Truncated ISO-BMFF box {box_type!r} at {pos} (size={box_size}, total={total})"
        )
        boxes.append((box_type, pos, box_size))
        pos += box_size
    assert pos == total, f"ISO-BMFF box walk ended at {pos} != {total}"
    return boxes


def inspect_iso_bmff_atoms(mp4_path: Path = MP4_PATH) -> dict[str, Any]:
    """Parses ISO-BMFF top-level atoms and checks `ftyp` header and `moov < mdat` fast-start."""
    assert mp4_path.is_file(), f"Missing MP4 deliverable: {mp4_path}"
    data = mp4_path.read_bytes()
    boxes = parse_mp4_top_level_boxes(data)
    atoms = [b_type.decode("latin1") for b_type, _, _ in boxes]
    moov_off = next((off for b_type, off, _ in boxes if b_type == b"moov"), None)
    mdat_off = next((off for b_type, off, _ in boxes if b_type == b"mdat"), None)
    major_brand = data[8:12].decode("latin1") if len(data) >= 12 and data[4:8] == b"ftyp" else ""
    return {
        "has_ftyp_header": len(data) >= 8 and data[4:8] == b"ftyp",
        "major_brand": major_brand,
        "atoms": atoms,
        "boxes": boxes,
        "moov_offset": moov_off,
        "mdat_offset": mdat_off,
        "is_faststart": moov_off is not None and mdat_off is not None and moov_off < mdat_off,
    }


def run_soundtrack_synthesizer(tmp_dir: Path, filename: str = "test_soundtrack.wav") -> Path:
    """Runs `video/synthesize_soundtrack.py` into `tmp_dir / filename` using stdlib Python."""
    assert SOUNDTRACK_SCRIPT_PATH.is_file(), (
        f"Missing soundtrack synthesizer deliverable: {SOUNDTRACK_SCRIPT_PATH}"
    )
    target = tmp_dir / filename
    attempts = [
        [sys.executable, "-B", str(SOUNDTRACK_SCRIPT_PATH), "--output", str(target)],
        [sys.executable, "-B", str(SOUNDTRACK_SCRIPT_PATH), "-o", str(target)],
        [sys.executable, "-B", str(SOUNDTRACK_SCRIPT_PATH), str(target)],
    ]
    last_err = ""
    for cmd in attempts:
        proc = subprocess.run(
            cmd,
            cwd=str(tmp_dir),
            capture_output=True,
            text=True,
            timeout=25,
            check=False,
        )
        if proc.returncode == 0 and target.is_file():
            break
        last_err = f"cmd={cmd} rc={proc.returncode} stderr={proc.stderr}"
    else:
        proc = subprocess.run(
            [sys.executable, "-B", str(SOUNDTRACK_SCRIPT_PATH)],
            cwd=str(tmp_dir),
            capture_output=True,
            text=True,
            timeout=25,
            check=False,
        )
        assert proc.returncode == 0, (
            f"synthesize_soundtrack.py failed:\n{last_err}\nfallback stderr={proc.stderr}"
        )
        wavs = sorted(tmp_dir.rglob("*.wav"))
        if wavs:
            target.write_bytes(wavs[0].read_bytes())
        else:
            video_wavs = sorted(VIDEO_DIR.glob("*.wav"))
            assert video_wavs, "synthesize_soundtrack.py emitted no .wav file"
            target.write_bytes(video_wavs[0].read_bytes())

    with wave.open(str(target), "rb") as wf:
        assert wf.getnframes() > 0, f"Synthesized WAV {target} has 0 frames"
    return target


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
    png_path: Path = POSTER_PNG_PATH,
    *,
    expected_size: tuple[int, int] | None = (1080, 1920),
) -> dict[str, Any]:
    """Validates RFC 2083 8-bit RGBA (`color_type=6`) PNG signature, CRCs, and distinct colors."""
    assert png_path.is_file(), f"Missing poster PNG deliverable: {png_path}"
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


def _vtt_ts_to_seconds(hh: str | None, mm: str, ss_mmm: str) -> float:
    hours = int(hh) if hh else 0
    minutes = int(mm)
    seconds = float(ss_mmm)
    return hours * 3600.0 + minutes * 60.0 + seconds


def parse_webvtt_cues(vtt_text: str) -> list[dict[str, Any]]:
    """Parses UTF-8 WebVTT text into a list of `{start, end, text}` cue dicts."""
    normalized = vtt_text.lstrip("\ufeff").replace("\r\n", "\n")
    lines = normalized.split("\n")
    assert lines and lines[0].strip().startswith("WEBVTT"), "WebVTT file must start with WEBVTT"

    blocks = re.split(r"\n\s*\n", normalized.strip())
    cues: list[dict[str, Any]] = []
    for block in blocks[1:]:
        blines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not blines or blines[0].startswith("NOTE") or blines[0].startswith("STYLE"):
            continue
        timing_idx = 0
        match = WEBVTT_CUE_TIMING_RE.match(blines[0])
        if match is None and len(blines) >= 2:
            timing_idx = 1
            match = WEBVTT_CUE_TIMING_RE.match(blines[1])
        assert match is not None, f"Invalid WebVTT cue timing block: {block!r}"
        start_sec = _vtt_ts_to_seconds(match.group(1), match.group(2), match.group(3))
        end_sec = _vtt_ts_to_seconds(match.group(4), match.group(5), match.group(6))
        cue_text = " ".join(blines[timing_idx + 1 :]).strip()
        cues.append(
            {
                "start": start_sec,
                "end": end_sec,
                "start_sec": start_sec,
                "end_sec": end_sec,
                "text": cue_text,
            }
        )
    return cues


def parse_and_validate_webvtt(vtt_path: Path = VTT_PATH) -> dict[str, Any]:
    """Reads and validates `stride-overview-30s.vtt` cues, boundaries, and hygiene."""
    assert vtt_path.is_file(), f"Missing WebVTT captions deliverable: {vtt_path}"
    text = vtt_path.read_text(encoding="utf-8")
    errors: list[str] = []
    for needle in FORBIDDEN_BOUNDARY_NEEDLES:
        hay = text.lower() if "@" in needle else text
        if needle in hay:
            errors.append(f"Forbidden boundary token in {vtt_path}")
    if "<script" in text.lower():
        errors.append("Forbidden <script tag in WebVTT")
    if not text.lstrip("\ufeff").startswith("WEBVTT"):
        errors.append("Missing WEBVTT header on line 1")
        return {"valid": False, "errors": errors, "cues": []}

    cues = parse_webvtt_cues(text)
    if len(cues) < 6:
        errors.append(f"Expected >= 6 cues, got {len(cues)}")
    for idx, cue in enumerate(cues):
        if not (cue["start"] < cue["end"]):
            errors.append(f"Cue {idx} non-positive duration: {cue}")
        if not cue["text"]:
            errors.append(f"Cue {idx} has empty text")
        if idx > 0 and cue["start"] < cues[idx - 1]["end"] - 1e-6:
            errors.append(f"Cue {idx} overlaps prior cue: {cues[idx - 1]} vs {cue}")
    if cues:
        if abs(cues[0]["start"] - 0.0) > 0.05:
            errors.append(f"First cue must start at ~0.0s, got {cues[0]['start']}")
        if abs(cues[-1]["end"] - 30.0) > 0.05:
            errors.append(f"Last cue must end at ~30.0s, got {cues[-1]['end']}")

    return {"valid": len(errors) == 0, "errors": errors, "cues": cues, "raw_text": text}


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


class _HyperFramesHTMLInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.root_attrs: dict[str, str] | None = None
        self.external_scripts: list[str] = []
        self.inline_scripts: list[str] = []
        self.styles: list[str] = []
        self.clips: list[dict[str, Any]] = []
        self.video_clips: list[dict[str, str]] = []
        self.all_ids: list[str] = []
        self.all_text_chunks: list[str] = []
        self._capture_tag: str | None = None
        self._capture_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k: (v if v is not None else "") for k, v in attrs}
        tag_lower = tag.lower()
        if attr_map.get("id"):
            self.all_ids.append(attr_map["id"])
        if "data-composition-id" in attr_map and self.root_attrs is None:
            self.root_attrs = attr_map
        classes = set(attr_map.get("class", "").split())
        if "clip" in classes:
            if tag_lower == "video":
                self.video_clips.append(attr_map)
            self.clips.append(
                {
                    "tag": tag_lower,
                    "id": attr_map.get("id", ""),
                    "classes": sorted(classes),
                    "data_start": attr_map.get("data-start"),
                    "data_duration": attr_map.get("data-duration"),
                    "data_track_index": attr_map.get("data-track-index", "0"),
                    "attrs": attr_map,
                }
            )
        if tag_lower == "script":
            src = attr_map.get("src", "").strip()
            if src:
                self.external_scripts.append(src)
            else:
                self._capture_tag = "script"
                self._capture_buf = []
        elif tag_lower == "style":
            self._capture_tag = "style"
            self._capture_buf = []

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        if self._capture_tag == tag_lower:
            body = "".join(self._capture_buf)
            if tag_lower == "script":
                self.inline_scripts.append(body)
            elif tag_lower == "style":
                self.styles.append(body)
            self._capture_tag = None
            self._capture_buf = []

    def handle_data(self, data: str) -> None:
        if self._capture_tag is not None:
            self._capture_buf.append(data)
        else:
            stripped = data.strip()
            if stripped:
                self.all_text_chunks.append(stripped)


def inspect_hyperframes_composition(html_path: Path = HYPERFRAMES_HTML_PATH) -> dict[str, Any]:
    """Parses `video/stride_explainer_30s.html` and extracts HyperFrames composition metadata."""
    assert html_path.is_file(), f"Missing HyperFrames HTML composition: {html_path}"
    raw_html = html_path.read_text(encoding="utf-8")
    parser = _HyperFramesHTMLInspector()
    parser.feed(raw_html)
    joined_styles = "\n".join(parser.styles)
    joined_text = re.sub(r"\s+", " ", " ".join(parser.all_text_chunks)).strip()
    return {
        "raw_html": raw_html,
        "root_attrs": parser.root_attrs,
        "external_scripts": parser.external_scripts,
        "inline_scripts": parser.inline_scripts,
        "styles": parser.styles,
        "joined_styles": joined_styles,
        "clips": parser.clips,
        "video_clips": parser.video_clips,
        "all_ids": parser.all_ids,
        "rendered_text": joined_text,
    }


def evaluate_hyperframes_timeline_in_node(
    html_path: Path = HYPERFRAMES_HTML_PATH,
    sample_times: list[float] | None = None,
) -> dict[str, Any]:
    """Executes `stride_explainer_30s.html`'s GSAP timeline and playback driver in `node:vm`."""
    parsed = inspect_hyperframes_composition(html_path)
    assert parsed["root_attrs"] is not None, "Missing [data-composition-id] root element"
    assert len(parsed["inline_scripts"]) >= 1, "Expected inline GSAP timeline/driver scripts"

    times = (
        sample_times
        if sample_times is not None
        else [0.0, 2.0, 4.5, 6.0, 9.5, 12.0, 16.0, 18.5, 21.5, 23.5, 26.0, 28.0, 30.0]
    )

    vm_runner_js = r"""
    const { compId, compStart, clipsMeta, allIds, inlineScripts, sampleEntries } = PAYLOAD;

    function makeDummyEl({
      id = "",
      classes = [],
      dataset = {},
      hasStartAttr = false,
      hasDurationAttr = false,
    } = {}) {
      return {
        id,
        _hasStartAttr: hasStartAttr,
        _hasDurationAttr: hasDurationAttr,
        children: [],
        appendChild(ch) {
          return ch;
        },
        removeChild(ch) {
          return ch;
        },
        classList: {
          contains: (c) => classes.includes(c),
          add() {},
          remove() {},
          toggle() {},
        },
        dataset: { ...dataset },
        style: { visibility: "hidden" },
        textContent: "",
        getAttribute(k) {
          if (k === "id") return id;
          if (k.startsWith("data-")) {
            const camel = k
              .slice(5)
              .replace(/-([a-z])/g, (_, ch) => ch.toUpperCase());
            return this.dataset[camel] ?? null;
          }
          return null;
        },
        setAttribute() {},
        querySelector: () => makeDummyEl(),
        querySelectorAll: () => [],
      };
    }

    const compRoot = makeDummyEl({
      id: "composition",
      dataset: {
        compositionId: compId,
        start: String(compStart),
        width: "1080",
        height: "1920",
      },
    });
    compRoot.getAttribute = (k) => {
      if (k === "data-composition-id") return compId;
      if (k === "data-start") return String(compStart);
      if (k === "data-width") return "1080";
      if (k === "data-height") return "1920";
      return null;
    };

    const clipDomNodes = clipsMeta.map((c) =>
      makeDummyEl({
        id: c.id,
        classes: c.classes,
        hasStartAttr: c.data_start !== null && c.data_start !== undefined,
        hasDurationAttr: c.data_duration !== null && c.data_duration !== undefined,
        dataset: {
          start: String(c.data_start ?? ""),
          duration: String(c.data_duration ?? ""),
          trackIndex: String(c.data_track_index ?? "0"),
        },
      })
    );

    const idMap = new Map();
    idMap.set("composition", compRoot);
    for (const cNode of clipDomNodes) {
      if (cNode.id) idMap.set(cNode.id, cNode);
    }
    for (const extraId of allIds) {
      if (!idMap.has(extraId)) {
        idMap.set(extraId, makeDummyEl({ id: extraId }));
      }
    }

    function queryDummyAll(sel) {
      const s = String(sel || "");
      if (s.includes(".clip")) {
        if (s.includes("data-start") && s.includes("data-duration")) {
          return clipDomNodes.filter(
            (n) =>
              n._hasStartAttr &&
              n._hasDurationAttr &&
              n.dataset.start !== "" &&
              n.dataset.duration !== ""
          );
        }
        return clipDomNodes;
      }
      if (s.startsWith("#")) {
        const hit = idMap.get(sel.slice(1));
        return hit ? [hit] : [];
      }
      return [makeDummyEl()];
    }

    function queryDummyOne(sel) {
      const s = String(sel || "");
      if (s.includes("data-composition-id") || s === "#composition") {
        return compRoot;
      }
      if (s.startsWith("#")) {
        return idMap.get(s.slice(1)) || makeDummyEl({ id: s.slice(1) });
      }
      if (s.includes(".clip")) {
        return queryDummyAll(s)[0] || null;
      }
      return makeDummyEl();
    }

    compRoot.querySelector = queryDummyOne;
    compRoot.querySelectorAll = queryDummyAll;

    const fakeDoc = {
      body: makeDummyEl({ id: "body" }),
      documentElement: makeDummyEl({ id: "documentElement" }),
      createElement: (tag) => makeDummyEl({ id: String(tag || "") }),
      createElementNS: (_ns, tag) => makeDummyEl({ id: String(tag || "") }),
      getElementById: (id) => idMap.get(id) || makeDummyEl({ id }),
      querySelector: queryDummyOne,
      querySelectorAll: queryDummyAll,
      addEventListener() {},
    };

    function createGsapTimeline(opts = {}) {
      const defaultDur =
        opts.defaults && typeof opts.defaults.duration === "number"
          ? opts.defaults.duration
          : 0.5;
      const labels = new Map();
      let cursor = 0;
      let prevStart = 0;
      let prevEnd = 0;
      let maxTime = 0;
      let pausedState = Boolean(opts.paused);
      let playCalled = false;
      let infiniteRepeat = opts.repeat === -1;
      const seekHistory = [];

      function resolvePos(pos) {
        if (pos === undefined || pos === null) return cursor;
        if (typeof pos === "number") return pos;
        const s = String(pos).trim();
        if (/^-?\d+(?:\.\d+)?$/.test(s)) return parseFloat(s);
        if (s === "<") return prevStart;
        if (s.startsWith("<+=")) return prevStart + parseFloat(s.slice(3));
        if (s.startsWith("<-=")) return Math.max(0, prevStart - parseFloat(s.slice(3)));
        if (s.startsWith("<")) return prevStart + (parseFloat(s.slice(1)) || 0);
        if (s === ">") return prevEnd;
        if (s.startsWith(">+=")) return prevEnd + parseFloat(s.slice(3));
        if (s.startsWith(">-=")) return Math.max(0, prevEnd - parseFloat(s.slice(3)));
        if (s.startsWith(">")) return prevEnd + (parseFloat(s.slice(1)) || 0);
        if (s.startsWith("+=")) return cursor + parseFloat(s.slice(2));
        if (s.startsWith("-=")) return Math.max(0, cursor - parseFloat(s.slice(2)));
        const lm = /^([a-zA-Z0-9_-]+)(?:([+-]=)(-?\d+(?:\.\d+)?))?$/.exec(s);
        if (lm) {
          const base = labels.has(lm[1]) ? labels.get(lm[1]) : cursor;
          if (!lm[2]) return base;
          const delta = parseFloat(lm[3]);
          return lm[2] === "+=" ? base + delta : Math.max(0, base - delta);
        }
        return cursor;
      }

      function recordTween(vars, pos, isSet = false) {
        if (vars && vars.repeat === -1) infiniteRepeat = true;
        let dur = isSet
          ? 0
          : vars && typeof vars.duration === "number"
            ? vars.duration
            : defaultDur;
        if (vars && typeof vars.repeat === "number" && vars.repeat > 0) {
          dur = dur * (1 + vars.repeat);
        }
        const start = resolvePos(pos);
        const end = start + dur;
        prevStart = start;
        prevEnd = end;
        if (end > maxTime) maxTime = end;
        cursor = maxTime;
        return api;
      }

      const api = {
        get _paused() {
          return pausedState;
        },
        get _playCalled() {
          return playCalled;
        },
        get _infiniteRepeat() {
          return infiniteRepeat;
        },
        get _seekHistory() {
          return seekHistory;
        },
        set(_t, vars, pos) {
          return recordTween(vars, pos, true);
        },
        to(_t, vars, pos) {
          return recordTween(vars, pos, false);
        },
        from(_t, vars, pos) {
          return recordTween(vars, pos, false);
        },
        fromTo(_t, _fVars, toVars, pos) {
          return recordTween(toVars, pos, false);
        },
        addLabel(name, pos) {
          labels.set(String(name), resolvePos(pos));
          return api;
        },
        add(child, pos) {
          if (typeof child === "string") {
            labels.set(child, resolvePos(pos));
          } else if (child && typeof child.duration === "function") {
            const start = resolvePos(pos);
            const end = start + child.duration();
            prevStart = start;
            prevEnd = end;
            if (end > maxTime) maxTime = end;
            cursor = maxTime;
          }
          return api;
        },
        call(_fn, _params, pos) {
          return recordTween({}, pos, true);
        },
        pause() {
          pausedState = true;
          return api;
        },
        play() {
          playCalled = true;
          pausedState = false;
          return api;
        },
        seek(t) {
          seekHistory.push(Number(t));
          return api;
        },
        duration() {
          return maxTime;
        },
        totalDuration() {
          return maxTime;
        },
      };
      return api;
    }

    const gsapStub = {
      timeline: (opts) => createGsapTimeline(opts),
      set: () => {},
      to: () => {},
      from: () => {},
      fromTo: () => {},
      registerPlugin: () => {},
      utils: {
        toArray: (x) => (Array.isArray(x) ? x : [x]),
        clamp: (a, b, v) => Math.min(b, Math.max(a, v)),
        interpolate: (a, b, p) => a + (b - a) * p,
      },
    };

    let fakeNowMs = 0;
    const rafCallbacks = [];
    const winObj = {
      document: fakeDoc,
      gsap: gsapStub,
      performance: { now: () => fakeNowMs },
      requestAnimationFrame: (cb) => {
        rafCallbacks.push(cb);
        return rafCallbacks.length;
      },
      addEventListener() {},
    };
    winObj.window = winObj;

    const ctx = vm.createContext({
      window: winObj,
      globalThis: winObj,
      document: fakeDoc,
      gsap: gsapStub,
      performance: winObj.performance,
      requestAnimationFrame: winObj.requestAnimationFrame,
      setTimeout: () => 0,
      clearTimeout: () => {},
      parseFloat,
      parseInt,
      Number,
      Math,
      String,
      Array,
      Object,
      Map,
      Set,
      console,
    });

    // 1. Run timeline script(s) except driver (or run first script and check sync registration)
    const timelineScripts =
      inlineScripts.length > 1 ? inlineScripts.slice(0, -1) : [inlineScripts[0]];
    for (const code of timelineScripts) {
      vm.runInContext(code, ctx);
    }

    const tl = winObj.__timelines ? winObj.__timelines[compId] : undefined;
    const registeredSync = Boolean(tl);
    const pausedAfterTimeline = tl ? Boolean(tl._paused) : false;
    const playCalledAfterTimeline = tl ? Boolean(tl._playCalled) : false;
    const infiniteRepeat = tl ? Boolean(tl._infiniteRepeat) : false;
    const duration = tl ? Number(tl.duration()) : -1;

    // 2. Run driver script if separate (or already ran if single combined script)
    if (inlineScripts.length > 1) {
      vm.runInContext(inlineScripts[inlineScripts.length - 1], ctx);
    }

    // Clear initial tick seek at t=0 and step sampleTimes deterministically
    if (tl) tl._seekHistory.length = 0;
    const visibleClipsByTime = {};
    for (const entry of sampleEntries) {
      fakeNowMs = Number(entry.t) * 1000.0;
      const tickFn = rafCallbacks.pop();
      if (typeof tickFn === "function") {
        tickFn(fakeNowMs);
      }
      visibleClipsByTime[entry.key] = clipDomNodes
        .filter((n) => n.style.visibility === "visible")
        .map((n) => n.id);
    }

    emitResult({
      registeredSync,
      paused: pausedAfterTimeline,
      playCalled: playCalledAfterTimeline,
      infiniteRepeat,
      duration,
      seekHistory: tl ? tl._seekHistory : [],
      visibleClipsByTime,
    });
    """

    comp_id = parsed["root_attrs"].get("data-composition-id", "stride-overview-30s")
    comp_start = float(parsed["root_attrs"].get("data-start", "0") or "0")
    return run_node_esm(
        vm_runner_js,
        payload={
            "compId": comp_id,
            "compStart": comp_start,
            "clipsMeta": parsed["clips"],
            "allIds": parsed["all_ids"],
            "inlineScripts": parsed["inline_scripts"],
            "sampleEntries": [{"t": float(t), "key": str(t)} for t in times],
        },
        with_dom_prelude=True,
    )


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
    "EXPECTED_TOOLTIP_MAP",
    "EXPECTED_VIDEO_CHAPTERS",
    "FFMPEG_BIN",
    "FFPROBE_BIN",
    "FORBIDDEN_BOUNDARY_NEEDLES",
    "HYPERFRAMES_HTML_PATH",
    "JSON_SENTINEL",
    "JS_DIR",
    "MEDIA_DIR",
    "MP4_PATH",
    "NODE_MEMORY_PRELUDE_JS",
    "PNG_SIGNATURE",
    "POSTER_PNG_PATH",
    "RENDER_SCRIPT_PATH",
    "SOUNDTRACK_SCRIPT_PATH",
    "STATIC_DIR",
    "STRIDE_BUILD_START_TS",
    "VIDEO_DIR",
    "VTT_PATH",
    "assert_demo_directory_untouched",
    "assert_stride_hygiene",
    "build_minimal_png_bytes",
    "capture_live_api_snapshot",
    "evaluate_hyperframes_timeline_in_node",
    "inspect_hyperframes_composition",
    "inspect_iso_bmff_atoms",
    "inspect_rgba_png",
    "live_stride_http_bridge",
    "parse_and_validate_webvtt",
    "parse_csp_directives",
    "parse_mp4_top_level_boxes",
    "parse_webvtt_cues",
    "probe_mp4_streams_and_format",
    "run_node_esm",
    "run_soundtrack_synthesizer",
    "strip_js_comments",
]
