/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Pure SVG Chart Geometry Calculators & createElementNS Renderers (Zero inline CSS styles) */

import { sanitizeHexColor, svgEl } from "./dom.js";

export const VALID_PLAN_PERIODS = [
  "today",
  "this_week",
  "last_7_days",
  "this_month",
  "last_30_days",
];

function round2(n) {
  if (!Number.isFinite(n)) {
    return 0;
  }
  return Math.round(n * 100) / 100;
}

function clamp(n, lo, hi) {
  return Math.min(hi, Math.max(lo, n));
}

function nonNeg(n) {
  const v = Number(n);
  return Number.isFinite(v) && v > 0 ? v : 0;
}

function resolveDoc(opts, docArg) {
  if (docArg && typeof docArg.createElementNS === "function") {
    return docArg;
  }
  if (opts && opts.doc && typeof opts.doc.createElementNS === "function") {
    return opts.doc;
  }
  return globalThis.document;
}

/* 1. Today Stacked Pace Bar */
export function computeStackedPaceBarGeometry(pace = {}, opts = {}) {
  const width = nonNeg(opts.width) || 320;
  const height = nonNeg(opts.height) || 36;
  const barY = 4;
  const barHeight = Math.max(8, height - 8);
  const categories = Array.isArray(pace?.categories) ? pace.categories : [];

  let totalBudget = 0;
  let totalLogged = 0;
  for (const cat of categories) {
    totalBudget += nonNeg(cat.planned_daily_minutes);
    totalLogged += nonNeg(cat.logged_minutes);
  }
  const explicitUnlogged =
    pace && pace.unlogged_minutes !== undefined && pace.unlogged_minutes !== null
      ? nonNeg(pace.unlogged_minutes)
      : Math.max(0, totalBudget - totalLogged);

  const scaleDenom = Math.max(1, totalBudget, totalLogged, totalLogged + explicitUnlogged);

  let cursorX = 0;
  const segments = [];
  for (const cat of categories) {
    const logged = nonNeg(cat.logged_minutes);
    const segWidth = round2(clamp((logged / scaleDenom) * width, 0, width - cursorX));
    segments.push({
      categoryId: cat.category_id || "",
      name: cat.name || "Category",
      color: sanitizeHexColor(cat.color, "#2F66D0"),
      loggedMinutes: logged,
      x: round2(cursorX),
      y: barY,
      width: segWidth,
      height: barHeight,
      isUnlogged: false,
    });
    cursorX = round2(cursorX + segWidth);
  }

  const remainingPx = Math.max(0, round2(width - cursorX));
  const unloggedWidth =
    explicitUnlogged > 0
      ? round2(clamp((explicitUnlogged / scaleDenom) * width, 0, remainingPx))
      : 0;

  const unloggedSegment = {
    categoryId: "__unlogged__",
    name: "Unlogged",
    loggedMinutes: explicitUnlogged,
    x: round2(cursorX),
    y: barY,
    width: unloggedWidth,
    height: barHeight,
    isUnlogged: true,
  };

  return {
    width,
    height,
    barY,
    barHeight,
    scaleDenom,
    segments,
    unloggedSegment,
  };
}

export function renderStackedPaceBar(pace = {}, opts = {}, docArg = null) {
  const doc = resolveDoc(opts, docArg);
  const geom = computeStackedPaceBarGeometry(pace, opts);
  const children = [
    svgEl("title", { text: "Planned versus logged time today" }, [], doc),
    svgEl(
      "rect",
      {
        x: 0,
        y: geom.barY,
        width: geom.width,
        height: geom.barHeight,
        rx: 7,
        class: "chart-bar-track",
      },
      [],
      doc
    ),
  ];

  for (const seg of geom.segments) {
    if (seg.width > 0) {
      children.push(
        svgEl(
          "rect",
          {
            x: seg.x,
            y: seg.y,
            width: seg.width,
            height: seg.height,
            fill: seg.color,
            "data-category-id": seg.categoryId,
          },
          [],
          doc
        )
      );
    }
  }

  if (geom.unloggedSegment.width > 0) {
    children.push(
      svgEl(
        "rect",
        {
          x: geom.unloggedSegment.x,
          y: geom.unloggedSegment.y,
          width: geom.unloggedSegment.width,
          height: geom.unloggedSegment.height,
          class: "chart-bar-unlogged",
          "data-series": "unlogged",
        },
        [],
        doc
      )
    );
  }

  return svgEl(
    "svg",
    {
      class: "pace-bar-svg",
      viewBox: `0 0 ${geom.width} ${geom.height}`,
      role: "img",
      "aria-label": "Today planned versus actual time bar",
    },
    children,
    doc
  );
}

/* 2. 5-Period Plan-vs-Actual + Explicit Unlogged Bar Chart */
export function computePlanVsActualGeometry(planVsActual = {}, opts = {}) {
  const width = nonNeg(opts.width) || 340;
  const barStartX = 112;
  const plotWidth = nonNeg(opts.plotWidth) || 172;
  const rowHeight = 44;
  const topPad = 8;

  const categories = Array.isArray(planVsActual?.categories)
    ? planVsActual.categories
    : [];
  const totalBudget = nonNeg(planVsActual?.total_budget_minutes);
  const totalLogged = nonNeg(planVsActual?.total_logged_minutes);
  const rawUnlogged =
    planVsActual &&
    planVsActual.unlogged_minutes !== undefined &&
    planVsActual.unlogged_minutes !== null
      ? nonNeg(planVsActual.unlogged_minutes)
      : Math.max(0, totalBudget - totalLogged);
  const unloggedMinutes = totalLogged >= totalBudget && totalBudget > 0 ? 0 : rawUnlogged;

  let maxMinutes = Math.max(1, unloggedMinutes);
  for (const cat of categories) {
    maxMinutes = Math.max(
      maxMinutes,
      nonNeg(cat.planned_minutes),
      nonNeg(cat.logged_minutes)
    );
  }

  const rows = categories.map((cat, idx) => {
    const plannedMin = nonNeg(cat.planned_minutes);
    const loggedMin = nonNeg(cat.logged_minutes);
    const rowY = topPad + idx * rowHeight;
    const plannedWidth = round2(clamp((plannedMin / maxMinutes) * plotWidth, 0, plotWidth));
    const loggedWidth = round2(clamp((loggedMin / maxMinutes) * plotWidth, 0, plotWidth));
    return {
      id: cat.category_id || `cat_${idx}`,
      name: cat.name || "Category",
      color: sanitizeHexColor(cat.color, "#2F66D0"),
      plannedMinutes: plannedMin,
      loggedMinutes: loggedMin,
      plannedWidth,
      loggedWidth,
      actualWidth: loggedWidth,
      rowY,
      isUnlogged: false,
    };
  });

  const unloggedRowY = topPad + categories.length * rowHeight;
  const unloggedWidth = round2(
    clamp((unloggedMinutes / maxMinutes) * plotWidth, 0, plotWidth)
  );
  const unloggedPct =
    totalBudget > 0 ? Math.round((unloggedMinutes / totalBudget) * 100) : 0;

  const unloggedRow = {
    id: "__unlogged__",
    name: "Unlogged",
    color: "#DDD9CE",
    plannedMinutes: 0,
    loggedMinutes: unloggedMinutes,
    unloggedMinutes,
    plannedWidth: 0,
    loggedWidth: unloggedWidth,
    actualWidth: unloggedWidth,
    unloggedWidth,
    unloggedPct,
    rowY: unloggedRowY,
    isUnlogged: true,
  };

  rows.push(unloggedRow);

  const height = topPad * 2 + rows.length * rowHeight;
  return {
    width,
    height,
    barStartX,
    plotWidth,
    rowHeight,
    maxMinutes,
    totalBudgetMinutes: totalBudget,
    totalLoggedMinutes: totalLogged,
    unloggedMinutes,
    rows,
    unloggedRow,
  };
}

export const computePlanVsActualBars = computePlanVsActualGeometry;

export function renderPlanVsActualChart(planVsActual = {}, opts = {}, docArg = null) {
  const doc = resolveDoc(opts, docArg);
  const geom = computePlanVsActualGeometry(planVsActual, opts);
  const children = [
    svgEl("title", { text: "Planned versus actual minutes with explicit unlogged time" }, [], doc),
  ];

  for (const row of geom.rows) {
    const labelText =
      row.name.length > 15 ? `${row.name.slice(0, 14)}…` : row.name;
    const rowGroup = [
      svgEl(
        "text",
        {
          x: 4,
          y: row.rowY + 24,
          class: "chart-axis-label",
          text: labelText,
        },
        [],
        doc
      ),
    ];

    if (row.isUnlogged) {
      rowGroup.push(
        svgEl(
          "rect",
          {
            x: geom.barStartX,
            y: row.rowY + 14,
            width: geom.plotWidth,
            height: 14,
            rx: 4,
            class: "chart-bar-track",
          },
          [],
          doc
        ),
        svgEl(
          "rect",
          {
            x: geom.barStartX,
            y: row.rowY + 14,
            width: row.unloggedWidth,
            height: 14,
            rx: 4,
            class: "chart-bar-unlogged",
            "data-series": "unlogged",
          },
          [],
          doc
        ),
        svgEl(
          "text",
          {
            x: geom.barStartX + geom.plotWidth + 6,
            y: row.rowY + 25,
            class: "chart-value-label",
            text: `${Math.round(row.unloggedMinutes)}m`,
          },
          [],
          doc
        )
      );
    } else {
      rowGroup.push(
        svgEl(
          "rect",
          {
            x: geom.barStartX,
            y: row.rowY + 10,
            width: row.plannedWidth,
            height: 8,
            rx: 3,
            class: "chart-bar-planned",
            "data-series": "planned",
          },
          [],
          doc
        ),
        svgEl(
          "rect",
          {
            x: geom.barStartX,
            y: row.rowY + 21,
            width: row.loggedWidth,
            height: 12,
            rx: 4,
            fill: row.color,
            "data-series": "actual",
          },
          [],
          doc
        ),
        svgEl(
          "text",
          {
            x: geom.barStartX + geom.plotWidth + 6,
            y: row.rowY + 29,
            class: "chart-value-label",
            text: `${Math.round(row.loggedMinutes)}/${Math.round(row.plannedMinutes)}m`,
          },
          [],
          doc
        )
      );
    }

    children.push(
      svgEl(
        "g",
        { "data-row-id": row.id },
        rowGroup,
        doc
      )
    );
  }

  return svgEl(
    "svg",
    {
      class: "plan-chart-svg",
      viewBox: `0 0 ${geom.width} ${geom.height}`,
      role: "img",
      "aria-label": "Plan versus actual category bars including unlogged time",
    },
    children,
    doc
  );
}

/* 3. Monday–Sunday Capacity Strip */
export function computeCapacityStripGeometry(days = [], opts = {}) {
  const width = nonNeg(opts.width) || 336;
  const height = nonNeg(opts.height) || 126;
  const list = Array.isArray(days) ? days.slice(0, 7) : [];
  const count = Math.max(1, list.length);
  const colWidth = round2(width / count);
  const barWidth = 22;
  const trackTopY = 24;
  const trackBottomY = 92;
  const maxBarHeight = trackBottomY - trackTopY;

  let maxScale = 1;
  for (const d of list) {
    maxScale = Math.max(
      maxScale,
      nonNeg(d.budget_minutes) * 1.25,
      nonNeg(d.committed_minutes)
    );
  }

  const columns = list.map((d, idx) => {
    const committed = nonNeg(d.committed_minutes);
    const budget = nonNeg(d.budget_minutes);
    const overloaded =
      Boolean(d.overloaded) || (budget > 0 && committed > budget);
    const overflowMinutes = Math.max(0, committed - budget);
    const centerX = round2(colWidth * idx + colWidth / 2);
    const barX = round2(centerX - barWidth / 2);
    const committedHeight = round2(
      clamp((committed / maxScale) * maxBarHeight, 0, maxBarHeight)
    );
    const committedY = round2(trackBottomY - committedHeight);
    const budgetLineY = round2(
      trackBottomY - clamp((budget / maxScale) * maxBarHeight, 0, maxBarHeight)
    );

    return {
      date: d.date || "",
      weekday: d.weekday || ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][idx] || "",
      committedMinutes: committed,
      budgetMinutes: budget,
      overloaded,
      overflowMinutes,
      centerX,
      barX,
      barWidth,
      committedY,
      committedHeight,
      budgetLineY,
      marker: overloaded ? { cx: centerX, cy: 11, overflowMinutes } : null,
    };
  });

  return {
    width,
    height,
    trackTopY,
    trackBottomY,
    maxBarHeight,
    maxScale,
    columns,
  };
}

export function renderCapacityStripChart(days = [], opts = {}, docArg = null) {
  const doc = resolveDoc(opts, docArg);
  const geom = computeCapacityStripGeometry(days, opts);
  const children = [
    svgEl("title", { text: "Monday to Sunday committed minutes versus daily budget" }, [], doc),
  ];

  for (const col of geom.columns) {
    const colChildren = [
      svgEl(
        "rect",
        {
          x: col.barX,
          y: geom.trackTopY,
          width: col.barWidth,
          height: geom.maxBarHeight,
          rx: 5,
          class: "chart-bar-track",
        },
        [],
        doc
      ),
      svgEl(
        "rect",
        {
          x: col.barX,
          y: col.committedY,
          width: col.barWidth,
          height: col.committedHeight,
          rx: 5,
          class: col.overloaded
            ? "capacity-bar capacity-bar--overloaded"
            : "capacity-bar",
        },
        [],
        doc
      ),
      svgEl(
        "line",
        {
          x1: round2(col.barX - 3),
          y1: col.budgetLineY,
          x2: round2(col.barX + col.barWidth + 3),
          y2: col.budgetLineY,
          class: "capacity-budget-line",
        },
        [],
        doc
      ),
      svgEl(
        "text",
        {
          x: col.centerX,
          y: 108,
          "text-anchor": "middle",
          class: "chart-axis-label",
          text: col.weekday,
        },
        [],
        doc
      ),
      svgEl(
        "text",
        {
          x: col.centerX,
          y: 121,
          "text-anchor": "middle",
          class: "chart-value-label",
          text: `${Math.round(col.committedMinutes)}m`,
        },
        [],
        doc
      ),
    ];

    if (col.marker) {
      colChildren.push(
        svgEl(
          "circle",
          {
            cx: col.marker.cx,
            cy: col.marker.cy,
            r: 4.5,
            class: "capacity-overload-dot",
          },
          [],
          doc
        )
      );
    }

    children.push(
      svgEl(
        "g",
        {
          "data-weekday": col.weekday,
          "data-date": col.date,
          "data-overloaded": col.overloaded ? "true" : "false",
        },
        colChildren,
        doc
      )
    );
  }

  return svgEl(
    "svg",
    {
      class: "capacity-chart-svg",
      viewBox: `0 0 ${geom.width} ${geom.height}`,
      role: "img",
      "aria-label": "Weekly capacity strip comparing committed minutes to daily budget",
    },
    children,
    doc
  );
}

export const renderCapacityStrip = renderCapacityStripChart;

/* 4. Goal Measurement SVG Line Chart (Values + Target Line + OLS Linear Trend) */
function parseValidEpochDay(localDate) {
  if (typeof localDate !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(localDate)) {
    return null;
  }
  const [y, m, d] = localDate.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d));
  if (
    !Number.isFinite(dt.getTime()) ||
    dt.getUTCFullYear() !== y ||
    dt.getUTCMonth() !== m - 1 ||
    dt.getUTCDate() !== d
  ) {
    return null;
  }
  return Math.floor(dt.getTime() / 86400000);
}

export function computeMeasurementChartGeometry(metric = {}, measurements = [], opts = {}) {
  const width = nonNeg(opts.width) || 340;
  const height = nonNeg(opts.height) || 180;
  const plotLeft = width < 60 ? Math.min(44, Math.floor(width * 0.25)) : 44;
  const rightPad = width < 60 ? Math.floor(width * 0.15) : 16;
  const plotRight = clamp(Math.max(plotLeft + 1, width - rightPad), 0, width);
  const plotTop = height < 48 ? Math.min(18, Math.floor(height * 0.15)) : 18;
  const bottomPad = height < 48 ? Math.floor(height * 0.2) : 28;
  const plotBottom = clamp(Math.max(plotTop + 1, height - bottomPad), 0, height);
  const plotWidth = Math.max(1, plotRight - plotLeft);
  const plotHeight = Math.max(1, plotBottom - plotTop);

  const baseline = Number.isFinite(Number(metric?.baseline)) ? Number(metric.baseline) : 0;
  const target = Number.isFinite(Number(metric?.target)) ? Number(metric.target) : 100;

  const rawList = Array.isArray(measurements) ? measurements : [];
  const valid = rawList
    .map((m, idx) => {
      const val = typeof m === "number" ? m : Number(m?.value);
      const localDate = typeof m === "object" && m ? m.local_date || "" : "";
      const createdAt = typeof m === "object" && m ? m.created_at || "" : "";
      return {
        value: val,
        localDate,
        epochDay: parseValidEpochDay(localDate),
        createdAt,
        origIdx: idx,
      };
    })
    .filter((item) => Number.isFinite(item.value));

  const allDated = valid.length > 0 && valid.every((item) => item.epochDay !== null);

  valid.sort((a, b) => {
    if (allDated && a.epochDay !== b.epochDay) {
      return a.epochDay - b.epochDay;
    }
    if (a.createdAt && b.createdAt && a.createdAt !== b.createdAt) {
      return a.createdAt < b.createdAt ? -1 : 1;
    }
    return a.origIdx - b.origIdx;
  });

  const domainVals = [baseline, target, ...valid.map((v) => v.value)];
  const vLow = Math.min(...domainVals);
  const vHigh = Math.max(...domainVals);
  const span = vHigh - vLow;
  const pad = span > 0 ? span * 0.1 : 1.0;
  const yMin = vLow - pad;
  const yMax = vHigh + pad;
  const yDenom = Math.max(1e-9, yMax - yMin);

  const mapX = (rawX) => round2(clamp(rawX, 0, width));
  const mapY = (v) =>
    round2(clamp(plotBottom - ((v - yMin) / yDenom) * plotHeight, 0, height));

  const targetY = clamp(mapY(target), plotTop, plotBottom);
  const baselineY = clamp(mapY(baseline), plotTop, plotBottom);

  const n = valid.length;
  if (n === 0) {
    return {
      width,
      height,
      plotLeft,
      plotRight,
      plotTop,
      plotBottom,
      yMin: round2(yMin),
      yMax: round2(yMax),
      targetY,
      baselineY,
      points: [],
      pathD: "",
      valuePathD: "",
      trendLine: null,
    };
  }

  if (n === 1) {
    const cx = mapX(plotLeft + plotWidth / 2);
    const cy = mapY(valid[0].value);
    const singleD = `M ${cx} ${cy}`;
    return {
      width,
      height,
      plotLeft,
      plotRight,
      plotTop,
      plotBottom,
      yMin: round2(yMin),
      yMax: round2(yMax),
      targetY,
      baselineY,
      points: [{ x: cx, y: cy, value: valid[0].value, localDate: valid[0].localDate }],
      pathD: singleD,
      valuePathD: singleD,
      trendLine: null,
    };
  }

  const epochDays = allDated ? valid.map((item) => item.epochDay) : [];
  const tMin = allDated ? Math.min(...epochDays) : 0;
  const tMax = allDated ? Math.max(...epochDays) : 0;
  const useDays = allDated && tMax > tMin;

  const uVals = valid.map((_, idx) => (useDays ? epochDays[idx] - tMin : idx));
  const uMax = useDays ? tMax - tMin : n - 1;

  const points = valid.map((item, idx) => {
    const x = mapX(plotLeft + (uVals[idx] / uMax) * plotWidth);
    const y = mapY(item.value);
    return {
      x,
      y,
      u: uVals[idx],
      value: item.value,
      localDate: item.localDate,
    };
  });

  const pathD = points
    .map((pt, idx) => `${idx === 0 ? "M" : "L"} ${pt.x} ${pt.y}`)
    .join(" ");

  const uMean = uVals.reduce((acc, u) => acc + u, 0) / n;
  const vMean = points.reduce((acc, p) => acc + p.value, 0) / n;
  let sUU = 0;
  let sUV = 0;
  for (let i = 0; i < n; i += 1) {
    const du = uVals[i] - uMean;
    sUU += du * du;
    sUV += du * (points[i].value - vMean);
  }
  const slope = sUU > 0 ? sUV / sUU : 0;
  const intercept = vMean - slope * uMean;

  const vStart = clamp(intercept + slope * uVals[0], yMin, yMax);
  const vEnd = clamp(intercept + slope * uVals[n - 1], yMin, yMax);
  const startX = points[0].x;
  const endX = points[n - 1].x;
  const startY = mapY(vStart);
  const endY = mapY(vEnd);
  const trendPathD = `M ${startX} ${startY} L ${endX} ${endY}`;

  return {
    width,
    height,
    plotLeft,
    plotRight,
    plotTop,
    plotBottom,
    yMin: round2(yMin),
    yMax: round2(yMax),
    targetY,
    baselineY,
    points,
    pathD,
    valuePathD: pathD,
    trendLine: {
      startX,
      startY,
      endX,
      endY,
      slope: round2(slope),
      pathD: trendPathD,
    },
  };
}

export const computeMeasurementTrendGeometry = computeMeasurementChartGeometry;

export function renderMeasurementChart(
  metric = {},
  measurements = [],
  opts = {},
  docArg = null
) {
  const doc = resolveDoc(opts, docArg);
  const geom = computeMeasurementChartGeometry(metric, measurements, opts);
  const unit = metric?.unit ? ` ${metric.unit}` : "";
  const metricName = metric?.name || "Metric";

  const children = [
    svgEl("title", { text: `${metricName} measurement trend chart` }, [], doc),
    svgEl(
      "line",
      {
        x1: geom.plotLeft,
        y1: geom.plotBottom,
        x2: geom.plotRight,
        y2: geom.plotBottom,
        class: "trend-grid-line",
      },
      [],
      doc
    ),
    svgEl(
      "line",
      {
        x1: geom.plotLeft,
        y1: geom.targetY,
        x2: geom.plotRight,
        y2: geom.targetY,
        class: "trend-target-line",
        "data-line": "target",
      },
      [],
      doc
    ),
    svgEl(
      "text",
      {
        x: 4,
        y: clamp(geom.targetY + 4, Math.min(12, geom.height), Math.max(0, geom.height - 6)),
        class: "chart-axis-label",
        text: `${metric?.target ?? ""}${unit}`,
      },
      [],
      doc
    ),
  ];

  if (geom.trendLine) {
    children.push(
      svgEl(
        "path",
        {
          d: geom.trendLine.pathD,
          class: "trend-ols-line",
          "data-line": "trend",
        },
        [],
        doc
      )
    );
  }

  if (geom.points.length >= 2 && geom.valuePathD) {
    children.push(
      svgEl(
        "path",
        {
          d: geom.valuePathD,
          class: "trend-value-line",
          "data-line": "values",
        },
        [],
        doc
      )
    );
  }

  for (const pt of geom.points) {
    children.push(
      svgEl(
        "circle",
        {
          cx: pt.x,
          cy: pt.y,
          r: 4,
          class: "trend-point",
          "data-value": String(pt.value),
        },
        [],
        doc
      )
    );
  }

  return svgEl(
    "svg",
    {
      class: "measurement-chart-svg",
      viewBox: `0 0 ${geom.width} ${geom.height}`,
      role: "img",
      "aria-label": `${metricName} measurements and target trend`,
    },
    children,
    doc
  );
}

export const renderMeasurementTrendChart = renderMeasurementChart;

/* 6. 30-Day Habit Chain Grid (Me View) */
export const VALID_CHAIN_STATUSES = [
  "met",
  "minimum",
  "slip",
  "missed",
  "not_due",
  "pending",
];

const CHAIN_STATUS_SET = new Set(VALID_CHAIN_STATUSES);

export function computeChainGrid30dGeometry(chain30d = [], opts = {}) {
  const width = nonNeg(opts.width) || 320;
  const cols = Math.max(1, Math.trunc(nonNeg(opts.cols) || 10));
  const rows = Math.max(1, Math.trunc(nonNeg(opts.rows) || 3));
  const padX = opts.padX !== undefined ? nonNeg(opts.padX) : 8;
  const padY = opts.padY !== undefined ? nonNeg(opts.padY) : 8;
  const gap = opts.gap !== undefined ? nonNeg(opts.gap) : 6;
  const cellHeight = nonNeg(opts.cellHeight) || 20;

  const maxCells = cols * rows;
  const items = Array.isArray(chain30d) ? chain30d.slice(-maxCells) : [];
  const cellWidth = round2(Math.max(4, (width - padX * 2 - gap * (cols - 1)) / cols));
  const height = round2(padY * 2 + rows * cellHeight + gap * (rows - 1));

  const counts = {
    met: 0,
    minimum: 0,
    slip: 0,
    missed: 0,
    not_due: 0,
    pending: 0,
  };

  const cells = items.map((raw, index) => {
    const rawStatus = typeof raw?.status === "string" ? raw.status : "not_due";
    const status = CHAIN_STATUS_SET.has(rawStatus) ? rawStatus : "not_due";
    counts[status] += 1;
    const col = index % cols;
    const row = Math.floor(index / cols);
    const x = round2(padX + col * (cellWidth + gap));
    const y = round2(padY + row * (cellHeight + gap));
    return {
      index,
      col,
      row,
      x,
      y,
      cellWidth,
      cellHeight,
      rx: 5,
      local_date: typeof raw?.local_date === "string" ? raw.local_date : "",
      status,
    };
  });

  return {
    width,
    height,
    cols,
    rows,
    cells,
    counts,
  };
}

export function renderChainGrid30d(chain30d = [], opts = {}, docArg = null) {
  const doc = resolveDoc(opts, docArg);
  const geom = computeChainGrid30dGeometry(chain30d, opts);
  const summaryText = `${geom.counts.met} met, ${geom.counts.minimum} 2-min rescues, ${geom.counts.missed + geom.counts.slip} missed/slips over 30 days`;

  const children = [
    svgEl("title", { text: summaryText }, [], doc),
    ...geom.cells.map((c) =>
      svgEl(
        "rect",
        {
          x: c.x,
          y: c.y,
          width: c.cellWidth,
          height: c.cellHeight,
          rx: c.rx,
          class: `chain-cell chain-cell--${c.status}`,
          "data-date": c.local_date,
          "data-status": c.status,
        },
        [],
        doc
      )
    ),
  ];

  return svgEl(
    "svg",
    {
      class: "chain-grid-svg",
      viewBox: `0 0 ${geom.width} ${geom.height}`,
      role: "img",
      "aria-label": "30-day habit chain grid",
    },
    children,
    doc
  );
}

