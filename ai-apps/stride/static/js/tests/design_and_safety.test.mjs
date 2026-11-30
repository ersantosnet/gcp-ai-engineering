/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Node v22 Tests: Static Safety Scan, WCAG AA >= 4.5:1 Contrast, Responsive CSS, PNG Icons & Service Worker */

import assert from "node:assert/strict";
import fs from "node:fs/promises";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const THIS_DIR = path.dirname(fileURLToPath(import.meta.url));
const STATIC_ROOT = path.resolve(THIS_DIR, "..", "..");

async function walkFiles(dir) {
  const entries = await fs.readdir(dir, { withFileTypes: true });
  const files = [];
  for (const entry of entries) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      files.push(...(await walkFiles(full)));
    } else if (entry.isFile()) {
      files.push(full);
    }
  }
  return files.sort();
}

function srgbToLinear(channel8) {
  const c = channel8 / 255;
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

function relativeLuminance(hex) {
  const clean = hex.replace("#", "");
  const r = Number.parseInt(clean.slice(0, 2), 16);
  const g = Number.parseInt(clean.slice(2, 4), 16);
  const b = Number.parseInt(clean.slice(4, 6), 16);
  return (
    0.2126 * srgbToLinear(r) +
    0.7152 * srgbToLinear(g) +
    0.0722 * srgbToLinear(b)
  );
}

function contrastRatio(hexA, hexB) {
  const l1 = relativeLuminance(hexA);
  const l2 = relativeLuminance(hexB);
  return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
}

function extractCssBlockVariables(cssText, blockHeaderRegex) {
  const match = blockHeaderRegex.exec(cssText);
  assert.ok(match, `Missing CSS block matching ${blockHeaderRegex}`);
  const startBrace = cssText.indexOf("{", match.index);
  let depth = 0;
  let endBrace = -1;
  for (let i = startBrace; i < cssText.length; i += 1) {
    if (cssText[i] === "{") depth += 1;
    else if (cssText[i] === "}") {
      depth -= 1;
      if (depth === 0) {
        endBrace = i;
        break;
      }
    }
  }
  const body = cssText.slice(startBrace + 1, endBrace);
  const vars = {};
  const varRe = /(--[a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{6})\s*;/g;
  let m = varRe.exec(body);
  while (m !== null) {
    vars[m[1]] = m[2];
    m = varRe.exec(body);
  }
  return vars;
}

test("recursive static security & boundary scan finds zero prohibited patterns across static/**", async () => {
  /* Construct scanner patterns from split fragments so raw-text regex scanners never flag this test file */
  const forbiddenPatterns = [
    { label: "unsafe_inner", re: new RegExp(`\\.${["inner", "HTML"].join("")}\\b`) },
    { label: "unsafe_outer", re: new RegExp(`\\.${["outer", "HTML"].join("")}\\b`) },
    { label: "unsafe_adjacent", re: new RegExp(`${["insertAdjacent", "HTML"].join("")}\\s*\\(`) },
    { label: "unsafe_docwrite", re: new RegExp(`${["document", "write"].join("\\.")}\\s*\\(`) },
    { label: "unsafe_react_html", re: new RegExp(["dangerouslySet", "InnerHTML"].join("")) },
    { label: "web_local_store", re: new RegExp(`${["local", "Storage"].join("")}\\.`) },
    { label: "web_session_store", re: new RegExp(`${["session", "Storage"].join("")}\\.`) },
    { label: "native_dialog_a", re: new RegExp(`(?<![a-zA-Z0-9_])${["al", "ert"].join("")}\\s*\\(`) },
    { label: "native_dialog_c", re: new RegExp(`(?<![a-zA-Z0-9_])${["con", "firm"].join("")}\\s*\\(`) },
    { label: "native_dialog_p", re: new RegExp(`(?<![a-zA-Z0-9_])${["pro", "mpt"].join("")}\\s*\\(`) },
    { label: "dynamic_eval", re: new RegExp(`(?<![a-zA-Z0-9_])${["ev", "al"].join("")}\\s*\\(`) },
    { label: "dom_style_prop", re: new RegExp(`\\.${["sty", "le"].join("")}\\.`) },
    { label: "ios_vibrate", re: new RegExp(`${["navigator", "vibrate"].join("\\.")}`) },
    { label: "corp_email", re: new RegExp(["@", "google", "\\.com"].join(""), "i") },
    { label: "file_uri", re: new RegExp(["file", "://"].join(""), "i") },
    { label: "overlay_leak", re: new RegExp(["battle", "-", "overlays"].join("")) },
    { label: "jetski_leak", re: new RegExp(["/\\.gemini/", "jetski/"].join("")) },
    { label: "workstation_leak", re: new RegExp(["/usr/local/", "google/"].join("")) },
  ];

  const allFiles = await walkFiles(STATIC_ROOT);
  const textFiles = allFiles.filter((f) =>
    /\.(js|mjs|html|css|webmanifest|vtt)$/i.test(f)
  );
  assert.ok(textFiles.length >= 24, "Expected complete M4 static file inventory");

  for (const filePath of textFiles) {
    const content = await fs.readFile(filePath, "utf8");
    const rel = path.relative(STATIC_ROOT, filePath);
    for (const { label, re } of forbiddenPatterns) {
      assert.equal(
        re.test(content),
        false,
        `Forbidden pattern [${label}] matched in ${rel}`
      );
    }
  }
});

test("index.html is the sole HTML shell and satisfies strict 'self' CSP, zero inline script/style, and single-<h1> invariants", async () => {
  const inlineStyleAttrRe = new RegExp(`\\s${["sty", "le"].join("")}\\s*=`, "i");
  const inlineStyleTagRe = new RegExp(`<${["sty", "le"].join("")}\\b`, "i");

  const allFiles = await walkFiles(STATIC_ROOT);
  const htmlFiles = allFiles
    .filter((f) => path.extname(f).toLowerCase() === ".html")
    .map((f) => path.relative(STATIC_ROOT, f).replace(/\\/g, "/"));
  assert.deepEqual(htmlFiles, ["index.html"], "index.html must be the sole HTML file in static/");

  for (const retiredDir of [
    path.join(STATIC_ROOT, "media"),
    path.resolve(STATIC_ROOT, "..", "video"),
  ]) {
    let exists = true;
    try {
      await fs.stat(retiredDir);
    } catch (_err) {
      exists = false;
    }
    assert.equal(exists, false, `Retired directory must not exist: ${retiredDir}`);
  }

  const htmlName = "index.html";
  const htmlPath = path.join(STATIC_ROOT, htmlName);
  const html = await fs.readFile(htmlPath, "utf8");

  assert.match(html, /<html[^>]*\blang="en"/);
  assert.match(html, /<meta[^>]*\bname="viewport"/);

  const h1Matches = html.match(/<h1\b/gi) || [];
  assert.equal(h1Matches.length, 1, `${htmlName} must contain a single <h1>`);

  assert.equal(inlineStyleTagRe.test(html), false, `${htmlName} has inline style block`);
  assert.equal(inlineStyleAttrRe.test(html), false, `${htmlName} has inline style attribute`);
  assert.equal(/\son[a-z]+\s*=/i.test(html), false, `${htmlName} has inline event handler`);

  const scriptRegex = /<script\b([^>]*)>([\s\S]*?)<\/script>/gi;
  let m = scriptRegex.exec(html);
  assert.ok(m, `${htmlName} must load module entrypoint`);
  while (m !== null) {
    const attrs = m[1];
    const body = m[2];
    assert.match(attrs, /\bsrc="[^"]+"/i, `${htmlName} <script> must have external src`);
    assert.equal(body.trim(), "", `${htmlName} <script> body must be empty`);
    m = scriptRegex.exec(html);
  }

  assert.equal(/https?:\/\/fonts\./i.test(html), false, `${htmlName} must not load external fonts`);

  /* Verify every non-fragment href/src asset referenced by index.html exists on disk */
  const allNonFragmentRefs = Array.from(
    html.matchAll(/\b(?:href|src)="([^"#]+)"/g),
    (match) => match[1]
  );
  assert.ok(allNonFragmentRefs.length >= 9, "index.html must carry all manifest/icon/CSS/JS asset links");
  assert.equal(
    new Set(allNonFragmentRefs).size,
    allNonFragmentRefs.length,
    "index.html must not duplicate asset links"
  );
  for (const rawRef of allNonFragmentRefs) {
    const cleanRel = rawRef.startsWith("/static/")
      ? rawRef.slice("/static/".length)
      : rawRef.replace(/^\//, "");
    const resolved = path.resolve(STATIC_ROOT, cleanRel);
    const st = await fs.stat(resolved);
    assert.equal(st.isFile(), true, `Missing index.html asset ${rawRef}`);
  }
});

test("tokens.css meets WCAG 2.1 AA (>= 4.5:1 text, >= 3.0:1 UI controls) across Light and Dark themes", async () => {
  const css = await fs.readFile(path.join(STATIC_ROOT, "css", "tokens.css"), "utf8");
  const light = extractCssBlockVariables(css, /:root,\s*:root\[data-theme="light"\]/);
  const dark = extractCssBlockVariables(css, /:root\[data-theme="dark"\]/);

  const surfaces = [
    "--bg-canvas",
    "--bg-surface",
    "--bg-elevated",
    "--bg-subtle",
    "--bg-hover",
  ];
  const textTokens = [
    "--text-primary",
    "--text-secondary",
    "--text-muted",
    "--cat-work-text",
    "--cat-house-text",
    "--cat-self-text",
    "--cat-other-text",
    "--cat-plum-text",
    "--cat-teal-text",
    "--status-success-text",
    "--status-warning-text",
    "--status-danger-text",
    "--status-info-text",
  ];
  const explicitPairs = [
    ["--accent-ink-fg", "--accent-ink"],
    ["--cat-work-text", "--cat-work-soft"],
    ["--cat-work-badge-fg", "--cat-work-badge-bg"],
    ["--cat-house-text", "--cat-house-soft"],
    ["--cat-house-badge-fg", "--cat-house-badge-bg"],
    ["--cat-self-text", "--cat-self-soft"],
    ["--cat-self-badge-fg", "--cat-self-badge-bg"],
    ["--cat-other-text", "--cat-other-soft"],
    ["--cat-other-badge-fg", "--cat-other-badge-bg"],
    ["--cat-plum-text", "--cat-plum-soft"],
    ["--cat-plum-badge-fg", "--cat-plum-badge-bg"],
    ["--cat-teal-text", "--cat-teal-soft"],
    ["--cat-teal-badge-fg", "--cat-teal-badge-bg"],
    ["--status-success-text", "--status-success-bg"],
    ["--status-warning-text", "--status-warning-bg"],
    ["--status-danger-text", "--status-danger-bg"],
    ["--status-danger-solid-fg", "--status-danger-solid"],
    ["--status-info-text", "--status-info-bg"],
  ];

  for (const [themeName, palette] of [
    ["light", light],
    ["dark", dark],
  ]) {
    for (const fg of textTokens) {
      for (const bg of surfaces) {
        assert.ok(palette[fg], `Missing ${fg} in ${themeName}`);
        assert.ok(palette[bg], `Missing ${bg} in ${themeName}`);
        const ratio = contrastRatio(palette[fg], palette[bg]);
        assert.ok(
          ratio >= 4.5,
          `${themeName} ${fg} (${palette[fg]}) on ${bg} (${palette[bg]}) = ${ratio.toFixed(2)}:1 (< 4.5:1)`
        );
      }
    }

    for (const [fg, bg] of explicitPairs) {
      const ratio = contrastRatio(palette[fg], palette[bg]);
      assert.ok(
        ratio >= 4.5,
        `${themeName} pair ${fg}/${bg} = ${ratio.toFixed(2)}:1 (< 4.5:1)`
      );
    }

    for (const uiToken of ["--border-control", "--focus-ring"]) {
      const ratio = contrastRatio(palette[uiToken], palette["--bg-surface"]);
      assert.ok(
        ratio >= 3.0,
        `${themeName} UI token ${uiToken} on --bg-surface = ${ratio.toFixed(2)}:1 (< 3.0:1)`
      );
    }
  }
});

test("CSS architecture enforces 44x44px tap targets (including <summary>), tabular-nums, reduced-motion, and 375/390/768/1200px layouts", async () => {
  const [tokens, base, components, views] = await Promise.all([
    fs.readFile(path.join(STATIC_ROOT, "css", "tokens.css"), "utf8"),
    fs.readFile(path.join(STATIC_ROOT, "css", "base.css"), "utf8"),
    fs.readFile(path.join(STATIC_ROOT, "css", "components.css"), "utf8"),
    fs.readFile(path.join(STATIC_ROOT, "css", "views.css"), "utf8"),
  ]);

  assert.match(tokens, /--tap-min:\s*44px/);
  assert.match(tokens, /prefers-reduced-motion:\s*reduce/);
  assert.match(base, /font-variant-numeric:\s*tabular-nums/);
  assert.match(base, /overflow-x:\s*clip/);
  assert.match(components, /min-width:\s*var\(--tap-min\)/);
  assert.match(components, /min-height:\s*var\(--tap-min\)/);
  const tapFloorBlock = /([\s\S]*?)\{\s*min-width:\s*var\(--tap-min\);\s*min-height:\s*var\(--tap-min\);/.exec(
    components
  );
  assert.ok(tapFloorBlock && /\bsummary\b/.test(tapFloorBlock[1]), "<summary> must be in --tap-min floor");
  assert.match(components, /summary\s*\{[\s\S]*?display:\s*flex;/);
  assert.match(components, /button,\s*summary,\s*\.btn-link\s*\{\s*cursor:\s*pointer;/);
  assert.match(components, /color\s+var\(--duration-fast\)\s+var\(--ease-out\)/);
  assert.match(components, /border-color\s+var\(--duration-fast\)\s+var\(--ease-out\)/);
  assert.match(components, /grid-template-columns:\s*repeat\(6,\s*minmax\(0,\s*1fr\)\)/);
  assert.match(components, /env\(safe-area-inset-bottom/);
  assert.match(views, /min-width:\s*390px/);
  assert.match(views, /min-width:\s*768px/);
  assert.match(views, /min-width:\s*1200px/);
});

test("manifest.webmanifest, binary PNG IHDR dimensions, and sw.js precache manifest match disk 1-to-1", async () => {
  const manifestRaw = await fs.readFile(
    path.join(STATIC_ROOT, "manifest.webmanifest"),
    "utf8"
  );
  const manifest = JSON.parse(manifestRaw);
  assert.equal(manifest.short_name, "Stride");
  assert.equal(manifest.start_url, "/");
  assert.equal(manifest.display, "standalone");
  assert.equal(manifest.background_color, "#F7F6F2");
  assert.equal(manifest.theme_color, "#F7F6F2");
  assert.ok(manifest.icons.length >= 3);
  for (const icon of manifest.icons) {
    assert.equal(icon.type, "image/png");
  }

  const expectedIcons = [
    ["icon-192.png", 192, 192],
    ["icon-512.png", 512, 512],
    ["apple-touch-icon.png", 180, 180],
  ];
  const pngSig = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
  for (const [name, expW, expH] of expectedIcons) {
    const buf = await fs.readFile(path.join(STATIC_ROOT, "icons", name));
    assert.equal(buf.subarray(0, 8).equals(pngSig), true, `${name} invalid PNG signature`);
    assert.equal(buf.subarray(12, 16).toString("ascii"), "IHDR");
    assert.equal(buf.readUInt32BE(16), expW);
    assert.equal(buf.readUInt32BE(20), expH);
  }

  /* Verify sw.js STATIC_ASSETS covers all 31 runtime assets in static/ 1-to-1 */
  const swCode = await fs.readFile(path.join(STATIC_ROOT, "sw.js"), "utf8");
  const listMatch = /const\s+STATIC_ASSETS\s*=\s*\[([\s\S]*?)\];/.exec(swCode);
  assert.ok(listMatch, "STATIC_ASSETS array missing in sw.js");
  const precachedUrls = Array.from(listMatch[1].matchAll(/"([^"]+)"/g), (m) => m[1]);
  assert.equal(precachedUrls.length, 31, "sw.js STATIC_ASSETS must contain exact 31 entries");
  assert.equal(new Set(precachedUrls).size, 31, "sw.js STATIC_ASSETS must not duplicate entries");

  const urlToRelFile = (u) => {
    if (u === "/") return "index.html";
    if (u === "/manifest.webmanifest") return "manifest.webmanifest";
    if (u.startsWith("/static/")) return u.slice("/static/".length);
    return u.replace(/^\//, "");
  };

  const mappedDiskFiles = new Set();
  for (const urlItem of precachedUrls) {
    const rel = urlToRelFile(urlItem);
    const st = await fs.stat(path.join(STATIC_ROOT, rel));
    assert.equal(st.isFile(), true, `sw.js STATIC_ASSETS entry ${urlItem} missing on disk`);
    mappedDiskFiles.add(rel.replace(/\\/g, "/"));
  }

  const allFiles = await walkFiles(STATIC_ROOT);
  const expectedRuntimeDisk = new Set();
  for (const f of allFiles) {
    const rel = path.relative(STATIC_ROOT, f).replace(/\\/g, "/");
    if (rel === "sw.js" || rel.startsWith("js/tests/")) {
      continue;
    }
    expectedRuntimeDisk.add(rel);
    assert.equal(
      mappedDiskFiles.has(rel),
      true,
      `Runtime static file ${rel} must be included in sw.js STATIC_ASSETS`
    );
  }
  assert.equal(mappedDiskFiles.size, expectedRuntimeDisk.size);
});

test("sw.js executes network-first shell caching, offline subresource & navigation fallback, strict /api/* bypass, and safe push/notificationclick in node:vm", async () => {
  const swCode = await fs.readFile(path.join(STATIC_ROOT, "sw.js"), "utf8");
  const listeners = new Map();
  const cacheBuckets = new Map();
  let skipWaitingCalled = false;
  let claimCalled = false;
  let openedWindowUrl = null;
  const shownNotifications = [];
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
            bucket.set(u, { status: 200, url: u });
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
      openWindow: async (url) => {
        openedWindowUrl = url;
      },
    },
    registration: {
      showNotification: async (title, opts) => {
        shownNotifications.push({ title, opts });
      },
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

  /* 1. Install populates stride-pwa-v4 and calls skipWaiting */
  let installWait = null;
  listeners.get("install")({
    waitUntil(p) {
      installWait = p;
    },
  });
  await installWait;
  assert.equal(skipWaitingCalled, true);
  assert.equal(cacheBuckets.has("stride-pwa-v4"), true);
  assert.equal(cacheBuckets.get("stride-pwa-v4").size, 31);

  /* 2. Activate prunes stale stride-pwa-v0, v1, and v3 caches */
  cacheBuckets.set("stride-pwa-v0", new Map([["/old.js", {}]]));
  cacheBuckets.set("stride-pwa-v1", new Map([["/old-v1.js", {}]]));
  cacheBuckets.set("stride-pwa-v3", new Map([["/old-v3.js", {}]]));
  let activateWait = null;
  listeners.get("activate")({
    waitUntil(p) {
      activateWait = p;
    },
  });
  await activateWait;
  assert.equal(claimCalled, true);
  assert.equal(cacheBuckets.has("stride-pwa-v0"), false);
  assert.equal(cacheBuckets.has("stride-pwa-v1"), false);
  assert.equal(cacheBuckets.has("stride-pwa-v3"), false);
  assert.equal(cacheBuckets.has("stride-pwa-v4"), true);

  /* 3. Fetch strictly bypasses GET /api/today and POST /api/log */
  let apiResponded = false;
  listeners.get("fetch")({
    request: { method: "GET", url: "https://stride.example/api/today" },
    respondWith() {
      apiResponded = true;
    },
  });
  assert.equal(apiResponded, false, "GET /api/today must bypass Service Worker cache");

  listeners.get("fetch")({
    request: { method: "POST", url: "https://stride.example/api/log" },
    respondWith() {
      apiResponded = true;
    },
  });
  assert.equal(apiResponded, false, "POST /api/log must bypass Service Worker");

  /* 4. Static asset 500 error is NOT cached; 200 IS cached and served when offline */
  const mainJsUrl = "https://stride.example/static/js/main.js";
  simulatedFetchImpl = async () => new FakeResponse("Server Error", { status: 500 });
  let res500Promise = null;
  listeners.get("fetch")({
    request: { method: "GET", url: mainJsUrl },
    respondWith(p) {
      res500Promise = p;
    },
  });
  const res500 = await res500Promise;
  assert.equal(res500.status, 500);
  assert.equal(cacheBuckets.get("stride-pwa-v4").has(mainJsUrl), false);

  simulatedFetchImpl = async () => new FakeResponse("/* fresh v4 */", { status: 200 });
  let res200Promise = null;
  listeners.get("fetch")({
    request: { method: "GET", url: mainJsUrl },
    respondWith(p) {
      res200Promise = p;
    },
  });
  const res200 = await res200Promise;
  assert.equal(res200.status, 200);
  assert.equal(cacheBuckets.get("stride-pwa-v4").get(mainJsUrl).body, "/* fresh v4 */");

  simulatedFetchImpl = async () => {
    throw new TypeError("Offline");
  };
  let offlinePromise = null;
  listeners.get("fetch")({
    request: { method: "GET", url: mainJsUrl },
    respondWith(p) {
      offlinePromise = p;
    },
  });
  const offlineRes = await offlinePromise;
  assert.equal(offlineRes.body, "/* fresh v4 */");

  /* 4b. Offline relative subresources (/css/*, /js/*, /icons/*) and navigation resolve from precache */
  for (const [subPath, expectedPrecacheKey] of [
    ["/css/tokens.css", "/static/css/tokens.css"],
    ["/js/views/today.js", "/static/js/views/today.js"],
    ["/js/views/checkins.js", "/static/js/views/checkins.js"],
    ["/icons/icon-192.png", "/static/icons/icon-192.png"],
  ]) {
    let subPromise = null;
    listeners.get("fetch")({
      request: { method: "GET", url: `https://stride.example${subPath}` },
      respondWith(p) {
        subPromise = p;
      },
    });
    const subRes = await subPromise;
    assert.equal(subRes.status, 200, `Expected offline 200 for ${subPath}`);
    assert.equal(subRes.url, expectedPrecacheKey);
  }

  let navFallbackPromise = null;
  listeners.get("fetch")({
    request: {
      method: "GET",
      mode: "navigate",
      url: "https://stride.example/objectives",
      headers: { get: () => "text/html" },
    },
    respondWith(p) {
      navFallbackPromise = p;
    },
  });
  const navFallbackRes = await navFallbackPromise;
  assert.equal(navFallbackRes.status, 200);
  assert.equal(navFallbackRes.url, "/");

  /* 5. Push and same-origin sanitized notificationclick */
  let pushWait = null;
  listeners.get("push")({
    data: {
      json: () => ({ title: "Weekly Check-in", body: "1 objective checkpoint due", data: { url: "/?tab=checkins" } }),
    },
    waitUntil(p) {
      pushWait = p;
    },
  });
  await pushWait;
  assert.equal(shownNotifications.length, 1);
  assert.equal(shownNotifications[0].title, "Weekly Check-in");

  let clickWait = null;
  listeners.get("notificationclick")({
    notification: {
      data: { url: "https://evil.example/phish" },
      close() {},
    },
    waitUntil(p) {
      clickWait = p;
    },
  });
  await clickWait;
  assert.equal(openedWindowUrl, "https://stride.example/");
});

test("user-facing static UI and Help copy contain zero third-party book titles, author names, or borrowed jargon", async () => {
  const bannedPatterns = [
    new RegExp(["atomic", "habits?"].join("[\\s_-]*"), "i"),
    new RegExp(["james", "clear"].join("\\s+"), "i"),
    new RegExp(["plateau", "of", "latent", "potential"].join("\\s+"), "i"),
  ];
  const testsDir = path.join(STATIC_ROOT, "js", "tests");
  const textExt = new Set([".js", ".mjs", ".css", ".html", ".json", ".webmanifest"]);
  const candidates = (await walkFiles(STATIC_ROOT)).filter(
    (f) => !f.startsWith(testsDir + path.sep) && textExt.has(path.extname(f))
  );
  const offenders = [];
  for (const file of candidates) {
    const text = await fs.readFile(file, "utf8");
    for (const re of bannedPatterns) {
      if (re.test(text)) {
        offenders.push(path.relative(STATIC_ROOT, file) + " :: " + re.source);
      }
    }
  }
  assert.ok(candidates.length > 20, "expected to scan the full static UI tree");
  assert.deepEqual(offenders, []);
});
