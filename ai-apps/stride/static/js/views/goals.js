/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Objectives Hub: Phased Objective Dashboards, Blueprint Quick-Start, Weekly Commitment Bar, Metric Charts & General Habits */

import { renderMeasurementChart } from "../ui/charts.js";
import { clearChildren, el, renderProgressBar } from "../ui/dom.js";
import {
  WEEKDAY_SHORT_LABELS,
  formatDurationSecMmSs,
  formatMetricValue,
  formatPercent,
  formatScheduleSummary,
  formatVerdictBadge,
  formatWeeklyCapacityRatio,
  parseDurationMmSs,
  parseQuickIncrements,
} from "../ui/format.js";
import { renderHelpTip } from "../ui/tooltip.js";
import { STARTER_BLUEPRINT_CATALOG, openObjectiveWizard } from "./wizard.js";

function isDocumentLike(candidate) {
  return Boolean(candidate && typeof candidate.createElement === "function");
}

function safeIdSlug(raw, fallback = "item") {
  const cleaned = String(raw || fallback)
    .replace(/[^a-zA-Z0-9_-]/g, "_")
    .slice(0, 32);
  return cleaned || fallback;
}

function setNodeHidden(node, isHidden) {
  const flag = Boolean(isHidden);
  node.hidden = flag;
  if (flag) {
    node.setAttribute("hidden", "");
  } else if (typeof node.removeAttribute === "function") {
    node.removeAttribute("hidden");
  }
}

function renderWeeklyCapacityCard(weeklyCapacity, openHelp, doc) {
  if (!weeklyCapacity || typeof weeklyCapacity !== "object") {
    return null;
  }
  const plannedHrs = Number(weeklyCapacity.total_committed_hours ?? 0);
  const capHrs =
    weeklyCapacity.weekly_capacity_hours !== undefined &&
    weeklyCapacity.weekly_capacity_hours !== null
      ? Number(weeklyCapacity.weekly_capacity_hours)
      : null;
  const over = Boolean(weeklyCapacity.over_capacity);
  const ratioText = formatWeeklyCapacityRatio(plannedHrs, capHrs);

  return el(
    "div",
    {
      className: over
        ? "weekly-capacity-bar weekly-capacity-bar--over"
        : "weekly-capacity-bar",
      dataset: { weeklyCapacityBar: "true", overCapacity: over ? "true" : "false" },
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
              el("span", { className: "field-label", text: "Weekly commitment" }, [], doc),
              renderHelpTip("weekly-capacity", { onOpenArticle: openHelp }, doc),
            ],
            doc
          ),
          el(
            "span",
            {
              className: over
                ? "badge-chip badge-chip--warning tabular-nums"
                : "badge-chip badge-chip--success tabular-nums",
              text: ratioText,
            },
            [],
            doc
          ),
        ],
        doc
      ),
      capHrs && capHrs > 0
        ? renderProgressBar(
            {
              value: Math.min(plannedHrs, capHrs),
              max: capHrs,
              color: over ? "#C25B28" : "#6C9E78",
              label: `Weekly commitment ${ratioText}`,
            },
            doc
          )
        : null,
      over
        ? el(
            "p",
            {
              className: "badge-chip badge-chip--warning badge-chip--wrap",
              role: "status",
              text:
                weeklyCapacity.warning_message ||
                `Planned load exceeds ${capHrs} h/wk capacity — soft warning (saving stays enabled).`,
            },
            [],
            doc
          )
        : null,
    ],
    doc
  );
}

function renderBlueprintQuickStartCard(blueprints, onPickBlueprint, doc) {
  const list =
    Array.isArray(blueprints) && blueprints.length > 0
      ? blueprints
      : STARTER_BLUEPRINT_CATALOG;

  return el(
    "article",
    { className: "card span-full blueprint-quickstart-card", dataset: { blueprintQuickstart: "true" } },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el("h2", { className: "card-title", text: "Quick-start a phased objective" }, [], doc),
          el("span", { className: "caption-copy", text: "1-tap blueprints" }, [], doc),
        ],
        doc
      ),
      el(
        "p",
        {
          className: "muted-copy",
          text: "Pick a proven phased plan with built-in check-in rhythms, 2-min starters, and obstacle plans.",
        },
        [],
        doc
      ),
      el(
        "div",
        { className: "pill-row" },
        list.map((bp) =>
          el(
            "button",
            {
              type: "button",
              className: "pill-chip",
              text: bp.title || bp.blueprint_id,
              dataset: { blueprintChip: bp.blueprint_id },
              on: {
                click: (e) => onPickBlueprint(bp.blueprint_id, e.currentTarget),
              },
            },
            [],
            doc
          )
        ),
        doc
      ),
    ],
    doc
  );
}

function renderMetricBlock(metricEntry, goal, itemCheckpoints, goalExpectedCurves, gSlug, mIdx, localDate, actions, doc) {
  const metric = metricEntry?.metric || {};
  const measurements = Array.isArray(metricEntry?.measurements) ? metricEntry.measurements : [];
  const pct = Number(metricEntry?.progress_pct ?? 0);
  const kind = metric.measure_kind || "number";
  const latestFormatted =
    metricEntry?.latest_value !== null && metricEntry?.latest_value !== undefined
      ? formatMetricValue(metricEntry.latest_value, metric)
      : `Baseline ${formatMetricValue(metric.baseline, metric)}`;
  const targetFormatted = formatMetricValue(metric.target, metric);

  const mSlug = `${gSlug}-m${mIdx}`;
  const valId = `${mSlug}-val`;
  const noteId = `${mSlug}-note`;
  const editNameId = `${mSlug}-edit-name`;
  const editUnitId = `${mSlug}-edit-unit`;
  const editTargetId = `${mSlug}-edit-target`;
  const editCadenceId = `${mSlug}-edit-cadence`;

  const isAutoCumulative =
    kind === "cumulative" &&
    Array.isArray(metric.source_activity_ids) &&
    metric.source_activity_ids.length > 0;

  let valInput = null;
  if (kind === "ordinal" && Array.isArray(metric.ordinal_labels) && metric.ordinal_labels.length >= 2) {
    valInput = el(
      "select",
      {
        id: valId,
        className: "select-input",
        value: String(Math.round(Number(metricEntry?.latest_value ?? metric.baseline ?? 0))),
      },
      metric.ordinal_labels.map((lbl, idx) => el("option", { value: String(idx), text: lbl }, [], doc)),
      doc
    );
  } else if (kind === "duration_sec") {
    valInput = el(
      "input",
      {
        id: valId,
        type: "text",
        required: true,
        className: "text-input tabular-nums",
        placeholder: "mm:ss (e.g., 24:30)",
      },
      [],
      doc
    );
  } else {
    valInput = el(
      "input",
      {
        id: valId,
        type: "number",
        step: kind === "milestone" ? "1" : "any",
        required: true,
        className: "text-input tabular-nums",
        placeholder: `New value (${metric.unit || "value"})`,
      },
      [],
      doc
    );
  }

  const noteInput = el(
    "input",
    {
      id: noteId,
      type: "text",
      className: "text-input",
      maxlength: 300,
      placeholder: "Note (optional)",
    },
    [],
    doc
  );

  /* Inline Edit Metric form (toggled via Edit Metric button) */
  const editNameInput = el(
    "input",
    {
      id: editNameId,
      type: "text",
      className: "text-input",
      value: metric.name || "",
      required: true,
    },
    [],
    doc
  );
  const editUnitInput = el(
    "input",
    {
      id: editUnitId,
      type: "text",
      className: "text-input",
      value: metric.unit || "",
      required: true,
    },
    [],
    doc
  );
  const editTargetInput = el(
    "input",
    {
      id: editTargetId,
      type: kind === "duration_sec" ? "text" : "number",
      step: kind === "duration_sec" ? undefined : "any",
      className: "text-input tabular-nums",
      value:
        kind === "duration_sec"
          ? formatDurationSecMmSs(metric.target)
          : String(metric.target ?? ""),
      required: true,
    },
    [],
    doc
  );
  const editCadenceSelect = el(
    "select",
    {
      id: editCadenceId,
      className: "select-input",
      value: metric.cadence || "weekly",
    },
    [
      el("option", { value: "daily", text: "Daily" }, [], doc),
      el("option", { value: "weekly", text: "Weekly" }, [], doc),
      el("option", { value: "every_two_weeks", text: "Every two weeks" }, [], doc),
      el("option", { value: "monthly", text: "Monthly" }, [], doc),
    ],
    doc
  );

  const editMetricForm = el(
    "form",
    {
      className: "form-stack metric-edit-form",
      hidden: true,
      dataset: { editMetricForm: metric.metric_id || "" },
      on: {
        submit: (e) => {
          e.preventDefault();
          const parsedTarget =
            kind === "duration_sec"
              ? parseDurationMmSs(editTargetInput.value)
              : Number(editTargetInput.value);
          if (parsedTarget === null || !Number.isFinite(parsedTarget)) return;
          const handler = actions?.onUpdateMetric;
          handler?.(goal.goal_id, metric.metric_id, {
            name: editNameInput.value.trim() || metric.name,
            unit: editUnitInput.value.trim() || metric.unit,
            target: parsedTarget,
            cadence: editCadenceSelect.value,
          });
          setNodeHidden(editMetricForm, true);
        },
      },
    },
    [
      el(
        "div",
        { className: "form-row" },
        [
          el(
            "div",
            { className: "field-group" },
            [el("label", { className: "field-label", for: editNameId, text: "Metric name" }, [], doc), editNameInput],
            doc
          ),
          el(
            "div",
            { className: "field-group" },
            [el("label", { className: "field-label", for: editUnitId, text: "Unit" }, [], doc), editUnitInput],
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
                { className: "field-label", for: editTargetId, text: kind === "duration_sec" ? "Target (mm:ss)" : "Target" },
                [],
                doc
              ),
              editTargetInput,
            ],
            doc
          ),
          el(
            "div",
            { className: "field-group" },
            [el("label", { className: "field-label", for: editCadenceId, text: "Cadence" }, [], doc), editCadenceSelect],
            doc
          ),
        ],
        doc
      ),
      el(
        "div",
        { className: "pill-row" },
        [
          el("button", { type: "submit", className: "pill-btn pill-btn--primary pill-btn--compact", text: "Save metric" }, [], doc),
          el(
            "button",
            {
              type: "button",
              className: "pill-btn pill-btn--compact",
              text: "Cancel",
              on: { click: () => setNodeHidden(editMetricForm, true) },
            },
            [],
            doc
          ),
        ],
        doc
      ),
    ],
    doc
  );

  const expectedCurve =
    (Array.isArray(metricEntry?.expected_curve) && metricEntry.expected_curve.length > 0
      ? metricEntry.expected_curve
      : null) ||
    (goalExpectedCurves && metric.metric_id ? goalExpectedCurves[metric.metric_id] : null);

  return el(
    "div",
    { className: "form-stack metric-block", dataset: { metricId: metric.metric_id || "" } },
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
              text: `${metric.name || "Measure"}: ${latestFormatted} → ${targetFormatted}`,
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
              metricEntry?.projected_completion_date
                ? el(
                    "span",
                    {
                      className: "badge-chip tabular-nums",
                      text: `ETA ${metricEntry.projected_completion_date}`,
                    },
                    [],
                    doc
                  )
                : null,
              el(
                "span",
                { className: "badge-chip badge-chip--success tabular-nums", text: formatPercent(pct) },
                [],
                doc
              ),
              el(
                "button",
                {
                  type: "button",
                  className: "pill-btn pill-btn--compact",
                  text: "Edit Metric",
                  dataset: { action: "edit-metric", metricId: metric.metric_id || "" },
                  on: {
                    click: () => setNodeHidden(editMetricForm, !editMetricForm.hidden),
                  },
                },
                [],
                doc
              ),
            ],
            doc
          ),
        ],
        doc
      ),
      editMetricForm,
      renderProgressBar({ value: Math.max(0, Math.min(100, pct)), max: 100, color: goal.color || "#2F66D0" }, doc),
      el(
        "div",
        { className: "chart-slot" },
        [
          renderMeasurementChart(doc, metric, measurements, goal, {
            expectedCurve,
            checkpoints: itemCheckpoints,
          }),
        ],
        doc
      ),
      isAutoCumulative
        ? el(
            "p",
            {
              className: "caption-copy tabular-nums",
              text: `Auto-summed from linked habit logs (${metric.cumulative_source_field || "minutes"}).`,
            },
            [],
            doc
          )
        : el(
            "form",
            {
              className: "form-row",
              on: {
                submit: (e) => {
                  e.preventDefault();
                  const raw = String(valInput.value ?? "").trim();
                  if (!raw) return;
                  const val = kind === "duration_sec" ? parseDurationMmSs(raw) : Number(raw);
                  if (val === null || !Number.isFinite(val)) return;
                  const logFn = actions?.onLogMeasurement || actions?.onRecordMeasurement;
                  logFn?.(metric.metric_id, {
                    value: val,
                    local_date: localDate,
                    note: noteInput.value.trim(),
                  });
                  if (kind !== "ordinal") {
                    valInput.value = "";
                  }
                  noteInput.value = "";
                },
              },
            },
            [
              el(
                "div",
                { className: "field-group" },
                [
                  el(
                    "label",
                    { className: "field-label", for: valId, text: `Record ${metric.name || "measure"}` },
                    [],
                    doc
                  ),
                  valInput,
                ],
                doc
              ),
              el(
                "div",
                { className: "field-group" },
                [el("label", { className: "field-label", for: noteId, text: "Note (optional)" }, [], doc), noteInput],
                doc
              ),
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

function renderGoalCard(item, gIdx, localDate, tone, allActivities, actions, doc) {
  const goal = item?.goal || {};
  const gSlug = `g-${gIdx}-${safeIdSlug(goal.goal_id, "obj")}`;
  const linked = Array.isArray(item?.linked_activities) ? item.linked_activities : [];
  const linkedTasks = Array.isArray(item?.linked_tasks) ? item.linked_tasks : [];
  const metrics = Array.isArray(item?.metrics) ? item.metrics : [];
  const phases = Array.isArray(goal.phases) ? goal.phases : [];
  const activePhase = item?.active_phase || null;
  const diag = item?.diagnostic && typeof item.diagnostic === "object" ? item.diagnostic : null;
  const verdictBadge = formatVerdictBadge(diag?.verdict || "getting_started", tone);

  const votes30d = Number(item?.identity_votes_30d ?? 0);
  const votesTotal = Number(item?.identity_votes_total ?? 0);
  const showVoteBadge = Boolean(goal.identity_statement || votesTotal > 0 || votes30d > 0);
  const isHousehold = goal.visibility === "household";
  const isPaused = goal.status === "paused";
  const showExtendCta = Boolean(
    activePhase &&
      (diag?.phase_transition_warning ||
        (diag && Number.isFinite(Number(diag.adherence_pct)) && Number(diag.adherence_pct) < 70))
  );

  /* Inline Edit Objective Form */
  const editTitleId = `${gSlug}-edit-title`;
  const editWhyId = `${gSlug}-edit-why`;
  const editIdStmtId = `${gSlug}-edit-identity`;
  const editTargetDateId = `${gSlug}-edit-target`;
  const editVisId = `${gSlug}-edit-visibility`;
  const editShareMsId = `${gSlug}-edit-share-ms`;

  const editTitleInput = el("input", { id: editTitleId, type: "text", className: "text-input", value: goal.title || "", required: true }, [], doc);
  const editWhyInput = el("input", { id: editWhyId, type: "text", className: "text-input", value: goal.why || "" }, [], doc);
  const editIdentityInput = el("input", { id: editIdStmtId, type: "text", className: "text-input", maxlength: 160, value: goal.identity_statement || "" }, [], doc);
  const editDateInput = el("input", { id: editTargetDateId, type: "date", className: "text-input tabular-nums", value: goal.target_date || "" }, [], doc);
  const editVisSelect = el(
    "select",
    { id: editVisId, className: "select-input", value: isHousehold ? "household" : "private" },
    [
      el("option", { value: "private", text: "Private (only me)" }, [], doc),
      el("option", { value: "household", text: "Shared with Family" }, [], doc),
    ],
    doc
  );
  const editShareMsCheck = el(
    "input",
    { id: editShareMsId, type: "checkbox", checked: Boolean(goal.share_measurements_with_household) },
    [],
    doc
  );

  const editGoalForm = el(
    "form",
    {
      className: "form-stack goal-edit-form",
      hidden: true,
      dataset: { editGoalForm: goal.goal_id || "" },
      on: {
        submit: (e) => {
          e.preventDefault();
          const vis = editVisSelect.value === "household" ? "household" : "private";
          actions?.onSaveGoal?.({
            goal_id: goal.goal_id,
            title: editTitleInput.value.trim() || goal.title,
            why: editWhyInput.value.trim(),
            identity_statement: editIdentityInput.value.trim(),
            target_date: editDateInput.value || null,
            visibility: vis,
            share_measurements_with_household: vis === "household" && Boolean(editShareMsCheck.checked),
            status: goal.status || "active",
          });
          setNodeHidden(editGoalForm, true);
        },
      },
    },
    [
      el("div", { className: "field-group" }, [el("label", { className: "field-label", for: editTitleId, text: "Objective title" }, [], doc), editTitleInput], doc),
      el("div", { className: "field-group" }, [el("label", { className: "field-label", for: editWhyId, text: "Why it matters" }, [], doc), editWhyInput], doc),
      el("div", { className: "field-group" }, [el("label", { className: "field-label", for: editIdStmtId, text: "Identity statement" }, [], doc), editIdentityInput], doc),
      el(
        "div",
        { className: "form-row" },
        [
          el("div", { className: "field-group" }, [el("label", { className: "field-label", for: editTargetDateId, text: "Target date" }, [], doc), editDateInput], doc),
          el("div", { className: "field-group" }, [el("label", { className: "field-label", for: editVisId, text: "Visibility" }, [], doc), editVisSelect], doc),
        ],
        doc
      ),
      el(
        "div",
        { className: "switch-row" },
        [el("label", { className: "field-label", for: editShareMsId, text: "Share measurements with household" }, [], doc), editShareMsCheck],
        doc
      ),
      el(
        "div",
        { className: "pill-row" },
        [
          el("button", { type: "submit", className: "pill-btn pill-btn--primary pill-btn--compact", text: "Save objective" }, [], doc),
          el(
            "button",
            {
              type: "button",
              className: "pill-btn pill-btn--compact",
              text: "Cancel",
              on: { click: () => setNodeHidden(editGoalForm, true) },
            },
            [],
            doc
          ),
        ],
        doc
      ),
    ],
    doc
  );

  /* Phase timeline strip */
  const phaseStrip =
    phases.length > 0
      ? el(
          "div",
          { className: "field-group phase-timeline-wrap", dataset: { phaseTimeline: goal.goal_id || "" } },
          [
            el("span", { className: "field-label", text: "Phase timeline" }, [], doc),
            el(
              "div",
              { className: "pill-row phase-timeline-strip" },
              phases.map((p) => {
                const isActive = activePhase && p.phase_id === activePhase.phase_id;
                return el(
                  "span",
                  {
                    className: isActive
                      ? "badge-chip badge-chip--info tabular-nums is-active"
                      : "badge-chip tabular-nums",
                    text: `${p.title} (${p.start_date}–${p.end_date})`,
                    dataset: { phaseId: p.phase_id || "", phaseActive: isActive ? "true" : "false" },
                  },
                  [],
                  doc
                );
              }),
              doc
            ),
            showExtendCta
              ? el(
                  "button",
                  {
                    type: "button",
                    className: "pill-btn pill-btn--compact",
                    text: "Extend Current Phase (+1 wk)",
                    dataset: { action: "extend-phase", goalId: goal.goal_id || "", phaseId: activePhase.phase_id || "" },
                    on: {
                      click: () =>
                        actions?.onExtendPhase?.(goal.goal_id, {
                          phase_id: activePhase.phase_id,
                          extra_days: 7,
                          shift_target_date: true,
                        }),
                    },
                  },
                  [],
                  doc
                )
              : null,
          ],
          doc
        )
      : null;

  /* Expandable Habits & Milestone Tasks drawer (ZERO interactive controls inside <summary>!) */
  const habitById = new Map(allActivities.map((a) => [a.activity_id, a]));
  const habitRows = linked.map((actSummary) => {
    const fullAct = habitById.get(actSummary.activity_id) || actSummary;
    const schedSummary = formatScheduleSummary(fullAct);
    return el(
      "li",
      { className: "switch-row" },
      [
        el(
          "div",
          { className: "field-group" },
          [
            el("span", { className: "task-title", text: `${actSummary.title} (${schedSummary})` }, [], doc),
            Array.isArray(fullAct.if_then_plans) && fullAct.if_then_plans.length > 0
              ? el(
                  "span",
                  {
                    className: "caption-copy",
                    text: `If ${fullAct.if_then_plans[0].trigger}, then ${fullAct.if_then_plans[0].action}`,
                  },
                  [],
                  doc
                )
              : null,
          ],
          doc
        ),
        el(
          "span",
          {
            className: "badge-chip badge-chip--wrap tabular-nums",
            text: `7d ${actSummary.consistency_7d_pct ?? 0}% · 30d ${actSummary.consistency_30d_pct ?? 0}% · ${actSummary.current_streak ?? 0} streak`,
          },
          [],
          doc
        ),
      ],
      doc
    );
  });

  const addHabitTitleId = `${gSlug}-h-title`;
  const addHabitModeId = `${gSlug}-h-mode`;
  const addHabitFreqId = `${gSlug}-h-freq`;
  const addHabitTargetId = `${gSlug}-h-target`;
  const addHabitMinId = `${gSlug}-h-min`;
  const addHabitTrigId = `${gSlug}-h-if`;
  const addHabitActId = `${gSlug}-h-then`;

  const addHabitTitle = el("input", { id: addHabitTitleId, type: "text", className: "text-input", placeholder: "New linked habit title", required: true }, [], doc);
  const addHabitMode = el(
    "select",
    { id: addHabitModeId, className: "select-input", value: "times_per_week" },
    [
      el("option", { value: "fixed_days", text: "Fixed weekdays" }, [], doc),
      el("option", { value: "times_per_week", text: "Times per week" }, [], doc),
      el("option", { value: "every_n_days", text: "Every N days" }, [], doc),
      el("option", { value: "times_per_month", text: "Times per month" }, [], doc),
    ],
    doc
  );
  const addHabitFreq = el("input", { id: addHabitFreqId, type: "number", min: 1, max: 31, className: "text-input tabular-nums", value: 3 }, [], doc);
  const addHabitTarget = el("input", { id: addHabitTargetId, type: "number", min: 1, max: 600, className: "text-input tabular-nums", value: 30 }, [], doc);
  const addHabitMin = el("input", { id: addHabitMinId, type: "text", className: "text-input", placeholder: "2-min bad-day starter (optional)" }, [], doc);
  const addHabitTrig = el("input", { id: addHabitTrigId, type: "text", className: "text-input", placeholder: "If obstacle (optional)" }, [], doc);
  const addHabitThen = el("input", { id: addHabitActId, type: "text", className: "text-input", placeholder: "Then backup action (optional)" }, [], doc);

  const addHabitForm = el(
    "form",
    {
      className: "form-stack",
      on: {
        submit: (e) => {
          e.preventDefault();
          const title = addHabitTitle.value.trim();
          if (!title) return;
          const mode = addHabitMode.value || "times_per_week";
          const ifThen =
            addHabitTrig.value.trim() && addHabitThen.value.trim()
              ? [{ trigger: addHabitTrig.value.trim(), action: addHabitThen.value.trim() }]
              : [];
          actions?.onSaveActivity?.({
            title,
            goal_id: goal.goal_id,
            category_id: goal.category_id || null,
            kind: "duration",
            daily_target: Math.max(1, Number(addHabitTarget.value) || 30),
            schedule_mode: mode,
            frequency_target: mode === "fixed_days" ? null : Math.max(1, Number(addHabitFreq.value) || 3),
            schedule_days: [0, 1, 2, 3, 4, 5, 6],
            quick_increments: [15, 30, 60],
            minimum_version: addHabitMin.value.trim(),
            if_then_plans: ifThen,
          });
          addHabitTitle.value = "";
          addHabitMin.value = "";
          addHabitTrig.value = "";
          addHabitThen.value = "";
        },
      },
    },
    [
      el("div", { className: "field-group" }, [el("label", { className: "field-label", for: addHabitTitleId, text: "Add linked habit" }, [], doc), addHabitTitle], doc),
      el(
        "div",
        { className: "form-row" },
        [
          el("div", { className: "field-group" }, [el("label", { className: "field-label", for: addHabitModeId, text: "Schedule mode" }, [], doc), addHabitMode], doc),
          el("div", { className: "field-group" }, [el("label", { className: "field-label", for: addHabitFreqId, text: "Frequency" }, [], doc), addHabitFreq], doc),
          el("div", { className: "field-group" }, [el("label", { className: "field-label", for: addHabitTargetId, text: "Minutes" }, [], doc), addHabitTarget], doc),
        ],
        doc
      ),
      el("div", { className: "field-group" }, [el("label", { className: "field-label", for: addHabitMinId, text: "2-min starter" }, [], doc), addHabitMin], doc),
      el(
        "div",
        { className: "form-row" },
        [
          el("div", { className: "field-group" }, [el("label", { className: "field-label", for: addHabitTrigId, text: "If trigger" }, [], doc), addHabitTrig], doc),
          el("div", { className: "field-group" }, [el("label", { className: "field-label", for: addHabitActId, text: "Then action" }, [], doc), addHabitThen], doc),
        ],
        doc
      ),
      el("button", { type: "submit", className: "pill-btn pill-btn--compact", text: "Add linked habit" }, [], doc),
    ],
    doc
  );

  const taskRows = linkedTasks.map((t) => {
    const isDone = t.status === "done";
    return el(
      "li",
      { className: "switch-row" },
      [
        el(
          "div",
          { className: "field-group" },
          [
            el("span", { className: isDone ? "task-title is-done" : "task-title", text: t.title }, [], doc),
            t.phase_label || t.due_date
              ? el(
                  "span",
                  {
                    className: "caption-copy tabular-nums",
                    text: [t.phase_label, t.due_date].filter(Boolean).join(" · "),
                  },
                  [],
                  doc
                )
              : null,
          ],
          doc
        ),
        isDone
          ? el("span", { className: "badge-chip badge-chip--success", text: "Done" }, [], doc)
          : el(
              "button",
              {
                type: "button",
                className: "pill-btn pill-btn--compact",
                text: "Complete",
                on: { click: () => actions?.onCompleteTask?.(t.task_id) },
              },
              [],
              doc
            ),
      ],
      doc
    );
  });

  const addTaskTitleId = `${gSlug}-t-title`;
  const addTaskDueId = `${gSlug}-t-due`;
  const addTaskMinId = `${gSlug}-t-min`;
  const addTaskTitle = el("input", { id: addTaskTitleId, type: "text", className: "text-input", placeholder: "New milestone task", required: true }, [], doc);
  const addTaskDue = el("input", { id: addTaskDueId, type: "date", className: "text-input tabular-nums", value: localDate }, [], doc);
  const addTaskMin = el("input", { id: addTaskMinId, type: "number", min: 5, max: 480, className: "text-input tabular-nums", value: 30 }, [], doc);

  const addTaskForm = el(
    "form",
    {
      className: "form-row",
      on: {
        submit: (e) => {
          e.preventDefault();
          const title = addTaskTitle.value.trim();
          if (!title) return;
          actions?.onCreateTask?.({
            title,
            goal_id: goal.goal_id,
            phase_id: activePhase?.phase_id || null,
            phase_label: activePhase?.title || "",
            category_id: goal.category_id || null,
            due_date: addTaskDue.value || null,
            estimated_minutes: Math.max(5, Number(addTaskMin.value) || 30),
          });
          addTaskTitle.value = "";
        },
      },
    },
    [
      el("div", { className: "field-group" }, [el("label", { className: "field-label", for: addTaskTitleId, text: "Milestone task" }, [], doc), addTaskTitle], doc),
      el("div", { className: "field-group" }, [el("label", { className: "field-label", for: addTaskDueId, text: "Due date" }, [], doc), addTaskDue], doc),
      el("div", { className: "field-group" }, [el("label", { className: "field-label", for: addTaskMinId, text: "Minutes" }, [], doc), addTaskMin], doc),
      el("button", { type: "submit", className: "pill-btn pill-btn--compact", text: "Add milestone task" }, [], doc),
    ],
    doc
  );

  const manageDrawer = el(
    "details",
    { className: "cue-drawer objective-plan-drawer" },
    [
      el(
        "summary",
        {
          className: "cue-drawer__summary",
          text: `Manage habits (${linked.length}) & milestone tasks (${linkedTasks.length})`,
        },
        [],
        doc
      ),
      el(
        "div",
        { className: "cue-drawer__body form-stack" },
        [
          habitRows.length > 0 ? el("ul", {}, habitRows, doc) : el("p", { className: "caption-copy", text: "No linked habits yet." }, [], doc),
          addHabitForm,
          el("hr", { className: "card-divider" }, [], doc),
          taskRows.length > 0 ? el("ul", {}, taskRows, doc) : el("p", { className: "caption-copy", text: "No milestone tasks yet." }, [], doc),
          addTaskForm,
        ],
        doc
      ),
    ],
    doc
  );

  return el(
    "article",
    { className: "card span-full objective-card", dataset: { goalId: goal.goal_id || "", goalStatus: goal.status || "active" } },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el("h2", { className: "card-title", text: goal.title || "Objective" }, [], doc),
          el(
            "div",
            { className: "top-bar__badges" },
            [
              el(
                "span",
                {
                  className: isHousehold ? "badge-chip badge-chip--info" : "badge-chip",
                  text: isHousehold ? "Shared with Family" : "Private",
                  dataset: { visibilityPill: goal.visibility || "private" },
                },
                [],
                doc
              ),
              isHousehold && goal.share_measurements_with_household
                ? el("span", { className: "badge-chip badge-chip--info", text: "Measures shared" }, [], doc)
                : null,
              el(
                "span",
                {
                  className: verdictBadge.badgeClass,
                  text: diag?.label || verdictBadge.label,
                  dataset: { verdictBadge: diag?.verdict || "getting_started" },
                },
                [],
                doc
              ),
              isPaused
                ? el("span", { className: "badge-chip badge-chip--warning", text: "Paused" }, [], doc)
                : null,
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
      diag?.summary ? el("p", { className: "caption-copy", text: diag.summary }, [], doc) : null,
      el(
        "div",
        { className: "pill-row" },
        [
          el(
            "button",
            {
              type: "button",
              className: "pill-btn pill-btn--primary pill-btn--compact",
              text: "Run Check-in",
              dataset: { action: "run-checkin", goalId: goal.goal_id || "" },
              on: {
                click: (e) =>
                  actions?.onOpenCheckpoint?.(goal.goal_id, {
                    triggerEl: e.currentTarget,
                    goalView: item,
                  }),
              },
            },
            [],
            doc
          ),
          el(
            "button",
            {
              type: "button",
              className: "pill-btn pill-btn--compact",
              text: "Edit Objective",
              dataset: { action: "edit-goal", goalId: goal.goal_id || "" },
              on: { click: () => setNodeHidden(editGoalForm, !editGoalForm.hidden) },
            },
            [],
            doc
          ),
          el(
            "button",
            {
              type: "button",
              className: "pill-btn pill-btn--compact",
              text: isPaused ? "Resume" : "Pause",
              dataset: { action: "pause-goal", goalId: goal.goal_id || "" },
              on: {
                click: () =>
                  actions?.onSaveGoal?.({
                    goal_id: goal.goal_id,
                    title: goal.title,
                    status: isPaused ? "active" : "paused",
                  }),
              },
            },
            [],
            doc
          ),
          el(
            "button",
            {
              type: "button",
              className: "pill-btn pill-btn--compact",
              text: "Archive",
              dataset: { action: "archive-goal", goalId: goal.goal_id || "" },
              on: {
                click: () =>
                  actions?.onSaveGoal?.({
                    goal_id: goal.goal_id,
                    title: goal.title,
                    status: "archived",
                  }),
              },
            },
            [],
            doc
          ),
        ],
        doc
      ),
      editGoalForm,
      phaseStrip,
      ...metrics.map((m, mIdx) =>
        renderMetricBlock(
          m,
          goal,
          item?.checkpoints || [],
          item?.expected_curve || null,
          gSlug,
          mIdx,
          localDate,
          actions,
          doc
        )
      ),
      manageDrawer,
    ],
    doc
  );
}

function renderGeneralHabitsSection(standaloneActivities, standaloneTasks, categories, actions, doc) {
  const titleInput = el(
    "input",
    {
      id: "goals-general-habit-title",
      type: "text",
      className: "text-input",
      placeholder: "e.g., 10m evening tidy reset",
      required: true,
    },
    [],
    doc
  );
  const kindSelect = el(
    "select",
    { id: "goals-general-habit-kind", className: "select-input", value: "duration" },
    [
      el("option", { value: "duration", text: "Duration (min)" }, [], doc),
      el("option", { value: "count", text: "Count" }, [], doc),
      el("option", { value: "yes_no", text: "Yes / No check" }, [], doc),
      el("option", { value: "avoid", text: "Avoid" }, [], doc),
    ],
    doc
  );
  const modeSelect = el(
    "select",
    { id: "goals-general-habit-mode", className: "select-input", value: "fixed_days" },
    [
      el("option", { value: "fixed_days", text: "Fixed weekdays" }, [], doc),
      el("option", { value: "times_per_week", text: "Times per week" }, [], doc),
      el("option", { value: "every_n_days", text: "Every N days" }, [], doc),
      el("option", { value: "times_per_month", text: "Times per month" }, [], doc),
    ],
    doc
  );
  const targetInput = el(
    "input",
    { id: "goals-general-habit-target", type: "number", min: 1, max: 600, className: "text-input tabular-nums", value: 15 },
    [],
    doc
  );
  const freqInput = el(
    "input",
    { id: "goals-general-habit-freq", type: "number", min: 1, max: 31, className: "text-input tabular-nums", value: 3 },
    [],
    doc
  );
  const catSelect = el(
    "select",
    { id: "goals-general-habit-cat", className: "select-input", value: "" },
    [
      el("option", { value: "", text: "No life area (optional)" }, [], doc),
      ...categories.map((c) => el("option", { value: c.category_id, text: c.name }, [], doc)),
    ],
    doc
  );
  const minInput = el(
    "input",
    { id: "goals-general-habit-min", type: "text", className: "text-input", placeholder: "2-min starter (optional)" },
    [],
    doc
  );

  const selectedDays = new Set([0, 1, 2, 3, 4, 5, 6]);
  const dayBtns = WEEKDAY_SHORT_LABELS.map((lbl, idx) => {
    const btn = el(
      "button",
      {
        type: "button",
        role: "switch",
        className: "pill-btn pill-btn--compact is-active",
        text: lbl,
        attrs: { "aria-checked": "true" },
        on: {
          click: () => {
            if (selectedDays.has(idx) && selectedDays.size > 1) {
              selectedDays.delete(idx);
              btn.classList.remove("is-active");
              btn.setAttribute("aria-checked", "false");
            } else {
              selectedDays.add(idx);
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
    "details",
    { className: "card span-full general-habits-drawer", dataset: { generalHabitsSection: "true" } },
    [
      el(
        "summary",
        {
          className: "cue-drawer__summary",
          text: `General Habits & Tasks (${standaloneActivities.length} habits · ${standaloneTasks.length} tasks)`,
        },
        [],
        doc
      ),
      el(
        "div",
        { className: "cue-drawer__body form-stack" },
        [
          standaloneActivities.length > 0
            ? el(
                "ul",
                {},
                standaloneActivities.map((a) =>
                  el(
                    "li",
                    { className: "switch-row" },
                    [
                      el("span", { className: "task-title", text: a.title }, [], doc),
                      el("span", { className: "badge-chip tabular-nums", text: formatScheduleSummary(a) }, [], doc),
                    ],
                    doc
                  )
                ),
                doc
              )
            : el("p", { className: "caption-copy", text: "No standalone habits outside objectives yet." }, [], doc),
          standaloneTasks.length > 0
            ? el(
                "ul",
                {},
                standaloneTasks.map((t) =>
                  el(
                    "li",
                    { className: "switch-row" },
                    [
                      el("span", { className: t.status === "done" ? "task-title is-done" : "task-title", text: t.title }, [], doc),
                      el("span", { className: "badge-chip tabular-nums", text: t.due_date || t.planned_date || t.status }, [], doc),
                    ],
                    doc
                  )
                ),
                doc
              )
            : null,
          el(
            "form",
            {
              className: "form-stack",
              on: {
                submit: (e) => {
                  e.preventDefault();
                  const title = titleInput.value.trim();
                  if (!title) return;
                  const kind = kindSelect.value || "duration";
                  const mode = modeSelect.value || "fixed_days";
                  actions?.onSaveActivity?.({
                    title,
                    goal_id: null,
                    category_id: catSelect.value || null,
                    kind,
                    daily_target:
                      kind === "yes_no" || kind === "avoid"
                        ? 1
                        : Math.max(1, Number(targetInput.value) || 15),
                    schedule_mode: mode,
                    frequency_target: mode === "fixed_days" ? null : Math.max(1, Number(freqInput.value) || 3),
                    schedule_days: Array.from(selectedDays).sort((a, b) => a - b),
                    quick_increments: parseQuickIncrements("", kind),
                    minimum_version: kind === "avoid" ? "" : minInput.value.trim(),
                  });
                  titleInput.value = "";
                  minInput.value = "";
                },
              },
            },
            [
              el("div", { className: "field-group" }, [el("label", { className: "field-label", for: "goals-general-habit-title", text: "Add general habit" }, [], doc), titleInput], doc),
              el(
                "div",
                { className: "form-row" },
                [
                  el("div", { className: "field-group" }, [el("label", { className: "field-label", for: "goals-general-habit-kind", text: "Kind" }, [], doc), kindSelect], doc),
                  el("div", { className: "field-group" }, [el("label", { className: "field-label", for: "goals-general-habit-mode", text: "Schedule mode" }, [], doc), modeSelect], doc),
                  el("div", { className: "field-group" }, [el("label", { className: "field-label", for: "goals-general-habit-target", text: "Target" }, [], doc), targetInput], doc),
                  el("div", { className: "field-group" }, [el("label", { className: "field-label", for: "goals-general-habit-freq", text: "Frequency" }, [], doc), freqInput], doc),
                ],
                doc
              ),
              el(
                "div",
                { className: "form-row" },
                [
                  el("div", { className: "field-group" }, [el("label", { className: "field-label", for: "goals-general-habit-cat", text: "Life area" }, [], doc), catSelect], doc),
                  el("div", { className: "field-group" }, [el("label", { className: "field-label", for: "goals-general-habit-min", text: "2-min starter" }, [], doc), minInput], doc),
                ],
                doc
              ),
              el("div", { className: "pill-row" }, dayBtns, doc),
              el("button", { type: "submit", className: "pill-btn pill-btn--primary pill-btn--compact", text: "Save general habit" }, [], doc),
            ],
            doc
          ),
        ],
        doc
      ),
    ],
    doc
  );
}

export function renderGoalsView(containerOrDoc, stateOrOpts = {}, maybeActions = {}) {
  let container = null;
  let doc = globalThis.document;
  let data = {};
  let state = {};
  let actions = {};
  let onOpenHelp = null;
  let onOpenArticle = null;

  if (isDocumentLike(containerOrDoc)) {
    doc = containerOrDoc;
    state = stateOrOpts && typeof stateOrOpts === "object" ? stateOrOpts : {};
    data = state.goalsData || state.goals || state;
    actions = maybeActions && typeof maybeActions === "object" ? maybeActions : {};
  } else {
    container = containerOrDoc;
    const opts = stateOrOpts && typeof stateOrOpts === "object" ? stateOrOpts : {};
    doc = opts.doc || container?.ownerDocument || globalThis.document;
    state = opts.state || {};
    data = opts.data || state.goalsData || state.goals || {};
    actions = opts.actions || {};
    onOpenHelp = opts.onOpenHelp || null;
    onOpenArticle = opts.onOpenArticle || null;
  }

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
  const activeGoalsCount = goals.filter((g) => (g?.goal?.status || "active") === "active").length;
  const localDate = state?.todayData?.local_date || state?.today?.local_date || "2026-11-22";
  const tone = state?.user?.tone || state?.todayData?.user?.tone || "balanced";
  const weeklyCapacity = data?.weekly_capacity || null;
  const aiPlannerEnabled = Boolean(data?.ai_planner_enabled ?? state?.meData?.ai_planner_enabled ?? false);
  const blueprints = Array.isArray(state?.blueprints) ? state.blueprints : STARTER_BLUEPRINT_CATALOG;

  const rawActivities =
    (Array.isArray(state?.todayData?.activities) ? state.todayData.activities : null) ||
    (Array.isArray(state?.today?.activities) ? state.today.activities : null) ||
    (Array.isArray(state?.activities) ? state.activities : null) ||
    [];
  const activeActivities = rawActivities.filter((a) => a && !a.archived);
  const standaloneActivities = activeActivities.filter((a) => !a.goal_id);

  const rawTasks =
    (Array.isArray(state?.todayData?.tasks) ? state.todayData.tasks : null) ||
    (Array.isArray(state?.today?.tasks) ? state.today.tasks : null) ||
    [];
  const standaloneTasks = rawTasks.filter((t) => t && t.status !== "archived" && !t.goal_id);

  const categories = (
    Array.isArray(state?.meData?.categories)
      ? state.meData.categories
      : Array.isArray(state?.categories)
        ? state.categories
        : []
  ).filter((c) => c && !c.archived);

  const launchWizard = (blueprintId = null, triggerEl = null) => {
    if (typeof actions?.onOpenWizard === "function") {
      actions.onOpenWizard({ blueprintId, triggerEl, aiPlannerEnabled });
      return;
    }
    openObjectiveWizard(doc, {
      triggerEl,
      localDate,
      categories,
      blueprints,
      aiPlannerEnabled,
      weeklyCapacity,
      initialBlueprintId: blueprintId,
      onCustomizeBlueprint: actions?.onCustomizeBlueprint,
      onDraftWithAi: actions?.onDraftWithAi,
      onCommitPlan: actions?.onCommitPlan,
    });
  };

  const headerCard = el(
    "article",
    { className: "card span-full objectives-header-card" },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el(
            "div",
            { className: "heading-with-tip" },
            [
              el("h2", { className: "card-title", text: "Objectives & Phased Plans" }, [], doc),
              renderHelpTip("objectives-and-phases", { onOpenArticle: openHelp }, doc),
            ],
            doc
          ),
          el(
            "button",
            {
              id: "goals-new-objective-btn",
              type: "button",
              className: "pill-btn pill-btn--primary",
              text: "+ New Objective",
              on: { click: (e) => launchWizard(null, e.currentTarget) },
            },
            [],
            doc
          ),
        ],
        doc
      ),
      renderWeeklyCapacityCard(weeklyCapacity, openHelp, doc),
    ],
    doc
  );

  const quickStartCard =
    activeGoalsCount < 2
      ? renderBlueprintQuickStartCard(blueprints, (bpId, triggerEl) => launchWizard(bpId, triggerEl), doc)
      : null;

  const grid = el(
    "div",
    { className: "goals-grid" },
    [
      headerCard,
      quickStartCard,
      ...(goals.length > 0
        ? goals.map((g, idx) => renderGoalCard(g, idx, localDate, tone, activeActivities, actions, doc))
        : [
            el(
              "article",
              { className: "card span-full" },
              [
                el("h2", { className: "card-title", text: "Turn a goal into a phased system" }, [], doc),
                el(
                  "p",
                  {
                    className: "muted-copy",
                    text: "Pick a quick-start blueprint above or tap + New Objective to set measures, phases, habits, and check-ins.",
                  },
                  [],
                  doc
                ),
              ],
              doc
            ),
          ]),
      renderGeneralHabitsSection(standaloneActivities, standaloneTasks, categories, actions, doc),
    ],
    doc
  );

  if (container) {
    clearChildren(container);
    container.appendChild(grid);
  }
  return grid;
}
