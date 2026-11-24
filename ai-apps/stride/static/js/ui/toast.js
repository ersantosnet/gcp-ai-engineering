/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Non-Blocking Accessible Status & Undo Toasts */

import { clearChildren, el } from "./dom.js";

export function dismissAllToasts(doc = globalThis.document) {
  if (!doc) {
    return;
  }
  const region = doc.getElementById("toast-region");
  if (region) {
    clearChildren(region);
  }
}

export function showToast(
  {
    message = "",
    kind = "info",
    badgeText = null,
    actionLabel = null,
    onAction = null,
    secondaryActionLabel = null,
    onSecondaryAction = null,
    durationMs = null,
  } = {},
  doc = globalThis.document
) {
  if (!doc || !message) {
    return null;
  }
  const region = doc.getElementById("toast-region");
  if (!region) {
    return null;
  }

  const safeKind = ["info", "success", "warning", "error"].includes(kind)
    ? kind
    : "info";
  const bannerRole = safeKind === "error" ? "alert" : "status";
  const ttl =
    typeof durationMs === "number" && durationMs > 0
      ? durationMs
      : actionLabel || secondaryActionLabel
        ? 6500
        : 4200;

  let dismissed = false;
  let actionTriggered = false;
  let secondaryTriggered = false;

  const bodyChildren = [
    el("span", { className: "toast-banner__text", text: String(message) }, [], doc),
  ];
  if (typeof badgeText === "string" && badgeText.trim().length > 0) {
    bodyChildren.push(
      el(
        "span",
        {
          className: "badge-chip badge-chip--info badge-chip--wrap tabular-nums",
          text: badgeText.trim(),
        },
        [],
        doc
      )
    );
  }

  const banner = el(
    "div",
    {
      className: `toast-banner toast-banner--${safeKind}`,
      role: bannerRole,
    },
    [el("div", { className: "toast-banner__body" }, bodyChildren, doc)],
    doc
  );

  let timerId = null;
  const removeToast = () => {
    if (dismissed) return;
    dismissed = true;
    if (timerId !== null) {
      clearTimeout(timerId);
      timerId = null;
    }
    banner.remove();
  };

  const controls = [];
  if (actionLabel && typeof onAction === "function") {
    controls.push(
      el(
        "button",
        {
          type: "button",
          className: "pill-btn pill-btn--primary pill-btn--compact",
          text: String(actionLabel),
          on: {
            click: async () => {
              if (actionTriggered) return;
              actionTriggered = true;
              removeToast();
              await onAction();
            },
          },
        },
        [],
        doc
      )
    );
  }

  if (secondaryActionLabel && typeof onSecondaryAction === "function") {
    controls.push(
      el(
        "button",
        {
          type: "button",
          className: "pill-btn pill-btn--compact",
          text: String(secondaryActionLabel),
          on: {
            click: async () => {
              if (secondaryTriggered) return;
              secondaryTriggered = true;
              removeToast();
              await onSecondaryAction();
            },
          },
        },
        [],
        doc
      )
    );
  }

  controls.push(
    el(
      "button",
      {
        type: "button",
        className: "icon-pill-btn",
        text: "Close",
        ariaLabel: "Dismiss notification",
        on: { click: removeToast },
      },
      [],
      doc
    )
  );

  banner.appendChild(el("div", { className: "pill-row toast-banner__actions" }, controls, doc));
  region.appendChild(banner);

  if (ttl > 0) {
    timerId = setTimeout(removeToast, ttl);
    if (timerId && typeof timerId.unref === "function") {
      timerId.unref();
    }
  }

  return { element: banner, dismiss: removeToast };
}
