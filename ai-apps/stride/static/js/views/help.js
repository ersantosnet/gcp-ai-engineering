/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Stride Help Center View: 9:16 Portrait 30s Video Hero, Chapter Seeks, Instant Search & 9 Collapsible Guides */

import {
  HELP_ARTICLES,
  HELP_CATEGORIES,
  HELP_VIDEO_CHAPTERS,
  filterHelpArticles,
  getHelpArticleById,
} from "../data/help_articles.js";
import { clearChildren, el, setSafeAttr } from "../ui/dom.js";

const VIDEO_MP4_SRC = "/static/media/stride-overview-30s.mp4";
const VIDEO_POSTER_SRC = "/static/media/stride-overview-poster.png";
const VIDEO_CAPTIONS_SRC = "/static/media/stride-overview-30s.vtt";

const CATEGORY_LABEL_BY_ID = new Map(
  HELP_CATEGORIES.map((cat) => [cat.id, cat.label])
);

const VALID_RETURN_TABS = new Set(["today", "plan", "goals", "family", "me"]);

const CHAPTER_LABEL_BY_SECONDS = new Map(
  HELP_VIDEO_CHAPTERS.map((ch) => [Number(ch.startSeconds), ch.timeLabel])
);

function isDocumentLike(candidate) {
  return Boolean(
    candidate &&
      typeof candidate === "object" &&
      typeof candidate.createElement === "function"
  );
}

function isDomElement(candidate) {
  return Boolean(
    candidate &&
      typeof candidate === "object" &&
      !isDocumentLike(candidate) &&
      (candidate.nodeType === 1 || typeof candidate.appendChild === "function")
  );
}

function setElementHidden(node, isHidden) {
  const flag = Boolean(isHidden);
  node.hidden = flag;
  if (flag) {
    setSafeAttr(node, "hidden", "");
  } else if (typeof node.removeAttribute === "function") {
    node.removeAttribute("hidden");
  }
}

function setDetailsOpen(detailsEl, isOpen) {
  const flag = Boolean(isOpen);
  detailsEl.open = flag;
  if (flag) {
    setSafeAttr(detailsEl, "open", "");
  } else if (typeof detailsEl.removeAttribute === "function") {
    detailsEl.removeAttribute("open");
  }
}

function resolveFirstString(...candidates) {
  for (const val of candidates) {
    if (typeof val === "string" && val.trim().length > 0) {
      return val.trim();
    }
  }
  return null;
}

function normalizeReturnTab(rawTab) {
  return rawTab && VALID_RETURN_TABS.has(rawTab) ? rawTab : "today";
}

function normalizeHelpArgs(arg1, arg2, arg3, arg4) {
  if (!arg1) {
    return { container: null, doc: null };
  }

  if (isDomElement(arg1)) {
    const opts =
      arg2 && typeof arg2 === "object" && !isDocumentLike(arg2) ? arg2 : {};
    const doc =
      (isDocumentLike(opts.doc) ? opts.doc : null) ||
      (isDocumentLike(arg2) ? arg2 : null) ||
      (isDocumentLike(arg3) ? arg3 : null) ||
      (isDocumentLike(arg4) ? arg4 : null) ||
      arg1.ownerDocument ||
      globalThis.document ||
      null;
    const posActions =
      arg3 && typeof arg3 === "object" && !isDocumentLike(arg3)
        ? arg3
        : typeof arg3 === "function"
          ? { onBack: arg3, onCloseHelp: arg3 }
          : null;
    const actions =
      posActions ||
      (opts.actions && typeof opts.actions === "object" ? opts.actions : {});
    const state =
      (opts.state && typeof opts.state === "object" ? opts.state : null) ||
      (opts.data && typeof opts.data === "object" ? opts.data : null) ||
      opts;

    const rawArticleId = resolveFirstString(
      opts.articleId,
      opts.activeArticleId,
      opts.activeHelpArticleId,
      state?.activeHelpArticleId,
      state?.activeArticleId,
      state?.articleId
    );
    const validArticle = rawArticleId ? getHelpArticleById(rawArticleId) : null;
    const previousTab = normalizeReturnTab(
      resolveFirstString(opts.previousTab, state?.previousTab)
    );
    const onBackHandler =
      actions?.onCloseHelp ||
      actions?.onBack ||
      opts.onCloseHelp ||
      opts.onBack ||
      (typeof arg2 === "function" ? arg2 : null);

    return {
      container: arg1,
      doc,
      targetArticleId: validArticle ? validArticle.id : null,
      previousTab,
      onBackHandler: typeof onBackHandler === "function" ? onBackHandler : null,
      initialQuery: typeof opts.initialQuery === "string" ? opts.initialQuery : "",
      initialCategory:
        typeof opts.initialCategory === "string" && opts.initialCategory
          ? opts.initialCategory
          : "all",
    };
  }

  if (typeof arg1 === "object" && !isDocumentLike(arg1)) {
    const targetContainer = isDomElement(arg1.container) ? arg1.container : null;
    const doc =
      (isDocumentLike(arg1.doc) ? arg1.doc : null) ||
      (isDocumentLike(arg2) ? arg2 : null) ||
      (isDocumentLike(arg3) ? arg3 : null) ||
      (targetContainer && targetContainer.ownerDocument) ||
      globalThis.document ||
      null;
    if (!doc) {
      return { container: null, doc: null };
    }
    const actions =
      (arg2 && typeof arg2 === "object" && !isDocumentLike(arg2) ? arg2 : null) ||
      (typeof arg2 === "function" ? { onBack: arg2, onCloseHelp: arg2 } : null) ||
      (arg1.actions && typeof arg1.actions === "object" ? arg1.actions : {});
    const state =
      arg1.state && typeof arg1.state === "object" ? arg1.state : arg1;
    const rawArticleId = resolveFirstString(
      arg1.articleId,
      arg1.activeArticleId,
      arg1.activeHelpArticleId,
      state?.activeHelpArticleId,
      state?.activeArticleId,
      state?.articleId
    );
    const validArticle = rawArticleId ? getHelpArticleById(rawArticleId) : null;
    const previousTab = normalizeReturnTab(
      resolveFirstString(arg1.previousTab, state?.previousTab)
    );
    const onBackHandler =
      actions?.onCloseHelp ||
      actions?.onBack ||
      arg1.onCloseHelp ||
      arg1.onBack ||
      null;

    return {
      container: targetContainer,
      detached: !targetContainer,
      doc,
      targetArticleId: validArticle ? validArticle.id : null,
      previousTab,
      onBackHandler: typeof onBackHandler === "function" ? onBackHandler : null,
      initialQuery: typeof arg1.initialQuery === "string" ? arg1.initialQuery : "",
      initialCategory:
        typeof arg1.initialCategory === "string" && arg1.initialCategory
          ? arg1.initialCategory
          : "all",
    };
  }

  return { container: null, doc: null };
}

export function renderHelpView(arg1, arg2, arg3, arg4) {
  const parsed = normalizeHelpArgs(arg1, arg2, arg3, arg4);
  if (!parsed.doc || (!parsed.container && !parsed.detached)) {
    return null;
  }

  const {
    container,
    doc,
    targetArticleId,
    previousTab,
    onBackHandler,
    initialQuery,
    initialCategory,
  } = parsed;

  if (container) {
    clearChildren(container);
  }

  let currentQuery = initialQuery;
  let currentCategory = CATEGORY_LABEL_BY_ID.has(initialCategory)
    ? initialCategory
    : "all";
  if (
    targetArticleId &&
    (currentQuery || currentCategory !== "all") &&
    !filterHelpArticles({
      query: currentQuery,
      category: currentCategory,
    }).some((item) => item.id === targetArticleId)
  ) {
    currentQuery = "";
    currentCategory = "all";
  }
  let activeChapterSeconds = Number(HELP_VIDEO_CHAPTERS[0]?.startSeconds || 0);
  let pendingSeekSec = null;

  const backBtn = el(
    "button",
    {
      type: "button",
      id: "help-back-btn",
      className: "pill-btn pill-btn--compact help-back-btn",
      text: "\u2190 Back",
      on: {
        click: () => {
          if (onBackHandler) {
            onBackHandler(previousTab);
          }
        },
      },
    },
    [],
    doc
  );

  const toolbarRow = el(
    "div",
    { className: "help-toolbar" },
    [
      backBtn,
      el(
        "p",
        {
          className: "muted-copy help-toolbar__lead",
          text: `Watch the 30-second feature reel (sound on or muted) or search all ${HELP_ARTICLES.length} guides and live formulas.`,
        },
        [],
        doc
      ),
    ],
    doc
  );

  const captionTrackEl = el(
    "track",
    {
      src: VIDEO_CAPTIONS_SRC,
      attrs: {
        kind: "captions",
        srclang: "en",
        label: "English",
        default: true,
      },
    },
    [],
    doc
  );

  const videoEl = el(
    "video",
    {
      id: "stride-help-video",
      className: "help-video-player",
      src: VIDEO_MP4_SRC,
      attrs: {
        controls: true,
        playsinline: true,
        preload: "metadata",
        poster: VIDEO_POSTER_SRC,
      },
    },
    [captionTrackEl],
    doc
  );
  if (videoEl.readyState === undefined || Number(videoEl.readyState) > 0) {
    try {
      videoEl.currentTime = 0;
    } catch (_err) {
      /* Ignore media reset errors before metadata finishes loading */
    }
  }
  videoEl.addEventListener("loadedmetadata", () => {
    if (pendingSeekSec !== null) {
      const deferredSec = pendingSeekSec;
      pendingSeekSec = null;
      try {
        videoEl.currentTime = deferredSec;
      } catch (_err) {
        /* Ignore media seek errors on restricted media implementations */
      }
    }
  });

  function seekVideoToSeconds(targetVideoEl, seconds) {
    const targetSec = Number(seconds);
    if (Number.isFinite(targetSec) && targetSec >= 0) {
      if (targetVideoEl.readyState === 0) {
        pendingSeekSec = targetSec;
      } else {
        try {
          targetVideoEl.currentTime = targetSec;
          pendingSeekSec = null;
        } catch (_err) {
          pendingSeekSec = targetSec;
        }
      }
    }
    if (typeof targetVideoEl.play === "function") {
      try {
        Promise.resolve(targetVideoEl.play()).catch(() => {});
      } catch (_err) {
        /* Ignore synchronous autoplay rejection in headless or restricted contexts */
      }
    }
  }

  const activeChapterCaptionEl = el(
    "p",
    {
      id: "help-active-chapter-caption",
      className: "muted-copy help-chapter-caption",
      text: HELP_VIDEO_CHAPTERS[0]?.caption || "",
    },
    [],
    doc
  );

  const chapterChipRecords = [];
  const syncActiveChapterUi = (selectedSeconds) => {
    activeChapterSeconds = Number(selectedSeconds);
    for (const rec of chapterChipRecords) {
      const isCur = rec.startSeconds === activeChapterSeconds;
      rec.btn.classList.toggle("is-active", isCur);
      setSafeAttr(rec.btn, "aria-pressed", isCur ? "true" : "false");
      if (isCur) {
        activeChapterCaptionEl.textContent = rec.caption;
      }
    }
  };

  const chapterButtons = HELP_VIDEO_CHAPTERS.map((ch, idx) => {
    const isInitial = idx === 0;
    const chipBtn = el(
      "button",
      {
        type: "button",
        className: isInitial
          ? "help-chapter-chip is-active tabular-nums"
          : "help-chapter-chip tabular-nums",
        dataset: { chapterSeconds: String(ch.startSeconds) },
        attrs: { "aria-pressed": isInitial ? "true" : "false" },
        on: {
          click: () => {
            syncActiveChapterUi(ch.startSeconds);
            seekVideoToSeconds(videoEl, ch.startSeconds);
          },
        },
      },
      [
        el(
          "span",
          {
            className: "help-chapter-chip__time tabular-nums",
            text: ch.timeLabel,
          },
          [],
          doc
        ),
        el(
          "span",
          { className: "help-chapter-chip__title", text: ch.title },
          [],
          doc
        ),
      ],
      doc
    );
    chapterChipRecords.push({
      startSeconds: Number(ch.startSeconds),
      caption: ch.caption,
      btn: chipBtn,
    });
    return chipBtn;
  });

  const videoHeroCard = el(
    "article",
    {
      className: "card card--hero help-hero-card",
      attrs: { "aria-labelledby": "help-video-heading" },
    },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el(
            "h2",
            {
              id: "help-video-heading",
              className: "card-title",
              text: "30-second Stride walkthrough",
            },
            [],
            doc
          ),
          el(
            "span",
            {
              className: "badge-chip tabular-nums",
              text: "0:30 \u2022 Captions on",
            },
            [],
            doc
          ),
        ],
        doc
      ),
      el(
        "div",
        { className: "help-hero-body" },
        [
          el("div", { className: "help-video-frame" }, [videoEl], doc),
          el(
            "div",
            { className: "help-chapters-pane" },
            [
              el(
                "p",
                {
                  className: "field-label",
                  text: "Jump to video chapter",
                },
                [],
                doc
              ),
              el(
                "div",
                {
                  className: "help-chapter-grid",
                  role: "group",
                  ariaLabel: "Video chapters",
                },
                chapterButtons,
                doc
              ),
              activeChapterCaptionEl,
            ],
            doc
          ),
        ],
        doc
      ),
    ],
    doc
  );

  const searchLabelEl = el(
    "label",
    {
      className: "field-label",
      for: "help-search-input",
      text: "Search help guides",
    },
    [],
    doc
  );

  const searchInputEl = el(
    "input",
    {
      type: "search",
      id: "help-search-input",
      className: "text-input help-search-input",
      placeholder: "Search pace, 2-min minimum, 10-minute timer, 47%, privacy...",
      ariaLabel: "Search help guides",
      value: currentQuery,
      attrs: { autocomplete: "off" },
    },
    [],
    doc
  );

  const resultsCountEl = el(
    "p",
    {
      id: "help-results-count",
      className: "caption-copy tabular-nums",
      role: "status",
    },
    [],
    doc
  );

  const categoryChipRecords = [];
  const categoryButtons = HELP_CATEGORIES.map((cat) => {
    const isSelected = cat.id === currentCategory;
    const catBtn = el(
      "button",
      {
        type: "button",
        className: isSelected
          ? "help-category-chip is-active"
          : "help-category-chip",
        text: cat.label,
        dataset: { helpCategory: cat.id },
        attrs: { "aria-pressed": isSelected ? "true" : "false" },
        on: {
          click: () => {
            currentCategory = cat.id;
            applyArticleFilter();
          },
        },
      },
      [],
      doc
    );
    categoryChipRecords.push({ id: cat.id, btn: catBtn });
    return catBtn;
  });

  const filterCard = el(
    "article",
    {
      className: "card span-full help-filter-card",
      attrs: { "aria-labelledby": "help-guides-heading" },
    },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el(
            "h2",
            {
              id: "help-guides-heading",
              className: "card-title",
              text: "Guides & exact formulas",
            },
            [],
            doc
          ),
          resultsCountEl,
        ],
        doc
      ),
      el(
        "div",
        { className: "field-group" },
        [searchLabelEl, searchInputEl],
        doc
      ),
      el(
        "div",
        {
          className: "help-category-strip",
          role: "group",
          ariaLabel: "Filter help guides by category",
        },
        categoryButtons,
        doc
      ),
    ],
    doc
  );

  const articleRecords = [];
  let expandedTargetEl = null;

  for (const article of HELP_ARTICLES) {
    const isTarget = Boolean(targetArticleId && article.id === targetArticleId);
    const categoryLabel =
      CATEGORY_LABEL_BY_ID.get(article.category) || article.category;
    const chapterTimeLabel =
      CHAPTER_LABEL_BY_SECONDS.get(Number(article.videoChapterSeconds)) || "0:00";

    const summaryEl = el(
      "summary",
      { className: "help-article-card__summary" },
      [
        el(
          "span",
          { className: "help-article-card__heading-group" },
          [
            el(
              "span",
              { className: "help-article-card__title", text: article.title },
              [],
              doc
            ),
            el(
              "span",
              {
                className: "help-article-card__summary-copy",
                text: article.summary,
              },
              [],
              doc
            ),
          ],
          doc
        ),
        el(
          "span",
          {
            className: "badge-chip help-article-card__cat-badge",
            text: categoryLabel,
          },
          [],
          doc
        ),
      ],
      doc
    );

    const stepItems = article.howToSteps.map((stepText) =>
      el(
        "li",
        { className: "help-steps-list__item", text: stepText },
        [],
        doc
      )
    );

    const watchBeatBtn = el(
      "button",
      {
        type: "button",
        className: "pill-btn pill-btn--compact help-article-video-btn tabular-nums",
        text: `Watch in 30s video (${chapterTimeLabel})`,
        on: {
          click: () => {
            syncActiveChapterUi(article.videoChapterSeconds);
            seekVideoToSeconds(videoEl, article.videoChapterSeconds);
            if (typeof videoEl.scrollIntoView === "function") {
              try {
                videoEl.scrollIntoView({ block: "nearest" });
              } catch (_err) {
                /* Ignore scrollIntoView errors in synthetic test DOMs */
              }
            }
          },
        },
      },
      [],
      doc
    );

    const bodyEl = el(
      "div",
      { className: "help-article-card__body" },
      [
        el(
          "div",
          { className: "help-article-section" },
          [
            el(
              "h3",
              {
                className: "help-article-section__label",
                text: "Why it matters",
              },
              [],
              doc
            ),
            el(
              "p",
              { className: "help-article-why", text: article.whyItMatters },
              [],
              doc
            ),
          ],
          doc
        ),
        el(
          "div",
          { className: "help-article-section" },
          [
            el(
              "h3",
              {
                className: "help-article-section__label",
                text: "How to use it",
              },
              [],
              doc
            ),
            el("ol", { className: "help-steps-list" }, stepItems, doc),
          ],
          doc
        ),
        el(
          "div",
          { className: "help-formula-box" },
          [
            el(
              "h3",
              {
                className: "help-article-section__label",
                text: "Formula / Example",
              },
              [],
              doc
            ),
            el(
              "p",
              {
                className: "help-formula-box__copy tabular-nums",
                text: article.formulaOrExample,
              },
              [],
              doc
            ),
          ],
          doc
        ),
        el("div", { className: "help-article-actions" }, [watchBeatBtn], doc),
      ],
      doc
    );

    const detailsEl = el(
      "details",
      {
        id: `help-article-${article.id}`,
        className: "card help-article-card",
        dataset: { articleId: article.id },
      },
      [summaryEl, bodyEl],
      doc
    );
    setDetailsOpen(detailsEl, isTarget);

    summaryEl.addEventListener("click", (evt) => {
      if (evt && typeof evt.preventDefault === "function") {
        evt.preventDefault();
      }
      setDetailsOpen(detailsEl, !detailsEl.open);
    });

    if (isTarget) {
      expandedTargetEl = detailsEl;
    }
    articleRecords.push({ id: article.id, detailsEl });
  }

  const clearSearchBtn = el(
    "button",
    {
      type: "button",
      id: "help-clear-search-btn",
      className: "pill-btn pill-btn--compact",
      text: "Clear search",
      on: {
        click: () => {
          currentQuery = "";
          currentCategory = "all";
          searchInputEl.value = "";
          applyArticleFilter();
          if (typeof searchInputEl.focus === "function") {
            searchInputEl.focus();
          }
        },
      },
    },
    [],
    doc
  );

  const emptyStateEl = el(
    "div",
    {
      id: "help-empty-state",
      className: "card help-empty-state",
      role: "status",
      hidden: true,
    },
    [
      el(
        "p",
        {
          className: "muted-copy",
          text: "No help guides matched your current search or category filter.",
        },
        [],
        doc
      ),
      el("div", { className: "pill-row" }, [clearSearchBtn], doc),
    ],
    doc
  );

  function applyArticleFilter() {
    for (const rec of categoryChipRecords) {
      const active = rec.id === currentCategory;
      rec.btn.classList.toggle("is-active", active);
      setSafeAttr(rec.btn, "aria-pressed", active ? "true" : "false");
    }

    const matched = filterHelpArticles({
      query: currentQuery,
      category: currentCategory,
    });
    const matchedIdSet = new Set(matched.map((item) => item.id));

    for (const rec of articleRecords) {
      setElementHidden(rec.detailsEl, !matchedIdSet.has(rec.id));
    }

    const visibleCount = matchedIdSet.size;
    const totalCount = HELP_ARTICLES.length;
    resultsCountEl.textContent =
      visibleCount === totalCount
        ? `Showing all ${totalCount} guides`
        : `Showing ${visibleCount} of ${totalCount} guides`;
    setElementHidden(emptyStateEl, visibleCount > 0);
  }

  const handleSearchChange = () => {
    currentQuery = searchInputEl.value || "";
    applyArticleFilter();
  };
  searchInputEl.addEventListener("input", handleSearchChange);
  searchInputEl.addEventListener("search", handleSearchChange);
  searchInputEl.addEventListener("keydown", (evt) => {
    if (!evt) {
      return;
    }
    if (evt.key === "Enter" && typeof evt.preventDefault === "function") {
      evt.preventDefault();
      return;
    }
    if (
      (evt.key === "Escape" || evt.key === "Esc") &&
      (searchInputEl.value || currentQuery)
    ) {
      if (typeof evt.preventDefault === "function") {
        evt.preventDefault();
      }
      searchInputEl.value = "";
      currentQuery = "";
      applyArticleFilter();
    }
  });

  applyArticleFilter();

  const articlesListEl = el(
    "div",
    { className: "help-articles-list" },
    [...articleRecords.map((rec) => rec.detailsEl), emptyStateEl],
    doc
  );

  const helpRootEl = el(
    "div",
    { className: "help-view" },
    [toolbarRow, videoHeroCard, filterCard, articlesListEl],
    doc
  );

  if (container) {
    container.appendChild(helpRootEl);
  }

  if (expandedTargetEl && typeof expandedTargetEl.scrollIntoView === "function") {
    try {
      expandedTargetEl.scrollIntoView({ block: "nearest" });
    } catch (_err) {
      /* Ignore scrollIntoView errors in headless test environments */
    }
  }

  return helpRootEl;
}
