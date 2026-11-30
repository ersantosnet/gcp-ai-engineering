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
"""Tier 1 opaque-box happy-path feature coverage suite (31 tests across F1-F3 & F6-F8)."""

from __future__ import annotations

import re
import subprocess
import sys
from html.parser import HTMLParser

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
    EXPECTED_HELP_CATEGORIES,
    EXPECTED_SW_CACHE_NAME,
    EXPECTED_SW_PRECACHE_COUNT,
    EXPECTED_TOOLTIP_MAP,
    FORBIDDEN_BOUNDARY_NEEDLES,
    JS_DIR,
    STATIC_DIR,
    assert_demo_directory_untouched,
    assert_stride_hygiene,
    capture_live_api_snapshot,
    parse_csp_directives,
    run_node_esm,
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


def test_t1_f1_01_help_articles_exports_nine_ordered_frozen_guides_with_required_schema() -> None:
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
    valid_cats = {cid for cid, _ in EXPECTED_HELP_CATEGORIES if cid != "all"}
    for art in articles:
        assert isinstance(art["title"], str) and art["title"].strip()
        assert art["category"] in valid_cats
        assert isinstance(art["summary"], str) and art["summary"].strip()
        assert isinstance(art["whyItMatters"], str) and art["whyItMatters"].strip()
        assert "\n" not in art["whyItMatters"], f"Expected 1-line whyItMatters in {art['id']}"
        assert isinstance(art["howToSteps"], list) and len(art["howToSteps"]) >= 3
        assert all(isinstance(step, str) and step.strip() for step in art["howToSteps"])
        assert isinstance(art["formulaOrExample"], str) and art["formulaOrExample"].strip()
        assert isinstance(art["keywords"], list) and len(art["keywords"]) >= 4
        assert "videoChapterSeconds" not in art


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

    obj = by_id["objectives-and-phases"].lower()
    assert "6 starter blueprints" in obj and "5-step objective architect" in obj
    assert "not medical advice" in obj
    assert "extend current phase" in obj
    for measure_kind in ("duration_sec", "ordinal", "milestone", "cumulative"):
        assert measure_kind in obj, f"Missing measure kind {measure_kind!r}"

    freq = by_id["flexible-frequencies-and-urgency"].lower()
    for mode in ("fixed_days", "times_per_week", "every_n_days", "times_per_month"):
        assert mode in freq, f"Missing recurrence mode {mode!r}"
    assert "1 credit per calendar day" in freq
    assert "urgent_must_do_today" in freq

    checkins = by_id["checkins-and-diagnosis"].lower()
    assert "70%" in checkins and "2×2" in checkins
    for verdict in (
        "on_track",
        "ahead_despite_gaps",
        "execution_gap",
        "early_lag_keep_going",
        "plan_adjustment_needed",
        "getting_started",
        "achieved",
        "paused",
    ):
        assert verdict in checkins, f"Missing 2x2 verdict {verdict!r}"
    assert "sunday" in checkins and "planned_week_days" in checkins

    recovery = by_id["if-then-and-recovery"].lower()
    assert "if-then" in recovery and "7-day recovery" in recovery
    assert "60%" in recovery and "0.5" in recovery and "1.0" in recovery
    assert "66-rep" in recovery or "66 reps" in recovery
    assert "zero evening close-out" in recovery or "no evening close-out" in recovery

    cap = by_id["weekly-capacity-and-life-areas"].lower()
    assert "1 to 112" in cap and "15 minutes" in cap
    assert "weekly_commitment_minutes" in cap
    assert "life areas" in cap

    family = by_id["family-and-privacy"].lower()
    assert "visibility = private" in family
    assert "share_measurements_with_household" in family
    assert "counter-propose" in family and "decline" in family

    quick = by_id["quick-logging-and-honesty"].lower()
    assert "2-min" in quick and "kept" in quick and "log slip" in quick
    assert "-1d" in quick and "-2d" in quick and "422" in quick and "undo" in quick

    score = by_id["discipline-score-and-hard-task"].lower()
    assert "0–100" in score and "15m" in score and "250" in score
    assert "10-min" in score and "600-second" in score and "2x" in score and "20" in score
    for reason_phrase in (
        "avoiding discomfort",
        "distracted",
        "underestimated time",
        "low energy",
        "real emergency",
    ):
        assert reason_phrase in score, f"Missing postpone reason {reason_phrase!r}"

    pwa = by_id["pwa-offline-and-security"].lower()
    assert "home screen" in pwa
    assert "22:00" in pwa and "07:00" in pwa
    assert "offline" in pwa and "outbox" in pwa and "idempotency_key" in pwa
    assert ".ics" in pwa and EXPECTED_SW_CACHE_NAME in pwa


def test_t1_f1_03_help_categories_contract_and_no_video_chapters_export() -> None:
    res = run_node_esm(
        r"""
        const mod = await import("./data/help_articles.js");
        emitResult({
          categories: mod.HELP_CATEGORIES,
          categoriesFrozen: Object.isFrozen(mod.HELP_CATEGORIES),
          hasVideoChapters: "HELP_VIDEO_CHAPTERS" in mod,
          articleCategories: mod.HELP_ARTICLES.map((a) => a.category),
        });
        """
    )
    assert res["categoriesFrozen"] is True
    assert res["hasVideoChapters"] is False
    actual_cats = [(c["id"], c["label"]) for c in res["categories"]]
    assert actual_cats == list(EXPECTED_HELP_CATEGORIES)
    valid_cat_ids = {cid for cid, _ in EXPECTED_HELP_CATEGORIES if cid != "all"}
    for art_cat in res["articleCategories"]:
        assert art_cat in valid_cat_ids, f"Unknown article category {art_cat!r}"


def test_t1_f1_04_help_tooltips_eleven_topic_specs_and_article_referential_integrity() -> None:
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
          listFrozen: Object.isFrozen(mod.HELP_TOOLTIP_LIST),
          count: norm.list.length,
          topicIds: Object.keys(norm.byTopicId),
          integrity,
        });
        """
    )
    assert res["isFrozen"] is True
    assert res["listFrozen"] is True
    assert res["count"] == len(EXPECTED_TOOLTIP_MAP)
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
        const diagIds = filterHelpArticles({ query: "70%" }).map((a) => a.id);
        const phaseIds = filterHelpArticles({ query: "Extend Current Phase" }).map((a) => a.id);
        const catArticles = filterHelpArticles({ category: firstCat });
        const sampleWord = catArticles[0].title.split(/\s+/)[0];
        const comboIds = filterHelpArticles({ query: sampleWord, category: firstCat }).map((a) => a.id);
        emitResult({
          firstCat,
          allIds,
          slipIds,
          homeIds,
          diagIds,
          phaseIds,
          catIds: catArticles.map((a) => a.id),
          catAllMatch: catArticles.every((a) => a.category === firstCat),
          comboIds,
        });
        """
    )
    assert res["allIds"] == list(EXPECTED_ARTICLE_IDS)
    assert "quick-logging-and-honesty" in res["slipIds"]
    assert "pwa-offline-and-security" in res["homeIds"]
    assert "checkins-and-diagnosis" in res["diagIds"]
    assert "objectives-and-phases" in res["phaseIds"]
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
        const tip2 = renderHelpTip("execution-reality", {}, doc);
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
          const tipEnd = renderHelpTip("execution-reality", { align: "end" }, doc);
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
# F3: Strict CSP, `stride-pwa-v4` SW & Scanner Rules — 5 Tests (M1)
# ===========================================================================


def test_t1_f3_01_csp_header_enforced_across_html_api_and_static_routes(
    anon_client: StrideE2EClient,
    auth_client: StrideE2EClient,
) -> None:
    checks = [
        (anon_client, "/"),
        (anon_client, "/manifest.webmanifest"),
        (anon_client, "/sw.js"),
        (anon_client, "/static/js/views/help.js"),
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

    missing_html = anon_client.get("/unknown-shell.html")
    assert missing_html.status_code == 404
    assert "script-src 'self'" in missing_html.headers.get("content-security-policy", "")


def test_t1_f3_02_service_worker_stride_pwa_v4_install_precache_and_legacy_cache_pruning() -> None:
    assert not (STATIC_DIR / "media").exists(), "Retired static/media directory must not exist"
    assert not (STRIDE_ROOT / "video").exists(), "Retired video directory must not exist"

    res = run_node_esm(
        r"""
        const vmSw = evaluateServiceWorkerInVm();
        vmSw.cacheBuckets.set("stride-pwa-v1", new Map([["/", { status: 200 }]]));
        vmSw.cacheBuckets.set("stride-pwa-v2", new Map([["/", { status: 200 }]]));
        vmSw.cacheBuckets.set("stride-pwa-v3", new Map([["/", { status: 200 }]]));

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

        const v4Bucket = vmSw.cacheBuckets.get(PAYLOAD.cacheName);
        emitResult({
          skipWaiting: vmSw.getSkipWaiting(),
          claim: vmSw.getClaim(),
          hasV4: Boolean(v4Bucket),
          remainingBuckets: Array.from(vmSw.cacheBuckets.keys()),
          precachedUrls: v4Bucket ? Array.from(v4Bucket.keys()) : [],
        });
        """,
        payload={"cacheName": EXPECTED_SW_CACHE_NAME},
    )
    assert res["skipWaiting"] is True
    assert res["claim"] is True
    assert res["hasV4"] is True
    assert res["remainingBuckets"] == [EXPECTED_SW_CACHE_NAME]

    precached = set(res["precachedUrls"])
    assert len(precached) == EXPECTED_SW_PRECACHE_COUNT
    assert "/static/js/data/help_articles.js" in precached
    assert "/static/js/ui/tooltip.js" in precached
    assert "/static/js/views/help.js" in precached
    assert "/static/js/views/checkins.js" in precached
    assert "/static/js/views/wizard.js" in precached
    assert "/static/js/views/checkpoint.js" in precached
    assert not any("/static/media/" in u or u.endswith(".mp4") for u in precached)

    expected_disk_urls: set[str] = set()
    for p in STATIC_DIR.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(STATIC_DIR).as_posix()
        if rel == "sw.js" or rel.startswith("js/tests/"):
            continue
        if rel == "index.html":
            expected_disk_urls.add("/")
        elif rel == "manifest.webmanifest":
            expected_disk_urls.add("/manifest.webmanifest")
        else:
            expected_disk_urls.add(f"/static/{rel}")
    assert precached == expected_disk_urls


def test_t1_f3_03_service_worker_caches_static_assets_and_bypasses_api_routes() -> None:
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

        const apiGet = probeFetch({ method: "GET", url: "https://stride.example/api/today" });
        const apiPost = probeFetch({ method: "POST", url: "https://stride.example/api/logs" });
        const crossOrigin = probeFetch({ method: "GET", url: "https://other.example/static/app.js" });

        const helpUrl = "https://stride.example/static/js/data/help_articles.js";
        vmSw.setSimulatedFetch(async () => new vmSw.FakeResponse("export const ok = 1;", { status: 200 }));
        const cOnline = probeFetch({ method: "GET", url: helpUrl });
        const onlineRes = await cOnline.promise;

        vmSw.setSimulatedFetch(async () => { throw new TypeError("Offline"); });
        const cOffline = probeFetch({ method: "GET", url: helpUrl });
        const offlineRes = await cOffline.promise;

        const navOffline = probeFetch({
          method: "GET",
          mode: "navigate",
          url: "https://stride.example/checkins",
        });
        const navRes = await navOffline.promise;

        const v4Keys = Array.from(vmSw.cacheBuckets.get(PAYLOAD.cacheName).keys());
        emitResult({
          apiGetBypassed: !apiGet.responded,
          apiPostBypassed: !apiPost.responded,
          crossOriginBypassed: !crossOrigin.responded,
          jsOnlineStatus: onlineRes.status,
          jsOfflineStatus: offlineRes.status,
          jsOfflineBody: offlineRes.body,
          navFallbackStatus: navRes.status,
          anyApiCached: v4Keys.some((k) => k.includes("/api/")),
        });
        """,
        payload={"cacheName": EXPECTED_SW_CACHE_NAME},
    )
    assert res == {
        "apiGetBypassed": True,
        "apiPostBypassed": True,
        "crossOriginBypassed": True,
        "jsOnlineStatus": 200,
        "jsOfflineStatus": 200,
        "jsOfflineBody": "export const ok = 1;",
        "navFallbackStatus": 200,
        "anyApiCached": False,
    }


def test_t1_f3_04_static_scan_and_design_safety_suites_pass_with_strict_csp(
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
    assert sorted(p.name for p in STATIC_DIR.glob("*.html")) == ["index.html"]
    assert not (STATIC_DIR / "media").exists()
    assert not (STRIDE_ROOT / "video").exists()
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
# F6: Text-Only Help Center View (`views/help.js`) — 4 Tests (M3)
# ===========================================================================


def test_t1_f6_01_help_view_renders_text_only_toolbar_back_button_and_v4_precache() -> None:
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

        const lead = root.querySelector(".help-toolbar__lead");
        const vmSw = evaluateServiceWorkerInVm();
        let waitP = null;
        vmSw.listeners.get("install")({ waitUntil(p) { waitP = p; } });
        await waitP;
        const swUrls = Array.from(vmSw.cacheBuckets.get(PAYLOAD.cacheName).keys());

        emitResult({
          hasBackBtn: Boolean(backBtn),
          backText: backBtn?.textContent?.trim() || "",
          backClicks,
          leadText: lead?.textContent?.trim() || "",
          videoCount: root.querySelectorAll("video").length,
          trackCount: root.querySelectorAll("track").length,
          chapterChipCount: root.querySelectorAll(".help-chapter-chip").length,
          articleVideoBtnCount: root.querySelectorAll(".help-article-video-btn").length,
          h1Count: root.querySelectorAll("h1").length,
          swCount: swUrls.length,
          swHasHelpJs: swUrls.includes("/static/js/views/help.js"),
        });
        """,
        payload={"cacheName": EXPECTED_SW_CACHE_NAME},
    )
    assert res["hasBackBtn"] is True
    assert "Back" in res["backText"]
    assert res["backClicks"] == 1
    assert "Search all 9 guides" in res["leadText"]
    assert res["videoCount"] == 0
    assert res["trackCount"] == 0
    assert res["chapterChipCount"] == 0
    assert res["articleVideoBtnCount"] == 0
    assert res["h1Count"] == 0
    assert res["swHasHelpJs"] is True
    assert res["swCount"] == EXPECTED_SW_PRECACHE_COUNT


def test_t1_f6_03_nine_collapsible_details_articles_render_why_steps_and_formula_boxes() -> None:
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
          const summaryEl = d.querySelector("summary");
          const olEl = d.querySelector("ol");
          return {
            id: d.id,
            hasSummary: Boolean(summaryEl?.textContent?.trim()),
            summaryButtons: summaryEl ? summaryEl.querySelectorAll("button").length : 0,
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
        assert d["summaryButtons"] == 0, f"Forbidden <button> inside <summary> in {d['id']}"
        assert d["hasOl"] is True, f"Expected numbered <ol> step list in {d['id']}"
        assert d["stepCount"] >= 3, f"Expected >= 3 <li> steps inside <ol> in {d['id']}"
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
    assert "help-article-discipline-score-and-hard-task" in res["afterTimerQuery"]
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
    assert ".help-formula-box" in combined_help_css
    assert "overflow-wrap" in combined_help_css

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
# F7: Top-Bar `?` Entry, `Me` Launcher Card & Non-Tab `"help"` Routing — 4 Tests (M3)
# ===========================================================================


def test_t1_f7_01_index_shell_mounts_topbar_help_button_and_unknown_html_returns_404(
    anon_client: StrideE2EClient,
) -> None:
    assert sorted(p.name for p in STATIC_DIR.glob("*.html")) == ["index.html"]
    index_res = anon_client.get("/")
    assert index_res.status_code == 200

    idx_parser = _ShellHtmlInspector()
    idx_parser.feed(index_res.text)

    assert idx_parser.topbar_attrs is not None, "Missing #app-topbar in index.html"
    assert idx_parser.help_btn_attrs is not None, "Missing #help-open-btn in index.html"
    assert idx_parser.help_btn_in_topbar is True, "#help-open-btn must sit inside #app-topbar"
    assert idx_parser.help_btn_attrs.get("type") == "button"
    assert "icon-pill-btn" in idx_parser.help_btn_attrs.get("class", "")
    assert idx_parser.help_btn_attrs.get("aria-label") == "Open Help Center"
    assert idx_parser.h1_count == 1
    assert idx_parser.inline_style_attrs == 0
    assert idx_parser.inline_event_attrs == 0
    assert idx_parser.inline_script_blocks == 0
    assert idx_parser.style_tags == 0

    unknown_res = anon_client.get("/unknown-shell.html")
    assert unknown_res.status_code == 404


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

        await router.navigate("checkins");
        const afterCheckins = { ...store.getState() };

        await router.navigate("help", { articleId: "checkins-and-diagnosis" });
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
          afterCheckinsTab: afterCheckins.activeTab,
          afterHelpTab: afterHelp.activeTab,
          afterHelpPrev: afterHelp.previousTab,
          afterHelpArt: afterHelp.activeHelpArticleId,
          headingOnHelp,
          activeNavCountOnHelp,
          afterInvalid,
        });
        """
    )
    assert res["tabIds"] == ["today", "goals", "checkins", "family", "me"]
    assert res["initPrev"] == "today"
    assert res["initArt"] is None
    assert res["afterCheckinsTab"] == "checkins"
    assert res["afterHelpTab"] == "help"
    assert res["afterHelpPrev"] == "checkins"
    assert res["afterHelpArt"] == "checkins-and-diagnosis"
    assert res["headingOnHelp"] == "Help Center"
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
        const helpCard = btn?.parentNode?.parentNode || root;
        emitResult({
          hasBtn: Boolean(btn),
          btnText: btn?.textContent?.trim() || "",
          helpCardText: helpCard?.textContent || "",
          formCount: forms.length,
          form0HasWeeklyCapacity: Boolean(forms[0]?.querySelector("#me-weekly-capacity")),
          form0HasDriftThreshold: Boolean(forms[0]?.querySelector("#me-drift-threshold")),
          form1HasCatName: Boolean(forms[1]?.querySelector("#me-category-name")),
          helpCalls,
        });
        """,
        payload={"me": me_payload},
    )
    assert res["hasBtn"] is True
    assert res["btnText"] == "Open Help Center"
    assert "Help Center" in res["helpCardText"]
    assert "9 guides" in res["helpCardText"]
    assert "30s" not in res["helpCardText"].lower()
    assert res["formCount"] == 2
    assert res["form0HasWeeklyCapacity"] is True
    assert res["form0HasDriftThreshold"] is True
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
        const videoCountA = doc.querySelectorAll("video").length;
        const cardCountA = doc.querySelectorAll(".help-article-card").length;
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

        emitResult({
          helpTitleA,
          videoCountA,
          cardCountA,
          navActiveA,
          backToGoals,
          helpTitleB,
          backToMe,
        });
        """,
        payload=snapshot,
    )
    assert res == {
        "helpTitleA": "Help Center",
        "videoCountA": 0,
        "cardCountA": 9,
        "navActiveA": 0,
        "backToGoals": True,
        "helpTitleB": "Help Center",
        "backToMe": True,
    }


# ===========================================================================
# F8: Restrained 11 `?` Topics (`12` Mounts), `README.md`, Licensing & Demo Boundary — 6 Tests (M3)
# ===========================================================================


def _seed_all_tooltip_mechanics(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    """Seeds a duration activity, daily hard task, regular task, goal+metric, and household+request."""
    cats = auth_client.category_map()
    work_id = cats["Core work"]["category_id"]
    today_date = auth_client.get("/api/today").json()["local_date"]

    act_res = auth_client.post(
        "/api/activities",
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
        "/api/activities",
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
    expected_today = ["discipline-score", "execution-reality", "hard-task-timer", "quick-logging"]
    assert res["topicsNoHard"] == expected_today
    assert res["topicsWithHard"] == expected_today
    assert res["sheetTopics"] == ["quick-logging"]
    assert res["summaryBtns"] == 0
    assert res["totalIds"] == res["uniqueIds"]


def test_t1_f8_02_checkins_goals_family_and_me_mount_exact_seven_remaining_mechanics(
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

    snap = capture_live_api_snapshot(auth_client)
    checkins_pop = snap["checkins"]
    goals_pop = snap["goals"]
    fam_pop = snap["family"]
    me_pop = snap["me"]

    res = run_node_esm(
        r"""
        const { renderCheckinsView } = await import("./views/checkins.js");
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
          checkins: topicsIn(renderCheckinsView, PAYLOAD.checkinsPop),
          goalsEmpty: topicsIn(renderGoalsView, PAYLOAD.goalsEmpty),
          goalsPop: topicsIn(renderGoalsView, PAYLOAD.goalsPop),
          famEmpty: topicsIn(renderFamilyView, PAYLOAD.famEmpty),
          famPop: topicsIn(renderFamilyView, PAYLOAD.famPop, { meData: PAYLOAD.mePop }),
          me: topicsIn(renderMeView, PAYLOAD.mePop),
        });
        """,
        payload={
            "checkinsPop": checkins_pop,
            "goalsEmpty": goals_empty,
            "goalsPop": goals_pop,
            "famEmpty": fam_empty,
            "famPop": fam_pop,
            "mePop": me_pop,
        },
    )
    assert res["checkins"] == [
        "checkpoints-and-diagnosis",
        "if-then-and-recovery",
        "sunday-weekly-review",
    ]
    assert res["goalsEmpty"] == ["objectives-and-phases", "weekly-capacity"]
    assert res["goalsPop"] == ["objectives-and-phases", "weekly-capacity"]
    assert res["famEmpty"] == ["task-requests"]
    assert res["famPop"] == ["task-requests"]
    assert res["me"] == ["points-freezes-sharing"]


def test_t1_f8_03_zero_help_tooltips_on_obvious_controls_navigation_or_theme_switches(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    _seed_all_tooltip_mechanics(e2e_harness, auth_client)
    snapshot = capture_live_api_snapshot(auth_client)

    res = run_node_esm(
        r"""
        const { renderTodayView } = await import("./views/today.js");
        const { renderCheckinsView } = await import("./views/checkins.js");
        const { renderGoalsView } = await import("./views/goals.js");
        const { renderFamilyView } = await import("./views/family.js");
        const { renderMeView } = await import("./views/me.js");
        const { openQuickLogSheet } = await import("./ui/sheet.js");

        const doc = hydrateHtmlShell("../index.html");
        const cToday = doc.createElement("section");
        const cCheckins = doc.createElement("section");
        const cGoals = doc.createElement("section");
        const cFamily = doc.createElement("section");
        const cMe = doc.createElement("section");
        for (const c of [cToday, cCheckins, cGoals, cFamily, cMe]) doc.body.appendChild(c);

        const sharedState = { meData: PAYLOAD.me, todayData: PAYLOAD.today };
        renderTodayView(cToday, { data: PAYLOAD.today, state: sharedState, actions: {}, doc });
        renderCheckinsView(cCheckins, { data: PAYLOAD.checkins, state: sharedState, actions: {}, doc });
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
        "totalMounts": 12,
        "uniqueTopicCount": 11,
        "navTips": 0,
        "topbarTips": 0,
        "pillRowTips": 0,
        "taskRowTips": 0,
    }


def test_t1_f8_04_end_to_end_deep_link_from_all_twelve_contextual_tooltips_into_expanded_help_articles(
    e2e_harness: E2EHarness,
    auth_client: StrideE2EClient,
) -> None:
    _seed_all_tooltip_mechanics(e2e_harness, auth_client)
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
          { tab: "today", inSheet: false, topic: "execution-reality" },
          { tab: "today", inSheet: false, topic: "hard-task-timer" },
          { tab: "today", inSheet: false, topic: "quick-logging" },
          { tab: "today", inSheet: true, topic: "quick-logging" },
          { tab: "goals", inSheet: false, topic: "objectives-and-phases" },
          { tab: "goals", inSheet: false, topic: "weekly-capacity" },
          { tab: "checkins", inSheet: false, topic: "checkpoints-and-diagnosis" },
          { tab: "checkins", inSheet: false, topic: "if-then-and-recovery" },
          { tab: "checkins", inSheet: false, topic: "sunday-weekly-review" },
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
          const onHelpTitle = doc.getElementById("app-page-title").textContent === "Help Center";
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
    assert len(res["results"]) == 12
    for item in res["results"]:
        assert item["sheetClosed"] is True, f"Sheet remained open for {item}"
        assert item["onHelpTitle"] is True, f"Did not navigate to Help for {item}"
        assert item["articleExpanded"] is True, f"Target article not expanded for {item}"
        assert item["returnedToTab"] is True, f"Did not return to prior tab for {item}"


def test_t1_f8_05_stride_readme_and_repo_hygiene_enforce_clean_boundaries() -> None:
    readme_path = STRIDE_ROOT / "README.md"
    assert readme_path.is_file()
    text = readme_path.read_text(encoding="utf-8")
    lower = text.lower()
    assert "help" in lower
    assert "tooltip" in lower or "popover" in lower
    assert "media-src 'self'" in text or "script-src 'self'" in text
    for needle in FORBIDDEN_BOUNDARY_NEEDLES:
        hay = lower if "@" in needle else text
        assert needle not in hay, f"Forbidden boundary token in {readme_path}"
    for private_prefix in (".gemini/", ".agents/", "_agents/", "AGENTS.md", "GEMINI.md"):
        assert f"]({private_prefix}" not in text

    assert sorted(p.name for p in STATIC_DIR.glob("*.html")) == ["index.html"]
    assert not (STATIC_DIR / "media").exists()
    assert not (STRIDE_ROOT / "video").exists()


def test_t1_f8_06_full_node_suite_apache_headers_and_untouched_demo_regression(
    node_test_runner: NodeTestRunner,
) -> None:
    all_proc = node_test_runner.run_all()
    assert all_proc.returncode == 0
    pass_counts = [
        int(m.group(1))
        for m in re.finditer(r"(?:ℹ|#)\s*pass\s+(\d+)", all_proc.stdout)
    ]
    assert pass_counts and pass_counts[-1] >= 90, (
        f"Expected >= 90 passed Node tests, got:\n{all_proc.stdout}"
    )
    help_proc = node_test_runner.run_matching("help_and_tooltips")
    assert help_proc.returncode == 0
    assert_stride_hygiene()
    assert_demo_directory_untouched()
