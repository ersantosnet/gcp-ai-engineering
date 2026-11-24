/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Accessible Contextual "?" Popover Engine (Hover Bridge, Tap Toggle, Escape & Outside-Tap Close, Zero Inline Styles) */

import { getHelpTooltip } from "../data/help_articles.js";
import { el, setSafeAttr } from "./dom.js";

export const HOVER_BRIDGE_MS = 120;
const AUTO_OPEN_CLICK_GUARD_MS = 350;
const VIEWPORT_SAFE_MARGIN_PX = 12;
const DEFAULT_POPOVER_WIDTH_PX = 240;
const WIDE_POPOVER_WIDTH_PX = 288;
const DEFAULT_POPOVER_HEIGHT_PX = 164;
const BOTTOM_NAV_CLEARANCE_PX = 76;

let popoverSeq = 0;
const activeRecordByDoc = new WeakMap();

export function containsNode(root, target) {
  if (!root || !target) {
    return false;
  }
  let cur = target;
  while (cur) {
    if (cur === root) {
      return true;
    }
    cur = cur.parentNode || null;
  }
  return false;
}

function setHiddenState(node, isHidden) {
  const flag = Boolean(isHidden);
  node.hidden = flag;
  if (flag) {
    setSafeAttr(node, "hidden", "");
  } else if (typeof node.removeAttribute === "function") {
    node.removeAttribute("hidden");
  }
}

function applyStaticAlignment(popoverEl, align) {
  popoverEl.classList.toggle("help-popover--align-start", align === "start");
  popoverEl.classList.toggle("help-popover--align-end", align === "end");
  popoverEl.classList.toggle("help-popover--above", align === "above");
}

function applyViewportAlignment(triggerBtn, popoverEl, align, doc) {
  if (typeof triggerBtn.getBoundingClientRect !== "function") {
    applyStaticAlignment(popoverEl, align);
    return;
  }
  const triggerRect = triggerBtn.getBoundingClientRect();
  if (
    !triggerRect ||
    !Number.isFinite(triggerRect.left) ||
    !Number.isFinite(triggerRect.right)
  ) {
    applyStaticAlignment(popoverEl, align);
    return;
  }

  const win = (doc && doc.defaultView) || globalThis.window || null;
  const vw =
    win && Number.isFinite(win.innerWidth) && win.innerWidth > 0
      ? win.innerWidth
      : 390;
  const vh =
    win && Number.isFinite(win.innerHeight) && win.innerHeight > 0
      ? win.innerHeight
      : 844;

  const fallbackWidth =
    vw >= 480 ? WIDE_POPOVER_WIDTH_PX : DEFAULT_POPOVER_WIDTH_PX;
  let popWidth = Math.min(fallbackWidth, Math.max(180, vw - 32));
  let popHeight = DEFAULT_POPOVER_HEIGHT_PX;

  if (typeof popoverEl.getBoundingClientRect === "function") {
    const popRect = popoverEl.getBoundingClientRect();
    if (popRect && Number.isFinite(popRect.width) && popRect.width > 0) {
      popWidth = popRect.width;
    }
    if (popRect && Number.isFinite(popRect.height) && popRect.height > 0) {
      popHeight = popRect.height;
    }
  }

  const centerX = (triggerRect.left + triggerRect.right) / 2;
  const halfPop = popWidth / 2;

  let horizontalMode = "center";
  if (
    align === "start" &&
    triggerRect.left + popWidth <= vw - VIEWPORT_SAFE_MARGIN_PX
  ) {
    horizontalMode = "start";
  } else if (
    align === "end" &&
    triggerRect.right - popWidth >= VIEWPORT_SAFE_MARGIN_PX
  ) {
    horizontalMode = "end";
  } else if (centerX - halfPop < VIEWPORT_SAFE_MARGIN_PX) {
    horizontalMode = "start";
  } else if (centerX + halfPop > vw - VIEWPORT_SAFE_MARGIN_PX) {
    horizontalMode = "end";
  }

  const bottomLimit = vh - BOTTOM_NAV_CLEARANCE_PX;
  const fitsBelow = triggerRect.bottom + popHeight + 8 <= bottomLimit;
  const fitsAbove = triggerRect.top - popHeight - 8 >= VIEWPORT_SAFE_MARGIN_PX;
  const openAbove =
    align === "above" ? fitsAbove || !fitsBelow : !fitsBelow && fitsAbove;

  popoverEl.classList.toggle(
    "help-popover--align-start",
    horizontalMode === "start"
  );
  popoverEl.classList.toggle(
    "help-popover--align-end",
    horizontalMode === "end"
  );
  popoverEl.classList.toggle("help-popover--above", openAbove);
}

export function closeActiveHelpPopover(
  doc = globalThis.document,
  options = {}
) {
  if (!doc) {
    return false;
  }
  const { restoreFocus = true } =
    options && typeof options === "object" ? options : {};
  const active = activeRecordByDoc.get(doc);
  if (active) {
    active.close({ restoreFocus });
    return true;
  }

  let closedAny = false;
  if (typeof doc.querySelectorAll === "function") {
    for (const pop of doc.querySelectorAll(".help-popover")) {
      if (!pop.hidden || !pop.hasAttribute("hidden")) {
        setHiddenState(pop, true);
        closedAny = true;
      }
    }
    for (const btn of doc.querySelectorAll(".help-tip-btn")) {
      if (btn.getAttribute("aria-expanded") === "true") {
        setSafeAttr(btn, "aria-expanded", "false");
        closedAny = true;
      }
    }
    for (const anc of doc.querySelectorAll(".help-tip-anchor")) {
      anc.classList.remove("is-open");
    }
  }
  return closedAny;
}

export function renderHelpTip(
  topicId,
  options = {},
  doc = globalThis.document
) {
  const { onOpenArticle, align = "auto" } =
    options && typeof options === "object" ? options : {};
  const spec = getHelpTooltip(topicId);
  if (!spec) {
    return el("span", { className: "help-tip-empty", hidden: true }, [], doc);
  }

  popoverSeq += 1;
  const safeTopic = String(spec.topicId).replace(/[^a-zA-Z0-9_-]/g, "");
  const popoverId = `help-popover-${safeTopic}-${popoverSeq}`;

  const glyph = el(
    "span",
    {
      className: "help-tip-glyph",
      text: "?",
      attrs: { "aria-hidden": "true" },
    },
    [],
    doc
  );

  const triggerBtn = el(
    "button",
    {
      type: "button",
      className: "help-tip-btn",
      ariaLabel: `Help: ${spec.label}`,
      dataset: { helpTrigger: spec.topicId },
      attrs: {
        "aria-expanded": "false",
        "aria-controls": popoverId,
      },
    },
    [glyph],
    doc
  );

  const titleEl = el(
    "p",
    {
      className: "help-popover__title",
      text: spec.label,
    },
    [],
    doc
  );

  const bodyEl = el(
    "p",
    {
      className: "help-popover__body",
      text: spec.body,
    },
    [],
    doc
  );

  const guideLinkBtn = el(
    "button",
    {
      type: "button",
      className: "help-popover__link",
      text: "Read full guide \u2192",
      dataset: { helpArticleLink: spec.articleId },
    },
    [],
    doc
  );

  const popoverEl = el(
    "div",
    {
      id: popoverId,
      className: "help-popover",
      role: "region",
      ariaLabel: spec.label,
      hidden: true,
      dataset: { helpPopover: spec.topicId },
    },
    [titleEl, bodyEl, guideLinkBtn],
    doc
  );
  applyStaticAlignment(popoverEl, align);

  const anchor = el(
    "span",
    {
      className: "help-tip-anchor",
      dataset: { helpTopic: spec.topicId },
    },
    [triggerBtn, popoverEl],
    doc
  );

  let isOpen = false;
  let pinnedByClick = false;
  let autoOpenedAtMs = 0;
  let pointerDownStartedClosed = false;
  let suppressFocusOpen = false;
  let hoverCloseTimer = null;
  let docListenersAttached = false;
  let wasConnectedOnOpen = false;
  let openRootNode = null;

  const isDetachedAfterOpen = () => {
    if (
      wasConnectedOnOpen &&
      !containsNode(doc?.documentElement, anchor) &&
      !containsNode(doc?.body, anchor)
    ) {
      return true;
    }
    if (openRootNode && !containsNode(openRootNode, anchor)) {
      return true;
    }
    let cur = anchor ? anchor.parentNode : null;
    while (cur) {
      if (
        String(cur.tagName || "").toUpperCase() === "DIALOG" &&
        !cur.open &&
        (typeof cur.hasAttribute !== "function" || !cur.hasAttribute("open"))
      ) {
        return true;
      }
      cur = cur.parentNode || null;
    }
    return false;
  };

  const clearHoverTimer = () => {
    if (hoverCloseTimer !== null) {
      clearTimeout(hoverCloseTimer);
      hoverCloseTimer = null;
    }
  };

  const onDocOutsidePointer = (evt) => {
    if (!isOpen) {
      return;
    }
    if (isDetachedAfterOpen()) {
      closePopover({ restoreFocus: false });
      return;
    }
    const target = (evt && evt.target) || (doc && doc.body) || null;
    if (target && containsNode(anchor, target)) {
      return;
    }
    closePopover({ restoreFocus: false });
  };

  const onEscapeKeyDown = (evt) => {
    if (!isOpen || !evt) {
      return;
    }
    if (isDetachedAfterOpen()) {
      closePopover({ restoreFocus: false });
      return;
    }
    if (evt.key === "Escape" || evt.key === "Esc") {
      if (typeof evt.preventDefault === "function") {
        evt.preventDefault();
      }
      if (typeof evt.stopPropagation === "function") {
        evt.stopPropagation();
      }
      closePopover({ restoreFocus: true });
    }
  };

  const attachGlobalDismissListeners = () => {
    if (docListenersAttached || !doc) {
      return;
    }
    docListenersAttached = true;
    if (typeof doc.addEventListener === "function") {
      doc.addEventListener("pointerdown", onDocOutsidePointer);
      doc.addEventListener("touchstart", onDocOutsidePointer);
      doc.addEventListener("click", onDocOutsidePointer);
      doc.addEventListener("keydown", onEscapeKeyDown);
    }
    if (doc.body && typeof doc.body.addEventListener === "function") {
      doc.body.addEventListener("pointerdown", onDocOutsidePointer);
      doc.body.addEventListener("touchstart", onDocOutsidePointer);
      doc.body.addEventListener("click", onDocOutsidePointer);
      doc.body.addEventListener("keydown", onEscapeKeyDown);
    }
  };

  const detachGlobalDismissListeners = () => {
    if (!docListenersAttached || !doc) {
      return;
    }
    docListenersAttached = false;
    if (typeof doc.removeEventListener === "function") {
      doc.removeEventListener("pointerdown", onDocOutsidePointer);
      doc.removeEventListener("touchstart", onDocOutsidePointer);
      doc.removeEventListener("click", onDocOutsidePointer);
      doc.removeEventListener("keydown", onEscapeKeyDown);
    }
    if (doc.body && typeof doc.body.removeEventListener === "function") {
      doc.body.removeEventListener("pointerdown", onDocOutsidePointer);
      doc.body.removeEventListener("touchstart", onDocOutsidePointer);
      doc.body.removeEventListener("click", onDocOutsidePointer);
      doc.body.removeEventListener("keydown", onEscapeKeyDown);
    }
  };

  function closePopover({ restoreFocus = false } = {}) {
    clearHoverTimer();
    detachGlobalDismissListeners();
    pointerDownStartedClosed = false;
    wasConnectedOnOpen = false;
    openRootNode = null;
    if (!isOpen) {
      setHiddenState(popoverEl, true);
      setSafeAttr(triggerBtn, "aria-expanded", "false");
      anchor.classList.remove("is-open");
      return;
    }
    isOpen = false;
    pinnedByClick = false;
    autoOpenedAtMs = 0;
    setHiddenState(popoverEl, true);
    setSafeAttr(triggerBtn, "aria-expanded", "false");
    anchor.classList.remove("is-open");
    if (doc && activeRecordByDoc.get(doc)?.popoverId === popoverId) {
      activeRecordByDoc.delete(doc);
    }
    if (restoreFocus && typeof triggerBtn.focus === "function") {
      suppressFocusOpen = true;
      try {
        triggerBtn.focus();
      } finally {
        suppressFocusOpen = false;
      }
    }
  }

  function openPopover(mode = "auto") {
    clearHoverTimer();
    if (doc) {
      const prev = activeRecordByDoc.get(doc);
      if (prev && prev.popoverId !== popoverId) {
        prev.close({ restoreFocus: false });
      }
    }
    wasConnectedOnOpen = Boolean(
      (doc?.documentElement && containsNode(doc.documentElement, anchor)) ||
        (doc?.body && containsNode(doc.body, anchor))
    );
    let top = anchor;
    while (top && top.parentNode) {
      top = top.parentNode;
    }
    openRootNode = top && top !== anchor ? top : null;
    if (!isOpen) {
      isOpen = true;
      if (mode === "click") {
        pinnedByClick = true;
      } else {
        pinnedByClick = false;
        autoOpenedAtMs = Date.now();
      }
      anchor.classList.add("is-open");
      setHiddenState(popoverEl, false);
      setSafeAttr(triggerBtn, "aria-expanded", "true");
      applyViewportAlignment(triggerBtn, popoverEl, align, doc);
      if (doc) {
        activeRecordByDoc.set(doc, { popoverId, close: closePopover });
      }
      attachGlobalDismissListeners();
    } else if (mode === "click") {
      pinnedByClick = true;
    }
  }

  const scheduleHoverClose = (evt) => {
    if (!isOpen || pinnedByClick) {
      return;
    }
    if (evt && evt.relatedTarget && containsNode(anchor, evt.relatedTarget)) {
      return;
    }
    clearHoverTimer();
    hoverCloseTimer = setTimeout(() => {
      hoverCloseTimer = null;
      if (isOpen && !pinnedByClick) {
        closePopover({ restoreFocus: false });
      }
    }, HOVER_BRIDGE_MS);
  };

  const onFocusLeave = (evt) => {
    if (!isOpen || pinnedByClick) {
      return;
    }
    if (evt && evt.relatedTarget) {
      if (!containsNode(anchor, evt.relatedTarget)) {
        closePopover({ restoreFocus: false });
      }
      return;
    }
    if (doc && doc.activeElement && !containsNode(anchor, doc.activeElement)) {
      closePopover({ restoreFocus: false });
    }
  };

  triggerBtn.addEventListener("pointerdown", () => {
    pointerDownStartedClosed = !isOpen;
  });
  triggerBtn.addEventListener("mouseenter", () => {
    openPopover("auto");
  });
  triggerBtn.addEventListener("mouseleave", scheduleHoverClose);
  triggerBtn.addEventListener("focusin", () => {
    if (suppressFocusOpen) {
      return;
    }
    openPopover("auto");
  });
  triggerBtn.addEventListener("focus", () => {
    if (suppressFocusOpen) {
      return;
    }
    openPopover("auto");
  });
  triggerBtn.addEventListener("focusout", onFocusLeave);
  triggerBtn.addEventListener("blur", onFocusLeave);

  popoverEl.addEventListener("mouseenter", clearHoverTimer);
  popoverEl.addEventListener("mouseleave", scheduleHoverClose);
  popoverEl.addEventListener("focusin", clearHoverTimer);
  popoverEl.addEventListener("focusout", onFocusLeave);
  anchor.addEventListener("mouseenter", clearHoverTimer);
  anchor.addEventListener("mouseleave", scheduleHoverClose);

  triggerBtn.addEventListener("click", (evt) => {
    if (evt && typeof evt.stopPropagation === "function") {
      evt.stopPropagation();
    }
    const startedClosed = pointerDownStartedClosed;
    pointerDownStartedClosed = false;
    if (!isOpen) {
      openPopover("click");
      return;
    }
    if (
      startedClosed ||
      (!pinnedByClick && Date.now() - autoOpenedAtMs < AUTO_OPEN_CLICK_GUARD_MS)
    ) {
      pinnedByClick = true;
      return;
    }
    closePopover({ restoreFocus: false });
  });

  guideLinkBtn.addEventListener("focus", clearHoverTimer);
  guideLinkBtn.addEventListener("blur", onFocusLeave);
  guideLinkBtn.addEventListener("click", (evt) => {
    if (evt && typeof evt.stopPropagation === "function") {
      evt.stopPropagation();
    }
    closePopover({ restoreFocus: false });
    if (typeof onOpenArticle === "function") {
      onOpenArticle(spec.articleId);
    }
  });

  for (const keyTarget of [anchor, triggerBtn, popoverEl, guideLinkBtn]) {
    keyTarget.addEventListener("keydown", onEscapeKeyDown);
  }

  return anchor;
}
