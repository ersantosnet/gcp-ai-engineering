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
"""Tier 1 opaque-box happy-path feature coverage suite (44 tests across F1-F8)."""

from __future__ import annotations

import math
import re
import struct
import subprocess
import sys
import wave
from html.parser import HTMLParser
from pathlib import Path

from e2e_tests.conftest import (
    STRIDE_ROOT,
    E2EHarness,
    NodeTestRunner,
    StrideE2EClient,
    parse_css_theme_tokens,
    strip_js_comments,
    wcag_contrast_ratio,
)
from e2e_tests.help_suite.helpers import (
    CSS_DIR,
    EXPECTED_ARTICLE_IDS,
    EXPECTED_TOOLTIP_MAP,
    EXPECTED_VIDEO_CHAPTERS,
    FORBIDDEN_BOUNDARY_NEEDLES,
    HYPERFRAMES_HTML_PATH,
    JS_DIR,
    MP4_PATH,
    PNG_SIGNATURE,
    POSTER_PNG_PATH,
    RENDER_SCRIPT_PATH,
    SOUNDTRACK_SCRIPT_PATH,
    STATIC_DIR,
    VIDEO_DIR,
    VTT_PATH,
    assert_demo_directory_untouched,
    assert_stride_hygiene,
    capture_live_api_snapshot,
    evaluate_hyperframes_timeline_in_node,
    inspect_hyperframes_composition,
    inspect_iso_bmff_atoms,
    inspect_rgba_png,
    parse_and_validate_webvtt,
    parse_csp_directives,
    probe_mp4_streams_and_format,
    run_node_esm,
    run_soundtrack_synthesizer,
)


class _ShellHtmlInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.h1_count = 0
        self.topbar_attrs: dict[str, str] | None = None
        self.help_btn_attrs: dict[str, str] | None = None
        self.help_btn_in_topbar = False
        self.inline_style_attrs = 0
        self.inline_event_attrs = 0
        self.inline_script_blocks = 0
        self.style_tags = 0
        self.non_fragment_links: list[str] = []
        self._in_topbar_depth = 0
        self._in_inline_script = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v if v is not None else "") for k, v in attrs}
        tag_lower = tag.lower()
        if tag_lower == "h1":
            self.h1_count += 1
        if tag_lower == "style":
            self.style_tags += 1
        if tag_lower == "header" and attr_map.get("id") == "app-topbar":
            self.topbar_attrs = attr_map
            self._in_topbar_depth = 1
        elif self._in_topbar_depth > 0 and tag_lower not in (
            "meta",
            "link",
            "img",
            "input",
            "br",
            "hr",
            "source",
            "track",
        ):
            self._in_topbar_depth += 1

        if attr_map.get("id") == "help-open-btn":
            self.help_btn_attrs = attr_map
            self.help_btn_in_topbar = self._in_topbar_depth > 0

        if "style" in attr_map:
            self.inline_style_attrs += 1
        if any(k.startswith("on") for k in attr_map):
            self.inline_event_attrs += 1
        if tag_lower == "script" and not attr_map.get("src"):
            self._in_inline_script = True
            self.inline_script_blocks += 1

        for url_attr in ("href", "src"):
            val = attr_map.get(url_attr, "").strip()
            if val and not val.startswith("#"):
                self.non_fragment_links.append(val)

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        if tag_lower == "script" and self._in_inline_script:
            self._in_inline_script = False
        if self._in_topbar_depth > 0:
            self._in_topbar_depth -= 1


# ===========================================================================
# F1: Help Knowledge Base (`static/js/data/help_articles.js`) — 6 Tests (M1)
# ===========================================================================


def test_t1_f1_01_help_articles_exports_eight_ordered_frozen_guides_with_required_schema() -> None:
    res = run_node_esm(
        r"""
        const mod = await import("./data/help_articles.js");
        const articles = mod.HELP_ARTICLES;
        emitResult({
          isArray: Array.isArray(articles),
          isFrozen: Object.isFrozen(articles),
          allItemsFrozen: Array.isArray(articles) && articles.every((a) => Object.isFrozen(a)),
          articles,
        });
        """
    )
    assert res["isArray"] is True
    assert res["isFrozen"] is True
    assert res["allItemsFrozen"] is True
    articles = res["articles"]
    assert [a["id"] for a in articles] == list(EXPECTED_ARTICLE_IDS)
    allowed_chapter_secs = {ch[1] for ch in EXPECTED_VIDEO_CHAPTERS}
    for art in articles:
        assert isinstance(art["title"], str) and art["title"].strip()
        assert isinstance(art["category"], str) and art["category"].strip()
        assert isinstance(art["summary"], str) and art["summary"].strip()
        assert isinstance(art["whyItMatters"], str) and art["whyItMatters"].strip()
        assert "\n" not in art["whyItMatters"], f"Expected 1-line whyItMatters in {art['id']}"
        assert isinstance(art["howToSteps"], list) and len(art["howToSteps"]) >= 2
        assert all(isinstance(step, str) and step.strip() for step in art["howToSteps"])
        assert isinstance(art["formulaOrExample"], str) and art["formulaOrExample"].strip()
        assert isinstance(art["keywords"], list) and len(art["keywords"]) >= 2
        assert float(art["videoChapterSeconds"]) in allowed_chapter_secs


def test_t1_f1_02_help_articles_formulas_match_live_backend_domain_rules() -> None:
    res = run_node_esm(
        r"""
        const { HELP_ARTICLES } = await import("./data/help_articles.js");
        const byId = {};
        for (const a of HELP_ARTICLES) {
          byId[a.id] = [
            a.title,
            a.summary,
            a.whyItMatters,
            ...(a.howToSteps || []),
            a.formulaOrExample,
            ...(a.keywords || []),
          ].join(" ");
        }
        emitResult({ byId });
        """
    )
    by_id: dict[str, str] = res["byId"]

    pace = by_id["pace-and-core-loop"].lower()
    assert "07:00" in pace and "22:00" in pace
    assert "deficit" in pace or "catch-up" in pace

    quick = by_id["quick-logging-and-honesty"].lower()
    assert "2" in quick and "min" in quick and "streak" in quick
    assert "kept" in quick and "slip" in quick
    assert "0" in quick and ("late" in quick or "2 day" in quick or "two day" in quick)

    plan = by_id["master-plan-and-capacity"].lower()
    assert "100%" in plan or "100" in plan
    assert "unlogged" in plan
    assert "capacity" in plan or "overload" in plan
    assert "sunday" in plan or "review" in plan

    score = by_id["consistency-score-and-points"].lower()
    assert "100" in score and "7" in score
    assert "15" in score
    assert "20" in score
    assert "250" in score

    hard = by_id["hard-task-and-reasons"].lower()
    assert "10" in hard and ("600" in hard or "10:00" in hard or "10-min" in hard or "10 min" in hard)
    assert "2x" in hard or "20" in hard
    for reason_phrase in (
        "avoiding discomfort",
        "distracted",
        "underestimated time",
        "low energy",
        "real emergency",
    ):
        assert reason_phrase in hard, f"Missing postpone reason {reason_phrase!r} in article 5"

    goals = by_id["goals-and-measurements"].lower()
    assert "47%" in goals or "47" in goals or "round" in goals
    assert "decrease" in goals or "decreasing" in goals
    assert "weekly" in goals and "monthly" in goals

    family = by_id["family-and-privacy"].lower()
    assert "category" in family and ("counter" in family or "propose" in family)
    assert "opt-in" in family or "private" in family or "privacy" in family

    pwa = by_id["iphone-pwa-and-reminders"].lower()
    assert "home screen" in pwa
    assert "22:00" in pwa or "quiet" in pwa
    assert "offline" in pwa or "outbox" in pwa
    assert ".ics" in pwa or "calendar" in pwa


def test_t1_f1_03_help_categories_and_six_video_chapters_contract() -> None:
    res = run_node_esm(
        r"""
        const { HELP_ARTICLES, HELP_CATEGORIES, HELP_VIDEO_CHAPTERS } = await import(
          "./data/help_articles.js"
        );
        emitResult({
          categories: HELP_CATEGORIES,
          chapters: HELP_VIDEO_CHAPTERS,
          chaptersFrozen: Object.isFrozen(HELP_VIDEO_CHAPTERS),
          articleCategories: HELP_ARTICLES.map((a) => a.category),
        });
        """
    )
    cats = res["categories"]
    assert isinstance(cats, list) and len(cats) >= 2
    assert cats[0]["id"] == "all" and cats[0]["label"] == "All guides"
    valid_cat_ids = {c["id"] for c in cats if c["id"] != "all"}
    for art_cat in res["articleCategories"]:
        assert art_cat in valid_cat_ids, f"Unknown article category {art_cat!r}"

    assert res["chaptersFrozen"] is True
    chapters = res["chapters"]
    assert len(chapters) == 6
    actual_tuples = [
        (ch["timeLabel"], float(ch["startSeconds"]), float(ch["endSeconds"])) for ch in chapters
    ]
    assert actual_tuples == list(EXPECTED_VIDEO_CHAPTERS)
    for ch in chapters:
        assert isinstance(ch["id"], str) and ch["id"].strip()
        assert isinstance(ch["title"], str) and ch["title"].strip()
        assert isinstance(ch["caption"], str) and ch["caption"].strip()


def test_t1_f1_04_help_tooltips_ten_topic_specs_and_article_referential_integrity() -> None:
    res = run_node_esm(
        r"""
        const mod = await import("./data/help_articles.js");
        const norm = normalizeHelpTooltips(mod);
        const integrity = {};
        for (const [topicId, spec] of Object.entries(norm.byTopicId)) {
          integrity[topicId] = {
            spec,
            hasTargetArticle: Boolean(mod.getHelpArticleById(spec.articleId)),
          };
        }
        emitResult({
          isFrozen: Object.isFrozen(mod.HELP_TOOLTIPS),
          count: norm.list.length,
          topicIds: Object.keys(norm.byTopicId),
          integrity,
        });
        """
    )
    assert res["isFrozen"] is True
    assert res["count"] == 12
    assert set(res["topicIds"]) == set(EXPECTED_TOOLTIP_MAP.keys())
    for topic_id, expected_art_id in EXPECTED_TOOLTIP_MAP.items():
        entry = res["integrity"][topic_id]
        spec = entry["spec"]
        assert spec["topicId"] == topic_id
        assert spec["articleId"] == expected_art_id
        assert entry["hasTargetArticle"] is True
        assert isinstance(spec["label"], str) and spec["label"].strip()
        body_str = str(spec["body"]).strip()
        assert 20 <= len(body_str) <= 450
        sentences = [s for s in re.split(r"[.!?]+(?:\s+|$)", body_str) if s.strip()]
        assert 1 <= len(sentences) <= 2


def test_t1_f1_05_get_help_article_and_tooltip_lookup_helpers() -> None:
    res = run_node_esm(
        r"""
        const mod = await import("./data/help_articles.js");
        const foundArticles = PAYLOAD.articleIds.map((id) => mod.getHelpArticleById(id)?.id || null);
        const foundTooltips = PAYLOAD.topicIds.map((id) => mod.getHelpTooltip(id)?.topicId || null);
        emitResult({
          foundArticles,
          foundTooltips,
          missingArticleUnknown: mod.getHelpArticleById("unknown"),
          missingArticleEmpty: mod.getHelpArticleById(""),
          missingTooltipUnknown: mod.getHelpTooltip("unknown"),
          missingTooltipEmpty: mod.getHelpTooltip(""),
        });
        """,
        payload={
            "articleIds": list(EXPECTED_ARTICLE_IDS),
            "topicIds": list(EXPECTED_TOOLTIP_MAP.keys()),
        },
    )
    assert res["foundArticles"] == list(EXPECTED_ARTICLE_IDS)
    assert res["foundTooltips"] == list(EXPECTED_TOOLTIP_MAP.keys())
    assert res["missingArticleUnknown"] is None
    assert res["missingArticleEmpty"] is None
    assert res["missingTooltipUnknown"] is None
    assert res["missingTooltipEmpty"] is None


def test_t1_f1_06_filter_help_articles_by_keyword_and_category() -> None:
    res = run_node_esm(
        r"""
        const { HELP_CATEGORIES, filterHelpArticles } = await import("./data/help_articles.js");
        const firstCat = HELP_CATEGORIES.find((c) => c.id !== "all").id;
        const allIds = filterHelpArticles().map((a) => a.id);
        const slipIds = filterHelpArticles({ query: "SLIP" }).map((a) => a.id);
        const homeIds = filterHelpArticles({ query: "Home Screen" }).map((a) => a.id);
        const cadenceIds = filterHelpArticles({ query: "cadence" }).map((a) => a.id);
        const catArticles = filterHelpArticles({ category: firstCat });
        const sampleWord = catArticles[0].title.split(/\s+/)[0];
        const comboIds = filterHelpArticles({ query: sampleWord, category: firstCat }).map((a) => a.id);
        emitResult({
          firstCat,
          allIds,
          slipIds,
          homeIds,
          cadenceIds,
          catIds: catArticles.map((a) => a.id),
          catAllMatch: catArticles.every((a) => a.category === firstCat),
          comboIds,
        });
        """
    )
    assert res["allIds"] == list(EXPECTED_ARTICLE_IDS)
    assert "quick-logging-and-honesty" in res["slipIds"]
    assert "iphone-pwa-and-reminders" in res["homeIds"]
    assert "goals-and-measurements" in res["cadenceIds"]
    assert len(res["catIds"]) >= 1 and res["catAllMatch"] is True
    assert len(res["comboIds"]) >= 1
    assert set(res["comboIds"]).issubset(set(res["catIds"]))


# ===========================================================================
# F2: Accessible Contextual `?` Popover Engine (`tooltip.js` + `components.css`) — 6 Tests (M1)
# ===========================================================================


def test_t1_f2_01_render_help_tip_dom_structure_aria_attributes_and_unique_ids() -> None:
    res = run_node_esm(
        r"""
        const { renderHelpTip } = await import("./ui/tooltip.js");
        const doc = createTrackedMemoryDocument();
        const tip1 = renderHelpTip("quick-logging", {}, doc);
        const tip2 = renderHelpTip("quick-logging", {}, doc);
        doc.body.appendChild(tip1);
        doc.body.appendChild(tip2);

        function inspectTip(anchor) {
          const btn = anchor.querySelector(".help-tip-btn");
          const glyph = anchor.querySelector(".help-tip-glyph");
          const pop = anchor.querySelector(".help-popover");
          const title = pop?.querySelector(".help-popover__title");
          const body = pop?.querySelector(".help-popover__body");
          const link = pop?.querySelector(".help-popover__link");
          return {
            anchorTag: anchor.tagName,
            anchorClass: anchor.className,
            topicAttr: anchor.getAttribute("data-help-topic"),
            btnType: btn?.getAttribute("type"),
            btnTrigger: btn?.getAttribute("data-help-trigger"),
            btnAriaLabel: btn?.getAttribute("aria-label"),
            btnExpanded: btn?.getAttribute("aria-expanded"),
            btnControls: btn?.getAttribute("aria-controls"),
            glyphText: glyph?.textContent,
            glyphHidden: glyph?.getAttribute("aria-hidden"),
            popId: pop?.id,
            popRole: pop?.getAttribute("role"),
            popHidden: pop?.hasAttribute("hidden"),
            hasTitle: Boolean(title?.textContent?.trim()),
            hasBody: Boolean(body?.textContent?.trim()),
            linkTag: link?.tagName,
            linkArticle: link?.getAttribute("data-help-article-link"),
            linkText: link?.textContent?.trim(),
          };
        }
        emitResult({ t1: inspectTip(tip1), t2: inspectTip(tip2) });
        """
    )
    t1, t2 = res["t1"], res["t2"]
    for t in (t1, t2):
        assert t["anchorTag"] == "SPAN"
        assert "help-tip-anchor" in t["anchorClass"]
        assert t["topicAttr"] == "quick-logging"
        assert t["btnType"] == "button"
        assert t["btnTrigger"] == "quick-logging"
        assert t["btnAriaLabel"].startswith("Help:")
        assert t["btnExpanded"] == "false"
        assert t["btnControls"] == t["popId"]
        assert re.match(r"^help-popover-quick-logging-\d+$", t["popId"])
        assert t["glyphText"] == "?"
        assert t["glyphHidden"] == "true"
        assert t["popRole"] == "region"
        assert t["popHidden"] is True
        assert t["hasTitle"] is True and t["hasBody"] is True
        assert t["linkTag"] in ("BUTTON", "A")
        assert t["linkArticle"] == "quick-logging-and-honesty"
        assert "Read full guide" in t["linkText"]
    assert t1["popId"] != t2["popId"]


def test_t1_f2_02_desktop_hover_and_keyboard_focus_open_with_single_active_popover() -> None:
    res = run_node_esm(
        r"""
        const { renderHelpTip } = await import("./ui/tooltip.js");
        const doc = createTrackedMemoryDocument();
        const tip1 = renderHelpTip("discipline-score", {}, doc);
        const tip2 = renderHelpTip("pace-and-catch-up", {}, doc);
        doc.body.appendChild(tip1);
        doc.body.appendChild(tip2);

        const btn1 = tip1.querySelector(".help-tip-btn");
        const pop1 = tip1.querySelector(".help-popover");
        const btn2 = tip2.querySelector(".help-tip-btn");
        const pop2 = tip2.querySelector(".help-popover");

        btn1.dispatchEvent({ type: "mouseenter" });
        const afterHover1 = {
          exp1: btn1.getAttribute("aria-expanded"),
          vis1: !pop1.hasAttribute("hidden"),
        };

        btn1.dispatchEvent({ type: "mouseleave" });
        pop1.dispatchEvent({ type: "mouseenter" });
        await new Promise((r) => setTimeout(r, 120));
        const duringBridge = {
          exp1: btn1.getAttribute("aria-expanded"),
          vis1: !pop1.hasAttribute("hidden"),
        };

        btn2.dispatchEvent({ type: "focusin" });
        btn2.dispatchEvent({ type: "focus" });
        const afterFocus2 = {
          exp1: btn1.getAttribute("aria-expanded"),
          vis1: !pop1.hasAttribute("hidden"),
          exp2: btn2.getAttribute("aria-expanded"),
          vis2: !pop2.hasAttribute("hidden"),
        };
        emitResult({ afterHover1, duringBridge, afterFocus2 });
        """
    )
    assert res["afterHover1"] == {"exp1": "true", "vis1": True}
    assert res["duringBridge"] == {"exp1": "true", "vis1": True}
    assert res["afterFocus2"] == {"exp1": "false", "vis1": False, "exp2": "true", "vis2": True}


def test_t1_f2_03_mobile_tap_toggle_escape_and_outside_pointer_dismissal() -> None:
    res = run_node_esm(
        r"""
        const { closeActiveHelpPopover, renderHelpTip } = await import("./ui/tooltip.js");
        const doc = createTrackedMemoryDocument();
        const tip = renderHelpTip("hard-task-timer", {}, doc);
        const outside = doc.createElement("div");
        outside.id = "outside-card";
        doc.body.appendChild(tip);
        doc.body.appendChild(outside);

        const btn = tip.querySelector(".help-tip-btn");
        const pop = tip.querySelector(".help-popover");

        btn.click();
        const open1 = btn.getAttribute("aria-expanded") === "true" && !pop.hasAttribute("hidden");
        btn.click();
        const close1 = btn.getAttribute("aria-expanded") === "false" && pop.hasAttribute("hidden");

        btn.click();
        outside.focus();
        dispatchEscapeKey(doc, btn);
        const closeEsc =
          btn.getAttribute("aria-expanded") === "false" &&
          pop.hasAttribute("hidden") &&
          doc.activeElement === btn;

        btn.click();
        dispatchOutsideTap(doc, outside);
        const closeOut = btn.getAttribute("aria-expanded") === "false" && pop.hasAttribute("hidden");

        btn.click();
        closeActiveHelpPopover(doc);
        const closeProg = btn.getAttribute("aria-expanded") === "false" && pop.hasAttribute("hidden");

        emitResult({ open1, close1, closeEsc, closeOut, closeProg });
        """
    )
    assert res == {
        "open1": True,
        "close1": True,
        "closeEsc": True,
        "closeOut": True,
        "closeProg": True,
    }


def test_t1_f2_04_read_full_guide_deep_link_callback_invokes_target_article_and_closes() -> None:
    res = run_node_esm(
        r"""
        const { renderHelpTip } = await import("./ui/tooltip.js");
        const doc = createTrackedMemoryDocument();
        const opened = [];
        const closedStates = [];

        for (const topicId of PAYLOAD.topicIds) {
          const tip = renderHelpTip(topicId, { onOpenArticle: (id) => opened.push(id) }, doc);
          doc.body.appendChild(tip);
          const btn = tip.querySelector(".help-tip-btn");
          const pop = tip.querySelector(".help-popover");
          const link = pop.querySelector(".help-popover__link");
          btn.click();
          link.click();
          closedStates.push(
            btn.getAttribute("aria-expanded") === "false" && pop.hasAttribute("hidden")
          );
        }
        emitResult({ opened, allClosed: closedStates.every(Boolean) });
        """,
        payload={"topicIds": list(EXPECTED_TOOLTIP_MAP.keys())},
    )
    assert res["opened"] == list(EXPECTED_TOOLTIP_MAP.values())
    assert res["allClosed"] is True


def test_t1_f2_05_viewport_alignment_modifier_classes_with_zero_inline_style_mutations() -> None:
    tooltip_path = JS_DIR / "ui" / "tooltip.js"
    assert tooltip_path.is_file(), f"Missing tooltip module: {tooltip_path}"
    stripped_src = strip_js_comments(tooltip_path.read_text(encoding="utf-8"))
    assert ".style" not in stripped_src
    assert '["style"]' not in stripped_src and "['style']" not in stripped_src
    assert "cssText" not in stripped_src
    assert "innerHTML" not in stripped_src

    res = run_node_esm(
        r"""
        const { renderHelpTip } = await import("./ui/tooltip.js");
        const doc = createTrackedMemoryDocument();
        const win = createMockWindow({ width: 375, height: 812 });
        doc.defaultView = win;
        const prevWin = globalThis.window;
        globalThis.window = win;
        try {
          const tipStart = renderHelpTip("discipline-score", { align: "start" }, doc);
          const tipEnd = renderHelpTip("pace-and-catch-up", { align: "end" }, doc);
          const tipAbove = renderHelpTip("hard-task-timer", { align: "above" }, doc);
          const tipAuto = renderHelpTip("quick-logging", { align: "auto" }, doc);
          for (const t of [tipStart, tipEnd, tipAbove, tipAuto]) doc.body.appendChild(t);

          const autoBtn = tipAuto.querySelector(".help-tip-btn");
          const autoPop = tipAuto.querySelector(".help-popover");
          autoBtn.getBoundingClientRect = () => ({
            left: 330,
            right: 370,
            top: 760,
            bottom: 804,
            width: 40,
            height: 44,
          });
          autoPop.getBoundingClientRect = () => ({
            left: 210,
            right: 490,
            top: 808,
            bottom: 948,
            width: 280,
            height: 140,
          });

          tipStart.querySelector(".help-tip-btn").click();
          const startClass = tipStart.querySelector(".help-popover").className;
          tipEnd.querySelector(".help-tip-btn").click();
          const endClass = tipEnd.querySelector(".help-popover").className;
          tipAbove.querySelector(".help-tip-btn").click();
          const aboveClass = tipAbove.querySelector(".help-popover").className;
          autoBtn.click();
          const autoClass = autoPop.className;

          const styledCount = doc.querySelectorAll("[style]").length;
          emitResult({ startClass, endClass, aboveClass, autoClass, styledCount });
        } finally {
          globalThis.window = prevWin;
        }
        """
    )
    assert "help-popover--align-start" in res["startClass"]
    assert "help-popover--align-end" in res["endClass"]
    assert "help-popover--above" in res["aboveClass"]
    assert (
        "help-popover--align-end" in res["autoClass"]
        or "help-popover--above" in res["autoClass"]
    )
    assert res["styledCount"] == 0


def test_t1_f2_06_tap_target_44px_and_wcag_aa_contrast_in_light_and_dark_themes() -> None:
    tokens_css = (CSS_DIR / "tokens.css").read_text(encoding="utf-8")
    components_css = (CSS_DIR / "components.css").read_text(encoding="utf-8")
    light_tokens, dark_tokens = parse_css_theme_tokens(tokens_css)

    assert light_tokens.get("--tap-min") == "44px"
    assert ".help-tip-btn" in components_css
    assert ".help-tip-glyph" in components_css
    assert ".help-popover" in components_css
    assert "18px" in components_css
    assert "var(--tap-min" in components_css or "44px" in components_css

    for theme_name, pal in (("light", light_tokens), ("dark", dark_tokens)):
        for fg_key in ("--text-primary", "--text-secondary", "--text-muted"):
            for bg_key in ("--bg-surface", "--bg-elevated", "--bg-subtle"):
                ratio = wcag_contrast_ratio(pal[fg_key], pal[bg_key])
                assert ratio >= 4.5, f"{theme_name} {fg_key} on {bg_key} = {ratio:.2f} < 4.5"
        for ui_key in ("--border-control", "--focus-ring"):
            ratio_ui = wcag_contrast_ratio(pal[ui_key], pal["--bg-surface"])
            assert ratio_ui >= 3.0, f"{theme_name} {ui_key} contrast {ratio_ui:.2f} < 3.0"


# ===========================================================================
# F3: `media-src 'self'` CSP, `stride-pwa-v3` SW & Scanner Rules — 5 Tests (M1)
# ===========================================================================


def test_t1_f3_01_csp_header_includes_media_src_self_across_html_api_and_static_routes(
    anon_client: StrideE2EClient,
    auth_client: StrideE2EClient,
) -> None:
    checks = [
        (anon_client, "/"),
        (anon_client, "/prototype.html"),
        (anon_client, "/sw.js"),
        (anon_client, "/api/health"),
        (auth_client, "/api/today"),
    ]
    for client, route in checks:
        resp = client.get(route)
        assert resp.status_code == 200, f"Route {route} returned {resp.status_code}"
        csp = resp.headers.get("content-security-policy", "")
        assert "media-src 'self'" in csp
        assert "default-src 'self'" in csp
        assert "script-src 'self'" in csp
        assert "style-src 'self'" in csp
        assert "frame-ancestors 'none'" in csp
        assert "unsafe-inline" not in csp
        assert "unsafe-eval" not in csp
        assert "jsdelivr" not in csp


def test_t1_f3_02_service_worker_stride_pwa_v2_install_precache_and_v1_cache_pruning() -> None:
    res = run_node_esm(
        r"""
        const vmSw = evaluateServiceWorkerInVm();
        vmSw.cacheBuckets.set("stride-pwa-v1", new Map([["/", { status: 200 }]]));

        let installWait = null;
        vmSw.listeners.get("install")({
          waitUntil(p) {
            installWait = p;
          },
        });
        await installWait;

        let activateWait = null;
        vmSw.listeners.get("activate")({
          waitUntil(p) {
            activateWait = p;
          },
        });
        await activateWait;

        const v3Bucket = vmSw.cacheBuckets.get("stride-pwa-v3");
        emitResult({
          skipWaiting: vmSw.getSkipWaiting(),
          claim: vmSw.getClaim(),
          hasV2: Boolean(v3Bucket),
          hasV1: vmSw.cacheBuckets.has("stride-pwa-v1"),
          precachedUrls: v3Bucket ? Array.from(v3Bucket.keys()) : [],
        });
        """
    )
    assert res["skipWaiting"] is True
    assert res["claim"] is True
    assert res["hasV2"] is True
    assert res["hasV1"] is False

    precached = set(res["precachedUrls"])
    assert len(precached) >= 30
    assert "/static/js/data/help_articles.js" in precached
    assert "/static/js/ui/tooltip.js" in precached
    assert not any(u.endswith(".mp4") for u in precached)

    expected_disk_urls: set[str] = set()
    for p in STATIC_DIR.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(STATIC_DIR).as_posix()
        if rel == "sw.js" or rel.startswith("js/tests/") or rel.endswith(".mp4"):
            continue
        if rel == "index.html":
            expected_disk_urls.add("/")
        elif rel in ("prototype.html", "manifest.webmanifest"):
            expected_disk_urls.add(f"/{rel}")
        else:
            expected_disk_urls.add(f"/static/{rel}")
    assert precached == expected_disk_urls


def test_t1_f3_03_service_worker_bypasses_mp4_and_http_range_requests_safely() -> None:
    res = run_node_esm(
        r"""
        const vmSw = evaluateServiceWorkerInVm();
        let installWait = null;
        vmSw.listeners.get("install")({ waitUntil(p) { installWait = p; } });
        await installWait;

        function probeFetch(request) {
          let responded = false;
          let promise = null;
          vmSw.listeners.get("fetch")({
            request,
            respondWith(p) {
              responded = true;
              promise = p;
            },
          });
          return { responded, promise };
        }

        const c1 = probeFetch({
          method: "GET",
          url: "https://stride.example/static/media/stride-overview-30s.mp4",
        });
        const c2 = probeFetch({
          method: "GET",
          url: "https://stride.example/static/media/stride-overview-30s.mp4",
          headers: { get: (k) => (k.toLowerCase() === "range" ? "bytes=0-1023" : null) },
        });
        const c3 = probeFetch({
          method: "GET",
          url: "https://stride.example/static/media/stride-overview-poster.png",
          headers: { get: (k) => (k.toLowerCase() === "range" ? "bytes=0-63" : null) },
        });

        const helpUrl = "https://stride.example/static/js/data/help_articles.js";
        vmSw.setSimulatedFetch(async () => new vmSw.FakeResponse("export const ok = 1;", { status: 200 }));
        const c4Online = probeFetch({ method: "GET", url: helpUrl });
        const onlineRes = await c4Online.promise;

        vmSw.setSimulatedFetch(async () => { throw new TypeError("Offline"); });
        const c4Offline = probeFetch({ method: "GET", url: helpUrl });
        const offlineRes = await c4Offline.promise;

        const v3Keys = Array.from(vmSw.cacheBuckets.get("stride-pwa-v3").keys());
        emitResult({
          mp4NoHeadersBypassed: !c1.responded,
          mp4RangeBypassed: !c2.responded,
          otherRangeBypassed: !c3.responded,
          jsOnlineStatus: onlineRes.status,
          jsOfflineStatus: offlineRes.status,
          jsOfflineBody: offlineRes.body,
          anyMp4Cached: v3Keys.some((k) => k.endsWith(".mp4")),
        });
        """
    )
    assert res == {
        "mp4NoHeadersBypassed": True,
        "mp4RangeBypassed": True,
        "otherRangeBypassed": True,
        "jsOnlineStatus": 200,
        "jsOfflineStatus": 200,
        "jsOfflineBody": "export const ok = 1;",
        "anyMp4Cached": False,
    }


def test_t1_f3_04_static_scan_and_design_safety_suites_pass_with_media_rules(
    anon_client: StrideE2EClient,
    node_test_runner: NodeTestRunner,
) -> None:
    csp = anon_client.get("/").headers["content-security-policy"]
    directives = parse_csp_directives(csp)
    assert "unsafe-inline" not in csp.lower()
    assert "unsafe-eval" not in csp.lower()
    for self_dir in (
        "default-src",
        "script-src",
        "style-src",
        "media-src",
        "connect-src",
        "manifest-src",
        "worker-src",
        "base-uri",
    ):
        assert directives.get(self_dir) == ["'self'"], (
            f"Expected {self_dir} == [\"'self'\"], got {directives.get(self_dir)!r}"
        )
    assert directives.get("img-src") == ["'self'", "data:"]
    assert directives.get("font-src") == ["'self'", "data:"]
    assert directives.get("object-src") == ["'none'"]
    assert directives.get("frame-ancestors") == ["'none'"]
    assert "'self'" in directives.get("form-action", [])

    scan_proc = subprocess.run(
        [
            sys.executable,
            "-B",
            "-m",
            "pytest",
            str(STRIDE_ROOT / "tests" / "test_static_scan.py"),
            "-q",
            "-p",
            "no:cacheprovider",
        ],
        cwd=str(STRIDE_ROOT),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert scan_proc.returncode == 0, (
        f"tests/test_static_scan.py failed (rc={scan_proc.returncode}):\n"
        f"STDOUT:\n{scan_proc.stdout}\nSTDERR:\n{scan_proc.stderr}"
    )
    proc = node_test_runner.run_matching("design_and_safety")
    assert proc.returncode == 0


def test_t1_f3_05_frontend_static_assets_maintain_zero_banned_sinks_and_zero_boundary_leaks() -> None:
    assert_stride_hygiene()
    for p in sorted(STATIC_DIR.rglob("*")):
        if not p.is_file() or "tests" in p.parts:
            continue
        if p.suffix in (".js", ".mjs"):
            cleaned = strip_js_comments(p.read_text(encoding="utf-8"))
            for banned in (
                "innerHTML",
                "outerHTML",
                "insertAdjacentHTML",
                "document.write",
                "window.alert(",
                "window.confirm(",
                "window.prompt(",
                "cdn.jsdelivr.net",
            ):
                assert banned not in cleaned, f"Banned token {banned!r} found in {p}"
            assert ".style." not in cleaned, f"Inline .style mutation found in {p}"
        elif p.suffix == ".html":
            html_text = p.read_text(encoding="utf-8")
            assert 'style="' not in html_text.lower(), f"Inline style attr in {p}"
            assert "cdn.jsdelivr.net" not in html_text.lower(), f"External CDN in {p}"


# ===========================================================================
# F4: Canonical `1080x1920` (`9:16`) 30s HyperFrames Composition — 5 Tests (M2)
# ===========================================================================


def test_t1_f4_01_hyperframes_root_canvas_attributes_and_clip_visibility_css() -> None:
    info = inspect_hyperframes_composition(HYPERFRAMES_HTML_PATH)
    assert HYPERFRAMES_HTML_PATH.parent == VIDEO_DIR
    assert not list(STATIC_DIR.rglob("*explainer*"))

    root = info["root_attrs"]
    assert root is not None
    assert root.get("data-composition-id") == "stride-overview-30s"
    assert root.get("data-start") == "0"
    assert root.get("data-width") == "1080"
    assert root.get("data-height") == "1920"
    sizing_css = root.get("style", "") + "\n" + info["joined_styles"]
    assert "1080px" in sizing_css and "1920px" in sizing_css
    assert "https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js" in info["external_scripts"]

    styles = info["joined_styles"]
    assert re.search(r"\.clip\s*\{[^}]*visibility\s*:\s*hidden", styles)
    for token in ("#F7F6F2", "#2F66D0", "#E09B2D", "#6C9E78", "#D15F3B", "tabular-nums"):
        assert token.lower() in info["raw_html"].lower(), f"Expected Calm Daylight token {token}"


def test_t1_f4_02_six_storyboard_scenes_numeric_timing_and_track_non_overlap() -> None:
    info = inspect_hyperframes_composition(HYPERFRAMES_HTML_PATH)
    assert info["video_clips"] == []
    clips = info["clips"]
    assert len(clips) >= 6

    by_track: dict[int, list[tuple[float, float, str]]] = {}
    scene_windows: set[tuple[float, float]] = set()
    for clip in clips:
        assert clip["data_start"] is not None and clip["data_duration"] is not None
        start = float(clip["data_start"])
        dur = float(clip["data_duration"])
        track = int(clip["data_track_index"])
        assert start >= 0.0 and dur > 0.0 and start + dur <= 30.001
        by_track.setdefault(track, []).append((start, start + dur, clip["id"]))
        scene_windows.add((round(start, 2), round(start + dur, 2)))

    for track, spans in by_track.items():
        ordered = sorted(spans, key=lambda x: x[0])
        for idx in range(1, len(ordered)):
            assert ordered[idx - 1][1] <= ordered[idx][0] + 1e-6, (
                f"Overlapping clips on track {track}: {ordered[idx - 1]} vs {ordered[idx]}"
            )

    expected_spans = {(0.0, 4.5), (4.5, 9.5), (9.5, 16.0), (16.0, 21.5), (21.5, 26.0), (26.0, 30.0)}
    assert expected_spans.issubset(scene_windows)

    txt = info["rendered_text"].lower()
    for phrase in (
        "know where your time goes",
        "two taps",
        "10:00",
        "measured results",
        "privacy",
        "stride",
    ):
        assert phrase in txt, f"Expected storyboard phrase {phrase!r} in composition"


def test_t1_f4_03_synchronous_paused_gsap_timeline_registered_and_extended_to_30s() -> None:
    info = inspect_hyperframes_composition(HYPERFRAMES_HTML_PATH)
    timeline_js = strip_js_comments(info["inline_scripts"][0])
    assert "repeat: -1" not in timeline_js and "repeat:-1" not in timeline_js
    assert "Date.now" not in timeline_js
    assert "Math.random" not in timeline_js

    vm_res = evaluate_hyperframes_timeline_in_node(HYPERFRAMES_HTML_PATH)
    assert vm_res["registeredSync"] is True
    assert vm_res["paused"] is True
    assert vm_res["playCalled"] is False
    assert vm_res["infiniteRepeat"] is False
    assert abs(float(vm_res["duration"]) - 30.0) < 1e-6


def test_t1_f4_04_verbatim_hyperframes_playback_driver_seeks_and_toggles_clips() -> None:
    info = inspect_hyperframes_composition(HYPERFRAMES_HTML_PATH)
    driver_src = info["inline_scripts"][-1]
    for marker in (
        "[data-composition-id]",
        ".clip[data-start][data-duration]",
        "performance.now()",
        "parseFloat(clip.dataset.start)",
        "parseFloat(clip.dataset.duration)",
        "clip.style.visibility",
        "timeline.seek(t)",
        "requestAnimationFrame(tick)",
    ):
        assert marker in driver_src, f"Missing playback driver marker {marker!r}"

    samples = [0.0, 2.0, 6.0, 12.0, 18.5, 23.5, 28.0]
    vm_res = evaluate_hyperframes_timeline_in_node(HYPERFRAMES_HTML_PATH, sample_times=samples)
    assert len(vm_res["seekHistory"]) == len(samples)
    for t_sec in samples:
        vis = vm_res["visibleClipsByTime"][str(t_sec)]
        assert len(vis) >= 1, f"Expected active visible clip at t={t_sec}s"


def test_t1_f4_05_video_pipeline_source_files_hygiene_and_zero_literal_file_urls() -> None:
    for p in (HYPERFRAMES_HTML_PATH, SOUNDTRACK_SCRIPT_PATH, RENDER_SCRIPT_PATH):
        assert p.is_file(), f"Missing video build pipeline file: {p}"
    assert_stride_hygiene([HYPERFRAMES_HTML_PATH, SOUNDTRACK_SCRIPT_PATH, RENDER_SCRIPT_PATH])


# ===========================================================================
# F5: Procedural 30s Soundtrack, CDP Renderer & Media Assets — 6 Tests (M2)
# ===========================================================================


def test_t1_f5_01_synthesize_soundtrack_generates_deterministic_30s_pcm_wav(
    tmp_path: Path,
) -> None:
    wav1 = run_soundtrack_synthesizer(tmp_path, "run1.wav")
    wav2 = run_soundtrack_synthesizer(tmp_path, "run2.wav")
    assert wav1.read_bytes() == wav2.read_bytes(), "Expected byte-identical deterministic WAV"

    with wave.open(str(wav1), "rb") as wf:
        nch = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        nframes = wf.getnframes()
        pcm_bytes = wf.readframes(nframes)

    assert sampwidth == 2
    assert framerate >= 22050
    duration = nframes / float(framerate)
    assert abs(duration - 30.0) <= 0.05

    total_samples = nframes * nch
    samples = struct.unpack(f"<{total_samples}h", pcm_bytes)
    peak = max(abs(s) for s in samples) / 32768.0
    assert 0.01 < peak < 0.99

    for _, start_s, end_s in EXPECTED_VIDEO_CHAPTERS:
        i0 = int(start_s * framerate) * nch
        i1 = min(total_samples, int(end_s * framerate) * nch)
        win_slice = samples[i0:i1:max(1, nch * 4)]
        rms = math.sqrt(sum(float(x) * float(x) for x in win_slice) / len(win_slice))
        assert rms > 40.0, f"Silent soundtrack window [{start_s}, {end_s}] rms={rms}"


def test_t1_f5_02_ffprobe_verifies_mp4_1080x1920_h264_yuv420p_aac_and_30s_duration() -> None:
    meta = probe_mp4_streams_and_format(MP4_PATH)
    vs = meta["video_stream"]
    aus = meta["audio_stream"]
    assert vs["codec_name"] == "h264"
    assert int(vs["width"]) == 1080
    assert int(vs["height"]) == 1920
    assert vs["pix_fmt"] == "yuv420p"
    assert aus["codec_name"] == "aac"
    assert 29.85 <= meta["duration"] <= 30.15
    assert 50_000 < meta["size_bytes"] < 5 * 1024 * 1024


def test_t1_f5_03_mp4_iso_bmff_ftyp_header_and_faststart_moov_before_mdat() -> None:
    bmff = inspect_iso_bmff_atoms(MP4_PATH)
    assert bmff["has_ftyp_header"] is True
    assert "moov" in bmff["atoms"] and "mdat" in bmff["atoms"]
    assert bmff["is_faststart"] is True
    assert bmff["moov_offset"] < bmff["mdat_offset"]


def test_t1_f5_04_poster_png_is_1080x1920_8bit_rgba_color_type_6_with_valid_crcs() -> None:
    png_info = inspect_rgba_png(POSTER_PNG_PATH, expected_size=(1080, 1920))
    assert png_info["valid"] is True, f"Poster PNG errors: {png_info['errors']}"
    assert png_info["width"] == 1080 and png_info["height"] == 1920
    assert png_info["bit_depth"] == 8 and png_info["color_type"] == 6
    assert png_info["raw_scanline_bytes"] == 1920 * (1 + 1080 * 4)
    assert png_info["distinct_sampled_colors"] >= 12


def test_t1_f5_05_webvtt_captions_cover_0_to_30s_across_all_six_scenes() -> None:
    vtt = parse_and_validate_webvtt(VTT_PATH)
    assert vtt["valid"] is True, f"WebVTT errors: {vtt['errors']}"
    assert len(vtt["cues"]) >= 6
    assert abs(vtt["cues"][0]["start_sec"] - 0.0) <= 0.05
    assert abs(vtt["cues"][-1]["end_sec"] - 30.0) <= 0.05

    sw_res = run_node_esm(
        r"""
        const vmSw = evaluateServiceWorkerInVm();
        let waitP = null;
        vmSw.listeners.get("install")({ waitUntil(p) { waitP = p; } });
        await waitP;
        emitResult({ urls: Array.from(vmSw.cacheBuckets.get("stride-pwa-v3").keys()) });
        """
    )
    urls = set(sw_res["urls"])
    assert len(urls) >= 32
    assert "/static/media/stride-overview-poster.png" in urls
    assert "/static/media/stride-overview-30s.vtt" in urls
    assert "/static/media/stride-overview-30s.mp4" not in urls


def test_t1_f5_06_http_static_serving_mp4_range_206_vtt_and_poster_mime_headers(
    anon_client: StrideE2EClient,
) -> None:
    full_mp4 = anon_client.get("/static/media/stride-overview-30s.mp4")
    assert full_mp4.status_code == 200
    assert full_mp4.headers["content-type"].lower().startswith("video/mp4")
    assert full_mp4.headers.get("accept-ranges", "").lower() == "bytes"
    assert "media-src 'self'" in full_mp4.headers.get("content-security-policy", "")

    range_mp4 = anon_client.get(
        "/static/media/stride-overview-30s.mp4",
        headers={"Range": "bytes=0-1023"},
    )
    assert range_mp4.status_code == 206
    assert range_mp4.headers.get("content-range", "").startswith("bytes 0-1023/")
    assert len(range_mp4.content) == 1024
    assert range_mp4.content[4:8] == b"ftyp"

    vtt_res = anon_client.get("/static/media/stride-overview-30s.vtt")
    assert vtt_res.status_code == 200
    assert "text/vtt" in vtt_res.headers["content-type"].lower()
    assert vtt_res.text.lstrip("\ufeff").startswith("WEBVTT")

    poster_res = anon_client.get("/static/media/stride-overview-poster.png")
    assert poster_res.status_code == 200
    assert poster_res.headers["content-type"].lower() == "image/png"
    assert poster_res.content[:8] == PNG_SIGNATURE


# ===========================================================================
# F6: Help Center View & `9:16` Video Hero Player (`views/help.js`) — 5 Tests (M3)
# ===========================================================================


def test_t1_f6_01_help_view_renders_back_button_9x16_video_hero_and_default_english_track() -> None:
    res = run_node_esm(
        r"""
        const helpMod = await import("./views/help.js");
        const doc = createTrackedMemoryDocument();
        const root = doc.createElement("div");
        doc.body.appendChild(root);
        let backClicks = 0;
        invokeRenderHelpView(helpMod, root, { onBack: () => { backClicks += 1; } }, doc);

        const backBtn = root.querySelector("#help-back-btn");
        backBtn?.click();

        const video = root.querySelector("#stride-help-video");
        const track = video?.querySelector("track");

        const vmSw = evaluateServiceWorkerInVm();
        let waitP = null;
        vmSw.listeners.get("install")({ waitUntil(p) { waitP = p; } });
        await waitP;
        const swUrls = Array.from(vmSw.cacheBuckets.get("stride-pwa-v3").keys());

        emitResult({
          hasBackBtn: Boolean(backBtn),
          backText: backBtn?.textContent?.trim() || "",
          backClicks,
          videoClass: video?.className || "",
          hasControls: Boolean(video?.hasAttribute("controls")),
          hasPlaysinline: Boolean(video?.hasAttribute("playsinline")),
          preload: video?.getAttribute("preload"),
          poster: video?.getAttribute("poster"),
          videoSrc: getVideoSource(video),
          trackKind: track?.getAttribute("kind"),
          trackSrc: track?.getAttribute("src"),
          trackSrclang: track?.getAttribute("srclang"),
          trackLabel: track?.getAttribute("label"),
          trackDefault: Boolean(track?.hasAttribute("default")),
          h1Count: root.querySelectorAll("h1").length,
          swCount: swUrls.length,
          swHasHelpJs: swUrls.includes("/static/js/views/help.js"),
        });
        """
    )
    assert res["hasBackBtn"] is True
    assert "Back" in res["backText"]
    assert res["backClicks"] == 1
    assert "help-video-player" in res["videoClass"]
    assert res["hasControls"] is True
    assert res["hasPlaysinline"] is True
    assert res["preload"] == "metadata"
    assert res["poster"] == "/static/media/stride-overview-poster.png"
    assert res["videoSrc"] == "/static/media/stride-overview-30s.mp4"
    assert res["trackKind"] == "captions"
    assert res["trackSrc"] == "/static/media/stride-overview-30s.vtt"
    assert res["trackSrclang"] == "en"
    assert res["trackLabel"] == "English"
    assert res["trackDefault"] is True
    assert res["h1Count"] == 0
    assert res["swHasHelpJs"] is True
    assert res["swCount"] == 33


def test_t1_f6_02_six_video_chapter_chips_seek_current_time_and_guard_play() -> None:
    res = run_node_esm(
        r"""
        const helpMod = await import("./views/help.js");
        const doc = createTrackedMemoryDocument();
        const root = doc.createElement("div");
        doc.body.appendChild(root);
        invokeRenderHelpView(helpMod, root, {}, doc);

        const video = root.querySelector("#stride-help-video");
        const chips = root.querySelectorAll(".help-chapter-chip");
        const chipAttrs = chips.map((c) => c.getAttribute("data-chapter-seconds"));
        const chipTexts = chips.map((c) => c.textContent);

        const seeksWithoutPlay = [];
        for (const chip of chips) {
          chip.click();
          seeksWithoutPlay.push(Number(video.currentTime));
        }

        let playCount = 0;
        video.play = () => {
          playCount += 1;
          return Promise.resolve();
        };
        const seeksWithPlay = [];
        for (const chip of chips) {
          chip.click();
          seeksWithPlay.push(Number(video.currentTime));
        }

        emitResult({ chipAttrs, chipTexts, seeksWithoutPlay, seeksWithPlay, playCount });
        """
    )
    assert res["chipAttrs"] == ["0", "4.5", "9.5", "16", "21.5", "26"]
    for idx, (label, _, _) in enumerate(EXPECTED_VIDEO_CHAPTERS):
        assert label in res["chipTexts"][idx]
    assert res["seeksWithoutPlay"] == [0.0, 4.5, 9.5, 16.0, 21.5, 26.0]
    assert res["seeksWithPlay"] == [0.0, 4.5, 9.5, 16.0, 21.5, 26.0]
    assert res["playCount"] == 6


def test_t1_f6_03_eight_collapsible_details_articles_render_why_steps_and_formula_boxes() -> None:
    res = run_node_esm(
        r"""
        const { HELP_ARTICLES } = await import("./data/help_articles.js");
        const helpMod = await import("./views/help.js");
        const doc = createTrackedMemoryDocument();
        const root = doc.createElement("div");
        doc.body.appendChild(root);
        invokeRenderHelpView(helpMod, root, {}, doc);

        const articlesByDomId = new Map(
          HELP_ARTICLES.map((art) => [`help-article-${art.id}`, art])
        );
        const detailsList = root.querySelectorAll("details");
        const detailMeta = detailsList.map((d) => {
          const art = articlesByDomId.get(d.id);
          const olEl = d.querySelector("ol");
          return {
            id: d.id,
            hasSummary: Boolean(d.querySelector("summary")?.textContent?.trim()),
            hasOl: Boolean(olEl),
            stepCount: olEl ? olEl.querySelectorAll("li").length : 0,
            hasWhyItMatters: Boolean(art && d.textContent.includes(art.whyItMatters)),
            hasFormulaOrExample: Boolean(art && d.textContent.includes(art.formulaOrExample)),
            text: d.textContent,
          };
        });

        const allIds = root.querySelectorAll("[id]").map((n) => n.id);
        const searchInput =
          root.querySelector("#help-search-input") || root.querySelectorAll("input")[0];
        const matchingLabel = searchInput?.id
          ? root.querySelector(`[for="${searchInput.id}"]`)
          : null;

        emitResult({
          detailMeta,
          totalIdNodes: allIds.length,
          uniqueIdCount: new Set(allIds).size,
          hasSearchAccessibleName: Boolean(
            searchInput?.getAttribute("aria-label") || matchingLabel?.textContent?.trim()
          ),
        });
        """
    )
    expected_dom_ids = [f"help-article-{aid}" for aid in EXPECTED_ARTICLE_IDS]
    assert [d["id"] for d in res["detailMeta"]] == expected_dom_ids
    for d in res["detailMeta"]:
        assert d["hasSummary"] is True, f"Missing <summary> in {d['id']}"
        assert d["hasOl"] is True, f"Expected numbered <ol> step list in {d['id']}"
        assert d["stepCount"] >= 2, f"Expected >= 2 <li> steps inside <ol> in {d['id']}"
        assert d["hasWhyItMatters"] is True, f"Missing whyItMatters copy in {d['id']}"
        assert d["hasFormulaOrExample"] is True, f"Missing formulaOrExample copy in {d['id']}"
        assert len(d["text"]) >= 60
    assert res["totalIdNodes"] == res["uniqueIdCount"]
    assert res["hasSearchAccessibleName"] is True


def test_t1_f6_04_instant_keyword_search_category_filter_chips_and_empty_state_reset() -> None:
    res = run_node_esm(
        r"""
        const { HELP_CATEGORIES } = await import("./data/help_articles.js");
        const helpMod = await import("./views/help.js");
        const doc = createTrackedMemoryDocument();
        const root = doc.createElement("div");
        doc.body.appendChild(root);
        invokeRenderHelpView(helpMod, root, {}, doc);

        const searchInput =
          root.querySelector("#help-search-input") || root.querySelectorAll("input")[0];
        searchInput.value = "10-minute";
        searchInput.dispatchEvent({ type: "input" });
        const afterTimerQuery = getVisibleDetails(root).map((d) => d.id);

        searchInput.value = "zzzz-nomatch-999";
        searchInput.dispatchEvent({ type: "input" });
        const afterNoMatch = getVisibleDetails(root).length;
        const resetBtn = root
          .querySelectorAll("button")
          .find((b) => /clear|reset|show all/i.test(b.textContent) && !isElementHidden(b));
        resetBtn?.click();
        const afterResetCount = getVisibleDetails(root).length;
        const inputAfterReset = searchInput.value;

        const targetCat = HELP_CATEGORIES.find((c) => c.id !== "all");
        const catBtn =
          root.querySelector(`[data-help-category="${targetCat.id}"]`) ||
          root.querySelectorAll("button").find((b) => b.textContent.trim() === targetCat.label);
        catBtn?.click();
        const afterCatCount = getVisibleDetails(root).length;

        const allBtn =
          root.querySelector('[data-help-category="all"]') ||
          root.querySelectorAll("button").find((b) => b.textContent.trim() === "All guides");
        allBtn?.click();
        const afterAllCount = getVisibleDetails(root).length;

        emitResult({
          afterTimerQuery,
          afterNoMatch,
          hadResetBtn: Boolean(resetBtn),
          afterResetCount,
          inputAfterReset,
          afterCatCount,
          afterAllCount,
        });
        """
    )
    assert "help-article-hard-task-and-reasons" in res["afterTimerQuery"]
    assert len(res["afterTimerQuery"]) < 9
    assert res["afterNoMatch"] == 0
    assert res["hadResetBtn"] is True
    assert res["afterResetCount"] == 9
    assert res["inputAfterReset"] == ""
    assert 1 <= res["afterCatCount"] < 9
    assert res["afterAllCount"] == 9


def test_t1_f6_05_deep_link_article_id_auto_expands_target_details_and_375px_css_layout() -> None:
    base_css = (CSS_DIR / "base.css").read_text(encoding="utf-8")
    views_css = (CSS_DIR / "views.css").read_text(encoding="utf-8")
    components_css = (CSS_DIR / "components.css").read_text(encoding="utf-8")
    assert re.search(r"overflow-x\s*:\s*clip", base_css)

    combined_help_css = views_css + "\n" + components_css
    assert re.search(r"aspect-ratio\s*:\s*9\s*/\s*16", combined_help_css)
    assert "max-height" in combined_help_css or "max-width" in combined_help_css

    def _find_base_mobile_help_width_violations(css_text: str) -> list[str]:
        cleaned = re.sub(r"/\*.*?\*/", "", css_text, flags=re.DOTALL)
        violations: list[str] = []

        def _walk_blocks(chunk: str) -> None:
            pos = 0
            total = len(chunk)
            while pos < total:
                b_open = chunk.find("{", pos)
                if b_open == -1:
                    break
                selector = chunk[pos:b_open].strip()
                depth = 1
                cur = b_open + 1
                while cur < total and depth > 0:
                    if chunk[cur] == "{":
                        depth += 1
                    elif chunk[cur] == "}":
                        depth -= 1
                    cur += 1
                body = chunk[b_open + 1 : cur - 1]
                pos = cur
                sel_low = selector.lower()
                if sel_low.startswith("@media"):
                    if not re.search(r"min-width\s*:", sel_low):
                        _walk_blocks(body)
                    continue
                if sel_low.startswith("@"):
                    continue
                if ".help-" in selector:
                    for decl in body.split(";"):
                        m = re.match(
                            r"^\s*(width|min-width)\s*:\s*(\d+(?:\.\d+)?)px(?:\s*!important)?\s*$",
                            decl,
                            re.IGNORECASE,
                        )
                        if m and float(m.group(2)) > 351.0:
                            violations.append(f"{selector}: {decl.strip()}")

        _walk_blocks(cleaned)
        return violations

    assert _find_base_mobile_help_width_violations(views_css) == []
    assert _find_base_mobile_help_width_violations(components_css) == []

    res = run_node_esm(
        r"""
        const helpMod = await import("./views/help.js");
        const doc = createTrackedMemoryDocument();
        const checks = [];
        for (const targetId of PAYLOAD.articleIds) {
          const root = doc.createElement("div");
          invokeRenderHelpView(helpMod, root, { articleId: targetId }, doc);
          const targetEl = root.querySelector(`#help-article-${targetId}`);
          checks.push(Boolean(targetEl && targetEl.open === true && targetEl.hasAttribute("open")));
        }
        emitResult({ allExpanded: checks.every(Boolean), count: checks.length });
        """,
        payload={"articleIds": list(EXPECTED_ARTICLE_IDS)},
    )
    assert res == {"allExpanded": True, "count": 9}


# ===========================================================================
# F7: Top-Bar `?` Entry, `Me` Launcher Card & Non-Tab `"help"` Routing — 5 Tests (M3)
# ===========================================================================


def test_t1_f7_01_index_and_prototype_shells_mount_topbar_help_button_preserving_html_invariants(
    anon_client: StrideE2EClient,
) -> None:
    index_res = anon_client.get("/")
    proto_res = anon_client.get("/prototype.html")
    assert index_res.status_code == 200 and proto_res.status_code == 200

    idx_parser = _ShellHtmlInspector()
    idx_parser.feed(index_res.text)
    proto_parser = _ShellHtmlInspector()
    proto_parser.feed(proto_res.text)

    for label, p in (("index.html", idx_parser), ("prototype.html", proto_parser)):
        assert p.topbar_attrs is not None, f"Missing #app-topbar in {label}"
        assert p.help_btn_attrs is not None, f"Missing #help-open-btn in {label}"
        assert p.help_btn_in_topbar is True, f"#help-open-btn must sit inside #app-topbar in {label}"
        assert p.help_btn_attrs.get("type") == "button"
        assert "icon-pill-btn" in p.help_btn_attrs.get("class", "")
        assert p.help_btn_attrs.get("aria-label") == "Open Help and 30-second video guide"
        assert p.h1_count == 1
        assert p.inline_style_attrs == 0
        assert p.inline_event_attrs == 0
        assert p.inline_script_blocks == 0
        assert p.style_tags == 0

    assert len(proto_parser.non_fragment_links) == 7
    assert len(set(proto_parser.non_fragment_links)) == 7


def test_t1_f7_02_store_and_router_keep_five_tabs_while_routing_help_and_previous_tab() -> None:
    res = run_node_esm(
        r"""
        const { createStore } = await import("./store.js");
        const { TAB_IDS, createRouter, syncShellChrome } = await import("./router.js");
        const doc = hydrateHtmlShell("../index.html");
        const store = createStore({ authenticated: true, user: { name: "Ana" } });

        const init = store.getState();
        const router = createRouter({
          store,
          doc,
          renderTab: async () => {
            syncShellChrome(store.getState(), {}, doc);
          },
        });

        await router.navigate("plan");
        const afterPlan = { ...store.getState() };

        await router.navigate("help", { articleId: "master-plan-and-capacity" });
        const afterHelp = { ...store.getState() };
        const headingOnHelp = doc.getElementById("app-page-title").textContent;
        const activeNavCountOnHelp = doc
          .getElementById("primary-nav")
          .querySelectorAll("[data-tab]")
          .filter((b) => b.getAttribute("aria-current") === "page").length;

        await router.navigate("invalid_xyz");
        const afterInvalid = store.getState().activeTab;

        emitResult({
          tabIds: TAB_IDS,
          initPrev: init.previousTab,
          initArt: init.activeHelpArticleId,
          afterPlanTab: afterPlan.activeTab,
          afterHelpTab: afterHelp.activeTab,
          afterHelpPrev: afterHelp.previousTab,
          afterHelpArt: afterHelp.activeHelpArticleId,
          headingOnHelp,
          activeNavCountOnHelp,
          afterInvalid,
        });
        """
    )
    assert res["tabIds"] == ["today", "plan", "goals", "family", "me"]
    assert res["initPrev"] == "today"
    assert res["initArt"] is None
    assert res["afterPlanTab"] == "plan"
    assert res["afterHelpTab"] == "help"
    assert res["afterHelpPrev"] == "plan"
    assert res["afterHelpArt"] == "master-plan-and-capacity"
    assert res["headingOnHelp"] == "Help & 30s Video Guide"
    assert res["activeNavCountOnHelp"] == 0
    assert res["afterInvalid"] == "today"


def test_t1_f7_03_me_view_renders_form_free_help_launcher_card_opening_help_center(
    auth_client: StrideE2EClient,
) -> None:
    me_payload = auth_client.get("/api/me").json()
    res = run_node_esm(
        r"""
        const { renderMeView } = await import("./views/me.js");
        const doc = createTrackedMemoryDocument();
        const root = doc.createElement("div");
        doc.body.appendChild(root);
        const helpCalls = [];
        const onOpenHelp = (arg = null) => helpCalls.push(arg ?? null);

        renderMeView(root, {
          data: PAYLOAD.me,
          onOpenHelp,
          actions: {
            onOpenHelp,
            onSaveSettings() {},
            onEnablePush() {},
            onSaveCategory() {},
            onExportData() {},
            onLogout() {},
            onPromptDeleteAccount() {},
          },
          doc,
        });

        const btn = root.querySelector("#me-open-help-btn");
        btn?.click();
        const forms = root.querySelectorAll("form");
        emitResult({
          hasBtn: Boolean(btn),
          formCount: forms.length,
          form0HasActiveStart: Boolean(forms[0]?.querySelector("#me-active-start")),
          form1HasCatName: Boolean(forms[1]?.querySelector("#me-category-name")),
          helpCalls,
        });
        """,
        payload={"me": me_payload},
    )
    assert res["hasBtn"] is True
    assert res["formCount"] == 2
    assert res["form0HasActiveStart"] is True
    assert res["form1HasCatName"] is True
    assert res["helpCalls"] == [None]


def test_t1_f7_04_live_pwa_main_js_topbar_and_me_card_navigate_to_help_and_back_to_prior_tab(
    auth_client: StrideE2EClient,
) -> None:
    snapshot = capture_live_api_snapshot(auth_client)
    res = run_node_esm(
        r"""
        const { bootStrideApp } = await import("./main.js");
        const doc = hydrateHtmlShell("../index.html");
        const win = createMockWindow();
        installApiSnapshotFetch(PAYLOAD);
        await bootStrideApp(doc, win);
        await flushAsync();

        doc.getElementById("nav-tab-goals").click();
        await flushAsync();
        doc.getElementById("help-open-btn").click();
        await flushAsync();
        const helpTitleA = doc.getElementById("app-page-title").textContent;
        const hasVideoA = Boolean(doc.getElementById("stride-help-video"));
        const navActiveA = doc
          .getElementById("primary-nav")
          .querySelectorAll("[data-tab]")
          .filter((b) => b.getAttribute("aria-current") === "page").length;
        doc.getElementById("help-back-btn").click();
        await flushAsync();
        const backToGoals =
          doc.getElementById("nav-tab-goals").getAttribute("aria-current") === "page";

        doc.getElementById("nav-tab-me").click();
        await flushAsync();
        doc.getElementById("me-open-help-btn").click();
        await flushAsync();
        const helpTitleB = doc.getElementById("app-page-title").textContent;
        doc.getElementById("help-back-btn").click();
        await flushAsync();
        const backToMe =
          doc.getElementById("nav-tab-me").getAttribute("aria-current") === "page";

        emitResult({ helpTitleA, hasVideoA, navActiveA, backToGoals, helpTitleB, backToMe });
        """,
        payload=snapshot,
    )
    assert res == {
        "helpTitleA": "Help & 30s Video Guide",
        "hasVideoA": True,
        "navActiveA": 0,
        "backToGoals": True,
        "helpTitleB": "Help & 30s Video Guide",
        "backToMe": True,
    }


def test_t1_f7_05_prototype_shell_topbar_and_me_card_navigate_to_help_and_back_offline() -> None:
    res = run_node_esm(
        r"""
        const { bootPrototype } = await import("./prototype.js");
        globalThis.fetch = () => {
          throw new Error("prototype.html must execute strictly offline with zero network calls");
        };
        const doc = hydrateHtmlShell("../prototype.html");
        const win = createMockWindow();
        bootPrototype(doc, win);

        doc.querySelector('[data-tab="family"]').click();
        doc.getElementById("help-open-btn").click();
        const titleA = doc.getElementById("page-heading").textContent;
        const helpPanelEl = doc.getElementById("panel-help");
        const helpVideoEl = doc.getElementById("stride-help-video");
        const helpBackEl = doc.getElementById("help-back-btn");
        const panelHelpVis =
          Boolean(helpVideoEl && !isElementHidden(helpVideoEl)) &&
          Boolean(helpBackEl && !isElementHidden(helpBackEl)) &&
          (!helpPanelEl || !isElementHidden(helpPanelEl));
        const familyHiddenOnHelp = isElementHidden(doc.getElementById("panel-family"));
        const detailsCount = getVisibleDetails(helpPanelEl || doc.body).filter((d) =>
          String(d.id || "").startsWith("help-article-")
        ).length;
        helpBackEl.click();
        const backFamilyVis =
          !isElementHidden(doc.getElementById("panel-family")) &&
          isElementHidden(doc.getElementById("stride-help-video"));

        doc.querySelector('[data-tab="me"]').click();
        doc.getElementById("me-open-help-btn").click();
        const titleB = doc.getElementById("page-heading").textContent;
        doc.getElementById("help-back-btn").click();
        const backMeVis = !isElementHidden(doc.getElementById("panel-me"));

        // Minimal synthetic DOM without #panel-help
        const minDoc = createTrackedMemoryDocument();
        const main = el("main", { id: "main-content" }, [
          el("h1", { id: "page-heading" }, [], minDoc),
          el("section", { id: "panel-today" }, [], minDoc),
          el("section", { id: "panel-plan", hidden: true }, [], minDoc),
          el("section", { id: "panel-goals", hidden: true }, [], minDoc),
          el("section", { id: "panel-family", hidden: true }, [], minDoc),
          el("section", { id: "panel-me", hidden: true }, [], minDoc),
        ], minDoc);
        minDoc.body.appendChild(main);
        bootPrototype(minDoc, win);

        emitResult({
          titleA,
          panelHelpVis,
          familyHiddenOnHelp,
          detailsCount,
          backFamilyVis,
          titleB,
          backMeVis,
          minBooted: minDoc.documentElement.getAttribute("data-proto-booted") === "true",
        });
        """
    )
    assert res == {
        "titleA": "Help & 30s Video Guide",
        "panelHelpVis": True,
        "familyHiddenOnHelp": True,
        "detailsCount": 9,
        "backFamilyVis": True,
        "titleB": "Help & 30s Video Guide",
        "backMeVis": True,
        "minBooted": True,
    }


# ===========================================================================
# F8: Restrained 12 `?` Topics (`13` Mounts), `README.md`, Licensing & Demo Boundary — 6 Tests (M3)
# ===========================================================================


def _seed_all_ten_tooltip_mechanics(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    """Seeds a duration activity, daily hard task, regular task, goal+metric, and household+request."""
    cats = auth_client.category_map()
    work_id = cats["Core work"]["category_id"]
    today_date = auth_client.get("/api/today").json()["local_date"]

    act_res = auth_client.post(
        "/api/plan/activities",
        json={"title": "Gym", "category_id": work_id, "kind": "duration", "daily_target": 60},
    )
    assert act_res.status_code == 200, act_res.text
    act_id = act_res.json()["activity"]["activity_id"]

    hard_res = auth_client.post(
        "/api/tasks",
        json={
            "title": "Finish Q4 report",
            "category_id": work_id,
            "planned_date": today_date,
            "is_hard_task": True,
        },
    )
    assert hard_res.status_code == 200, hard_res.text

    reg_res = auth_client.post(
        "/api/tasks",
        json={"title": "Book dentist", "category_id": work_id, "planned_date": today_date},
    )
    assert reg_res.status_code == 200, reg_res.text

    goal_res = auth_client.post(
        "/api/goals",
        json={
            "title": "Strong & Energized",
            "why": "Sustained vitality",
            "target_date": "2027-03-01",
            "linked_activity_ids": [act_id],
        },
    )
    assert goal_res.status_code == 200, goal_res.text
    goal_id = goal_res.json()["goal"]["goal_id"]

    metric_res = auth_client.post(
        f"/api/goals/{goal_id}/metrics",
        json={
            "name": "Weight",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 74.0,
            "target": 68.0,
            "cadence": "weekly",
        },
    )
    assert metric_res.status_code == 200, metric_res.text

    eri = e2e_harness.onboard_household_member(
        auth_client,
        email="eri@example.com",
        name="Eri",
    )
    ana_uid = auth_client.user["user_id"]  # type: ignore[index]
    req_res = eri.post(
        "/api/family/requests",
        json={
            "recipient_user_id": ana_uid,
            "title": "Pick up groceries",
            "estimated_minutes": 20,
            "suggested_date": today_date,
        },
    )
    assert req_res.status_code == 200, req_res.text


def test_t1_f8_01_today_and_quick_log_sheet_mount_exact_four_mechanics_with_unique_ids(
    auth_client: StrideE2EClient,
) -> None:
    cats = auth_client.category_map()
    work_id = cats["Core work"]["category_id"]
    auth_client.post(
        "/api/plan/activities",
        json={"title": "Deep work", "category_id": work_id, "kind": "duration", "daily_target": 60},
    )
    today_no_hard = auth_client.get("/api/today").json()

    auth_client.post(
        "/api/tasks",
        json={
            "title": "Hard tax filing",
            "category_id": work_id,
            "planned_date": today_no_hard["local_date"],
            "is_hard_task": True,
        },
    )
    today_with_hard = auth_client.get("/api/today").json()

    res = run_node_esm(
        r"""
        const { renderTodayView } = await import("./views/today.js");
        const { openQuickLogSheet } = await import("./ui/sheet.js");
        const doc = createTrackedMemoryDocument();
        const todayRoot = el("div", { id: "today-root" }, [], doc);
        const sheetDialog = el("dialog", { id: "quick-log-sheet" }, [], doc);
        doc.body.appendChild(todayRoot);
        doc.body.appendChild(sheetDialog);

        renderTodayView(todayRoot, { data: PAYLOAD.noHard, actions: {}, doc });
        const topicsNoHard = todayRoot
          .querySelectorAll(".help-tip-anchor")
          .map((n) => n.getAttribute("data-help-topic"))
          .sort();

        renderTodayView(todayRoot, { data: PAYLOAD.withHard, actions: {}, doc });
        openQuickLogSheet(
          {
            activities: PAYLOAD.withHard.activities,
            categories: PAYLOAD.categories,
            localDate: PAYLOAD.withHard.local_date,
          },
          doc
        );
        const topicsWithHard = todayRoot
          .querySelectorAll(".help-tip-anchor")
          .map((n) => n.getAttribute("data-help-topic"))
          .sort();
        const sheetTopics = sheetDialog
          .querySelectorAll(".help-tip-anchor")
          .map((n) => n.getAttribute("data-help-topic"));

        const summaryBtns = doc
          .querySelectorAll("summary")
          .reduce((acc, s) => acc + s.querySelectorAll("button").length, 0);
        const allIds = doc.querySelectorAll("[id]").map((n) => n.id);

        emitResult({
          topicsNoHard,
          topicsWithHard,
          sheetTopics,
          summaryBtns,
          totalIds: allIds.length,
          uniqueIds: new Set(allIds).size,
        });
        """,
        payload={
            "noHard": today_no_hard,
            "withHard": today_with_hard,
            "categories": list(cats.values()),
        },
    )
    expected_today = ["discipline-score", "hard-task-timer", "pace-and-catch-up", "quick-logging"]
    assert res["topicsNoHard"] == expected_today
    assert res["topicsWithHard"] == expected_today
    assert res["sheetTopics"] == ["quick-logging"]
    assert res["summaryBtns"] == 0
    assert res["totalIds"] == res["uniqueIds"]


def test_t1_f8_02_plan_goals_family_and_me_mount_exact_six_remaining_mechanics(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    goals_empty = auth_client.get("/api/goals").json()
    fam_empty = auth_client.get("/api/family").json()

    today_date = auth_client.get("/api/today").json()["local_date"]
    goal_res = auth_client.post(
        "/api/goals",
        json={"title": "Strength", "why": "Health", "target_date": "2027-03-01"},
    )
    assert goal_res.status_code == 200, goal_res.text
    goal_id = goal_res.json()["goal"]["goal_id"]
    metric_res = auth_client.post(
        f"/api/goals/{goal_id}/metrics",
        json={
            "name": "Weight",
            "unit": "kg",
            "direction": "decrease",
            "baseline": 74.0,
            "target": 68.0,
            "cadence": "weekly",
        },
    )
    assert metric_res.status_code == 200, metric_res.text

    eri = e2e_harness.onboard_household_member(auth_client, email="eri@example.com", name="Eri")
    ana_uid = auth_client.user["user_id"]  # type: ignore[index]
    req_res = eri.post(
        "/api/family/requests",
        json={
            "recipient_user_id": ana_uid,
            "title": "Pick up groceries",
            "estimated_minutes": 20,
            "suggested_date": today_date,
        },
    )
    assert req_res.status_code == 200, req_res.text

    plan_pop = auth_client.get("/api/plan?period=today").json()
    goals_pop = auth_client.get("/api/goals").json()
    fam_pop = auth_client.get("/api/family").json()
    me_pop = auth_client.get("/api/me").json()

    res = run_node_esm(
        r"""
        const { renderPlanView } = await import("./views/plan.js");
        const { renderGoalsView } = await import("./views/goals.js");
        const { renderFamilyView } = await import("./views/family.js");
        const { renderMeView } = await import("./views/me.js");
        const doc = createTrackedMemoryDocument();

        function topicsIn(renderFn, data, state = {}) {
          const box = doc.createElement("div");
          renderFn(box, { data, state, actions: {}, doc });
          return box
            .querySelectorAll(".help-tip-anchor")
            .map((n) => n.getAttribute("data-help-topic"))
            .sort();
        }

        emitResult({
          plan: topicsIn(renderPlanView, PAYLOAD.planPop),
          goalsEmpty: topicsIn(renderGoalsView, PAYLOAD.goalsEmpty),
          goalsPop: topicsIn(renderGoalsView, PAYLOAD.goalsPop),
          famEmpty: topicsIn(renderFamilyView, PAYLOAD.famEmpty),
          famPop: topicsIn(renderFamilyView, PAYLOAD.famPop, { meData: PAYLOAD.mePop }),
          me: topicsIn(renderMeView, PAYLOAD.mePop),
        });
        """,
        payload={
            "planPop": plan_pop,
            "goalsEmpty": goals_empty,
            "goalsPop": goals_pop,
            "famEmpty": fam_empty,
            "famPop": fam_pop,
            "mePop": me_pop,
        },
    )
    assert res["plan"] == [
        "capacity-strip",
        "cue-stack-and-swap",
        "master-time-budget",
        "sunday-weekly-review",
    ]
    assert res["goalsEmpty"] == ["identity-and-plateau", "outcome-metrics"]
    assert res["goalsPop"] == ["identity-and-plateau", "outcome-metrics"]
    assert res["famEmpty"] == ["task-requests"]
    assert res["famPop"] == ["task-requests"]
    assert res["me"] == ["points-freezes-sharing"]


def test_t1_f8_03_zero_help_tooltips_on_obvious_controls_navigation_or_theme_switches(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    _seed_all_ten_tooltip_mechanics(e2e_harness, auth_client)
    snapshot = capture_live_api_snapshot(auth_client)

    res = run_node_esm(
        r"""
        const { renderTodayView } = await import("./views/today.js");
        const { renderPlanView } = await import("./views/plan.js");
        const { renderGoalsView } = await import("./views/goals.js");
        const { renderFamilyView } = await import("./views/family.js");
        const { renderMeView } = await import("./views/me.js");
        const { openQuickLogSheet } = await import("./ui/sheet.js");

        const doc = hydrateHtmlShell("../index.html");
        const cToday = doc.createElement("section");
        const cPlan = doc.createElement("section");
        const cGoals = doc.createElement("section");
        const cFamily = doc.createElement("section");
        const cMe = doc.createElement("section");
        for (const c of [cToday, cPlan, cGoals, cFamily, cMe]) doc.body.appendChild(c);

        const sharedState = { meData: PAYLOAD.me, todayData: PAYLOAD.today };
        renderTodayView(cToday, { data: PAYLOAD.today, state: sharedState, actions: {}, doc });
        renderPlanView(cPlan, { data: PAYLOAD.plan, state: sharedState, actions: {}, doc });
        renderGoalsView(cGoals, { data: PAYLOAD.goals, state: sharedState, actions: {}, doc });
        renderFamilyView(cFamily, { data: PAYLOAD.family, state: sharedState, actions: {}, doc });
        renderMeView(cMe, { data: PAYLOAD.me, state: sharedState, actions: {}, doc });
        openQuickLogSheet(
          {
            activities: PAYLOAD.today.activities,
            categories: PAYLOAD.me.categories,
            localDate: PAYLOAD.today.local_date,
          },
          doc
        );

        const allAnchors = doc.querySelectorAll(".help-tip-anchor");
        const uniqueTopics = new Set(allAnchors.map((a) => a.getAttribute("data-help-topic")));
        const navTips = doc.getElementById("primary-nav").querySelectorAll(".help-tip-btn").length;
        const topbarTips = doc.getElementById("app-topbar").querySelectorAll(".help-tip-btn").length;
        const pillRowTips = doc
          .querySelectorAll(".pill-row")
          .reduce((acc, r) => acc + r.querySelectorAll(".help-tip-btn").length, 0);
        const taskRowTips = doc
          .querySelectorAll(".task-row")
          .reduce((acc, r) => acc + r.querySelectorAll(".help-tip-btn").length, 0);

        emitResult({
          totalMounts: allAnchors.length,
          uniqueTopicCount: uniqueTopics.size,
          navTips,
          topbarTips,
          pillRowTips,
          taskRowTips,
        });
        """,
        payload=snapshot,
    )
    assert res == {
        "totalMounts": 13,
        "uniqueTopicCount": 12,
        "navTips": 0,
        "topbarTips": 0,
        "pillRowTips": 0,
        "taskRowTips": 0,
    }


def test_t1_f8_04_end_to_end_deep_link_from_all_ten_contextual_tooltips_into_expanded_help_articles(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    _seed_all_ten_tooltip_mechanics(e2e_harness, auth_client)
    snapshot = capture_live_api_snapshot(auth_client)
    res = run_node_esm(
        r"""
        const { bootStrideApp } = await import("./main.js");
        const doc = hydrateHtmlShell("../index.html");
        const win = createMockWindow();
        installApiSnapshotFetch(PAYLOAD.snapshot);
        await bootStrideApp(doc, win);
        await flushAsync();

        const planSteps = [
          { tab: "today", inSheet: false, topic: "discipline-score" },
          { tab: "today", inSheet: false, topic: "pace-and-catch-up" },
          { tab: "today", inSheet: false, topic: "hard-task-timer" },
          { tab: "today", inSheet: false, topic: "quick-logging" },
          { tab: "today", inSheet: true, topic: "quick-logging" },
          { tab: "plan", inSheet: false, topic: "capacity-strip" },
          { tab: "plan", inSheet: false, topic: "cue-stack-and-swap" },
          { tab: "plan", inSheet: false, topic: "master-time-budget" },
          { tab: "plan", inSheet: false, topic: "sunday-weekly-review" },
          { tab: "goals", inSheet: false, topic: "outcome-metrics" },
          { tab: "goals", inSheet: false, topic: "identity-and-plateau" },
          { tab: "family", inSheet: false, topic: "task-requests" },
          { tab: "me", inSheet: false, topic: "points-freezes-sharing" },
        ];

        const results = [];
        for (const step of planSteps) {
          doc.getElementById(`nav-tab-${step.tab}`).click();
          await flushAsync();

          let scope = doc.getElementById("view-root");
          if (step.inSheet) {
            doc.getElementById("open-log-sheet-btn").click();
            await flushAsync();
            scope = doc.getElementById("quick-log-sheet");
          }

          const trigger = scope.querySelector(`[data-help-trigger="${step.topic}"]`);
          trigger.click();
          const expectedArt = PAYLOAD.tooltipMap[step.topic];
          const popId = trigger.getAttribute("aria-controls");
          const popEl = (popId && doc.getElementById(popId)) || scope;
          const link = popEl.querySelector(`[data-help-article-link="${expectedArt}"]`);
          link.click();
          await flushAsync();

          const sheetClosed = !doc.getElementById("quick-log-sheet").open;
          const onHelpTitle =
            doc.getElementById("app-page-title").textContent === "Help & 30s Video Guide";
          const detailsEl = doc.getElementById(`help-article-${expectedArt}`);
          const articleExpanded = Boolean(
            detailsEl && detailsEl.open === true && detailsEl.hasAttribute("open")
          );

          doc.getElementById("help-back-btn").click();
          await flushAsync();
          const returnedToTab =
            doc.getElementById(`nav-tab-${step.tab}`).getAttribute("aria-current") === "page";

          results.push({
            topic: step.topic,
            inSheet: step.inSheet,
            sheetClosed,
            onHelpTitle,
            articleExpanded,
            returnedToTab,
          });
        }
        emitResult({ results });
        """,
        payload={"snapshot": snapshot, "tooltipMap": EXPECTED_TOOLTIP_MAP},
    )
    assert len(res["results"]) == 13
    for item in res["results"]:
        assert item["sheetClosed"] is True, f"Sheet remained open for {item}"
        assert item["onHelpTitle"] is True, f"Did not navigate to Help for {item}"
        assert item["articleExpanded"] is True, f"Target article not expanded for {item}"
        assert item["returnedToTab"] is True, f"Did not return to prior tab for {item}"


def test_t1_f8_05_stride_readme_documents_help_center_tooltips_media_src_csp_and_hyperframes_build() -> None:
    readme_path = STRIDE_ROOT / "README.md"
    assert readme_path.is_file()
    text = readme_path.read_text(encoding="utf-8")
    lower = text.lower()
    assert "help" in lower and ("30s" in lower or "video" in lower)
    assert "tooltip" in lower or "popover" in lower
    assert "render_hyperframes.mjs" in text and "stride_explainer_30s.html" in text
    assert "stride-overview-30s.mp4" in text
    assert "media-src 'self'" in text
    for needle in FORBIDDEN_BOUNDARY_NEEDLES:
        hay = lower if "@" in needle else text
        assert needle not in hay, f"Forbidden boundary token in {readme_path}"
    for private_prefix in (".gemini/", ".agents/", "_agents/", "AGENTS.md", "GEMINI.md"):
        assert f"]({private_prefix}" not in text


def test_t1_f8_06_full_node_suite_apache_headers_and_untouched_demo_regression(
    node_test_runner: NodeTestRunner,
) -> None:
    all_proc = node_test_runner.run_all()
    assert all_proc.returncode == 0
    pass_counts = [
        int(m.group(1))
        for m in re.finditer(r"(?:ℹ|#)\s*pass\s+(\d+)", all_proc.stdout)
    ]
    assert pass_counts and pass_counts[-1] >= 68, (
        f"Expected >= 68 passed Node tests (> 60 baseline), got:\n{all_proc.stdout}"
    )
    help_proc = node_test_runner.run_matching("help_and_tooltips")
    assert help_proc.returncode == 0
    assert_stride_hygiene()
    assert_demo_directory_untouched()
