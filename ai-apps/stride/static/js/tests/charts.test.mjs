/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Node v22 Unit Tests: SVG Chart Geometry Helpers, Piecewise Phase Pace Curves & Execution Reality Renderers */

import assert from "node:assert/strict";
import test from "node:test";

import {
  VALID_CHECKINS_PERIODS,
  VALID_PLAN_PERIODS,
  computeCapacityStripGeometry,
  computeChainGrid30dGeometry,
  computeMeasurementChartGeometry,
  computeMeasurementTrendGeometry,
  computeObjectiveExecutionChartGeometry,
  computePlanVsActualBars,
  computeStackedPaceBarGeometry,
  renderCapacityStrip,
  renderChainGrid30d,
  renderMeasurementChart,
  renderMeasurementTrendChart,
  renderObjectiveExecutionChart,
  renderPlanVsActualChart,
  renderStackedPaceBar,
} from "../ui/charts.js";
import { SVG_NS, createMemoryDocument } from "../ui/dom.js";

const STYLE_ATTR_NAME = ["sty", "le"].join("");

function assertNoInlineStyleInTree(node) {
  assert.equal(node.hasAttribute(STYLE_ATTR_NAME), false);
  for (const child of node.children) {
    assertNoInlineStyleInTree(child);
  }
}

function assertNoNonFiniteSvgAttrs(node) {
  for (const [k, v] of node._attrs.entries()) {
    assert.equal(
      /NaN|Infinity/.test(String(v)),
      false,
      `Found non-finite SVG attribute ${k}="${v}" on <${node.tagName}>`
    );
  }
  for (const child of node.children) {
    assertNoNonFiniteSvgAttrs(child);
  }
}

test("plan-vs-actual bar geometry covers all 5 periods and emits explicit unlogged time bar", () => {
  assert.deepEqual(VALID_PLAN_PERIODS, [
    "today",
    "this_week",
    "last_7_days",
    "this_month",
    "last_30_days",
  ]);

  const todayPva = {
    days_in_period: 1,
    total_budget_minutes: 600,
    total_logged_minutes: 365,
    unlogged_minutes: 235,
    categories: [
      { category_id: "cat_work", name: "Core work", color: "#2F66D0", planned_minutes: 240, logged_minutes: 180 },
      { category_id: "cat_house", name: "Housekeeping", color: "#E09B2D", planned_minutes: 180, logged_minutes: 110 },
      { category_id: "cat_self", name: "Self-improvement", color: "#6C9E78", planned_minutes: 120, logged_minutes: 45 },
      { category_id: "cat_other", name: "Other", color: "#D15F3B", planned_minutes: 60, logged_minutes: 30 },
    ],
  };

  const geom = computePlanVsActualBars(todayPva);
  assert.equal(geom.rows.length, 5);
  for (const row of geom.rows) {
    assert.ok(Number.isFinite(row.plannedWidth) && row.plannedWidth >= 0 && row.plannedWidth <= geom.plotWidth);
    assert.ok(Number.isFinite(row.loggedWidth) && row.loggedWidth >= 0 && row.loggedWidth <= geom.plotWidth);
  }

  assert.equal(geom.unloggedRow.id, "__unlogged__");
  assert.equal(geom.unloggedRow.isUnlogged, true);
  assert.ok(geom.unloggedRow.unloggedWidth > 0);
});

test("renderPlanVsActualChart and renderStackedPaceBar emit accessible SVG trees with zero style attributes", () => {
  const fakeDoc = createMemoryDocument();
  const svg = renderPlanVsActualChart(
    {
      total_budget_minutes: 600,
      total_logged_minutes: 300,
      unlogged_minutes: 300,
      categories: [
        { category_id: "cat_work", name: "Core work", color: "#2F66D0", planned_minutes: 240, logged_minutes: 150 },
      ],
    },
    { doc: fakeDoc }
  );

  assert.equal(svg.namespaceURI, SVG_NS);
  assert.ok(svg.getAttribute("viewBox"));
  assert.ok(svg.getAttribute("aria-label"));
  assert.ok(svg.querySelector("title"));
  assertNoInlineStyleInTree(svg);
  assertNoNonFiniteSvgAttrs(svg);

  const paceGeom = computeStackedPaceBarGeometry({
    unlogged_minutes: 300,
    categories: [
      { category_id: "cat_work", name: "Core work", color: "#2F66D0", planned_daily_minutes: 240, logged_minutes: 120 },
    ],
  });
  assert.equal(paceGeom.segments.length, 1);
  const paceSvg = renderStackedPaceBar(
    {
      unlogged_minutes: 300,
      categories: [
        { category_id: "cat_work", name: "Core work", color: "#2F66D0", planned_daily_minutes: 600, logged_minutes: 300 },
      ],
    },
    { doc: fakeDoc }
  );
  assertNoInlineStyleInTree(paceSvg);
  assertNoNonFiniteSvgAttrs(paceSvg);
});

test("Monday-Sunday capacity strip flags only days where committed minutes exceed daily budget", () => {
  const fakeDoc = createMemoryDocument();
  const strip = [
    { date: "2026-11-16", weekday: "Mon", committed_minutes: 540, budget_minutes: 600, overloaded: false },
    { date: "2026-11-17", weekday: "Tue", committed_minutes: 600, budget_minutes: 600, overloaded: false },
    { date: "2026-11-18", weekday: "Wed", committed_minutes: 690, budget_minutes: 600, overloaded: true },
  ];

  const geom = computeCapacityStripGeometry(strip);
  assert.deepEqual(geom.columns.map((c) => c.overloaded), [false, false, true]);
  const svg = renderCapacityStrip(strip, { doc: fakeDoc });
  assertNoInlineStyleInTree(svg);
  assertNoNonFiniteSvgAttrs(svg);
});

test("decreasing metric SVG trend chart (74.0 -> 71.2 toward 68.0 kg) computes path, targetY, and downward OLS trend", () => {
  const fakeDoc = createMemoryDocument();
  const metric = {
    name: "Morning weight",
    unit: "kg",
    direction: "decrease",
    baseline: 74.0,
    target: 68.0,
  };
  const measurements = [
    { value: 74.0, local_date: "2026-11-01" },
    { value: 72.8, local_date: "2026-11-08" },
    { value: 71.9, local_date: "2026-11-15" },
    { value: 71.2, local_date: "2026-11-22" },
  ];

  const geom = computeMeasurementTrendGeometry(metric, measurements);
  assert.match(
    geom.pathD,
    /^M \d+(\.\d+)? \d+(\.\d+)?( L \d+(\.\d+)? \d+(\.\d+)?){3}$/
  );
  assert.ok(geom.targetY >= geom.plotTop && geom.targetY <= geom.plotBottom);
  assert.ok(geom.trendLine, "Expected OLS trendLine");
  assert.ok(geom.trendLine.endY > geom.trendLine.startY);
  assert.ok(geom.targetY > geom.baselineY);

  const svg = renderMeasurementTrendChart(metric, measurements, { doc: fakeDoc });
  assert.equal(svg.querySelectorAll("circle").length, 4);
  assert.ok(svg.querySelector('[data-line="target"]'));
  assert.ok(svg.querySelector('[data-line="trend"]'));
  assertNoInlineStyleInTree(svg);
  assertNoNonFiniteSvgAttrs(svg);
});

test("piecewise Goal.phases Expected Pace curve models marathon Base -> Build -> Peak -> Taper dip accurately", () => {
  const fakeDoc = createMemoryDocument();
  const metric = {
    metric_id: "met_long_run",
    name: "Weekly long run",
    unit: "km",
    measure_kind: "number",
    direction: "increase",
    baseline: 8.0,
    target: 21.1,
  };
  const goal = {
    goal_id: "goal_marathon",
    start_date: "2026-01-01",
    target_date: "2026-04-23",
    phases: [
      {
        phase_id: "phs_base",
        title: "Base",
        start_date: "2026-01-01",
        end_date: "2026-01-28",
        sort_order: 0,
        metric_targets: { met_long_run: 12.0 },
      },
      {
        phase_id: "phs_build",
        title: "Build",
        start_date: "2026-01-29",
        end_date: "2026-03-04",
        sort_order: 1,
        metric_targets: { met_long_run: 16.0 },
      },
      {
        phase_id: "phs_peak",
        title: "Peak",
        start_date: "2026-03-05",
        end_date: "2026-04-08",
        sort_order: 2,
        metric_targets: { met_long_run: 19.0 },
      },
      {
        phase_id: "phs_taper",
        title: "Taper",
        start_date: "2026-04-09",
        end_date: "2026-04-23",
        sort_order: 3,
        metric_targets: { met_long_run: 12.0 },
      },
    ],
  };
  const measurements = [
    { value: 8.5, local_date: "2026-01-05" },
    { value: 12.5, local_date: "2026-01-30" },
    { value: 15.5, local_date: "2026-03-01" },
  ];
  const checkpoints = [
    { checkpoint_id: "chk_1", local_date: "2026-01-28", verdict: "working_on_track" },
    { checkpoint_id: "chk_2", local_date: "2026-03-04", verdict: "working_on_track" },
  ];

  const geom = computeMeasurementChartGeometry(metric, measurements, goal, { checkpoints });
  assert.equal(geom.expectedPoints.length, 5);
  assert.deepEqual(
    geom.expectedPoints.map((p) => p.value),
    [8.0, 12.0, 16.0, 19.0, 12.0]
  );
  /* In top-down SVG coords, Peak (19 km) has smaller Y than Build (16 km), and Taper (12 km) dips back to larger Y! */
  const buildPt = geom.expectedPoints[2];
  const peakPt = geom.expectedPoints[3];
  const taperPt = geom.expectedPoints[4];
  assert.ok(peakPt.y < buildPt.y, "Peak must rise above Build");
  assert.ok(taperPt.y > peakPt.y, "Taper must dip below Peak");
  assert.ok(geom.expectedPathD.startsWith("M "));
  assert.equal(geom.checkpointMarkers.length, 2);

  const svg = renderMeasurementChart(fakeDoc, metric, measurements, goal, { checkpoints });
  assert.equal(svg.namespaceURI, SVG_NS);
  const expectedLine = svg.querySelector('[data-line="expected"]');
  assert.ok(expectedLine, "Expected dashed piecewise pace path");
  assert.equal(expectedLine.getAttribute("class"), "trend-expected-line");
  const cpTicks = svg.querySelectorAll('[data-marker="checkpoint"]');
  assert.equal(cpTicks.length, 2);
  assertNoInlineStyleInTree(svg);
  assertNoNonFiniteSvgAttrs(svg);
});

test("renderMeasurementChart formats duration_sec (mm:ss) and ordinal (CEFR) Y-axis labels cleanly", () => {
  const fakeDoc = createMemoryDocument();

  const durationMetric = {
    metric_id: "met_5k",
    name: "5K Pace",
    unit: "sec",
    measure_kind: "duration_sec",
    direction: "decrease",
    baseline: 1680,
    target: 1440,
  };
  const durSvg = renderMeasurementChart(
    fakeDoc,
    durationMetric,
    [
      { value: 1680, local_date: "2026-11-01" },
      { value: 1560, local_date: "2026-11-15" },
    ],
    null,
    {}
  );
  const durTargetAxis = durSvg.querySelector('[data-axis="target"]');
  assert.equal(durTargetAxis.textContent, "24:00");
  assertNoInlineStyleInTree(durSvg);
  assertNoNonFiniteSvgAttrs(durSvg);

  const ordinalMetric = {
    metric_id: "met_cefr",
    name: "Spanish level",
    unit: "CEFR",
    measure_kind: "ordinal",
    direction: "increase",
    baseline: 0,
    target: 2,
    ordinal_labels: ["A1", "A2", "B1", "B2", "C1", "C2"],
  };
  const ordSvg = renderMeasurementChart(
    fakeDoc,
    ordinalMetric,
    [
      { value: 0, local_date: "2026-11-01" },
      { value: 1, local_date: "2026-11-20" },
    ],
    null,
    {}
  );
  const ordTargetAxis = ordSvg.querySelector('[data-axis="target"]');
  assert.equal(ordTargetAxis.textContent, "B1");
  assertNoInlineStyleInTree(ordSvg);
  assertNoNonFiniteSvgAttrs(ordSvg);
});

test("zero-point, single-point, and flat-domain measurement charts produce finite coordinates with or without goal phases", () => {
  const fakeDoc = createMemoryDocument();
  const metric = { name: "Resting HR", unit: "bpm", direction: "decrease", baseline: 70, target: 70 };

  const zeroGeom = computeMeasurementChartGeometry(metric, [], {
    goal_id: "g_empty",
    start_date: "2026-11-01",
    target_date: "2026-12-01",
    phases: [],
  });
  assert.equal(zeroGeom.pathD, "");
  assert.equal(zeroGeom.points.length, 0);
  assert.equal(zeroGeom.trendLine, null);
  assert.equal(zeroGeom.expectedPoints.length, 2);

  const singleGeom = computeMeasurementTrendGeometry(metric, [
    { value: 70, local_date: "2026-11-22" },
  ]);
  assert.equal(singleGeom.points.length, 1);
  assert.equal(Number.isFinite(singleGeom.points[0].x), true);
  assert.equal(Number.isFinite(singleGeom.points[0].y), true);

  const emptySvg = renderMeasurementChart(fakeDoc, metric, [], {
    goal_id: "g_empty",
    start_date: "2026-11-01",
    target_date: "2026-12-01",
    phases: [],
  });
  assertNoInlineStyleInTree(emptySvg);
  assertNoNonFiniteSvgAttrs(emptySvg);

  const flatSvg = renderMeasurementTrendChart(
    metric,
    [
      { value: 70, local_date: "2026-11-22" },
      { value: 70, local_date: "2026-11-22" },
      { value: 70, local_date: "2026-11-22" },
    ],
    { doc: fakeDoc }
  );
  assert.equal(flatSvg.querySelectorAll("circle").length, 3);
  assertNoInlineStyleInTree(flatSvg);
  assertNoNonFiniteSvgAttrs(flatSvg);
});

test("computeMeasurementTrendGeometry clamps tiny custom viewports and preserves undated/dated X spacing", () => {
  const fakeDoc = createMemoryDocument();
  const metric = { name: "Weight", unit: "kg", direction: "decrease", baseline: 74.0, target: 68.0 };

  for (const dims of [
    { width: 30, height: 30 },
    { width: 14, height: 14 },
  ]) {
    const tinyGeom = computeMeasurementTrendGeometry(
      metric,
      [
        { value: 74.0, local_date: "2026-11-01" },
        { value: 71.2, local_date: "2026-11-08" },
      ],
      dims
    );
    assert.ok(tinyGeom.plotLeft >= 0 && tinyGeom.plotLeft < tinyGeom.plotRight);
    assert.ok(tinyGeom.plotRight <= tinyGeom.width);
    assert.ok(tinyGeom.plotTop >= 0 && tinyGeom.plotTop < tinyGeom.plotBottom);
    assert.ok(tinyGeom.plotBottom <= tinyGeom.height);
    const tinySvg = renderMeasurementTrendChart(
      metric,
      [
        { value: 74.0, local_date: "2026-11-01" },
        { value: 71.2, local_date: "2026-11-08" },
      ],
      { ...dims, doc: fakeDoc }
    );
    assertNoInlineStyleInTree(tinySvg);
    assertNoNonFiniteSvgAttrs(tinySvg);
  }

  const mixedGeom = computeMeasurementTrendGeometry(metric, [
    { value: 74.0, local_date: "" },
    { value: 72.0, local_date: "2026-11-15" },
    { value: 71.2, local_date: "2026-11-22" },
  ]);
  assert.deepEqual(
    mixedGeom.points.map((p) => p.x),
    [44, 184, 324]
  );

  const datedGeom = computeMeasurementTrendGeometry(metric, [
    { value: 74.0, local_date: "2026-11-01" },
    { value: 73.5, local_date: "2026-11-02" },
    { value: 71.2, local_date: "2026-11-11" },
  ]);
  assert.deepEqual(
    datedGeom.points.map((p) => p.x),
    [44, 72, 324]
  );
});

test("renderObjectiveExecutionChart renders accessible Done / 2-Min / Missed / Left bars and handles empty input", () => {
  assert.deepEqual(VALID_CHECKINS_PERIODS, [
    "this_week",
    "last_7_days",
    "last_14_days",
    "last_30_days",
  ]);

  const fakeDoc = createMemoryDocument();
  const rows = [
    {
      goal_id: "g_run",
      goal_title: "Run Half-Marathon",
      planned_actions: 10,
      completed_actions: 6,
      minimum_rescued_actions: 2,
      missed_actions: 1,
      left_actions: 1,
      adherence_pct: 77.8,
      verdict: "working_on_track",
    },
    {
      goal_id: "g_es",
      goal_title: "Conversational Spanish B1",
      planned_actions: 10,
      completed_actions: 2,
      minimum_rescued_actions: 2,
      missed_actions: 5,
      left_actions: 1,
      adherence_pct: 33.3,
      verdict: "execution_gap",
    },
  ];

  const geom = computeObjectiveExecutionChartGeometry(rows);
  assert.equal(geom.rows.length, 2);
  assert.ok(geom.rows[0].doneWidth > 0);
  assert.ok(geom.rows[0].minWidth > 0);
  assert.ok(geom.rows[0].missedWidth > 0);
  assert.ok(geom.rows[0].leftWidth > 0);

  const svg = renderObjectiveExecutionChart(fakeDoc, rows);
  assert.equal(svg.namespaceURI, SVG_NS);
  assert.equal(svg.getAttribute("role"), "img");
  assert.ok(svg.getAttribute("aria-label"));
  assert.ok(svg.querySelector("title"));
  assert.equal(svg.querySelectorAll('[data-series="done"]').length, 2);
  assert.equal(svg.querySelectorAll('[data-series="minimum"]').length, 2);
  assert.equal(svg.querySelectorAll('[data-series="missed"]').length, 2);
  assertNoInlineStyleInTree(svg);
  assertNoNonFiniteSvgAttrs(svg);

  const emptySvg = renderObjectiveExecutionChart(fakeDoc, []);
  assert.equal(emptySvg.namespaceURI, SVG_NS);
  assertNoInlineStyleInTree(emptySvg);
  assertNoNonFiniteSvgAttrs(emptySvg);
});

test("renderChainGrid30d remains intact with finite SVG attributes and zero inline styles", () => {
  const fakeDoc = createMemoryDocument();
  const days = [
    { local_date: "2026-11-20", status: "met" },
    { local_date: "2026-11-21", status: "minimum" },
    { local_date: "2026-11-22", status: "missed" },
  ];
  const geom = computeChainGrid30dGeometry(days);
  assert.equal(geom.counts.met, 1);
  assert.equal(geom.counts.minimum, 1);
  assert.equal(geom.counts.missed, 1);
  const svg = renderChainGrid30d(days, { doc: fakeDoc });
  assert.equal(svg.querySelectorAll("rect").length, 3);
  assertNoInlineStyleInTree(svg);
  assertNoNonFiniteSvgAttrs(svg);
});
