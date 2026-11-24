/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Plan Screen: Mon–Sun Capacity Strip, 5-Period Plan-vs-Actual Chart, 100% Budget Editor, Activity CRUD & Sunday Review */

import {
  VALID_PLAN_PERIODS,
  renderCapacityStripChart,
  renderPlanVsActualChart,
} from "../ui/charts.js";
import { clearChildren, el, renderCategoryDot } from "../ui/dom.js";
import { formatMinutesShort, formatPostponeReasonLabel } from "../ui/format.js";
import { renderHelpTip } from "../ui/tooltip.js";

const PERIOD_LABELS = {
  today: "Today",
  this_week: "This week",
  last_7_days: "Last 7d",
  this_month: "This month",
  last_30_days: "Last 30d",
};

const WEEKDAY_OPTS = [
  { idx: 0, label: "Mon" },
  { idx: 1, label: "Tue" },
  { idx: 2, label: "Wed" },
  { idx: 3, label: "Thu" },
  { idx: 4, label: "Fri" },
  { idx: 5, label: "Sat" },
  { idx: 6, label: "Sun" },
];

export function parseQuickIncrements(rawText, kind = "duration") {
  if (kind === "yes_no" || kind === "avoid") {
    return [];
  }
  const tokens = String(rawText ?? "")
    .split(/[,\s]+/)
    .map((s) => s.trim())
    .filter(Boolean);
  const seen = new Set();
  const parsed = [];
  for (const tok of tokens) {
    if (!/^\d+$/.test(tok)) continue;
    const n = Number.parseInt(tok, 10);
    if (Number.isInteger(n) && n >= 1 && n <= 480 && !seen.has(n)) {
      seen.add(n);
      parsed.push(n);
    }
  }
  if (parsed.length > 0) {
    return parsed;
  }
  return kind === "count" ? [1] : [15, 30, 60];
}

function renderCapacityCard(plan, openHelp, doc) {
  const strip = Array.isArray(plan.capacity_strip) ? plan.capacity_strip : [];
  const overloadedDays = strip.filter(
    (d) => Boolean(d.overloaded) || (Number(d.budget_minutes) > 0 && Number(d.committed_minutes) > Number(d.budget_minutes))
  );

  return el(
    "article",
    { className: "card span-full" },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el(
            "div",
            { className: "heading-with-tip" },
            [
              el("h2", { className: "card-title", text: "Monday – Sunday capacity" }, [], doc),
              renderHelpTip("capacity-strip", { onOpenArticle: openHelp }, doc),
            ],
            doc
          ),
          overloadedDays.length > 0
            ? el(
                "span",
                {
                  className: "badge-chip badge-chip--danger tabular-nums",
                  text: `${overloadedDays.length} overloaded day${overloadedDays.length > 1 ? "s" : ""}`,
                },
                [],
                doc
              )
            : el("span", { className: "badge-chip badge-chip--success", text: "Within daily budget" }, [], doc),
        ],
        doc
      ),
      strip.length > 0
        ? el("div", { className: "chart-slot" }, [renderCapacityStripChart(strip, { doc }, doc)], doc)
        : el("p", { className: "muted-copy", text: "Capacity strip populates once budget and activities are set." }, [], doc),
    ],
    doc
  );
}

function renderPlanVsActualCard(plan, selectedPeriod, actions, doc) {
  const pva = plan.plan_vs_actual || {
    total_budget_minutes: 0,
    total_logged_minutes: 0,
    unlogged_minutes: 0,
    categories: [],
  };

  const periodButtons = VALID_PLAN_PERIODS.map((period) =>
    el(
      "button",
      {
        type: "button",
        className: period === selectedPeriod ? "pill-btn is-active" : "pill-btn",
        text: PERIOD_LABELS[period] || period,
        on: { click: () => actions?.onSelectPeriod?.(period) },
      },
      [],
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
          el("h2", { className: "card-title", text: "Plan vs actual & unlogged time" }, [], doc),
          el(
            "span",
            {
              className: "card-subtitle tabular-nums",
              text: `${formatMinutesShort(pva.total_logged_minutes)} logged / ${formatMinutesShort(pva.total_budget_minutes)} planned (${formatMinutesShort(pva.unlogged_minutes)} unlogged)`,
            },
            [],
            doc
          ),
        ],
        doc
      ),
      el("div", { className: "pill-row" }, periodButtons, doc),
      el("div", { className: "chart-slot" }, [renderPlanVsActualChart(pva, { doc }, doc)], doc),
    ],
    doc
  );
}

function renderWeekTasksCard(plan, doc) {
  const weekTasks = (Array.isArray(plan.week_tasks) ? plan.week_tasks : []).filter(
    (t) => t && t.status !== "archived"
  );
  if (weekTasks.length === 0) {
    return null;
  }
  const catColorMap = new Map(
    (Array.isArray(plan.categories) ? plan.categories : []).map((c) => [c.category_id, c.color])
  );
  const rows = weekTasks.map((task) => {
    const isDone = task.status === "done";
    const color = task.category_color || catColorMap.get(task.category_id) || "#2F66D0";
    const dateLabel = task.planned_date || task.due_date || "This week";
    return el(
      "li",
      { className: "switch-row" },
      [
        el(
          "div",
          { className: "task-title-wrap" },
          [
            renderCategoryDot(color, 11, doc),
            el(
              "span",
              { className: isDone ? "task-title is-done" : "task-title", text: task.title },
              [],
              doc
            ),
            task.sender_name
              ? el("span", { className: "sender-pill", text: `from ${task.sender_name}` }, [], doc)
              : null,
            el("span", { className: "caption-copy tabular-nums", text: `(${dateLabel})` }, [], doc),
          ],
          doc
        ),
        el(
          "span",
          {
            className: isDone
              ? "badge-chip badge-chip--success tabular-nums"
              : "badge-chip tabular-nums",
            text: `${task.estimated_minutes ?? 15}m · ${isDone ? "done" : "todo"}`,
          },
          [],
          doc
        ),
      ],
      doc
    );
  });
  return el(
    "article",
    { className: "card span-full" },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el("h2", { className: "card-title", text: "Scheduled week tasks" }, [], doc),
          el("span", { className: "badge-chip tabular-nums", text: `${weekTasks.length} scheduled` }, [], doc),
        ],
        doc
      ),
      el("ul", { className: "task-list" }, rows, doc),
    ],
    doc
  );
}

function renderBudgetEditorCard(plan, actions, openHelp, doc) {
  const categories = (Array.isArray(plan.categories) ? plan.categories : []).filter(
    (c) => !c.archived
  );
  const budget = plan.budget || { tracked_hours_per_day: 10.0, allocations: [] };
  const allocMap = new Map(
    (Array.isArray(budget.allocations) ? budget.allocations : []).map((a) => [
      a.category_id,
      Number(a.percent || 0),
    ])
  );

  const hoursInput = el(
    "input",
    {
      id: "plan-tracked-hours",
      type: "number",
      step: "0.5",
      min: "1",
      max: "24",
      className: "text-input tabular-nums",
      value: budget.tracked_hours_per_day ?? 10,
      ariaLabel: "Tracked hours per day",
    },
    [],
    doc
  );

  const sumBadge = el("span", { className: "badge-chip tabular-nums", text: "Total: 100%" }, [], doc);
  const allocInputs = [];

  const updateSum = () => {
    const total = allocInputs.reduce((acc, item) => acc + (Number(item.input.value) || 0), 0);
    const rounded = Math.round(total * 10) / 10;
    const isExact = Math.abs(total - 100) < 1e-4;
    sumBadge.textContent = `Total: ${rounded}%`;
    sumBadge.className = isExact
      ? "badge-chip badge-chip--success tabular-nums"
      : "badge-chip badge-chip--danger tabular-nums";
  };

  const rows = categories.map((cat) => {
    const pctVal = allocMap.has(cat.category_id) ? allocMap.get(cat.category_id) : 0;
    const pctInput = el(
      "input",
      {
        type: "number",
        step: "1",
        min: "0",
        max: "100",
        className: "text-input tabular-nums",
        value: pctVal,
        ariaLabel: `${cat.name} budget percentage`,
        on: { input: updateSum },
      },
      [],
      doc
    );
    allocInputs.push({ category_id: cat.category_id, input: pctInput });

    return el(
      "div",
      { className: "switch-row" },
      [
        el(
          "div",
          { className: "legend-item" },
          [renderCategoryDot(cat.color, 11, doc), el("span", { text: cat.name }, [], doc)],
          doc
        ),
        pctInput,
      ],
      doc
    );
  });

  updateSum();

  const form = el(
    "form",
    {
      className: "form-stack",
      on: {
        submit: (e) => {
          e.preventDefault();
          actions?.onSaveBudget?.({
            tracked_hours_per_day: Number(hoursInput.value) || 10,
            allocations: allocInputs.map((item) => ({
              category_id: item.category_id,
              percent: Number(item.input.value) || 0,
            })),
          });
        },
      },
    },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el(
            "div",
            { className: "heading-with-tip" },
            [
              el("h2", { className: "card-title", text: "Daily time budget (must total 100%)" }, [], doc),
              renderHelpTip("master-time-budget", { onOpenArticle: openHelp }, doc),
            ],
            doc
          ),
          sumBadge,
        ],
        doc
      ),
      el(
        "div",
        { className: "field-group" },
        [
          el("label", { className: "field-label", for: "plan-tracked-hours", text: "Tracked hours per day" }, [], doc),
          hoursInput,
        ],
        doc
      ),
      ...rows,
      el(
        "button",
        { type: "submit", className: "pill-btn pill-btn--primary", text: "Save time budget" },
        [],
        doc
      ),
    ],
    doc
  );

  return el("article", { className: "card" }, [form], doc);
}

const STARTER_CHIPS = [
  "Put on shoes",
  "Open notebook",
  "Fill water bottle",
  "2m tidy reset",
];

function setDetailsOpenAttr(detailsNode, isOpen) {
  const flag = Boolean(isOpen);
  detailsNode.open = flag;
  if (flag) {
    detailsNode.setAttribute("open", "");
  } else if (typeof detailsNode.removeAttribute === "function") {
    detailsNode.removeAttribute("open");
  }
}

function setFieldHidden(node, isHidden) {
  const flag = Boolean(isHidden);
  node.hidden = flag;
  if (flag) {
    node.setAttribute("hidden", "");
  } else if (typeof node.removeAttribute === "function") {
    node.removeAttribute("hidden");
  }
}

function renderActivityEditorCard(plan, actions, openHelp, doc) {
  const categories = (Array.isArray(plan.categories) ? plan.categories : []).filter(
    (c) => !c.archived
  );
  const activities = (Array.isArray(plan.activities) ? plan.activities : []).filter(
    (a) => !a.archived
  );

  let editingActivityId = null;

  const titleInput = el(
    "input",
    {
      id: "plan-activity-title",
      type: "text",
      className: "text-input",
      placeholder: "e.g., Morning run or No sugar",
      required: true,
      ariaLabel: "Activity title",
    },
    [],
    doc
  );
  const catSelect = el(
    "select",
    {
      id: "plan-activity-category",
      className: "select-input",
      required: true,
      value: categories[0]?.category_id || "",
      ariaLabel: "Activity category",
    },
    categories.map((c) => el("option", { value: c.category_id, text: c.name }, [], doc)),
    doc
  );
  const kindSelect = el(
    "select",
    {
      id: "plan-activity-kind",
      className: "select-input",
      value: "duration",
      ariaLabel: "Activity kind",
    },
    [
      el("option", { value: "duration", text: "Duration (minutes)" }, [], doc),
      el("option", { value: "count", text: "Count" }, [], doc),
      el("option", { value: "yes_no", text: "Yes / No check" }, [], doc),
      el("option", { value: "avoid", text: "Avoid (Kept / Log slip)" }, [], doc),
    ],
    doc
  );
  const targetInput = el(
    "input",
    {
      id: "plan-activity-target",
      type: "number",
      className: "text-input tabular-nums",
      min: 1,
      max: 600,
      value: 45,
      ariaLabel: "Daily target",
    },
    [],
    doc
  );
  const incrementsInput = el(
    "input",
    {
      id: "plan-activity-increments",
      type: "text",
      className: "text-input tabular-nums",
      value: "15, 30, 60",
      placeholder: "15, 30, 60",
      ariaLabel: "Quick-add increments (minutes)",
    },
    [],
    doc
  );
  const incrementsGroup = el(
    "div",
    { className: "field-group" },
    [
      el(
        "label",
        {
          className: "field-label",
          for: "plan-activity-increments",
          text: "Quick-add increments (minutes)",
        },
        [],
        doc
      ),
      incrementsInput,
    ],
    doc
  );
  const minVerInput = el(
    "input",
    {
      id: "plan-activity-min-version",
      type: "text",
      className: "text-input",
      maxLength: 160,
      placeholder: "2-min bad-day version (optional)",
      ariaLabel: "2-minute bad-day minimum version",
    },
    [],
    doc
  );

  const starterChipButtons = STARTER_CHIPS.map((chipLabel) =>
    el(
      "button",
      {
        type: "button",
        className: "pill-chip",
        text: chipLabel,
        on: {
          click: () => {
            minVerInput.value = chipLabel;
          },
        },
      },
      [],
      doc
    )
  );

  const minVerGroup = el(
    "div",
    { className: "field-group" },
    [
      el(
        "label",
        {
          className: "field-label",
          for: "plan-activity-min-version",
          text: "2-minute bad-day minimum version",
        },
        [],
        doc
      ),
      minVerInput,
      el("div", { className: "starter-chip-row" }, starterChipButtons, doc),
    ],
    doc
  );

  const cueTimeInput = el(
    "input",
    {
      id: "plan-activity-cue-time",
      type: "time",
      className: "text-input tabular-nums",
      ariaLabel: "Cue time (optional)",
    },
    [],
    doc
  );
  const cueLocationInput = el(
    "input",
    {
      id: "plan-activity-cue-location",
      type: "text",
      className: "text-input",
      maxLength: 80,
      placeholder: "e.g., Garage rack or desk",
      ariaLabel: "Cue location (optional)",
    },
    [],
    doc
  );
  const stackAfterIdSelect = el(
    "select",
    {
      id: "plan-activity-stack-after-id",
      className: "select-input",
      ariaLabel: "Stack after habit (optional)",
    },
    [],
    doc
  );

  const rebuildStackOptions = (excludeId = null, selectedVal = "") => {
    clearChildren(stackAfterIdSelect);
    stackAfterIdSelect.appendChild(
      el("option", { value: "", text: "None", selected: !selectedVal }, [], doc)
    );
    for (const act of activities) {
      if (!act.activity_id || act.activity_id === excludeId) continue;
      stackAfterIdSelect.appendChild(
        el(
          "option",
          {
            value: act.activity_id,
            text: act.title || act.activity_id,
            selected: act.activity_id === selectedVal,
          },
          [],
          doc
        )
      );
    }
    stackAfterIdSelect.value = selectedVal || "";
  };
  rebuildStackOptions(null, "");

  const stackAfterTextInput = el(
    "input",
    {
      id: "plan-activity-stack-after-text",
      type: "text",
      className: "text-input",
      maxLength: 100,
      placeholder: "e.g., Pouring morning coffee",
      ariaLabel: "Custom cue anchor (optional)",
    },
    [],
    doc
  );
  const rewardBundleInput = el(
    "input",
    {
      id: "plan-activity-reward-bundle",
      type: "text",
      className: "text-input",
      maxLength: 120,
      placeholder: "e.g., Favorite podcast while stretching",
      ariaLabel: "Reward bundle (optional)",
    },
    [],
    doc
  );
  const identityLabelInput = el(
    "input",
    {
      id: "plan-activity-identity-label",
      type: "text",
      className: "text-input",
      maxLength: 80,
      placeholder: "e.g., Focused writer",
      ariaLabel: "Identity label (optional)",
    },
    [],
    doc
  );
  const frictionPlanInput = el(
    "input",
    {
      id: "plan-activity-friction-plan",
      type: "text",
      className: "text-input",
      maxLength: 160,
      placeholder: "e.g., Keep sweets out of sight; fruit bowl on counter",
      ariaLabel: "Friction & healthy swap plan (optional)",
    },
    [],
    doc
  );

  const buildCueFields = el(
    "div",
    { className: "form-stack" },
    [
      el(
        "div",
        { className: "form-row" },
        [
          el(
            "div",
            { className: "field-group" },
            [
              el(
                "label",
                {
                  className: "field-label",
                  for: "plan-activity-cue-time",
                  text: "Cue time (optional)",
                },
                [],
                doc
              ),
              cueTimeInput,
            ],
            doc
          ),
          el(
            "div",
            { className: "field-group" },
            [
              el(
                "label",
                {
                  className: "field-label",
                  for: "plan-activity-cue-location",
                  text: "Cue location (optional)",
                },
                [],
                doc
              ),
              cueLocationInput,
            ],
            doc
          ),
        ],
        doc
      ),
      el(
        "div",
        { className: "form-row" },
        [
          el(
            "div",
            { className: "field-group" },
            [
              el(
                "label",
                {
                  className: "field-label",
                  for: "plan-activity-stack-after-id",
                  text: "Stack after habit (optional)",
                },
                [],
                doc
              ),
              stackAfterIdSelect,
            ],
            doc
          ),
          el(
            "div",
            { className: "field-group" },
            [
              el(
                "label",
                {
                  className: "field-label",
                  for: "plan-activity-stack-after-text",
                  text: "Custom cue anchor (optional)",
                },
                [],
                doc
              ),
              stackAfterTextInput,
            ],
            doc
          ),
        ],
        doc
      ),
      el(
        "div",
        { className: "form-row" },
        [
          el(
            "div",
            { className: "field-group" },
            [
              el(
                "label",
                {
                  className: "field-label",
                  for: "plan-activity-reward-bundle",
                  text: "Reward bundle (optional)",
                },
                [],
                doc
              ),
              rewardBundleInput,
            ],
            doc
          ),
          el(
            "div",
            { className: "field-group" },
            [
              el(
                "label",
                {
                  className: "field-label",
                  for: "plan-activity-identity-label",
                  text: "Identity label (optional)",
                },
                [],
                doc
              ),
              identityLabelInput,
            ],
            doc
          ),
        ],
        doc
      ),
    ],
    doc
  );

  const avoidCueFields = el(
    "div",
    { className: "form-stack", hidden: true },
    [
      el(
        "div",
        { className: "field-group" },
        [
          el(
            "label",
            {
              className: "field-label",
              for: "plan-activity-friction-plan",
              text: "Friction & healthy swap plan (optional)",
            },
            [],
            doc
          ),
          frictionPlanInput,
        ],
        doc
      ),
    ],
    doc
  );

  const cueDrawer = el(
    "details",
    { className: "cue-drawer" },
    [
      el(
        "summary",
        {
          className: "cue-drawer__summary",
          text: "Optional cue, habit stack & swap",
        },
        [],
        doc
      ),
      el("div", { className: "cue-drawer__body" }, [buildCueFields, avoidCueFields], doc),
    ],
    doc
  );

  const syncKindVisibility = () => {
    const chosenKind = kindSelect.value || "duration";
    const isDuration = chosenKind === "duration";
    const isAvoid = chosenKind === "avoid";
    setFieldHidden(incrementsGroup, !isDuration);
    setFieldHidden(minVerGroup, isAvoid);
    setFieldHidden(buildCueFields, isAvoid);
    setFieldHidden(avoidCueFields, !isAvoid);
  };
  kindSelect.addEventListener("change", syncKindVisibility);
  syncKindVisibility();

  const selectedDays = new Set([0, 1, 2, 3, 4, 5, 6]);
  const dayButtons = WEEKDAY_OPTS.map((wd) => {
    const btn = el(
      "button",
      {
        type: "button",
        role: "switch",
        className: "pill-btn is-active pill-btn--compact",
        text: wd.label,
        attrs: { "aria-checked": "true" },
        on: {
          click: () => {
            if (selectedDays.has(wd.idx) && selectedDays.size > 1) {
              selectedDays.delete(wd.idx);
              btn.classList.remove("is-active");
              btn.setAttribute("aria-checked", "false");
            } else {
              selectedDays.add(wd.idx);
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

  const syncDayButtons = () => {
    WEEKDAY_OPTS.forEach((wd, idx) => {
      const has = selectedDays.has(wd.idx);
      dayButtons[idx].classList.toggle("is-active", has);
      dayButtons[idx].setAttribute("aria-checked", has ? "true" : "false");
    });
  };

  const submitBtn = el(
    "button",
    { type: "submit", className: "pill-btn pill-btn--primary", text: "Save activity" },
    [],
    doc
  );

  const existingRows = activities.map((a) =>
    el(
      "li",
      { className: "switch-row" },
      [
        el("span", { className: "task-title", text: `${a.title} (${a.kind}, target ${a.daily_target})` }, [], doc),
        el(
          "button",
          {
            type: "button",
            className: "pill-btn pill-btn--compact",
            text: "Edit",
            ariaLabel: `Edit ${a.title}`,
            on: {
              click: () => {
                editingActivityId = a.activity_id || null;
                titleInput.value = a.title || "";
                if (a.category_id) catSelect.value = a.category_id;
                if (a.kind) kindSelect.value = a.kind;
                targetInput.value = String(a.daily_target || 30);
                incrementsInput.value =
                  a.kind === "duration"
                    ? Array.isArray(a.quick_increments) && a.quick_increments.length > 0
                      ? a.quick_increments.join(", ")
                      : "15, 30, 60"
                    : "";
                minVerInput.value = a.minimum_version || "";
                rebuildStackOptions(editingActivityId, a.stack_after_activity_id || "");
                cueTimeInput.value = a.cue_time || "";
                cueLocationInput.value = a.cue_location || "";
                stackAfterTextInput.value = a.stack_after_text || "";
                rewardBundleInput.value = a.reward_bundle || "";
                identityLabelInput.value = a.identity_label || "";
                frictionPlanInput.value = a.friction_plan || "";
                syncKindVisibility();
                setDetailsOpenAttr(
                  cueDrawer,
                  Boolean(
                    a.cue_time ||
                      a.cue_location ||
                      a.stack_after_activity_id ||
                      a.stack_after_text ||
                      a.reward_bundle ||
                      a.identity_label ||
                      a.friction_plan
                  )
                );
                selectedDays.clear();
                const days =
                  Array.isArray(a.schedule_days) && a.schedule_days.length > 0
                    ? a.schedule_days
                    : [0, 1, 2, 3, 4, 5, 6];
                for (const d of days) selectedDays.add(d);
                syncDayButtons();
                submitBtn.textContent = "Update activity";
              },
            },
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
    { className: "card" },
    [
      el(
        "div",
        { className: "heading-with-tip" },
        [
          el("h2", { className: "card-title", text: "Activities & daily schedules" }, [], doc),
          renderHelpTip("cue-stack-and-swap", { onOpenArticle: openHelp }, doc),
        ],
        doc
      ),
      existingRows.length > 0 ? el("ul", {}, existingRows, doc) : null,
      el(
        "form",
        {
          className: "form-stack",
          on: {
            submit: (e) => {
              e.preventDefault();
              const title = titleInput.value.trim();
              const chosenCat = catSelect.value || categories[0]?.category_id || "";
              const chosenKind = kindSelect.value || "duration";
              const isAvoid = chosenKind === "avoid";
              if (!title || !chosenCat) return;
              actions?.onSaveActivity?.({
                ...(editingActivityId ? { activity_id: editingActivityId } : {}),
                title,
                category_id: chosenCat,
                kind: chosenKind,
                daily_target:
                  isAvoid || chosenKind === "yes_no"
                    ? 1
                    : Math.max(1, Number(targetInput.value) || 30),
                schedule_days: Array.from(selectedDays).sort((x, y) => x - y),
                quick_increments:
                  chosenKind === "duration"
                    ? parseQuickIncrements(incrementsInput.value, "duration")
                    : chosenKind === "count"
                      ? [1]
                      : [],
                minimum_version: isAvoid ? "" : minVerInput.value.trim(),
                identity_label: isAvoid ? "" : identityLabelInput.value.trim(),
                cue_time: isAvoid ? "" : cueTimeInput.value.trim(),
                cue_location: isAvoid ? "" : cueLocationInput.value.trim(),
                stack_after_activity_id: isAvoid ? "" : stackAfterIdSelect.value,
                stack_after_text: isAvoid ? "" : stackAfterTextInput.value.trim(),
                reward_bundle: isAvoid ? "" : rewardBundleInput.value.trim(),
                friction_plan: isAvoid ? frictionPlanInput.value.trim() : "",
              });
              editingActivityId = null;
              titleInput.value = "";
              kindSelect.value = "duration";
              incrementsInput.value = "15, 30, 60";
              minVerInput.value = "";
              rebuildStackOptions(null, "");
              cueTimeInput.value = "";
              cueLocationInput.value = "";
              stackAfterTextInput.value = "";
              rewardBundleInput.value = "";
              identityLabelInput.value = "";
              frictionPlanInput.value = "";
              setDetailsOpenAttr(cueDrawer, false);
              syncKindVisibility();
              submitBtn.textContent = "Save activity";
            },
          },
        },
        [
          titleInput,
          el("div", { className: "form-row" }, [catSelect, kindSelect, targetInput], doc),
          incrementsGroup,
          minVerGroup,
          cueDrawer,
          el("div", { className: "pill-row" }, dayButtons, doc),
          submitBtn,
        ],
        doc
      ),
    ],
    doc
  );
}

function renderWeeklyReviewCard(plan, actions, openHelp, doc) {
  const latest = plan.latest_weekly_review;
  const weekStart =
    (Array.isArray(plan.capacity_strip) && plan.capacity_strip[0]?.date) ||
    latest?.week_start_date ||
    "2026-11-16";

  const digest =
    plan.review_digest && typeof plan.review_digest === "object"
      ? plan.review_digest
      : null;
  const digestGrid = digest
    ? el(
        "div",
        { className: "stats-grid review-digest-grid" },
        [
          [
            "On-pace days (7d)",
            String(digest.on_pace_days_7d ?? 0),
          ],
          [
            "Chains rescued (7d)",
            String(digest.chains_rescued_7d ?? 0),
          ],
          [
            "Identity votes (7d)",
            String(digest.identity_votes_7d ?? 0),
          ],
          [
            "Top delay reason",
            digest.top_postpone_reason
              ? formatPostponeReasonLabel(digest.top_postpone_reason)
              : "None",
          ],
        ].map(([label, val]) =>
          el(
            "div",
            { className: "stat-tile" },
            [
              el("span", { className: "stat-tile__label", text: label }, [], doc),
              el("span", { className: "stat-tile__value tabular-nums", text: val }, [], doc),
            ],
            doc
          )
        ),
        doc
      )
    : null;

  const goldilocksItems = Array.isArray(plan.goldilocks_suggestions)
    ? plan.goldilocks_suggestions.slice(0, 3)
    : [];
  const goldilocksList =
    goldilocksItems.length > 0
      ? el(
          "div",
          { className: "goldilocks-list" },
          goldilocksItems.map((s) =>
            el(
              "div",
              { className: "goldilocks-row" },
              [
                el(
                  "div",
                  {},
                  [
                    el("span", { className: "field-label", text: s.title || "Habit" }, [], doc),
                    el("p", { className: "muted-copy", text: s.summary || "" }, [], doc),
                  ],
                  doc
                ),
                el(
                  "button",
                  {
                    type: "button",
                    className: "pill-btn pill-btn--compact",
                    text: s.rule === "add_minimum" ? "Add 2-min starter" : "Apply resize",
                    dataset: {
                      goldilocksActivity: s.activity_id || "",
                      goldilocksRule: s.rule || "",
                    },
                    on: {
                      click: () => {
                        const act = (Array.isArray(plan.activities) ? plan.activities : []).find(
                          (x) => x.activity_id === s.activity_id
                        );
                        if (!act) return;
                        actions?.onSaveActivity?.({
                          activity_id: act.activity_id,
                          title: act.title,
                          category_id: act.category_id,
                          kind: act.kind,
                          daily_target:
                            s.rule === "add_minimum" ? act.daily_target : s.suggested_target,
                          schedule_days:
                            Array.isArray(act.schedule_days) && act.schedule_days.length > 0
                              ? act.schedule_days
                              : [0, 1, 2, 3, 4, 5, 6],
                          quick_increments: Array.isArray(act.quick_increments)
                            ? act.quick_increments
                            : parseQuickIncrements("", act.kind),
                          ...(s.rule === "add_minimum"
                            ? {
                                minimum_version:
                                  s.suggested_minimum_version ||
                                  `2-min starter: ${act.title}`.slice(0, 80).trimEnd(),
                              }
                            : {}),
                        });
                      },
                    },
                  },
                  [],
                  doc
                ),
              ],
              doc
            )
          ),
          doc
        )
      : null;

  const winsInput = el(
    "textarea",
    {
      id: "plan-review-wins",
      className: "text-input",
      rows: 2,
      placeholder: "What went right on plan this week?",
      value: latest?.wins_note || "",
      ariaLabel: "Wins",
    },
    [],
    doc
  );
  const missesInput = el(
    "textarea",
    {
      id: "plan-review-misses",
      className: "text-input",
      rows: 2,
      placeholder: "Where did unlogged time or deficits show up?",
      value: latest?.misses_note || "",
      ariaLabel: "Misses",
    },
    [],
    doc
  );
  const adjustInput = el(
    "textarea",
    {
      id: "plan-review-adjustment",
      className: "text-input",
      rows: 2,
      placeholder: "One concrete adjustment for next week",
      value: latest?.adjustment_note || "",
      ariaLabel: "One adjustment for next week",
    },
    [],
    doc
  );

  return el(
    "article",
    { className: "card span-full" },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el(
            "div",
            { className: "heading-with-tip" },
            [
              el("h2", { className: "card-title", text: "5-minute Sunday weekly review" }, [], doc),
              renderHelpTip("sunday-weekly-review", { onOpenArticle: openHelp }, doc),
            ],
            doc
          ),
          el("span", { className: "card-subtitle tabular-nums", text: `Week of ${weekStart}` }, [], doc),
        ],
        doc
      ),
      digestGrid,
      goldilocksList,
      el(
        "form",
        {
          className: "form-stack",
          on: {
            submit: (e) => {
              e.preventDefault();
              actions?.onSaveWeeklyReview?.({
                week_start_date: weekStart,
                wins_note: winsInput.value.trim() || "Consistent daily tracking",
                misses_note: missesInput.value.trim() || "Afternoon drift",
                adjustment_note: adjustInput.value.trim() || "Protect morning block",
                next_week_allocations: plan.budget?.allocations?.length
                  ? plan.budget.allocations
                  : null,
              });
            },
          },
        },
        [
          el("div", { className: "field-group" }, [el("label", { className: "field-label", for: "plan-review-wins", text: "Wins" }, [], doc), winsInput], doc),
          el("div", { className: "field-group" }, [el("label", { className: "field-label", for: "plan-review-misses", text: "Misses" }, [], doc), missesInput], doc),
          el("div", { className: "field-group" }, [el("label", { className: "field-label", for: "plan-review-adjustment", text: "One adjustment for next week" }, [], doc), adjustInput], doc),
          el("button", { type: "submit", className: "pill-btn pill-btn--primary", text: "Save weekly review" }, [], doc),
        ],
        doc
      ),
    ],
    doc
  );
}

export function renderPlanView(
  container,
  { data, state, actions, onOpenHelp, onOpenArticle, doc = globalThis.document } = {}
) {
  if (!container) {
    return;
  }
  clearChildren(container);
  const plan = data || {};
  const selectedPeriod = plan.period || state?.selectedPlanPeriod || "today";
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

  container.appendChild(
    el(
      "div",
      { className: "plan-grid" },
      [
        renderCapacityCard(plan, openHelp, doc),
        renderPlanVsActualCard(plan, selectedPeriod, actions, doc),
        renderWeekTasksCard(plan, doc),
        renderBudgetEditorCard(plan, actions, openHelp, doc),
        renderActivityEditorCard(plan, actions, openHelp, doc),
        renderWeeklyReviewCard(plan, actions, openHelp, doc),
      ],
      doc
    )
  );
}
