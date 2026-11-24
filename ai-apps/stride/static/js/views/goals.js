/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Goals Screen: Effort-Linked Goal Cards, Directional Metrics, Nearest-Int % & SVG Measurement Trend Charts */

import { renderMeasurementChart } from "../ui/charts.js";
import { clearChildren, el, renderProgressBar } from "../ui/dom.js";
import { formatPercent } from "../ui/format.js";
import { renderHelpTip } from "../ui/tooltip.js";

function renderMetricBlock(metricEntry, localDate, actions, doc) {
  const metric = metricEntry?.metric || {};
  const measurements = Array.isArray(metricEntry?.measurements)
    ? metricEntry.measurements
    : [];
  const pct = Number(metricEntry?.progress_pct ?? 0);
  const unit = metric.unit ? ` ${metric.unit}` : "";
  const latestText =
    metricEntry?.latest_value !== null && metricEntry?.latest_value !== undefined
      ? `${metricEntry.latest_value}${unit}`
      : `Baseline ${metric.baseline}${unit}`;

  const valInput = el(
    "input",
    {
      type: "number",
      step: "any",
      required: true,
      className: "text-input tabular-nums",
      placeholder: `New value (${metric.unit || "value"})`,
      ariaLabel: `Record ${metric.name} measurement`,
    },
    [],
    doc
  );
  const noteInput = el(
    "input",
    {
      type: "text",
      className: "text-input",
      placeholder: "Note (optional)",
      ariaLabel: `Note for ${metric.name}`,
    },
    [],
    doc
  );

  return el(
    "div",
    { className: "form-stack" },
    [
      el("hr", { className: "card-divider" }, [], doc),
      el(
        "div",
        { className: "card-header" },
        [
          el(
            "h3",
            {
              className: "activity-title tabular-nums",
              text: `${metric.name}: ${latestText} → ${metric.target}${unit}`,
            },
            [],
            doc
          ),
          el(
            "div",
            { className: "pill-row" },
            [
              metricEntry?.is_due
                ? el("span", { className: "badge-chip badge-chip--info", text: `${metric.cadence} due` }, [], doc)
                : null,
              el(
                "span",
                { className: "badge-chip badge-chip--success tabular-nums", text: formatPercent(pct) },
                [],
                doc
              ),
            ],
            doc
          ),
        ],
        doc
      ),
      renderProgressBar({ value: Math.max(0, Math.min(100, pct)), max: 100, color: "#2F66D0" }, doc),
      el(
        "div",
        { className: "chart-slot" },
        [renderMeasurementChart(metric, measurements, { doc }, doc)],
        doc
      ),
      el(
        "form",
        {
          className: "form-row",
          on: {
            submit: (e) => {
              e.preventDefault();
              const raw = String(valInput.value ?? "").trim();
              if (!raw) return;
              const val = Number(raw);
              if (!Number.isFinite(val)) return;
              actions?.onLogMeasurement?.(metric.metric_id, {
                value: val,
                local_date: localDate,
                note: noteInput.value.trim(),
              });
              valInput.value = "";
              noteInput.value = "";
            },
          },
        },
        [
          valInput,
          noteInput,
          el(
            "button",
            { type: "submit", className: "pill-btn pill-btn--primary", text: "Record measurement" },
            [],
            doc
          ),
        ],
        doc
      ),
    ],
    doc
  );
}

function momentumBadgeModifier(state) {
  if (state === "achieved") return "badge-chip badge-chip--success";
  if (state === "compounding") return "badge-chip badge-chip--self";
  if (state === "plateau_stay_course") return "badge-chip badge-chip--info";
  if (state === "effort_gap") return "badge-chip badge-chip--warning";
  return "badge-chip";
}

function renderGoalCard(item, localDate, actions, doc) {
  const goal = item?.goal || {};
  const linked = Array.isArray(item?.linked_activities) ? item.linked_activities : [];
  const metrics = Array.isArray(item?.metrics) ? item.metrics : [];
  const votes30d = Number(item?.identity_votes_30d ?? 0);
  const votesTotal = Number(item?.identity_votes_total ?? 0);
  const showVoteBadge = Boolean(goal.identity_statement || votesTotal > 0 || votes30d > 0);
  const ms =
    item?.momentum_signal && typeof item.momentum_signal === "object"
      ? item.momentum_signal
      : null;

  const effortRows = linked.map((act) =>
    el(
      "li",
      { className: "switch-row" },
      [
        el("span", { className: "task-title", text: `${act.title} (${act.kind})` }, [], doc),
        el(
          "span",
          {
            className: "badge-chip badge-chip--wrap tabular-nums",
            text: `7d ${act.consistency_7d_pct ?? 0}% · 30d ${act.consistency_30d_pct ?? 0}% · ${act.current_streak ?? 0}d streak`,
          },
          [],
          doc
        ),
      ],
      doc
    )
  );

  return el(
    "article",
    { className: "card span-full" },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el("h2", { className: "card-title", text: goal.title || "Goal" }, [], doc),
          el(
            "div",
            { className: "top-bar__badges" },
            [
              showVoteBadge
                ? el(
                    "span",
                    {
                      className: "badge-chip badge-chip--self badge-chip--wrap tabular-nums",
                      text: `${votes30d} votes (30d) \u00B7 ${votesTotal} total`,
                    },
                    [],
                    doc
                  )
                : null,
              goal.target_date
                ? el("span", { className: "card-subtitle tabular-nums", text: `Target ${goal.target_date}` }, [], doc)
                : null,
            ],
            doc
          ),
        ],
        doc
      ),
      goal.identity_statement
        ? el("p", { className: "goal-identity-copy", text: goal.identity_statement }, [], doc)
        : null,
      goal.why ? el("p", { className: "muted-copy", text: `Why: ${goal.why}` }, [], doc) : null,
      ms
        ? el(
            "div",
            {
              className: "momentum-banner",
              dataset: { momentumState: ms.state || "getting_started" },
            },
            [
              el(
                "span",
                {
                  className: momentumBadgeModifier(ms.state),
                  text: ms.label || ms.state || "Momentum",
                },
                [],
                doc
              ),
              ms.summary
                ? el("p", { className: "caption-copy", text: ms.summary }, [], doc)
                : null,
            ],
            doc
          )
        : null,
      effortRows.length > 0
        ? el(
            "div",
            { className: "field-group" },
            [
              el("span", { className: "field-label", text: "Linked daily effort consistency" }, [], doc),
              el("ul", {}, effortRows, doc),
            ],
            doc
          )
        : el("p", { className: "caption-copy", text: "No activities linked yet." }, [], doc),
      ...metrics.map((m) => renderMetricBlock(m, localDate, actions, doc)),
    ],
    doc
  );
}

function renderCreateGoalCard(availableActivities, actions, openHelp, doc) {
  const titleInput = el(
    "input",
    {
      id: "goals-create-title",
      type: "text",
      className: "text-input",
      placeholder: "Goal title (e.g., Reach 68 kg)",
      required: true,
      ariaLabel: "Goal title",
    },
    [],
    doc
  );
  const whyInput = el(
    "input",
    {
      id: "goals-create-why",
      type: "text",
      className: "text-input",
      placeholder: "Why this result matters",
      required: true,
      ariaLabel: "Why this result matters",
    },
    [],
    doc
  );
  const dateInput = el(
    "input",
    {
      id: "goals-create-target-date",
      type: "date",
      className: "text-input",
      value: "2027-03-01",
      required: true,
      ariaLabel: "Target date",
    },
    [],
    doc
  );
  const identityInput = el(
    "input",
    {
      id: "goals-create-identity",
      type: "text",
      className: "text-input",
      maxLength: 160,
      placeholder: "I am a runner who protects morning energy",
      ariaLabel: "Identity statement (optional)",
    },
    [],
    doc
  );

  const selectedActIds = new Set();
  const actSwitches = availableActivities.map((act) => {
    const btn = el(
      "button",
      {
        type: "button",
        role: "switch",
        className: "pill-btn pill-btn--compact",
        text: act.title,
        attrs: { "aria-checked": "false" },
        on: {
          click: () => {
            if (selectedActIds.has(act.activity_id)) {
              selectedActIds.delete(act.activity_id);
              btn.classList.remove("is-active");
              btn.setAttribute("aria-checked", "false");
            } else {
              selectedActIds.add(act.activity_id);
              btn.classList.add("is-active");
              btn.setAttribute("aria-checked", "true");
            }
          },
        },
      },
      [],
      doc
    );
    return btn;
  });

  return el(
    "article",
    { className: "card" },
    [
      el(
        "div",
        { className: "heading-with-tip" },
        [
          el("h2", { className: "card-title", text: "Create goal linked to effort" }, [], doc),
          renderHelpTip("outcome-metrics", { onOpenArticle: openHelp }, doc),
        ],
        doc
      ),
      el(
        "form",
        {
          className: "form-stack",
          on: {
            submit: (e) => {
              e.preventDefault();
              const title = titleInput.value.trim();
              if (!title) return;
              actions?.onSaveGoal?.({
                title,
                why: whyInput.value.trim() || "Sustained health and focus",
                target_date: dateInput.value,
                identity_statement: identityInput.value.trim(),
                linked_activity_ids: Array.from(selectedActIds),
              });
              titleInput.value = "";
              whyInput.value = "";
              identityInput.value = "";
            },
          },
        },
        [
          titleInput,
          whyInput,
          el(
            "div",
            { className: "field-group" },
            [
              el("label", { className: "field-label", for: "goals-create-target-date", text: "Target date" }, [], doc),
              dateInput,
            ],
            doc
          ),
          el(
            "div",
            { className: "field-group" },
            [
              el(
                "div",
                { className: "heading-with-tip" },
                [
                  el(
                    "label",
                    {
                      className: "field-label",
                      for: "goals-create-identity",
                      text: "Identity statement (optional)",
                    },
                    [],
                    doc
                  ),
                  renderHelpTip("identity-and-plateau", { onOpenArticle: openHelp }, doc),
                ],
                doc
              ),
              identityInput,
            ],
            doc
          ),
          actSwitches.length > 0
            ? el("div", { className: "field-group" }, [
                el("span", { className: "field-label", text: "Link effort & avoid activities" }, [], doc),
                el("div", { className: "pill-row" }, actSwitches, doc),
              ], doc)
            : null,
          el("button", { type: "submit", className: "pill-btn pill-btn--primary", text: "Create goal" }, [], doc),
        ],
        doc
      ),
    ],
    doc
  );
}

function renderAddMetricCard(goals, actions, doc) {
  const validGoals = Array.isArray(goals)
    ? goals.filter((g) => g?.goal?.goal_id)
    : [];
  if (validGoals.length === 0) {
    return null;
  }
  const goalSelect = el(
    "select",
    {
      id: "goals-metric-goal",
      className: "select-input",
      value: validGoals[0]?.goal?.goal_id || "",
      ariaLabel: "Select goal for metric",
    },
    validGoals.map((g) =>
      el(
        "option",
        { value: g?.goal?.goal_id || "", text: g?.goal?.title || "Goal" },
        [],
        doc
      )
    ),
    doc
  );
  const nameInput = el(
    "input",
    {
      id: "goals-metric-name",
      type: "text",
      className: "text-input",
      placeholder: "Metric name (e.g., Body weight)",
      required: true,
      ariaLabel: "Metric name",
    },
    [],
    doc
  );
  const unitInput = el(
    "input",
    {
      id: "goals-metric-unit",
      type: "text",
      className: "text-input",
      placeholder: "Unit (kg, min, %)",
      required: true,
      ariaLabel: "Metric unit",
    },
    [],
    doc
  );
  const dirSelect = el(
    "select",
    {
      id: "goals-metric-direction",
      className: "select-input",
      value: "decrease",
      ariaLabel: "Metric direction",
    },
    [
      el("option", { value: "decrease", text: "Decrease toward target" }, [], doc),
      el("option", { value: "increase", text: "Increase toward target" }, [], doc),
    ],
    doc
  );
  const baseInput = el(
    "input",
    {
      id: "goals-metric-baseline",
      type: "number",
      step: "any",
      className: "text-input tabular-nums",
      placeholder: "Baseline",
      required: true,
      ariaLabel: "Metric baseline value",
    },
    [],
    doc
  );
  const targetInput = el(
    "input",
    {
      id: "goals-metric-target",
      type: "number",
      step: "any",
      className: "text-input tabular-nums",
      placeholder: "Target",
      required: true,
      ariaLabel: "Metric target value",
    },
    [],
    doc
  );
  const cadenceSelect = el(
    "select",
    {
      id: "goals-metric-cadence",
      className: "select-input",
      value: "daily",
      ariaLabel: "Check-in cadence",
    },
    [
      el("option", { value: "daily", text: "Daily" }, [], doc),
      el("option", { value: "weekly", text: "Weekly" }, [], doc),
      el("option", { value: "every_two_weeks", text: "Every two weeks" }, [], doc),
      el("option", { value: "monthly", text: "Monthly" }, [], doc),
    ],
    doc
  );

  return el(
    "article",
    { className: "card" },
    [
      el("h2", { className: "card-title", text: "Add measured metric" }, [], doc),
      el(
        "form",
        {
          className: "form-stack",
          on: {
            submit: (e) => {
              e.preventDefault();
              if (!goalSelect.value || !nameInput.value.trim()) return;
              actions?.onCreateMetric?.(goalSelect.value, {
                name: nameInput.value.trim(),
                unit: unitInput.value.trim() || "units",
                direction: dirSelect.value,
                baseline: Number(baseInput.value),
                target: Number(targetInput.value),
                cadence: cadenceSelect.value,
              });
              nameInput.value = "";
              unitInput.value = "";
              baseInput.value = "";
              targetInput.value = "";
            },
          },
        },
        [
          goalSelect,
          el("div", { className: "form-row" }, [nameInput, unitInput], doc),
          el("div", { className: "form-row" }, [dirSelect, cadenceSelect], doc),
          el("div", { className: "form-row" }, [baseInput, targetInput], doc),
          el("button", { type: "submit", className: "pill-btn pill-btn--primary", text: "Add metric" }, [], doc),
        ],
        doc
      ),
    ],
    doc
  );
}

export function renderGoalsView(
  container,
  { data, state, actions, onOpenHelp, onOpenArticle, doc = globalThis.document } = {}
) {
  if (!container) {
    return;
  }
  clearChildren(container);
  const openHelp =
    typeof onOpenHelp === "function"
      ? onOpenHelp
      : typeof onOpenArticle === "function"
        ? onOpenArticle
        : typeof actions?.onOpenHelp === "function"
          ? actions.onOpenHelp
          : typeof actions?.onOpenArticle === "function"
            ? actions.onOpenArticle
            : null;
  const goals = Array.isArray(data?.goals) ? data.goals : [];
  const localDate = state?.todayData?.local_date || "2026-11-22";
  const rawActivities =
    (state?.planData?.activities?.length ? state.planData.activities : null) ||
    (state?.todayData?.activities?.length ? state.todayData.activities : null) ||
    [];
  const availableActivities = rawActivities.filter((a) => a && !a.archived);

  container.appendChild(
    el(
      "div",
      { className: "goals-grid" },
      [
        ...(goals.length > 0
          ? goals.map((g) => renderGoalCard(g, localDate, actions, doc))
          : [
              el(
                "article",
                { className: "card span-full" },
                [
                  el("h2", { className: "card-title", text: "Tie daily effort to measured results" }, [], doc),
                  el("p", { className: "muted-copy", text: "Create your first goal below and attach a measurable metric." }, [], doc),
                ],
                doc
              ),
            ]),
        renderCreateGoalCard(availableActivities, actions, openHelp, doc),
        renderAddMetricCard(goals, actions, doc),
      ],
      doc
    )
  );
}
