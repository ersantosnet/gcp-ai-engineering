/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Node v22 Unit Tests: SVG Chart Geometry Helpers & createElementNS Renderers */

import assert from "node:assert/strict";
import test from "node:test";

import {
  VALID_PLAN_PERIODS,
  computeCapacityStripGeometry,
  computeMeasurementTrendGeometry,
  computePlanVsActualBars,
  computeStackedPaceBarGeometry,
  renderCapacityStrip,
  renderMeasurementTrendChart,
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

  const monthGeom = computePlanVsActualBars({
    days_in_period: 30,
    total_budget_minutes: 18000,
    total_logged_minutes: 18000,
    unlogged_minutes: 0,
    categories: [
      { category_id: "cat_work", name: "Core work", color: "#2F66D0", planned_minutes: 7200, logged_minutes: 7200 },
    ],
  });
  assert.equal(monthGeom.unloggedRow.unloggedWidth, 0);
});

test("plan-vs-actual handles over-target logging and zero-budget without overflow or NaN", () => {
  const overGeom = computePlanVsActualBars({
    total_budget_minutes: 240,
    total_logged_minutes: 300,
    unlogged_minutes: 0,
    categories: [
      { category_id: "cat_work", name: "Core work", color: "#2F66D0", planned_minutes: 240, logged_minutes: 300 },
    ],
  });
  assert.equal(overGeom.rows[0].loggedWidth, overGeom.plotWidth);
  assert.ok(overGeom.rows[0].plannedWidth < overGeom.plotWidth);
  assert.equal(overGeom.unloggedRow.unloggedWidth, 0);

  const zeroGeom = computePlanVsActualBars({
    total_budget_minutes: 0,
    total_logged_minutes: 0,
    unlogged_minutes: 0,
    categories: [],
  });
  assert.equal(Number.isFinite(zeroGeom.unloggedRow.unloggedWidth), true);
  assert.equal(zeroGeom.unloggedRow.unloggedWidth, 0);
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
  const unloggedRect = svg.querySelector('[data-series="unlogged"]');
  assert.ok(unloggedRect, "Expected explicit unlogged bar rect");
  assertNoInlineStyleInTree(svg);

  const paceGeom = computeStackedPaceBarGeometry({
    unlogged_minutes: 300,
    categories: [
      { category_id: "cat_work", name: "Core work", color: "#2F66D0", planned_daily_minutes: 240, logged_minutes: 120 },
      { category_id: "cat_self", name: "Self-improvement", color: "#6C9E78", planned_daily_minutes: 360, logged_minutes: 180 },
    ],
  });
  assert.equal(paceGeom.segments.length, 2);
  assert.ok(paceGeom.unloggedSegment.width > 0);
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
});

test("Monday-Sunday capacity strip flags only days where committed minutes exceed daily budget", () => {
  const fakeDoc = createMemoryDocument();
  const strip = [
    { date: "2026-11-16", weekday: "Mon", committed_minutes: 540, budget_minutes: 600, overloaded: false },
    { date: "2026-11-17", weekday: "Tue", committed_minutes: 600, budget_minutes: 600, overloaded: false },
    { date: "2026-11-18", weekday: "Wed", committed_minutes: 690, budget_minutes: 600, overloaded: true },
    { date: "2026-11-19", weekday: "Thu", committed_minutes: 480, budget_minutes: 600, overloaded: false },
    { date: "2026-11-20", weekday: "Fri", committed_minutes: 510, budget_minutes: 600, overloaded: false },
    { date: "2026-11-21", weekday: "Sat", committed_minutes: 300, budget_minutes: 600, overloaded: false },
    { date: "2026-11-22", weekday: "Sun", committed_minutes: 240, budget_minutes: 600, overloaded: false },
  ];

  const geom = computeCapacityStripGeometry(strip);
  assert.equal(geom.columns.length, 7);
  assert.deepEqual(
    geom.columns.map((c) => c.overloaded),
    [false, false, true, false, false, false, false]
  );
  assert.equal(geom.columns[2].overflowMinutes, 90);
  assert.ok(geom.columns[2].marker);

  const svg = renderCapacityStrip(strip, { doc: fakeDoc });
  const overloadedNodes = svg.querySelectorAll('[data-overloaded="true"]');
  assert.equal(overloadedNodes.length, 1);
  assert.equal(overloadedNodes[0].getAttribute("data-weekday"), "Wed");
  assertNoInlineStyleInTree(svg);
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
  /* Weight decreases toward 68.0 -> top-down SVG Y increases toward targetY */
  assert.ok(geom.trendLine.endY > geom.trendLine.startY);
  assert.ok(geom.targetY > geom.baselineY);

  const svg = renderMeasurementTrendChart(metric, measurements, { doc: fakeDoc });
  assert.equal(svg.querySelectorAll("circle").length, 4);
  assert.ok(svg.querySelector('[data-line="target"]'));
  assert.ok(svg.querySelector('[data-line="trend"]'));
  assertNoInlineStyleInTree(svg);
});

test("increasing metric SVG trend chart slopes upward in top-down SVG coordinates", () => {
  const metric = {
    name: "Plank hold",
    unit: "sec",
    direction: "increase",
    baseline: 30,
    target: 120,
  };
  const measurements = [
    { value: 30, local_date: "2026-11-01" },
    { value: 55, local_date: "2026-11-10" },
    { value: 85, local_date: "2026-11-20" },
  ];

  const geom = computeMeasurementTrendGeometry(metric, measurements);
  assert.ok(geom.trendLine.endY < geom.trendLine.startY);
  assert.ok(geom.targetY < geom.baselineY);
});

test("zero-point, single-point, and flat-domain measurement charts produce finite coordinates", () => {
  const fakeDoc = createMemoryDocument();
  const metric = { name: "Resting HR", unit: "bpm", direction: "decrease", baseline: 70, target: 70 };

  const zeroGeom = computeMeasurementTrendGeometry(metric, []);
  assert.equal(zeroGeom.pathD, "");
  assert.equal(zeroGeom.points.length, 0);
  assert.equal(zeroGeom.trendLine, null);

  const singleGeom = computeMeasurementTrendGeometry(metric, [
    { value: 70, local_date: "2026-11-22" },
  ]);
  assert.equal(singleGeom.points.length, 1);
  assert.equal(Number.isFinite(singleGeom.points[0].x), true);
  assert.equal(Number.isFinite(singleGeom.points[0].y), true);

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
});

test("computeMeasurementTrendGeometry clamps tiny custom viewports and uses even spacing when mixed with undated points", () => {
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
    assert.ok(tinyGeom.targetY >= 0 && tinyGeom.targetY <= tinyGeom.height);
    assert.ok(tinyGeom.baselineY >= 0 && tinyGeom.baselineY <= tinyGeom.height);
    for (const pt of tinyGeom.points) {
      assert.ok(pt.x >= 0 && pt.x <= tinyGeom.width);
      assert.ok(pt.y >= 0 && pt.y <= tinyGeom.height);
    }
    const tinySvg = renderMeasurementTrendChart(
      metric,
      [
        { value: 74.0, local_date: "2026-11-01" },
        { value: 71.2, local_date: "2026-11-08" },
      ],
      { ...dims, doc: fakeDoc }
    );
    assertNoInlineStyleInTree(tinySvg);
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
