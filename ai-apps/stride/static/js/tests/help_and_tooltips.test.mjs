/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Node v22 Unit Tests: Help Knowledge Base (F1) & Accessible Contextual "?" Popovers (F2) */

import assert from "node:assert/strict";
import fs from "node:fs/promises";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

import {
  HELP_ARTICLES,
  HELP_CATEGORIES,
  HELP_TOOLTIP_LIST,
  HELP_TOOLTIPS,
  filterHelpArticles,
  getHelpArticleById,
  getHelpTooltip,
} from "../data/help_articles.js";
import { bootStrideApp } from "../main.js";
import { TAB_IDS, createRouter, syncShellChrome } from "../router.js";
import { appStore, createStore } from "../store.js";
import { createMemoryDocument, el } from "../ui/dom.js";
import {
  closeActiveSheet,
  openCalendarSheet,
  openConfirmDialog,
  openQuickLogSheet,
  openReasonSheet,
} from "../ui/sheet.js";
import {
  HOVER_BRIDGE_MS,
  closeActiveHelpPopover,
  containsNode,
  renderHelpTip,
} from "../ui/tooltip.js";
import { renderCheckinsView } from "../views/checkins.js";
import { renderFamilyView } from "../views/family.js";
import { renderGoalsView } from "../views/goals.js";
import { renderHelpView } from "../views/help.js";
import { renderMeView } from "../views/me.js";
import { renderTodayView } from "../views/today.js";

const THIS_DIR = path.dirname(fileURLToPath(import.meta.url));
const STATIC_ROOT = path.resolve(THIS_DIR, "..", "..");

const EXPECTED_ARTICLE_IDS = [
  "objectives-and-phases",
  "flexible-frequencies-and-urgency",
  "checkins-and-diagnosis",
  "if-then-and-recovery",
  "weekly-capacity-and-life-areas",
  "family-and-privacy",
  "quick-logging-and-honesty",
  "discipline-score-and-hard-task",
  "pwa-offline-and-security",
];

const EXPECTED_TOOLTIP_TO_ARTICLE = [
  ["execution-reality", "flexible-frequencies-and-urgency"],
  ["discipline-score", "discipline-score-and-hard-task"],
  ["hard-task-timer", "discipline-score-and-hard-task"],
  ["quick-logging", "quick-logging-and-honesty"],
  ["objectives-and-phases", "objectives-and-phases"],
  ["weekly-capacity", "weekly-capacity-and-life-areas"],
  ["checkpoints-and-diagnosis", "checkins-and-diagnosis"],
  ["if-then-and-recovery", "if-then-and-recovery"],
  ["sunday-weekly-review", "checkins-and-diagnosis"],
  ["task-requests", "family-and-privacy"],
  ["points-freezes-sharing", "family-and-privacy"],
];

function srgbToLinear(channel8) {
  const c = channel8 / 255;
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

function relativeLuminance(hex) {
  const clean = hex.replace("#", "");
  const r = Number.parseInt(clean.slice(0, 2), 16);
  const g = Number.parseInt(clean.slice(2, 4), 16);
  const b = Number.parseInt(clean.slice(4, 6), 16);
  return 0.2126 * srgbToLinear(r) + 0.7152 * srgbToLinear(g) + 0.0722 * srgbToLinear(b);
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

test("help_articles.js exports 9 deeply frozen v2 articles, categories, zero video fields, and instant search/category filtering", () => {
  assert.equal(Object.isFrozen(HELP_ARTICLES), true);
  assert.equal(Object.isFrozen(HELP_CATEGORIES), true);
  assert.deepEqual(
    HELP_ARTICLES.map((a) => a.id),
    EXPECTED_ARTICLE_IDS
  );

  assert.ok(Array.isArray(HELP_CATEGORIES) && HELP_CATEGORIES.length >= 2);
  assert.equal(HELP_CATEGORIES[0].id, "all");
  assert.equal(HELP_CATEGORIES[0].label, "All guides");
  const validCategoryIds = new Set(HELP_CATEGORIES.filter((c) => c.id !== "all").map((c) => c.id));

  for (const article of HELP_ARTICLES) {
    assert.equal(Object.isFrozen(article), true);
    assert.equal(Object.isFrozen(article.howToSteps), true);
    assert.equal(Object.isFrozen(article.keywords), true);
    assert.ok(article.title && article.title.trim().length > 0);
    assert.equal(validCategoryIds.has(article.category), true);
    assert.ok(article.summary && article.summary.trim().length > 0);
    assert.ok(article.whyItMatters && !article.whyItMatters.includes("\n"));
    assert.ok(Array.isArray(article.howToSteps) && article.howToSteps.length >= 3);
    assert.ok(article.formulaOrExample && article.formulaOrExample.trim().length > 0);
    assert.ok(Array.isArray(article.keywords) && article.keywords.length >= 5);
    assert.equal("videoChapterSeconds" in article, false);
    assert.equal(getHelpArticleById(article.id), article);
  }
  assert.equal(getHelpArticleById("nonexistent-article"), null);
  assert.equal(getHelpArticleById("__proto__"), null);
  assert.equal(getHelpArticleById("toString"), null);
  assert.equal(getHelpArticleById(null), null);

  assert.equal(filterHelpArticles().length, 9);
  assert.equal(filterHelpArticles("70%").some((a) => a.id === "checkins-and-diagnosis"), true);
  assert.equal(filterHelpArticles("Extend Current Phase").some((a) => a.id === "objectives-and-phases"), true);
  assert.equal(filterHelpArticles("anti cramming").some((a) => a.id === "flexible-frequencies-and-urgency"), true);
  assert.equal(filterHelpArticles("if then").some((a) => a.id === "if-then-and-recovery"), true);
  const sampleArticle = HELP_ARTICLES[3];
  const kwMatches = filterHelpArticles({
    query: `  ${sampleArticle.keywords[0].toUpperCase()}  `,
  });
  assert.equal(kwMatches.some((a) => a.id === sampleArticle.id), true);

  const hyphenNormalized = filterHelpArticles({
    query: "counter propose",
    category: "family-pwa",
  });
  assert.deepEqual(
    hyphenNormalized.map((a) => a.id),
    ["family-and-privacy"]
  );

  const catMatches = filterHelpArticles({ category: sampleArticle.category });
  assert.ok(catMatches.length >= 1);
  assert.equal(catMatches.every((a) => a.category === sampleArticle.category), true);

  assert.deepEqual(filterHelpArticles({ query: "zzzz-no-such-stride-topic-999" }), []);
  assert.deepEqual(filterHelpArticles({ category: "unknown-category" }), []);
});

test("all 11 HELP_TOOLTIPS specs resolve valid Help article IDs, keep concise 1-2 sentence copy, and guard unknown lookups", () => {
  assert.equal(Object.isFrozen(HELP_TOOLTIPS), true);
  assert.equal(Object.isFrozen(HELP_TOOLTIP_LIST), true);
  assert.equal(Object.keys(HELP_TOOLTIPS).length, 11);
  assert.equal(HELP_TOOLTIP_LIST.length, 11);

  for (const [topicId, expectedArticleId] of EXPECTED_TOOLTIP_TO_ARTICLE) {
    const spec = getHelpTooltip(topicId);
    assert.ok(spec, `Missing tooltip spec for ${topicId}`);
    assert.equal(Object.isFrozen(spec), true);
    assert.equal(spec.topicId, topicId);
    assert.equal(spec.articleId, expectedArticleId);
    assert.ok(spec.label && spec.label.trim().length > 0);
    assert.ok(spec.body && spec.body.trim().length > 10);
    const sentences = spec.body.trim().split(/(?<=[.!?])\s+/).filter(Boolean);
    assert.ok(
      sentences.length >= 1 && sentences.length <= 2,
      `Expected 1-2 sentences for ${topicId}, got ${sentences.length}`
    );
    assert.ok(getHelpArticleById(spec.articleId), `Broken article link ${spec.articleId}`);
  }
  assert.equal(getHelpTooltip("unknown-topic-id"), null);
  assert.equal(getHelpTooltip("__proto__"), null);
  assert.equal(getHelpTooltip(""), null);
  assert.equal(getHelpTooltip(null), null);
});

test("renderHelpTip builds accessible DOM with unique monotonic popover IDs, zero inline style attributes, and safe unknown fallback", () => {
  const fakeDoc = createMemoryDocument();
  const styleAttr = ["sty", "le"].join("");
  const container = el("div", {}, [], fakeDoc);
  fakeDoc.body.appendChild(container);

  for (const [topicId] of EXPECTED_TOOLTIP_TO_ARTICLE) {
    container.appendChild(renderHelpTip(topicId, {}, fakeDoc));
  }
  container.appendChild(renderHelpTip("quick-logging", null, fakeDoc));
  const emptyFallback = renderHelpTip("unknown-mechanic", {}, fakeDoc);
  container.appendChild(emptyFallback);
  assert.equal(emptyFallback.hidden, true);
  assert.equal(emptyFallback.querySelectorAll(".help-tip-btn").length, 0);

  const triggers = container.querySelectorAll(".help-tip-btn");
  const popovers = container.querySelectorAll(".help-popover");
  assert.equal(triggers.length, 12);
  assert.equal(popovers.length, 12);

  const seenIds = new Set();
  for (let i = 0; i < triggers.length; i += 1) {
    const btn = triggers[i];
    const pop = popovers[i];
    const controlsId = btn.getAttribute("aria-controls");
    assert.match(controlsId, /^help-popover-[a-z0-9-]+-\d+$/);
    assert.equal(pop.getAttribute("id"), controlsId);
    assert.equal(seenIds.has(controlsId), false, `Duplicate popover id ${controlsId}`);
    seenIds.add(controlsId);

    assert.equal(btn.getAttribute("type"), "button");
    assert.equal(btn.getAttribute("aria-expanded"), "false");
    assert.ok(btn.getAttribute("aria-label").startsWith("Help: "));
    const glyph = btn.querySelector(".help-tip-glyph");
    assert.equal(glyph.textContent, "?");
    assert.equal(glyph.getAttribute("aria-hidden"), "true");

    assert.equal(pop.getAttribute("role"), "region");
    assert.equal(pop.hidden, true);
    assert.equal(pop.hasAttribute("hidden"), true);
    assert.equal(btn.hasAttribute(styleAttr), false);
    assert.equal(pop.hasAttribute(styleAttr), false);
  }

  assert.equal(containsNode(container, triggers[0].querySelector(".help-tip-glyph")), true);
  assert.equal(containsNode(triggers[0], container), false);
  assert.equal(containsNode(null, triggers[0]), false);
});

test("desktop mouseenter/mouseleave hover bridge and keyboard focusin/focus open and close cleanly", async () => {
  const fakeDoc = createMemoryDocument();
  const anchor = renderHelpTip("discipline-score", {}, fakeDoc);
  fakeDoc.body.appendChild(anchor);

  const trigger = anchor.querySelector(".help-tip-btn");
  const popover = anchor.querySelector(".help-popover");

  trigger.dispatchEvent({ type: "mouseenter" });
  assert.equal(popover.hidden, false);
  assert.equal(popover.hasAttribute("hidden"), false);
  assert.equal(trigger.getAttribute("aria-expanded"), "true");

  trigger.dispatchEvent({ type: "mouseleave" });
  await new Promise((r) => setTimeout(r, Math.floor(HOVER_BRIDGE_MS / 3)));
  popover.dispatchEvent({ type: "mouseenter" });
  await new Promise((r) => setTimeout(r, HOVER_BRIDGE_MS + 40));
  assert.equal(popover.hidden, false);
  assert.equal(trigger.getAttribute("aria-expanded"), "true");

  popover.dispatchEvent({ type: "mouseleave" });
  await new Promise((r) => setTimeout(r, HOVER_BRIDGE_MS + 40));
  assert.equal(popover.hidden, true);
  assert.equal(trigger.getAttribute("aria-expanded"), "false");

  const outsideBtn = el("button", { text: "Outside" }, [], fakeDoc);
  fakeDoc.body.appendChild(outsideBtn);
  trigger.dispatchEvent({ type: "focusin" });
  assert.equal(popover.hidden, false);
  trigger.dispatchEvent({
    type: "focusout",
    relatedTarget: popover.querySelector(".help-popover__link"),
  });
  assert.equal(popover.hidden, false);
  popover.dispatchEvent({ type: "focusout", relatedTarget: outsideBtn });
  assert.equal(popover.hidden, true);
});

test("tap/click toggle, auto-open click guard, single-active-popover rule, outside-tap, and Escape focus restore work", () => {
  const fakeDoc = createMemoryDocument();
  const anchorA = renderHelpTip("execution-reality", {}, fakeDoc);
  const anchorB = renderHelpTip("hard-task-timer", {}, fakeDoc);
  const outsideNode = el("div", { text: "Card body" }, [], fakeDoc);
  fakeDoc.body.appendChild(anchorA);
  fakeDoc.body.appendChild(anchorB);
  fakeDoc.body.appendChild(outsideNode);

  const btnA = anchorA.querySelector(".help-tip-btn");
  const popA = anchorA.querySelector(".help-popover");
  const btnB = anchorB.querySelector(".help-tip-btn");
  const popB = anchorB.querySelector(".help-popover");

  btnA.click();
  assert.equal(popA.hidden, false);
  assert.equal(btnA.getAttribute("aria-expanded"), "true");
  btnA.click();
  assert.equal(popA.hidden, true);
  assert.equal(btnA.getAttribute("aria-expanded"), "false");

  btnA.dispatchEvent({ type: "mouseenter" });
  btnA.click();
  assert.equal(popA.hidden, false);
  btnA.click();
  assert.equal(popA.hidden, true);

  btnA.click();
  assert.equal(popA.hidden, false);
  btnB.click();
  assert.equal(popA.hidden, true);
  assert.equal(btnA.getAttribute("aria-expanded"), "false");
  assert.equal(popB.hidden, false);
  assert.equal(btnB.getAttribute("aria-expanded"), "true");

  fakeDoc.dispatchEvent({
    type: "pointerdown",
    target: popB.querySelector(".help-popover__body"),
  });
  assert.equal(popB.hidden, false);
  fakeDoc.dispatchEvent({ type: "pointerdown", target: outsideNode });
  assert.equal(popB.hidden, true);

  const linkA = popA.querySelector(".help-popover__link");
  const linkB = popB.querySelector(".help-popover__link");
  const outsideBtn = el("button", { type: "button", text: "Outside action" }, [], fakeDoc);
  fakeDoc.body.appendChild(outsideBtn);

  fakeDoc.activeElement = fakeDoc.body;
  const focusCalls = new Map();
  const bubbleFocusEvent = (startNode, type, relatedTarget) => {
    for (let cur = startNode; cur; cur = cur.parentNode) {
      if (typeof cur.dispatchEvent === "function") {
        cur.dispatchEvent({ type, target: startNode, relatedTarget });
      }
    }
    fakeDoc.dispatchEvent({ type, target: startNode, relatedTarget });
  };
  for (const focusable of [btnA, linkA, btnB, linkB, outsideBtn]) {
    focusCalls.set(focusable, 0);
    focusable.focus = () => {
      focusCalls.set(focusable, (focusCalls.get(focusable) || 0) + 1);
      if (fakeDoc.activeElement === focusable) {
        return;
      }
      const prev = fakeDoc.activeElement || null;
      fakeDoc.activeElement = focusable;
      if (prev && prev !== fakeDoc.body && typeof prev.dispatchEvent === "function") {
        prev.dispatchEvent({ type: "blur", target: prev, relatedTarget: focusable });
        bubbleFocusEvent(prev, "focusout", focusable);
      }
      focusable.dispatchEvent({ type: "focus", target: focusable, relatedTarget: prev });
      bubbleFocusEvent(focusable, "focusin", prev);
    };
    focusable.blur = () => {
      if (fakeDoc.activeElement !== focusable) {
        return;
      }
      fakeDoc.activeElement = fakeDoc.body;
      focusable.dispatchEvent({ type: "blur", target: focusable, relatedTarget: null });
      bubbleFocusEvent(focusable, "focusout", null);
    };
  }

  /* 1. Hover-opened popover (activeElement !== triggerBtn) + Escape stays closed & focuses triggerBtn */
  assert.equal(fakeDoc.activeElement, fakeDoc.body);
  btnA.dispatchEvent({ type: "mouseenter" });
  assert.equal(popA.hidden, false);
  assert.equal(btnA.getAttribute("aria-expanded"), "true");
  assert.equal(fakeDoc.activeElement, fakeDoc.body);
  fakeDoc.dispatchEvent({ type: "keydown", key: "Escape" });
  assert.equal(popA.hidden, true);
  assert.equal(popA.hasAttribute("hidden"), true);
  assert.equal(btnA.getAttribute("aria-expanded"), "false");
  assert.equal(fakeDoc.activeElement, btnA);
  assert.equal(focusCalls.get(btnA), 1);

  /* 2. Keyboard-tabbed into .help-popover__link (activeElement === linkBtn) + Escape stays closed & focuses triggerBtn */
  btnA.blur();
  assert.equal(fakeDoc.activeElement, fakeDoc.body);
  btnA.focus();
  assert.equal(popA.hidden, false);
  assert.equal(btnA.getAttribute("aria-expanded"), "true");
  linkA.focus();
  assert.equal(fakeDoc.activeElement, linkA);
  assert.equal(popA.hidden, false);
  linkA.dispatchEvent({ type: "keydown", key: "Escape" });
  assert.equal(popA.hidden, true);
  assert.equal(popA.hasAttribute("hidden"), true);
  assert.equal(btnA.getAttribute("aria-expanded"), "false");
  assert.equal(fakeDoc.activeElement, btnA);
  assert.equal(focusCalls.get(btnA), 3);

  /* 3. closeActiveHelpPopover(doc) default { restoreFocus: true } when activeElement !== triggerBtn stays closed & focuses triggerBtn */
  outsideBtn.focus();
  assert.equal(fakeDoc.activeElement, outsideBtn);
  btnB.click();
  assert.equal(popB.hidden, false);
  assert.equal(btnB.getAttribute("aria-expanded"), "true");
  assert.equal(fakeDoc.activeElement, outsideBtn);
  assert.equal(closeActiveHelpPopover(fakeDoc), true);
  assert.equal(popB.hidden, true);
  assert.equal(popB.hasAttribute("hidden"), true);
  assert.equal(btnB.getAttribute("aria-expanded"), "false");
  assert.equal(fakeDoc.activeElement, btnB);
  assert.equal(focusCalls.get(btnB), 1);

  /* 4. Subsequent blur + re-focus (both focus() and focusin) opens .help-popover normally (suppressFocusOpen not stuck) */
  btnB.blur();
  assert.equal(fakeDoc.activeElement, fakeDoc.body);
  assert.equal(popB.hidden, true);
  btnB.focus();
  assert.equal(popB.hidden, false);
  assert.equal(btnB.getAttribute("aria-expanded"), "true");
  assert.equal(fakeDoc.activeElement, btnB);
  outsideBtn.focus();
  assert.equal(fakeDoc.activeElement, outsideBtn);
  assert.equal(popB.hidden, true);

  fakeDoc.activeElement = btnA;
  bubbleFocusEvent(btnA, "focusin", outsideBtn);
  assert.equal(popA.hidden, false);
  assert.equal(btnA.getAttribute("aria-expanded"), "true");
  assert.equal(closeActiveHelpPopover(fakeDoc, { restoreFocus: false }), true);
  assert.equal(popA.hidden, true);
  assert.equal(btnA.getAttribute("aria-expanded"), "false");
});

test("Read full guide action button closes popover and deep-links all 11 tooltip topics to their target Help articles", () => {
  const fakeDoc = createMemoryDocument();
  const openedArticles = [];

  for (const [topicId, expectedArticleId] of EXPECTED_TOOLTIP_TO_ARTICLE) {
    const anchor = renderHelpTip(
      topicId,
      {
        onOpenArticle: (articleId) => openedArticles.push([topicId, articleId]),
      },
      fakeDoc
    );
    fakeDoc.body.appendChild(anchor);
    const btn = anchor.querySelector(".help-tip-btn");
    const pop = anchor.querySelector(".help-popover");
    const linkBtn = anchor.querySelector(".help-popover__link");

    assert.equal(linkBtn.textContent, "Read full guide \u2192");
    assert.equal(linkBtn.getAttribute("data-help-article-link"), expectedArticleId);

    btn.click();
    assert.equal(pop.hidden, false);
    linkBtn.click();
    assert.equal(pop.hidden, true);
    assert.equal(btn.getAttribute("aria-expanded"), "false");
  }

  assert.deepEqual(openedArticles, EXPECTED_TOOLTIP_TO_ARTICLE);
});

test("guarded getBoundingClientRect() clamps popover alignment at 375px via CSS modifier classes with zero inline style mutations", () => {
  const fakeDoc = createMemoryDocument();
  fakeDoc.defaultView = { innerWidth: 375, innerHeight: 667 };
  const styleAttr = ["sty", "le"].join("");

  const makeClampedTip = (rect) => {
    const anchor = renderHelpTip("weekly-capacity", {}, fakeDoc);
    fakeDoc.body.appendChild(anchor);
    const btn = anchor.querySelector(".help-tip-btn");
    const pop = anchor.querySelector(".help-popover");
    btn.getBoundingClientRect = () => rect;
    pop.getBoundingClientRect = () => ({ width: 240, height: 150 });
    btn.click();
    assert.equal(pop.hasAttribute(styleAttr), false);
    return pop;
  };

  const leftPop = makeClampedTip({
    left: 16,
    right: 60,
    top: 110,
    bottom: 154,
    width: 44,
    height: 44,
  });
  assert.equal(leftPop.classList.contains("help-popover--align-start"), true);
  assert.equal(leftPop.classList.contains("help-popover--align-end"), false);
  assert.equal(leftPop.classList.contains("help-popover--above"), false);

  const midPop = makeClampedTip({
    left: 165,
    right: 209,
    top: 110,
    bottom: 154,
    width: 44,
    height: 44,
  });
  assert.equal(midPop.classList.contains("help-popover--align-start"), false);
  assert.equal(midPop.classList.contains("help-popover--align-end"), false);

  const bottomRightPop = makeClampedTip({
    left: 315,
    right: 359,
    top: 520,
    bottom: 564,
    width: 44,
    height: 44,
  });
  assert.equal(bottomRightPop.classList.contains("help-popover--align-end"), true);
  assert.equal(bottomRightPop.classList.contains("help-popover--above"), true);
});

test("components.css enforces >= 44x44px tap floor on .help-tip-btn, 18x18px glyph, 375px width clamp, and >= 4.5:1 WCAG AA contrast", async () => {
  const [tokensCss, componentsCss] = await Promise.all([
    fs.readFile(path.join(STATIC_ROOT, "css", "tokens.css"), "utf8"),
    fs.readFile(path.join(STATIC_ROOT, "css", "components.css"), "utf8"),
  ]);

  const tapFloorBlock =
    /([\s\S]*?)\{\s*min-width:\s*var\(--tap-min\);\s*min-height:\s*var\(--tap-min\);/.exec(
      componentsCss
    );
  assert.ok(tapFloorBlock, "Missing universal --tap-min block in components.css");
  assert.match(tapFloorBlock[1], /\.help-tip-btn\b/);
  assert.match(tapFloorBlock[1], /\.help-popover__link\b/);
  assert.doesNotMatch(tapFloorBlock[1], /\.help-chapter-chip\b/);

  assert.match(
    componentsCss,
    /\.help-tip-glyph\s*\{[\s\S]*?width:\s*18px;[\s\S]*?height:\s*18px;/
  );
  assert.match(componentsCss, /\.help-popover\s*\{[\s\S]*?calc\(100vw\s*-\s*32px\)/);
  assert.match(componentsCss, /\.help-popover--align-start\b/);
  assert.match(componentsCss, /\.help-popover--align-end\b/);
  assert.match(componentsCss, /\.help-popover--above\b/);
  assert.match(componentsCss, /\.heading-with-tip\b/);

  const light = extractCssBlockVariables(tokensCss, /:root,\s*:root\[data-theme="light"\]/);
  const dark = extractCssBlockVariables(tokensCss, /:root\[data-theme="dark"\]/);
  const systemDark = extractCssBlockVariables(
    tokensCss,
    /@media\s*\(\s*prefers-color-scheme:\s*dark\s*\)/
  );

  for (const [themeName, palette] of [
    ["light", light],
    ["explicit_dark", dark],
    ["system_dark", systemDark],
  ]) {
    assert.ok(contrastRatio(palette["--text-muted"], palette["--bg-subtle"]) >= 4.5, themeName);
    assert.ok(
      contrastRatio(palette["--text-primary"], palette["--bg-elevated"]) >= 4.5,
      themeName
    );
    assert.ok(
      contrastRatio(palette["--text-secondary"], palette["--bg-elevated"]) >= 4.5,
      themeName
    );
    assert.ok(
      contrastRatio(palette["--cat-work-text"], palette["--bg-elevated"]) >= 4.5,
      themeName
    );
    assert.ok(
      contrastRatio(palette["--cat-work-text"], palette["--cat-work-soft"]) >= 4.5,
      themeName
    );
    assert.ok(
      contrastRatio(palette["--border-control"], palette["--bg-surface"]) >= 3.0,
      themeName
    );
  }
});

function isNodeHidden(node) {
  let cur = node;
  while (cur && cur.nodeType === 1) {
    if (cur.hidden === true || cur.hasAttribute("hidden")) {
      return true;
    }
    cur = cur.parentNode;
  }
  return false;
}

test("renderHelpView mounts searchable text Help Center with zero video/chapter elements, search/category/reset, and deep-link auto-expansion", async () => {
  const fakeDoc = createMemoryDocument();
  const styleAttr = ["sty", "le"].join("");
  const root = el("div", {}, [], fakeDoc);
  fakeDoc.body.appendChild(root);

  let backCount = 0;
  const onBack = () => {
    backCount += 1;
  };
  renderHelpView(root, {
    activeArticleId: null,
    articleId: null,
    previousTab: "checkins",
    onBack,
    state: { activeTab: "help", previousTab: "checkins", activeHelpArticleId: null },
    actions: { onBack, onCloseHelp: onBack },
    doc: fakeDoc,
  });

  assert.equal(root.querySelectorAll("h1").length, 0);
  assert.match(root.querySelector(".help-toolbar__lead")?.textContent || "", /all 9 guides/);
  const backBtn = root.querySelector("#help-back-btn");
  assert.ok(backBtn);
  backBtn.click();
  assert.equal(backCount, 1);

  /* Zero retired video, captions track, or chapter controls */
  assert.equal(root.querySelectorAll("video").length, 0);
  assert.equal(root.querySelectorAll("track").length, 0);
  assert.equal(root.querySelectorAll(".help-chapter-chip").length, 0);
  assert.equal(root.querySelectorAll(".help-article-video-btn").length, 0);

  /* Zero buttons or tooltip anchors inside any <summary> */
  for (const sum of root.querySelectorAll("summary")) {
    assert.equal(sum.querySelectorAll("button").length, 0);
    assert.equal(sum.querySelectorAll(".help-tip-anchor").length, 0);
  }

  const searchInput = root.querySelector("#help-search-input") || root.querySelector("input");
  assert.ok(searchInput);
  searchInput.value = "10-minute";
  searchInput.dispatchEvent({ type: "input" });
  const timerMatches = root.querySelectorAll("details").filter((d) => !isNodeHidden(d));
  assert.equal(
    timerMatches.some((d) => d.id === "help-article-discipline-score-and-hard-task"),
    true
  );
  assert.ok(timerMatches.length < 9);

  searchInput.value = "zzzz-unmatched-query-999";
  searchInput.dispatchEvent({ type: "input" });
  assert.equal(root.querySelectorAll("details").filter((d) => !isNodeHidden(d)).length, 0);
  const resetBtn = root
    .querySelectorAll("button")
    .find((b) => /clear|reset|show all/i.test(b.textContent) && !isNodeHidden(b));
  assert.ok(resetBtn);
  resetBtn.click();
  assert.equal(searchInput.value, "");
  assert.equal(root.querySelectorAll("details").filter((d) => !isNodeHidden(d)).length, 9);

  const nonAllCat = HELP_CATEGORIES.find((c) => c.id !== "all");
  const catChip = root
    .querySelectorAll("button")
    .find((b) => b.getAttribute("data-help-category") === nonAllCat.id);
  assert.ok(catChip);
  catChip.click();
  const catVisible = root.querySelectorAll("details").filter((d) => !isNodeHidden(d));
  assert.ok(catVisible.length >= 1 && catVisible.length < 9);

  for (const articleId of EXPECTED_ARTICLE_IDS) {
    const deepRoot = el("div", {}, [], fakeDoc);
    renderHelpView(deepRoot, {
      activeArticleId: articleId,
      articleId,
      state: { activeTab: "help", previousTab: "today", activeHelpArticleId: articleId },
      actions: { onBack },
      doc: fakeDoc,
    });
    const target = deepRoot.querySelector(`#help-article-${articleId}`);
    assert.ok(target);
    assert.equal(target.open, true);
    assert.equal(target.hasAttribute("open"), true);
    assert.equal(target.hasAttribute(styleAttr), false);
  }

  /* Conflict-only initial filter guard resets conflicting query/category while preserving compatible filters */
  const conflictRoot = el("div", {}, [], fakeDoc);
  renderHelpView(conflictRoot, {
    articleId: "objectives-and-phases",
    initialCategory: "family-pwa",
    initialQuery: "zzzz-conflicting-query",
    actions: { onBack },
    doc: fakeDoc,
  });
  const conflictTarget = conflictRoot.querySelector("#help-article-objectives-and-phases");
  assert.ok(conflictTarget);
  assert.equal(conflictTarget.open, true);
  assert.equal(isNodeHidden(conflictTarget), false);
  assert.equal(conflictRoot.querySelector("#help-search-input").value, "");
  const allChip = conflictRoot
    .querySelectorAll("button")
    .find((b) => b.getAttribute("data-help-category") === "all");
  assert.equal(allChip.classList.contains("is-active"), true);

  const compatRoot = el("div", {}, [], fakeDoc);
  renderHelpView(compatRoot, {
    articleId: "objectives-and-phases",
    initialCategory: "objectives",
    actions: { onBack },
    doc: fakeDoc,
  });
  const compatTarget = compatRoot.querySelector("#help-article-objectives-and-phases");
  assert.ok(compatTarget);
  assert.equal(compatTarget.open, true);
  assert.equal(isNodeHidden(compatTarget), false);
  const compatVisible = compatRoot.querySelectorAll("details").filter((d) => !isNodeHidden(d));
  assert.ok(compatVisible.length >= 1 && compatVisible.length < 9);

  const viewsCss = await fs.readFile(path.join(STATIC_ROOT, "css", "views.css"), "utf8");
  assert.doesNotMatch(viewsCss, /\.help-video-frame\b/);
  assert.doesNotMatch(viewsCss, /\.help-chapter-chip\b/);
});

test("router and store preserve 5-tab TAB_IDS lock while routing non-tab help, previousTab back return, and auth reset", async () => {
  assert.deepEqual(TAB_IDS, ["today", "goals", "checkins", "family", "me"]);

  const fakeDoc = createMemoryDocument();
  const pageTitle = el("h1", { id: "app-page-title", text: "Stride" }, [], fakeDoc);
  const navTabs = TAB_IDS.map((t) =>
    el(
      "button",
      {
        id: `nav-tab-${t}`,
        className: t === "today" ? "nav-tab is-active" : "nav-tab",
        dataset: { tab: t },
        attrs: t === "today" ? { "aria-current": "page" } : {},
      },
      [],
      fakeDoc
    )
  );
  const nav = el("nav", { id: "primary-nav", hidden: true }, navTabs, fakeDoc);
  fakeDoc.body.appendChild(pageTitle);
  fakeDoc.body.appendChild(nav);

  const store = createStore({ authenticated: true, user: { name: "Ana" } });
  assert.equal(store.getState().previousTab, "today");
  assert.equal(store.getState().activeHelpArticleId, null);

  const router = createRouter({
    store,
    doc: fakeDoc,
    renderTab: async () => {
      syncShellChrome(store.getState(), {}, fakeDoc);
    },
  });

  await router.navigate("checkins");
  assert.equal(store.getState().activeTab, "checkins");
  assert.equal(navTabs[2].getAttribute("aria-current"), "page");

  await router.navigate("help", { articleId: "checkins-and-diagnosis" });
  assert.equal(store.getState().activeTab, "help");
  assert.equal(store.getState().previousTab, "checkins");
  assert.equal(store.getState().activeHelpArticleId, "checkins-and-diagnosis");
  assert.equal(pageTitle.textContent, "Help Center");
  assert.equal(
    navTabs.some((b) => b.getAttribute("aria-current") === "page" || b.classList.contains("is-active")),
    false
  );

  /* Second navigate("help") while already on help must not clobber previousTab with "help" */
  await router.navigate("help", { articleId: "family-and-privacy" });
  assert.equal(store.getState().previousTab, "checkins");
  assert.equal(store.getState().activeHelpArticleId, "family-and-privacy");

  await router.navigate(store.getState().previousTab);
  assert.equal(store.getState().activeTab, "checkins");
  assert.equal(store.getState().activeHelpArticleId, null);
  assert.equal(navTabs[2].getAttribute("aria-current"), "page");

  await router.navigate("unknown_tab_xyz");
  assert.equal(store.getState().activeTab, "today");

  const resetState = store.resetAuthState();
  assert.equal(resetState.previousTab, "today");
  assert.equal(resetState.activeHelpArticleId, null);
});

test("all v2 contextual ? mounts render across populated and empty branches with unique IDs, form-free Me card, and clean sheet close", () => {
  const fakeDoc = createMemoryDocument();
  const cToday = el("section", {}, [], fakeDoc);
  const cCheckins = el("section", {}, [], fakeDoc);
  const cGoals = el("section", {}, [], fakeDoc);
  const cFamily = el("section", {}, [], fakeDoc);
  const cMe = el("section", {}, [], fakeDoc);
  const sheet = el("dialog", { id: "quick-log-sheet" }, [], fakeDoc);
  for (const node of [cToday, cCheckins, cGoals, cFamily, cMe, sheet]) {
    fakeDoc.body.appendChild(node);
  }

  const getTopics = (root) =>
    root
      .querySelectorAll(".help-tip-anchor")
      .map((a) => a.getAttribute("data-help-topic"))
      .sort();

  /* Empty / null branches first */
  renderTodayView(cToday, {
    data: { local_date: "2026-11-22", hard_task: null, formula_display: null, activities: [], tasks: [] },
    state: {},
    actions: {},
    doc: fakeDoc,
  });
  assert.deepEqual(getTopics(cToday), [
    "discipline-score",
    "execution-reality",
    "hard-task-timer",
    "quick-logging",
  ]);

  renderGoalsView(cGoals, { data: { goals: [] }, state: {}, actions: {}, doc: fakeDoc });
  assert.deepEqual(getTopics(cGoals), ["objectives-and-phases"]);

  renderFamilyView(cFamily, { data: { household: null }, state: {}, actions: {}, doc: fakeDoc });
  assert.deepEqual(getTopics(cFamily), ["task-requests"]);

  /* Populated branches simultaneously in one MemoryDocument */
  renderTodayView(cToday, {
    data: {
      local_date: "2026-11-22",
      discipline_score: 84,
      formula_display: { score: 84, total_weight: 75, terms: [{ title: "Gym", weight: 60, days_met: 5, days_due: 6 }] },
      hard_task: { task_id: "t1", title: "Write Q4 memo", estimated_minutes: 45 },
      activities: [{ activity_id: "a1", title: "Gym", category_id: "c1", kind: "duration", daily_target: 60 }],
      tasks: [{ task_id: "t1", title: "Write Q4 memo", category_id: "c1", status: "todo" }],
    },
    state: {},
    actions: {},
    doc: fakeDoc,
  });
  renderCheckinsView(cCheckins, {
    data: {
      period: "this_week",
      window_start_date: "2026-11-16",
      window_end_date: "2026-11-22",
      due_checkpoints: [],
      execution_by_objective: [],
      weekday_miss_hotspots: [],
      goldilocks_suggestions: [],
      flexible_habits: [],
      recent_checkpoints: [],
    },
    state: {},
    actions: {},
    doc: fakeDoc,
  });
  renderGoalsView(cGoals, {
    data: {
      weekly_capacity: { total_committed_hours: 6, weekly_capacity_hours: 10, over_capacity: false },
      goals: [
        { goal: { goal_id: "g1", title: "Goal A" }, metrics: [] },
        { goal: { goal_id: "g2", title: "Goal B" }, metrics: [] },
      ],
    },
    state: {},
    actions: {},
    doc: fakeDoc,
  });
  renderFamilyView(cFamily, {
    data: {
      household: { household_id: "h1", name: "Home" },
      members: [{ user_id: "u1", name: "Ana" }],
      inbox_requests: [{ request_id: "r1", title: "Groceries", status: "pending" }],
    },
    state: { meData: { categories: [{ category_id: "c1", name: "Core work", color: "#2F66D0" }] } },
    actions: {},
    doc: fakeDoc,
  });

  const meHelpCalls = [];
  renderMeView(cMe, {
    data: { user: { name: "Ana" }, categories: [{ category_id: "c1", name: "Core work", color: "#2F66D0" }] },
    actions: {
      onOpenHelp: (aid) => meHelpCalls.push(aid),
      onSaveSettings() {},
      onSaveCategory() {},
      onEnablePush() {},
      onExportData() {},
      onLogout() {},
      onPromptDeleteAccount() {},
    },
    doc: fakeDoc,
  });

  let sheetClosedBeforeHelp = false;
  const sheetHelpCalls = [];
  openQuickLogSheet(
    {
      activities: [{ activity_id: "a1", title: "Gym", category_id: "c1", kind: "duration", daily_target: 60 }],
      categories: [{ category_id: "c1", name: "Core work", color: "#2F66D0" }],
      localDate: "2026-11-22",
      onOpenHelp: (aid) => {
        sheetClosedBeforeHelp = sheet.open === false && !sheet.hasAttribute("open");
        sheetHelpCalls.push(aid);
      },
    },
    fakeDoc
  );

  assert.deepEqual(getTopics(cToday), [
    "discipline-score",
    "execution-reality",
    "hard-task-timer",
    "quick-logging",
  ]);
  assert.deepEqual(getTopics(sheet), ["quick-logging"]);
  assert.deepEqual(getTopics(cCheckins), [
    "checkpoints-and-diagnosis",
    "if-then-and-recovery",
    "sunday-weekly-review",
  ]);
  assert.deepEqual(getTopics(cGoals), ["objectives-and-phases", "weekly-capacity"]);
  assert.deepEqual(getTopics(cFamily), ["task-requests"]);
  assert.deepEqual(getTopics(cMe), ["points-freezes-sharing"]);

  const allAnchors = fakeDoc.querySelectorAll(".help-tip-anchor");
  assert.equal(allAnchors.length, 12);
  assert.equal(new Set(allAnchors.map((a) => a.getAttribute("data-help-topic"))).size, 11);

  const summaryViolations = fakeDoc
    .querySelectorAll("summary")
    .filter((s) => s.querySelectorAll("button").length > 0 || s.querySelectorAll(".help-tip-anchor").length > 0);
  assert.equal(summaryViolations.length, 0);

  const allIds = fakeDoc.querySelectorAll("[id]").map((n) => n.id);
  assert.equal(allIds.length, new Set(allIds).size);

  const meForms = cMe.querySelectorAll("form");
  assert.equal(meForms.length, 2);
  assert.ok(meForms[0].querySelector("#me-weekly-capacity"));
  assert.ok(meForms[1].querySelector("#me-category-name"));
  const meHelpBtn = cMe.querySelector("#me-open-help-btn");
  assert.ok(meHelpBtn);
  assert.equal(meHelpBtn.textContent, "Open Help Center");
  assert.equal(cMe.textContent.includes("30s"), false);
  meHelpBtn.click();
  assert.deepEqual(meHelpCalls, [null]);

  sheet.querySelector(".help-tip-btn").click();
  sheet.querySelector(".help-popover__link").click();
  assert.equal(sheetClosedBeforeHelp, true);
  assert.deepEqual(sheetHelpCalls, ["quick-logging-and-honesty"]);
});

test("zero ? badges appear on obvious action pills, task rows, nav tabs, or topbar switches in bootStrideApp", async () => {
  const fakeDoc = createMemoryDocument();
  const plusBtn = el("button", { id: "open-log-sheet-btn", text: "+" }, [], fakeDoc);
  const helpOpenBtn = el(
    "button",
    {
      id: "help-open-btn",
      type: "button",
      className: "icon-pill-btn",
      ariaLabel: "Open Help Center",
      text: "?",
    },
    [],
    fakeDoc
  );
  const navTabs = TAB_IDS.map((t) =>
    el("button", { id: `nav-tab-${t}`, className: "nav-tab", dataset: { tab: t }, text: t }, [], fakeDoc)
  );

  fakeDoc.body.appendChild(
    el(
      "header",
      { id: "app-topbar" },
      [
        helpOpenBtn,
        el("button", { id: "theme-toggle-btn", text: "Dark" }, [], fakeDoc),
      ],
      fakeDoc
    )
  );
  fakeDoc.body.appendChild(
    el(
      "main",
      { id: "main-content" },
      [
        el("h1", { id: "app-page-title", text: "Today" }, [], fakeDoc),
        el("div", { id: "page-title-actions" }, [], fakeDoc),
        el("div", { id: "view-root" }, [], fakeDoc),
      ],
      fakeDoc
    )
  );
  fakeDoc.body.appendChild(el("nav", { id: "primary-nav" }, [...navTabs, plusBtn], fakeDoc));
  fakeDoc.body.appendChild(el("dialog", { id: "quick-log-sheet" }, [], fakeDoc));
  fakeDoc.body.appendChild(el("dialog", { id: "action-modal" }, [], fakeDoc));
  fakeDoc.body.appendChild(el("div", { id: "toast-region" }, [], fakeDoc));

  const origFetch = globalThis.fetch;
  globalThis.fetch = async (urlPath) => {
    const jsonRes = (payload) => ({
      ok: true,
      status: 200,
      headers: { get: () => "application/json" },
      json: async () => payload,
    });
    if (urlPath === "/api/auth/session") {
      return jsonRes({
        authenticated: true,
        csrf_token: "csrf-help-test",
        user: { user_id: "u1", name: "Ana", tone: "balanced", theme: "light" },
      });
    }
    if (urlPath === "/api/today") {
      return jsonRes({
        local_date: "2026-11-22",
        discipline_score: 84,
        activities: [{ activity_id: "a1", title: "Gym", kind: "duration", daily_target: 60 }],
        tasks: [{ task_id: "t1", title: "Pack bag", status: "todo", estimated_minutes: 15 }],
        due_measurements: [],
      });
    }
    if (urlPath === "/api/me") {
      return jsonRes({ user: { user_id: "u1", name: "Ana" }, categories: [] });
    }
    if (urlPath === "/api/goals") {
      return jsonRes({ goals: [], general_habits: [] });
    }
    if (urlPath === "/api/blueprints") {
      return jsonRes({ blueprints: [] });
    }
    if (urlPath.startsWith("/api/checkins")) {
      return jsonRes({ period: "this_week", due_checkpoints: [], execution_by_objective: [], weekday_miss_hotspots: [] });
    }
    if (urlPath === "/api/family") {
      return jsonRes({ household: null });
    }
    return jsonRes({});
  };

  try {
    appStore.resetAuthState();
    await bootStrideApp(fakeDoc, {
      innerWidth: 375,
      innerHeight: 812,
      matchMedia: () => ({ matches: false }),
      addEventListener() {},
    });
    await new Promise((r) => setTimeout(r, 20));

    for (const tabBtn of navTabs) {
      tabBtn.click();
      await new Promise((r) => setTimeout(r, 15));
    }
    navTabs[0].click();
    await new Promise((r) => setTimeout(r, 15));
    plusBtn.click();

    assert.equal(fakeDoc.getElementById("primary-nav").querySelectorAll(".help-tip-anchor").length, 0);
    assert.equal(fakeDoc.getElementById("app-topbar").querySelectorAll(".help-tip-anchor").length, 0);
    assert.equal(
      fakeDoc.querySelectorAll(".pill-row").reduce((n, r) => n + r.querySelectorAll(".help-tip-anchor").length, 0),
      0
    );
    assert.equal(
      fakeDoc.querySelectorAll(".task-row").reduce((n, r) => n + r.querySelectorAll(".help-tip-anchor").length, 0),
      0
    );
    assert.equal(
      fakeDoc.querySelectorAll(".task-check-btn").reduce((n, r) => n + r.querySelectorAll(".help-tip-anchor").length, 0),
      0
    );

    /* Deep-link from Quick-Log sheet into Help and return to Today via <- Back */
    const sheet = fakeDoc.getElementById("quick-log-sheet");
    sheet.querySelector(".help-tip-btn").click();
    sheet.querySelector(".help-popover__link").click();
    await new Promise((r) => setTimeout(r, 15));
    assert.equal(sheet.open, false);
    assert.equal(fakeDoc.getElementById("app-page-title").textContent, "Help Center");
    assert.equal(
      fakeDoc.getElementById("help-article-quick-logging-and-honesty").open,
      true
    );
    fakeDoc.getElementById("help-back-btn").click();
    await new Promise((r) => setTimeout(r, 15));
    assert.equal(appStore.getState().activeTab, "today");
  } finally {
    globalThis.fetch = origFetch;
    appStore.resetAuthState();
  }
});

/* =========================================================================
 * Tier 5 White-Box Adversarial Tests (adv_*)
 * ========================================================================= */

test("adv_help_articles_unicode_minus_punctuation_and_deep_freeze", () => {
  const idsFor = (arg) => filterHelpArticles(arg).map((a) => a.id);

  assert.equal(idsFor("0\u2212100").includes("discipline-score-and-hard-task"), true);
  assert.equal(idsFor("0\uFF0D100").includes("discipline-score-and-hard-task"), true);
  assert.equal(idsFor("2\u2212min").includes("quick-logging-and-honesty"), true);
  assert.equal(idsFor("2\uFE63min").includes("quick-logging-and-honesty"), true);
  assert.equal(idsFor("10\u2212min").includes("discipline-score-and-hard-task"), true);
  assert.equal(idsFor("\u22121d").includes("quick-logging-and-honesty"), true);
  assert.equal(idsFor("discipline, score").includes("discipline-score-and-hard-task"), true);
  assert.equal(idsFor('"2-min"').includes("quick-logging-and-honesty"), true);
  assert.equal(idsFor("vapid?").includes("pwa-offline-and-security"), true);

  assert.equal(idsFor("+15m").includes("quick-logging-and-honesty"), true);
  assert.equal(idsFor("70%").includes("checkins-and-diagnosis"), true);
  assert.equal(idsFor(".ics").includes("pwa-offline-and-security"), true);
  assert.equal(idsFor("stride-pwa-v4").includes("pwa-offline-and-security"), true);

  assert.deepEqual(idsFor("???"), []);
  assert.deepEqual(idsFor(".*+?^${}()|[]\\"), []);

  assert.equal(filterHelpArticles(null).length, 9);
  assert.equal(filterHelpArticles(42).length, 9);
  assert.equal(filterHelpArticles({ query: null, category: null }).length, 9);

  for (const art of HELP_ARTICLES) {
    assert.equal(Object.isFrozen(art), true);
    assert.equal(Object.isFrozen(art.howToSteps), true);
    assert.equal(Object.isFrozen(art.keywords), true);
  }
  assert.throws(() => {
    HELP_ARTICLES[0].howToSteps.push("mutated step");
  }, TypeError);
});

test("adv_tooltip_detached_anchor_cleanup_no_escape_hijack", () => {
  const doc = createMemoryDocument();
  const sheet = el("dialog", { id: "quick-log-sheet" }, [], doc);
  const todayRoot = el("section", { id: "panel-today" }, [], doc);
  doc.body.appendChild(sheet);
  doc.body.appendChild(todayRoot);

  const activities = [
    { activity_id: "a1", title: "Gym", category_id: "c1", kind: "duration", daily_target: 60 },
  ];
  const categories = [{ category_id: "c1", name: "Core work", color: "#2F66D0" }];

  openQuickLogSheet({ activities, categories, localDate: "2026-11-22" }, doc);
  const firstSheetTrigger = sheet.querySelector('[data-help-trigger="quick-logging"]');
  assert.ok(firstSheetTrigger);
  let detachedSheetFocusCount = 0;
  firstSheetTrigger.focus = () => {
    detachedSheetFocusCount += 1;
  };
  firstSheetTrigger.click();
  assert.equal(firstSheetTrigger.getAttribute("aria-expanded"), "true");

  /* Re-opening QuickLogSheet replaces children and must close detached popover cleanly */
  openQuickLogSheet({ activities, categories, localDate: "2026-11-22" }, doc);
  assert.equal(containsNode(doc.documentElement, firstSheetTrigger), false);

  let prevented = false;
  let stopped = false;
  doc.dispatchEvent({
    type: "keydown",
    key: "Escape",
    preventDefault() {
      prevented = true;
    },
    stopPropagation() {
      stopped = true;
    },
  });
  assert.equal(prevented, false);
  assert.equal(stopped, false);
  assert.equal(detachedSheetFocusCount, 0);

  /* Re-rendering a view without explicit closeActiveHelpPopover must also self-heal on Escape */
  renderTodayView(todayRoot, {
    data: { local_date: "2026-11-22", discipline_score: 84, activities, tasks: [] },
    state: {},
    actions: {},
    doc,
  });
  const firstTodayTrigger = todayRoot.querySelector('[data-help-trigger="discipline-score"]');
  assert.ok(firstTodayTrigger);
  let detachedTodayFocusCount = 0;
  firstTodayTrigger.focus = () => {
    detachedTodayFocusCount += 1;
  };
  firstTodayTrigger.click();
  assert.equal(firstTodayTrigger.getAttribute("aria-expanded"), "true");

  renderTodayView(todayRoot, {
    data: { local_date: "2026-11-22", discipline_score: 85, activities, tasks: [] },
    state: {},
    actions: {},
    doc,
  });
  assert.equal(containsNode(doc.documentElement, firstTodayTrigger), false);

  let viewEscPrevented = false;
  let viewEscStopped = false;
  doc.dispatchEvent({
    type: "keydown",
    key: "Escape",
    preventDefault() {
      viewEscPrevented = true;
    },
    stopPropagation() {
      viewEscStopped = true;
    },
  });
  assert.equal(viewEscPrevented, false);
  assert.equal(viewEscStopped, false);
  assert.equal(detachedTodayFocusCount, 0);
});

test("adv_tooltip_viewport_clamping_slow_tap_focusout_multidoc_and_orphan_close", async () => {
  const doc1 = createMemoryDocument();
  doc1.defaultView = { innerWidth: 600, innerHeight: 900 };
  const doc2 = createMemoryDocument();
  doc2.defaultView = { innerWidth: 320, innerHeight: 500 };

  const anc1 = renderHelpTip("discipline-score", { align: "start" }, doc1);
  doc1.body.appendChild(anc1);
  const btn1 = anc1.querySelector(".help-tip-btn");
  const pop1 = anc1.querySelector(".help-popover");
  btn1.getBoundingClientRect = () => ({ left: 40, right: 84, top: 100, bottom: 144, width: 44, height: 44 });
  pop1.getBoundingClientRect = () => ({ width: 288, height: 150 });
  btn1.click();
  assert.equal(pop1.hidden, false);
  assert.equal(pop1.classList.contains("help-popover--align-start"), true);
  assert.equal(pop1.classList.contains("help-popover--above"), false);

  /* Opening in doc2 must not close doc1's active popover (WeakMap multi-doc isolation) */
  const anc2 = renderHelpTip("quick-logging", { align: "end" }, doc2);
  doc2.body.appendChild(anc2);
  const btn2 = anc2.querySelector(".help-tip-btn");
  const pop2 = anc2.querySelector(".help-popover");
  btn2.getBoundingClientRect = () => ({ left: 260, right: 304, top: 410, bottom: 454, width: 44, height: 44 });
  btn2.click();
  assert.equal(pop2.hidden, false);
  assert.equal(pop1.hidden, false);
  assert.equal(pop2.classList.contains("help-popover--align-end"), true);
  assert.equal(pop2.classList.contains("help-popover--above"), true);

  /* align: "above" near top edge (top: 16) flips below when there is room below */
  const ancTop = renderHelpTip("execution-reality", { align: "above" }, doc1);
  doc1.body.appendChild(ancTop);
  const btnTop = ancTop.querySelector(".help-tip-btn");
  const popTop = ancTop.querySelector(".help-popover");
  btnTop.getBoundingClientRect = () => ({ left: 220, right: 264, top: 16, bottom: 60, width: 44, height: 44 });
  btnTop.click();
  assert.equal(popTop.classList.contains("help-popover--above"), false);

  /* NaN / Infinity bounding rect falls back to static alignment */
  const ancNan = renderHelpTip("hard-task-timer", { align: "end" }, doc1);
  doc1.body.appendChild(ancNan);
  const btnNan = ancNan.querySelector(".help-tip-btn");
  const popNan = ancNan.querySelector(".help-popover");
  btnNan.getBoundingClientRect = () => ({ left: Number.NaN, right: Number.POSITIVE_INFINITY, top: 0, bottom: 0 });
  btnNan.click();
  assert.equal(popNan.classList.contains("help-popover--align-end"), true);

  /* Legacy key: "Esc" closes and restores focus without re-opening */
  let nanFocusCalls = 0;
  btnNan.focus = () => {
    nanFocusCalls += 1;
    btnNan.dispatchEvent({ type: "focus" });
  };
  btnNan.dispatchEvent({
    type: "keydown",
    key: "Esc",
    preventDefault() {},
    stopPropagation() {},
  });
  assert.equal(popNan.hidden, true);
  assert.equal(nanFocusCalls, 1);

  /* Slow tap (> 350 ms between focusin and click) pins open via pointerDownStartedClosed */
  const ancSlow = renderHelpTip("weekly-capacity", {}, doc1);
  doc1.body.appendChild(ancSlow);
  const btnSlow = ancSlow.querySelector(".help-tip-btn");
  const popSlow = ancSlow.querySelector(".help-popover");
  btnSlow.dispatchEvent({ type: "pointerdown" });
  btnSlow.dispatchEvent({ type: "focusin" });
  assert.equal(popSlow.hidden, false);
  await new Promise((r) => setTimeout(r, 370));
  btnSlow.click();
  assert.equal(popSlow.hidden, false);
  btnSlow.click();
  assert.equal(popSlow.hidden, true);

  /* mouseleave into popover child does not close; focusout via doc.activeElement closes unpinned popover */
  const outsideBtn = el("button", { text: "Outside" }, [], doc1);
  doc1.body.appendChild(outsideBtn);
  btnSlow.dispatchEvent({ type: "mouseenter" });
  assert.equal(popSlow.hidden, false);
  btnSlow.dispatchEvent({ type: "mouseleave", relatedTarget: popSlow });
  await new Promise((r) => setTimeout(r, HOVER_BRIDGE_MS + 30));
  assert.equal(popSlow.hidden, false);

  doc1.activeElement = outsideBtn;
  btnSlow.dispatchEvent({ type: "focusout" });
  assert.equal(popSlow.hidden, true);

  /* Clicking .help-popover__link when onOpenArticle is omitted closes cleanly */
  btnSlow.click();
  assert.equal(popSlow.hidden, false);
  popSlow.querySelector(".help-popover__link").click();
  assert.equal(popSlow.hidden, true);

  /* closeActiveHelpPopover(null) === false and orphan DOM fallback resets unrecorded open state */
  assert.equal(closeActiveHelpPopover(null), false);
  popSlow.hidden = false;
  popSlow.removeAttribute("hidden");
  btnSlow.setAttribute("aria-expanded", "true");
  ancSlow.classList.add("is-open");
  assert.equal(closeActiveHelpPopover(doc1), true);
  assert.equal(popSlow.hidden, true);
  assert.equal(btnSlow.getAttribute("aria-expanded"), "false");
  assert.equal(ancSlow.classList.contains("is-open"), false);
});

test("adv_help_view_summary_toggle_escape_reset_and_signatures", () => {
  assert.equal(renderHelpView(null), null);
  assert.equal(renderHelpView(123), null);

  const doc = createMemoryDocument();
  const backTargets = [];
  const detachedRoot = renderHelpView(
    {
      doc,
      articleId: "discipline-score-and-hard-task",
      initialCategory: "scoring",
      initialQuery: "discipline",
      previousTab: "goals",
    },
    (tab) => backTargets.push(tab)
  );
  assert.ok(detachedRoot);
  assert.equal(
    detachedRoot.querySelector("#help-results-count").textContent,
    "Showing 1 of 9 guides"
  );
  const scoringDetails = detachedRoot.querySelector("#help-article-discipline-score-and-hard-task");
  assert.equal(scoringDetails.open, true);
  assert.equal(detachedRoot.querySelectorAll("video").length, 0);
  detachedRoot.querySelector("#help-back-btn").click();
  assert.deepEqual(backTargets, ["goals"]);

  /* Conflicting initialCategory + initialQuery with deep-linked articleId resets to all 9 guides */
  const conflictRoot = renderHelpView({
    doc,
    articleId: "discipline-score-and-hard-task",
    initialCategory: "family-pwa",
    initialQuery: "zzz",
  });
  assert.equal(
    conflictRoot.querySelector("#help-results-count").textContent,
    "Showing all 9 guides"
  );
  const targetDetails = conflictRoot.querySelector("#help-article-discipline-score-and-hard-task");
  assert.equal(targetDetails.open, true);

  /* <summary> click toggles details open state */
  const summary = targetDetails.querySelector("summary");
  summary.click();
  assert.equal(targetDetails.open, false);
  summary.click();
  assert.equal(targetDetails.open, true);

  /* #help-search-input Enter prevents form submit, 'search' event filters, Escape clears query */
  const searchInput = conflictRoot.querySelector("#help-search-input");
  let enterPrevented = false;
  searchInput.dispatchEvent({
    type: "keydown",
    key: "Enter",
    preventDefault() {
      enterPrevented = true;
    },
  });
  assert.equal(enterPrevented, true);

  searchInput.value = "vapid";
  searchInput.dispatchEvent({ type: "search" });
  assert.equal(
    conflictRoot.querySelector("#help-results-count").textContent,
    "Showing 1 of 9 guides"
  );

  let escPrevented = false;
  searchInput.dispatchEvent({
    type: "keydown",
    key: "Escape",
    preventDefault() {
      escPrevented = true;
    },
  });
  assert.equal(escPrevented, true);
  assert.equal(searchInput.value, "");
  assert.equal(
    conflictRoot.querySelector("#help-results-count").textContent,
    "Showing all 9 guides"
  );
});

test("adv_help_back_self_loop_guard_and_unauth_shell_chrome", async () => {
  const doc = createMemoryDocument();
  const pageTitle = el("h1", { id: "app-page-title", text: "Stride" }, [], doc);
  const nav = el(
    "nav",
    { id: "primary-nav" },
    TAB_IDS.map((t) => el("button", { className: "nav-tab", dataset: { tab: t }, text: t }, [], doc)),
    doc
  );
  const helpOpenBtn = el("button", { id: "help-open-btn", type: "button", text: "?" }, [], doc);
  const viewRoot = el("main", { id: "view-root" }, [], doc);
  doc.body.appendChild(el("header", { id: "app-topbar" }, [helpOpenBtn], doc));
  doc.body.appendChild(pageTitle);
  doc.body.appendChild(viewRoot);
  doc.body.appendChild(nav);

  syncShellChrome({ authenticated: false, activeTab: "help" }, {}, doc);
  assert.equal(pageTitle.textContent, "Help Center");
  assert.equal(nav.hasAttribute("hidden"), true);

  syncShellChrome({ authenticated: false, activeTab: "today" }, {}, doc);
  assert.equal(pageTitle.textContent, "Sign in to Stride");
  assert.equal(nav.hasAttribute("hidden"), true);

  /* renderHelpView normalizes corrupted previousTab === "help" to "today" */
  const backArgs = [];
  const standaloneContainer = el("div", {}, [], doc);
  renderHelpView(standaloneContainer, {
    state: { activeTab: "help", previousTab: "help" },
    onBack: (tab) => backArgs.push(tab),
    doc,
  });
  standaloneContainer.querySelector("#help-back-btn").click();
  assert.deepEqual(backArgs, ["today"]);

  /* bootStrideApp exits "help" cleanly even if previousTab was corrupted to "help" */
  const origFetch = globalThis.fetch;
  globalThis.fetch = async () => ({
    ok: true,
    status: 200,
    headers: { get: () => "application/json" },
    json: async () => ({ authenticated: false, local_dev_auth: true, personas: [] }),
  });
  try {
    appStore.resetAuthState();
    await bootStrideApp(doc, {
      innerWidth: 390,
      innerHeight: 844,
      matchMedia: () => ({ matches: false }),
      addEventListener() {},
    });
    helpOpenBtn.click();
    await new Promise((r) => setTimeout(r, 15));
    assert.equal(appStore.getState().activeTab, "help");

    appStore.setState({ activeTab: "help", previousTab: "help" });
    doc.getElementById("help-back-btn").click();
    await new Promise((r) => setTimeout(r, 15));
    assert.equal(appStore.getState().activeTab, "today");
    assert.equal(pageTitle.textContent, "Sign in to Stride");
  } finally {
    globalThis.fetch = origFetch;
    appStore.resetAuthState();
  }
});

test("adv_all_four_activity_kinds_zero_pill_row_tooltips_and_defensive_actions", async () => {
  const doc = createMemoryDocument();
  const cToday = el("section", {}, [], doc);
  const cPlan = el("section", {}, [], doc);
  const cGoals = el("section", {}, [], doc);
  const cFamily = el("section", {}, [], doc);
  const cMe = el("section", {}, [], doc);
  const sheet = el("dialog", { id: "quick-log-sheet" }, [], doc);
  for (const s of [cToday, cPlan, cGoals, cFamily, cMe, sheet]) {
    doc.body.appendChild(s);
  }

  const fourKinds = [
    {
      activity_id: "act_dur",
      title: "Deep work",
      category_id: "c1",
      kind: "duration",
      daily_target: 60,
      quick_increments: [15, 30],
      minimum_version: "2m outline",
    },
    {
      activity_id: "act_cnt",
      title: "Hydration",
      category_id: "c1",
      kind: "count",
      daily_target: 8,
      minimum_version: "1 sip",
    },
    {
      activity_id: "act_yn",
      title: "Mobility",
      category_id: "c1",
      kind: "yes_no",
      daily_target: 1,
      minimum_version: "2 stretches",
    },
    {
      activity_id: "act_cnt_nomin",
      title: "Pomodoros",
      category_id: "c1",
      kind: "count",
      daily_target: 4,
    },
    {
      activity_id: "act_yn_nomin",
      title: "Vitamins",
      category_id: "c1",
      kind: "yes_no",
      daily_target: 1,
    },
    {
      activity_id: "act_avoid",
      title: "No sugar",
      category_id: "c1",
      kind: "avoid",
      daily_target: 1,
    },
  ];

  const todayLogged = [];
  renderTodayView(cToday, {
    data: {
      local_date: "2026-11-22",
      activities: fourKinds,
      tasks: [],
    },
    state: {},
    actions: {
      onQuickLog: (p) => todayLogged.push(p),
    },
    doc,
  });

  const sheetLogged = [];
  openQuickLogSheet(
    {
      activities: fourKinds,
      categories: [{ category_id: "c1", name: "Core work", color: "#2F66D0" }],
      localDate: "2026-11-22",
      onSubmitLog: async (p) => {
        sheetLogged.push(p);
      },
    },
    doc
  );

  /* Assert zero ? buttons or anchors inside any .pill-row across Today and QuickLogSheet */
  for (const row of doc.querySelectorAll(".pill-row")) {
    assert.equal(row.querySelectorAll(".help-tip-btn").length, 0);
    assert.equal(row.querySelectorAll(".help-tip-anchor").length, 0);
  }

  /* Verify count (+1), yes_no (Done), and 2-min minimum payloads on Today cards */
  const todayBtns = cToday.querySelectorAll("button");
  todayBtns.find((b) => b.textContent === "+1").click();
  todayBtns.find((b) => b.textContent === "2-min: 1 sip").click();
  const doneBtns = todayBtns.filter((b) => b.textContent === "Done");
  doneBtns[1].click();
  assert.equal(todayLogged[0].count_value, 1);
  assert.equal(todayLogged[0].outcome, "done");
  assert.equal(todayLogged[1].minutes, 2);
  assert.equal(todayLogged[1].outcome, "minimum");
  assert.equal(todayLogged[2].count_value, 1);
  assert.equal(todayLogged[2].outcome, "done");

  /* Switch QuickLogSheet to count activity and click '+1 count' */
  const hydrationPill = sheet.querySelectorAll("button").find((b) => b.textContent === "Hydration");
  assert.ok(hydrationPill);
  hydrationPill.click();
  for (const row of sheet.querySelectorAll(".pill-row")) {
    assert.equal(row.querySelectorAll(".help-tip-anchor").length, 0);
  }
  const plusOneSheetBtn = sheet.querySelectorAll("button").find((b) => b.textContent === "+1 count");
  assert.ok(plusOneSheetBtn);
  plusOneSheetBtn.click();
  await new Promise((r) => setTimeout(r, 5));
  assert.equal(sheetLogged[0].count_value, 1);
  assert.equal(sheetLogged[0].outcome, "done");

  /* Defensive guards: actions undefined & actions {} + null goal item + blank measurement submit */
  const measurementCalls = [];
  for (const actObj of [undefined, { onLogMeasurement: (_id, p) => measurementCalls.push(p) }]) {
    renderTodayView(cToday, {
      data: {
        local_date: "2026-11-22",
        pace: {
          catch_up_step: {
            title: "Write",
            category_id: "c1",
            suggested_minutes: 15,
            target_type: "activity",
            target_id: "act_dur",
          },
          categories: [{ category_id: "c1", name: "Core", color: "#2F66D0" }],
        },
        hard_task: { task_id: "ht1", title: "Ship M4", estimated_minutes: 30 },
        due_measurements: [
          { metric_id: "m1", goal_title: "Health", metric_name: "Weight", unit: "kg", cadence: "weekly" },
        ],
        activities: fourKinds,
        tasks: [{ task_id: "tk1", title: "Review PR", category_id: "c1", status: "todo" }],
      },
      state: { activeActivityTimers: {} },
      actions: actObj,
      doc,
    });
    for (const b of cToday.querySelectorAll("button")) {
      b.click();
    }
    for (const f of cToday.querySelectorAll("form")) {
      f.dispatchEvent({ type: "submit", preventDefault() {} });
    }

    renderCheckinsView(cPlan, {
      data: {
        period: "this_week",
        window_start_date: "2026-11-16",
        window_end_date: "2026-11-22",
        due_checkpoints: [],
        execution_by_objective: [],
        weekday_miss_hotspots: [],
        goldilocks_suggestions: [],
        flexible_habits: [],
        recent_checkpoints: [],
      },
      state: {},
      actions: actObj,
      doc,
    });
    for (const b of cPlan.querySelectorAll("button")) {
      b.click();
    }
    for (const f of cPlan.querySelectorAll("form")) {
      f.dispatchEvent({ type: "submit", preventDefault() {} });
    }

    renderGoalsView(cGoals, {
      data: {
        goals: [
          { goal: null, metrics: [] },
          {
            goal: { goal_id: "g1", title: "68 kg", status: "active" },
            metrics: [
              {
                metric: { metric_id: "m1", name: "Weight", unit: "kg", baseline: 74, target: 68, cadence: "weekly" },
                measurements: [],
                progress_pct: 47,
              },
            ],
          },
        ],
        general_habits: [],
      },
      state: { todayData: { activities: fourKinds } },
      actions: actObj,
      doc,
    });
    for (const f of cGoals.querySelectorAll("form")) {
      /* Note: metric measurement input stays "" -> must NOT log value: 0 */
      f.dispatchEvent({ type: "submit", preventDefault() {} });
    }

    renderFamilyView(cFamily, {
      data: {
        household: { household_id: "h1", name: "Home" },
        role: "admin",
        members: [
          { user_id: "u1", name: "Ana" },
          { user_id: "u2", name: "Eri" },
        ],
        inbox_requests: [{ request_id: "r1", title: "Shop", status: "pending" }],
        invitations: [],
      },
      state: {
        user: { user_id: "u1" },
        meData: { categories: [{ category_id: "c1", name: "Core", color: "#2F66D0" }] },
      },
      actions: actObj,
      doc,
    });
    cFamily.querySelector("#family-request-title").value = "Call vet";
    cFamily.querySelector("#family-invite-email").value = "partner@example.org";
    for (const b of cFamily.querySelectorAll("button")) {
      b.click();
    }
    for (const f of cFamily.querySelectorAll("form")) {
      f.dispatchEvent({ type: "submit", preventDefault() {} });
    }

    renderMeView(cMe, {
      data: { user: { name: "Ana" }, categories: [{ category_id: "c1", name: "Core", color: "#2F66D0" }] },
      actions: actObj,
      doc,
    });
    cMe.querySelector("#me-category-name").value = "Deep reading";
    for (const b of cMe.querySelectorAll("button")) {
      b.click();
    }
    for (const f of cMe.querySelectorAll("form")) {
      f.dispatchEvent({ type: "submit", preventDefault() {} });
    }
  }
  assert.equal(measurementCalls.length, 0, "Empty string measurement inputs must never log 0");
});

test("adv_service_worker_range_headers_206_cache_exclusion_and_offline_fallbacks", async () => {
  const swSource = await fs.readFile(path.join(STATIC_ROOT, "sw.js"), "utf8");
  const listeners = new Map();
  const cacheBuckets = new Map();
  let networkImpl = async () => {
    throw new Error("Offline");
  };

  class FakeResponse {
    constructor(body, init = {}) {
      this.body = body;
      this.status = init.status ?? 200;
      this.ok = this.status >= 200 && this.status < 300;
      this.headers = init.headers || {};
      this.url = init.url || "";
    }
    clone() {
      return new FakeResponse(this.body, {
        status: this.status,
        headers: this.headers,
        url: this.url,
      });
    }
  }

  const cachesApi = {
    async open(name) {
      if (!cacheBuckets.has(name)) {
        cacheBuckets.set(name, new Map());
      }
      const bucket = cacheBuckets.get(name);
      return {
        async addAll(urls) {
          for (const u of urls) {
            bucket.set(u, new FakeResponse(`precached:${u}`, { status: 200, url: u }));
          }
        },
        async put(req, res) {
          const key = typeof req === "string" ? req : new URL(req.url).pathname;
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
      const key = typeof req === "string" ? req : new URL(req.url).pathname;
      for (const bucket of cacheBuckets.values()) {
        if (bucket.has(key)) {
          return bucket.get(key);
        }
      }
      return undefined;
    },
  };

  vm.runInNewContext(swSource, {
    self: {
      location: { origin: "https://stride.example" },
      addEventListener(type, fn) {
        listeners.set(type, fn);
      },
      skipWaiting: async () => {},
      clients: { claim: async () => {}, matchAll: async () => [], openWindow: async () => {} },
      registration: { showNotification: async () => {} },
    },
    caches: cachesApi,
    fetch: (req) => networkImpl(req),
    Response: FakeResponse,
    Headers,
    URL,
    Promise,
  });

  let installDone = null;
  listeners.get("install")({
    waitUntil(p) {
      installDone = p;
    },
  });
  await installDone;

  const dispatchFetch = async (request) => {
    let responded = null;
    listeners.get("fetch")({
      request,
      respondWith(p) {
        responded = p;
      },
    });
    if (!responded) {
      return { bypassed: true, response: null };
    }
    return { bypassed: false, response: await responded };
  };

  /* Bypass checks: POST, cross-origin, /api, /api/today */
  for (const req of [
    { method: "POST", url: "https://stride.example/static/js/main.js" },
    { method: "GET", url: "https://cdn.other.example/app.js" },
    { method: "GET", url: "https://stride.example/api" },
    { method: "GET", url: "https://stride.example/api/today" },
  ]) {
    const out = await dispatchFetch(req);
    assert.equal(out.bypassed, true, `Expected bypass for ${req.method} ${req.url}`);
  }

  /* 206 Partial Content network response is returned without calling cache.put */
  networkImpl = async () => new FakeResponse("partial", { status: 206, url: "/uncached-slice.dat" });
  const res206 = await dispatchFetch({
    method: "GET",
    url: "https://stride.example/uncached-slice.dat",
  });
  assert.equal(res206.bypassed, false);
  assert.equal(res206.response.status, 206);
  assert.equal(cacheBuckets.get("stride-pwa-v4").has("/uncached-slice.dat"), false);

  /* Offline fallbacks: /css/tokens.css -> /static/css/tokens.css, navigate -> /, unknown binary -> 503 */
  networkImpl = async () => {
    throw new TypeError("Network offline");
  };
  const cssFallback = await dispatchFetch({
    method: "GET",
    url: "https://stride.example/css/tokens.css",
  });
  assert.equal(cssFallback.response.status, 200);
  assert.equal(cssFallback.response.url, "/static/css/tokens.css");

  const navFallback = await dispatchFetch({
    method: "GET",
    mode: "navigate",
    url: "https://stride.example/deep-route",
  });
  assert.equal(navFallback.response.status, 200);
  assert.equal(navFallback.response.url, "/");

  const binary503 = await dispatchFetch({
    method: "GET",
    mode: "cors",
    url: "https://stride.example/unknown-asset.bin",
  });
  assert.equal(binary503.response.status, 503);
  assert.equal(binary503.response.body, "Offline");
});

test("adv_r2_live_help_center_opens_text_only_and_returns_cleanly_on_back", async () => {
  const appDoc = createMemoryDocument();
  const appHelpBtn = el("button", { id: "help-open-btn", type: "button", text: "?" }, [], appDoc);
  const appNav = el(
    "nav",
    { id: "primary-nav" },
    TAB_IDS.map((t) => el("button", { className: "nav-tab", dataset: { tab: t }, text: t }, [], appDoc)),
    appDoc
  );
  appDoc.body.appendChild(el("header", { id: "app-topbar" }, [appHelpBtn], appDoc));
  appDoc.body.appendChild(el("h1", { id: "app-page-title", text: "Stride" }, [], appDoc));
  appDoc.body.appendChild(el("main", { id: "view-root" }, [], appDoc));
  appDoc.body.appendChild(appNav);

  const origFetch = globalThis.fetch;
  globalThis.fetch = async () => ({
    ok: true,
    status: 200,
    headers: { get: () => "application/json" },
    json: async () => ({ authenticated: false, local_dev_auth: true, personas: [] }),
  });
  try {
    appStore.resetAuthState();
    await bootStrideApp(appDoc, {
      innerWidth: 390,
      innerHeight: 844,
      matchMedia: () => ({ matches: false }),
      addEventListener() {},
    });
    appHelpBtn.click();
    await new Promise((r) => setTimeout(r, 15));
    assert.equal(appDoc.getElementById("app-page-title").textContent, "Help Center");
    assert.equal(appDoc.querySelectorAll("video").length, 0);
    assert.equal(appDoc.querySelectorAll("track").length, 0);
    assert.equal(appDoc.querySelectorAll(".help-chapter-chip").length, 0);
    assert.equal(appDoc.querySelectorAll(".help-article-card").length, 9);

    appDoc.getElementById("help-back-btn").click();
    await new Promise((r) => setTimeout(r, 15));
    assert.equal(appStore.getState().activeTab, "today");
    assert.equal(appDoc.getElementById("app-page-title").textContent, "Sign in to Stride");
  } finally {
    globalThis.fetch = origFetch;
    appStore.resetAuthState();
  }
});

test("adv_r2_help_search_ios_smart_quotes_and_slash_tokens", () => {
  const idsFor = (query) => filterHelpArticles(query).map((a) => a.id);

  assert.equal(idsFor("week\u2019s").includes("checkins-and-diagnosis") || idsFor("today\u2019s").includes("flexible-frequencies-and-urgency") || idsFor("if\u2010then").includes("if-then-and-recovery"), true);
  assert.equal(idsFor("\u201C2-min\u201D").includes("quick-logging-and-honesty"), true);
  assert.equal(idsFor("\u2018vapid\u2019").includes("pwa-offline-and-security"), true);
  assert.equal(idsFor("\u201Evapid\u201F").includes("pwa-offline-and-security"), true);
  assert.equal(idsFor("days met/due").includes("discipline-score-and-hard-task"), true);
  assert.equal(idsFor("yes/no").includes("quick-logging-and-honesty"), true);
  assert.equal(idsFor("yes/no").includes("discipline-score-and-hard-task"), true);

  /* Preserve colon times and raw substring matches */
  assert.equal(idsFor("07:00").includes("pwa-offline-and-security"), true);
  assert.equal(idsFor("22:00").includes("pwa-offline-and-security"), true);
  assert.equal(idsFor("+15m").includes("quick-logging-and-honesty"), true);
  assert.equal(idsFor("70%").includes("checkins-and-diagnosis"), true);
  assert.equal(idsFor("0.5").includes("if-then-and-recovery"), true);
  assert.equal(idsFor(".ics").includes("pwa-offline-and-security"), true);
  assert.equal(idsFor("stride-pwa-v4").includes("pwa-offline-and-security"), true);
});

test("adv_r2_closed_dialog_popover_never_hijacks_escape", () => {
  const doc = createMemoryDocument();
  const sheet = el("dialog", { id: "quick-log-sheet" }, [], doc);
  const actionModal = el("dialog", { id: "action-modal" }, [], doc);
  doc.body.appendChild(sheet);
  doc.body.appendChild(actionModal);

  const activities = [
    { activity_id: "a1", title: "Gym", category_id: "c1", kind: "duration", daily_target: 60 },
  ];
  const categories = [{ category_id: "c1", name: "Core work" }];

  /* 1. Native dialog.close() cleans up active ? popover and never hijacks Escape */
  openQuickLogSheet({ activities, categories, localDate: "2026-11-22" }, doc);
  const tipBtn1 = sheet.querySelector('[data-help-trigger="quick-logging"]');
  assert.ok(tipBtn1);
  let tip1FocusCalls = 0;
  tipBtn1.focus = () => {
    tip1FocusCalls += 1;
  };
  tipBtn1.click();
  assert.equal(tipBtn1.getAttribute("aria-expanded"), "true");

  sheet.close();
  assert.equal(sheet.open, false);
  assert.equal(tipBtn1.getAttribute("aria-expanded"), "false");

  let escPrevented = false;
  let escStopped = false;
  doc.dispatchEvent({
    type: "keydown",
    key: "Escape",
    preventDefault() {
      escPrevented = true;
    },
    stopPropagation() {
      escStopped = true;
    },
  });
  assert.equal(escPrevented, false);
  assert.equal(escStopped, false);
  assert.equal(tip1FocusCalls, 0);

  /* 2. Modal transitions (openReasonSheet / openConfirmDialog / openCalendarSheet) close active popover */
  for (const openModalFn of [
    () => openReasonSheet({ heading: "Move task" }, doc),
    () => openConfirmDialog({ heading: "Verify action" }, doc),
    () => openCalendarSheet({ title: "Gym block" }, doc),
  ]) {
    openQuickLogSheet({ activities, categories, localDate: "2026-11-22" }, doc);
    const activeTipBtn = sheet.querySelector('[data-help-trigger="quick-logging"]');
    const activePop = sheet.querySelector(".help-popover");
    activeTipBtn.click();
    assert.equal(activeTipBtn.getAttribute("aria-expanded"), "true");
    assert.equal(activePop.hidden, false);

    openModalFn();
    assert.equal(activeTipBtn.getAttribute("aria-expanded"), "false");
    assert.equal(activePop.hidden, true);
    closeActiveSheet(doc);
  }

  /* 3. Defense-in-depth in tooltip.js when an ancestor <dialog> closes without firing close listener */
  const rawDialog = el("dialog", { attrs: { open: "" } }, [], doc);
  rawDialog.open = true;
  const rawAnchor = renderHelpTip("quick-logging", {}, doc);
  rawDialog.appendChild(rawAnchor);
  doc.body.appendChild(rawDialog);

  const rawBtn = rawAnchor.querySelector(".help-tip-btn");
  let rawFocusCalls = 0;
  rawBtn.focus = () => {
    rawFocusCalls += 1;
  };
  rawBtn.click();
  assert.equal(rawBtn.getAttribute("aria-expanded"), "true");

  rawDialog.open = false;
  rawDialog.removeAttribute("open");

  let rawEscPrevented = false;
  doc.dispatchEvent({
    type: "keydown",
    key: "Escape",
    preventDefault() {
      rawEscPrevented = true;
    },
    stopPropagation() {},
  });
  assert.equal(rawEscPrevented, false);
  assert.equal(rawFocusCalls, 0);
  assert.equal(rawBtn.getAttribute("aria-expanded"), "false");
});

