/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Stride Service Worker (sw.js) — Versioned Network-First App Shell & RFC 8030 Push */

const CACHE_NAME = "stride-pwa-v3";

const STATIC_ASSETS = [
  "/",
  "/prototype.html",
  "/manifest.webmanifest",
  "/static/css/tokens.css",
  "/static/css/base.css",
  "/static/css/components.css",
  "/static/css/views.css",
  "/static/js/main.js",
  "/static/js/prototype.js",
  "/static/js/api.js",
  "/static/js/store.js",
  "/static/js/router.js",
  "/static/js/outbox.js",
  "/static/js/data/help_articles.js",
  "/static/js/views/today.js",
  "/static/js/views/plan.js",
  "/static/js/views/goals.js",
  "/static/js/views/family.js",
  "/static/js/views/me.js",
  "/static/js/views/signin.js",
  "/static/js/views/help.js",
  "/static/js/ui/dom.js",
  "/static/js/ui/charts.js",
  "/static/js/ui/celebrate.js",
  "/static/js/ui/sheet.js",
  "/static/js/ui/toast.js",
  "/static/js/ui/format.js",
  "/static/js/ui/tooltip.js",
  "/static/icons/icon-192.png",
  "/static/icons/icon-512.png",
  "/static/icons/apple-touch-icon.png",
  "/static/media/stride-overview-poster.png",
  "/static/media/stride-overview-30s.vtt",
];

function hasRangeHeader(headers) {
  if (!headers) {
    return false;
  }
  if (typeof headers.has === "function") {
    if (headers.has("__stride_probe__")) {
      return false;
    }
    return Boolean(headers.has("range") || headers.has("Range"));
  }
  if (typeof headers.get === "function") {
    const val = headers.get("range") || headers.get("Range");
    if (!val) {
      return false;
    }
    if (/^\s*bytes\s*=/i.test(String(val))) {
      return true;
    }
    return !headers.get("__stride_probe__");
  }
  return Boolean(headers.range || headers.Range);
}

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll(STATIC_ASSETS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((key) => key !== CACHE_NAME)
            .map((key) => caches.delete(key))
        )
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") {
    return;
  }
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) {
    return;
  }
  if (url.pathname === "/api" || url.pathname.startsWith("/api/")) {
    return;
  }
  if (url.pathname.toLowerCase().endsWith(".mp4") || hasRangeHeader(request.headers)) {
    return;
  }

  event.respondWith(
    fetch(request)
      .then((networkResponse) => {
        if (
          networkResponse &&
          networkResponse.ok &&
          networkResponse.status === 200
        ) {
          const responseClone = networkResponse.clone();
          caches
            .open(CACHE_NAME)
            .then((cache) => cache.put(request, responseClone))
            .catch(() => {});
        }
        return networkResponse;
      })
      .catch(async () => {
        const cached = await caches.match(request);
        if (cached) {
          return cached;
        }
        if (
          url.pathname.startsWith("/css/") ||
          url.pathname.startsWith("/js/") ||
          url.pathname.startsWith("/icons/") ||
          url.pathname.startsWith("/media/")
        ) {
          const staticCached = await caches.match(`/static${url.pathname}`);
          if (staticCached) {
            return staticCached;
          }
        }
        const accept =
          request.headers && typeof request.headers.get === "function"
            ? request.headers.get("Accept") || request.headers.get("accept") || ""
            : "";
        if (request.mode === "navigate" || accept.includes("text/html")) {
          if (url.pathname === "/static/prototype.html") {
            const protoCached = await caches.match("/prototype.html");
            if (protoCached) {
              return protoCached;
            }
          }
          const shell = await caches.match("/");
          if (shell) {
            return shell;
          }
        }
        return new Response("Offline", {
          status: 503,
          statusText: "Service Unavailable",
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        });
      })
  );
});

self.addEventListener("push", (event) => {
  const fallback = {
    title: "Stride Pace Check",
    body: "Review your planned vs logged time and take one catch-up step.",
    icon: "/static/icons/icon-192.png",
    badge: "/static/icons/icon-192.png",
    tag: "stride-reminder",
    data: { url: "/" },
  };

  let payload = { ...fallback };
  if (event.data) {
    try {
      const parsed = event.data.json();
      if (parsed && typeof parsed === "object") {
        payload = {
          ...fallback,
          ...parsed,
          data:
            parsed.data && typeof parsed.data === "object"
              ? parsed.data
              : fallback.data,
        };
      }
    } catch (_err) {
      const textBody = event.data.text();
      if (textBody) {
        payload.body = textBody;
      }
    }
  }

  event.waitUntil(
    self.registration.showNotification(String(payload.title || fallback.title), {
      body: String(payload.body || fallback.body),
      icon: String(payload.icon || fallback.icon),
      badge: String(payload.badge || fallback.badge),
      tag: String(payload.tag || fallback.tag),
      data: payload.data,
    })
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const rawUrl =
    event.notification.data && typeof event.notification.data.url === "string"
      ? event.notification.data.url
      : "/";

  let targetUrl = `${self.location.origin}/`;
  try {
    const resolved = new URL(rawUrl, self.location.origin);
    if (resolved.origin === self.location.origin) {
      targetUrl = resolved.href;
    }
  } catch (_err) {
    targetUrl = `${self.location.origin}/`;
  }

  event.waitUntil(
    self.clients
      .matchAll({ type: "window", includeUncontrolled: true })
      .then((windowClients) => {
        for (const client of windowClients) {
          try {
            const clientOrigin = new URL(client.url).origin;
            if (clientOrigin === self.location.origin && "focus" in client) {
              return client.focus();
            }
          } catch (_err) {
            /* ignore malformed client URL */
          }
        }
        if (self.clients.openWindow) {
          return self.clients.openWindow(targetUrl);
        }
        return null;
      })
  );
});
