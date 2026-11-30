/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* 4-Step Guided Checkpoint Review Modal: Record Measures, Execution Reality Audit, 2x2 Verdict & Idempotent 1-Tap Adjustments */

import { makeIdempotencyKey } from "../api.js";
import { renderMeasurementChart, renderObjectiveExecutionChart } from "../ui/charts.js";
import { clearChildren, el, setSafeAttr } from "../ui/dom.js";
import {
  formatDurationSecMmSs,
  formatMetricValue,
  formatPercent,
  formatVerdictBadge,
  parseDurationMmSs,
  shiftIsoDate,
} from "../ui/format.js";
import { closeActiveHelpPopover } from "../ui/tooltip.js";

export const CHECKPOINT_ADJUSTMENT_CATALOG = Object.freeze([
  { action: "keep_plan", label: "Keep plan", description: "Stay on your current schedule and targets." },
  { action: "shrink_targets", label: "Shrink targets", description: "Scale down a habit session target so you hit consistently." },
  { action: "adjust_frequency", label: "Adjust frequency", description: "Append a new effective-dated schedule without altering past weeks." },
  { action: "enter_7d_recovery", label: "7-Day Recovery Reset", description: "2-minute bad-day starters count as full adherence for 7 days." },
  { action: "extend_phase", label: "Extend Current Phase", description: "Add +7 or +14 days to your active phase while keeping completed phases intact." },
  { action: "add_if_then", label: "Add If-Then plan", description: "Attach an obstacle backup plan to a linked habit." },
  { action: "add_corrective_task", label: "Add corrective task", description: "Create a one-off milestone task to remove a bottleneck." },
  { action: "extend_target_date", label: "Extend target date", description: "Shift the objective target date to match realistic pace." },
  { action: "graduate_maintenance", label: "Graduate to maintenance", description: "Move established habits into maintenance mode." },
]);

const STEP_SPECS = [
  { id: "measures", num: 1, label: "1. Measures" },
  { id: "audit", num: 2, label: "2. Audit" },
  { id: "diagnosis", num: 3, label: "3. Diagnosis" },
  { id: "adjustments", num: 4, label: "4. Adjust & Save" },
];

function isDocumentLike(candidate) {
  return Boolean(candidate && typeof candidate.createElement === "function");
}

function showDialogSafely(dialog) {
  if (!dialog) return;
  if (typeof dialog.showModal === "function" && !dialog.open) {
    try {
      dialog.showModal();
      return;
    } catch (_err) {
      /* fallback for MemoryDocument */
    }
  }
  dialog.open = true;
  setSafeAttr(dialog, "open", "");
}

export function openCheckpointModal(docOrOpts, maybeOpts = {}) {
  const doc = isDocumentLike(docOrOpts)
    ? docOrOpts
    : isDocumentLike(maybeOpts)
      ? maybeOpts
      : globalThis.document;
  const options = isDocumentLike(docOrOpts)
    ? maybeOpts && typeof maybeOpts === "object"
      ? maybeOpts
      : {}
    : docOrOpts && typeof docOrOpts === "object"
      ? docOrOpts
      : {};

  const dialog = options.dialog || doc?.getElementById("action-modal");
  if (!dialog || !doc) {
    return null;
  }

  closeActiveHelpPopover(doc, { restoreFocus: false });

  const openerEl = options.triggerEl || doc.activeElement || null;
  const preview = options.preview && typeof options.preview === "object" ? options.preview : {};
  const goalView = options.goalView && typeof options.goalView === "object" ? options.goalView : {};
  const goal = goalView.goal || options.goal || {
    goal_id: preview.goal_id || "",
    title: preview.goal_title || "Objective",
    phases: preview.active_phase ? [preview.active_phase] : [],
  };
  const goalId = preview.goal_id || goal.goal_id || "";
  const tone = options.tone || "balanced";
  const localDate = options.localDate || preview.window_end_date || "2026-11-22";
  const priorCheckpoints = Array.isArray(options.checkpoints) ? options.checkpoints : [];
  const linkedActivities = Array.isArray(goalView.linked_activities)
    ? goalView.linked_activities
    : Array.isArray(options.activities)
      ? options.activities
      : [];
  const linkedTasks = Array.isArray(goalView.linked_tasks) ? goalView.linked_tasks : [];

  /* Single stable idempotency key for the entire open modal session */
  const sessionIdempotencyKey =
    typeof options.idempotencyKey === "string" && options.idempotencyKey.trim()
      ? options.idempotencyKey.trim()
      : makeIdempotencyKey("chk");

  const metricEntries = Array.isArray(goalView.metrics) && goalView.metrics.length > 0
    ? goalView.metrics
    : (Array.isArray(preview.metric_snapshots) ? preview.metric_snapshots : []).map((snap) => ({
        metric: {
          metric_id: snap.metric_id,
          name: snap.metric_name || "Measure",
          measure_kind: snap.measure_kind || "number",
          unit: snap.unit || "",
          baseline: snap.recorded_value ?? 0,
          target: snap.expected_value ?? snap.recorded_value ?? 100,
          ordinal_labels: [],
          source_activity_ids: [],
        },
        latest_value: snap.recorded_value,
        progress_pct: snap.actual_progress_pct ?? 0,
        expected_value_today: snap.expected_value,
        pace_delta_pct: snap.pace_delta_pct,
        projected_completion_date: snap.projected_completion_date,
        measurements: [],
      }));

  const measureDrafts = new Map();
  for (const entry of metricEntries) {
    const m = entry?.metric || {};
    if (!m.metric_id) continue;
    const snap = (preview.metric_snapshots || []).find((s) => s.metric_id === m.metric_id);
    const seedVal =
      entry?.latest_value !== null && entry?.latest_value !== undefined
        ? Number(entry.latest_value)
        : snap && Number.isFinite(Number(snap.recorded_value))
          ? Number(snap.recorded_value)
          : Number(m.baseline ?? 0);
    measureDrafts.set(m.metric_id, {
      metric: m,
      entry,
      rawText:
        m.measure_kind === "duration_sec"
          ? formatDurationSecMmSs(seedVal)
          : String(Number.isFinite(seedVal) ? seedVal : ""),
      value: Number.isFinite(seedVal) ? seedVal : null,
      note: "",
    });
  }

  const suggestedSet = new Set(
    Array.isArray(preview.suggested_adjustments)
      ? preview.suggested_adjustments
      : Array.isArray(preview.diagnostic?.recommended_actions)
        ? preview.diagnostic.recommended_actions
        : []
  );

  const selectedActions = new Set();
  if (suggestedSet.size > 0) {
    const firstSuggested = [...suggestedSet][0];
    if (firstSuggested) selectedActions.add(firstSuggested);
  } else {
    selectedActions.add("keep_plan");
  }

  const firstActivityId = linkedActivities[0]?.activity_id || "";
  const activePhase = preview.active_phase || goalView.active_phase || null;

  const adjustmentParams = {
    activity_id: firstActivityId,
    shrink_target: Math.max(10, Number(linkedActivities[0]?.daily_target || 30) - 10),
    schedule_mode: "times_per_week",
    frequency_target: 3,
    extra_days: 7,
    shift_target_date: true,
    if_then_trigger: "",
    if_then_action: "",
    task_title: "",
    task_due_date: shiftIsoDate(localDate, 3),
    task_estimated_minutes: 30,
    new_target_date: goal.target_date ? shiftIsoDate(goal.target_date, 14) : shiftIsoDate(localDate, 30),
  };

  let reflectionNote = "";
  let obstacleNote = "";
  let currentStep = options.initialStep !== undefined ? Number(options.initialStep) : 1;
  let statusNotice = { kind: "", text: "" };
  let isSubmitting = false;
  let closed = false;

  const onEscapeKey = (evt) => {
    if (evt && (evt.key === "Escape" || evt.key === "Esc")) {
      if (typeof evt.preventDefault === "function") {
        evt.preventDefault();
      }
      closeModal();
    }
  };

  const onBackdropClick = (evt) => {
    if (evt && evt.target === dialog) {
      closeModal();
    }
  };

  const onCancelEvt = (evt) => {
    if (typeof evt?.preventDefault === "function") {
      evt.preventDefault();
    }
    closeModal();
  };

  function closeModal() {
    if (closed) return;
    closed = true;
    closeActiveHelpPopover(doc, { restoreFocus: false });
    if (typeof dialog.removeEventListener === "function") {
      dialog.removeEventListener("keydown", onEscapeKey);
      dialog.removeEventListener("click", onBackdropClick);
      dialog.removeEventListener("cancel", onCancelEvt);
    }
    if (typeof doc.removeEventListener === "function") {
      doc.removeEventListener("keydown", onEscapeKey);
    }
    if (typeof dialog.close === "function" && dialog.open) {
      dialog.close();
    }
    dialog.open = false;
    if (typeof dialog.removeAttribute === "function") {
      dialog.removeAttribute("open");
    }
    if (openerEl && typeof openerEl.focus === "function") {
      openerEl.focus();
    }
    if (typeof options.onClose === "function") {
      options.onClose();
    }
  }

  dialog.addEventListener("keydown", onEscapeKey);
  dialog.addEventListener("click", onBackdropClick);
  dialog.addEventListener("cancel", onCancelEvt);
  if (typeof doc.addEventListener === "function") {
    doc.addEventListener("keydown", onEscapeKey);
  }

  function buildSubmitPayload() {
    const measurements = [];
    for (const [metricId, item] of measureDrafts.entries()) {
      const m = item.metric;
      if (
        m.measure_kind === "cumulative" &&
        Array.isArray(m.source_activity_ids) &&
        m.source_activity_ids.length > 0
      ) {
        continue;
      }
      if (item.value !== null && Number.isFinite(Number(item.value))) {
        measurements.push({
          metric_id: metricId,
          value: Number(item.value),
          note: String(item.note || "").trim(),
        });
      }
    }

    const adjustments = [];
    for (const actCode of selectedActions) {
      if (actCode === "keep_plan" || actCode === "enter_7d_recovery" || actCode === "graduate_maintenance") {
        adjustments.push({
          action: actCode,
          ...(adjustmentParams.activity_id ? { activity_id: adjustmentParams.activity_id } : {}),
        });
      } else if (actCode === "shrink_targets") {
        adjustments.push({
          action: "shrink_targets",
          ...(adjustmentParams.activity_id ? { activity_id: adjustmentParams.activity_id } : {}),
          daily_target: Math.max(1, Math.round(Number(adjustmentParams.shrink_target) || 15)),
        });
      } else if (actCode === "adjust_frequency") {
        const mode = adjustmentParams.schedule_mode || "times_per_week";
        const rawFreq = Math.round(Number(adjustmentParams.frequency_target) || 3);
        const clampedFreq =
          mode === "every_n_days"
            ? Math.max(2, Math.min(30, rawFreq))
            : mode === "times_per_month"
              ? Math.max(1, Math.min(31, rawFreq))
              : Math.max(1, Math.min(7, rawFreq));
        adjustments.push({
          action: "adjust_frequency",
          ...(adjustmentParams.activity_id ? { activity_id: adjustmentParams.activity_id } : {}),
          schedule_mode: mode,
          frequency_target: clampedFreq,
        });
      } else if (actCode === "extend_phase") {
        adjustments.push({
          action: "extend_phase",
          ...(activePhase?.phase_id ? { phase_id: activePhase.phase_id } : {}),
          extra_days: Math.max(1, Math.min(90, Math.round(Number(adjustmentParams.extra_days) || 7))),
          shift_target_date: Boolean(adjustmentParams.shift_target_date),
        });
      } else if (actCode === "add_if_then") {
        if (adjustmentParams.if_then_trigger.trim() && adjustmentParams.if_then_action.trim()) {
          adjustments.push({
            action: "add_if_then",
            ...(adjustmentParams.activity_id ? { activity_id: adjustmentParams.activity_id } : {}),
            if_then_plan: {
              trigger: adjustmentParams.if_then_trigger.trim(),
              action: adjustmentParams.if_then_action.trim(),
            },
          });
        }
      } else if (actCode === "add_corrective_task") {
        if (adjustmentParams.task_title.trim()) {
          adjustments.push({
            action: "add_corrective_task",
            task_title: adjustmentParams.task_title.trim(),
            task_due_date: adjustmentParams.task_due_date || null,
            task_estimated_minutes: Math.max(
              5,
              Math.min(480, Math.round(Number(adjustmentParams.task_estimated_minutes) || 30))
            ),
          });
        }
      } else if (actCode === "extend_target_date") {
        if (adjustmentParams.new_target_date) {
          adjustments.push({
            action: "extend_target_date",
            new_target_date: adjustmentParams.new_target_date,
          });
        }
      }
    }

    return {
      idempotency_key: sessionIdempotencyKey,
      local_date: localDate,
      measurements,
      reflection_note: String(reflectionNote || "").trim(),
      obstacle_note: String(obstacleNote || "").trim(),
      adjustments,
    };
  }

  async function handleSubmit() {
    if (isSubmitting) {
      return;
    }
    const payload = buildSubmitPayload();
    if (typeof options.onSubmitCheckpoint !== "function") {
      closeModal();
      return;
    }
    isSubmitting = true;
    statusNotice = { kind: "info", text: "Saving check-in..." };
    render();
    try {
      await options.onSubmitCheckpoint(goalId, payload);
      if (options.closeOnSuccess !== false) {
        closeModal();
      } else {
        isSubmitting = false;
        statusNotice = { kind: "success", text: "Check-in saved." };
        render();
      }
    } catch (err) {
      isSubmitting = false;
      statusNotice = {
        kind: "danger",
        text: err?.message || "Could not save check-in. You can safely retry without duplicating points.",
      };
      render();
    }
  }

  function renderStep1Measures() {
    const blocks = [];
    let idx = 0;
    for (const [metricId, item] of measureDrafts.entries()) {
      const m = item.metric;
      const kind = m.measure_kind || "number";
      const valId = `chk-m-${idx}-val`;
      const noteId = `chk-m-${idx}-note`;
      idx += 1;

      const isAutoCumulative =
        kind === "cumulative" &&
        Array.isArray(m.source_activity_ids) &&
        m.source_activity_ids.length > 0;

      let controlNode = null;
      if (isAutoCumulative) {
        controlNode = el(
          "p",
          {
            className: "badge-chip badge-chip--info tabular-nums",
            text: `Auto-summed from linked habits: ${formatMetricValue(item.value, m)}`,
          },
          [],
          doc
        );
      } else if (kind === "ordinal" && Array.isArray(m.ordinal_labels) && m.ordinal_labels.length >= 2) {
        controlNode = el(
          "div",
          { className: "field-group" },
          [
            el("label", { className: "field-label", for: valId, text: `${m.name} level` }, [], doc),
            el(
              "select",
              {
                id: valId,
                className: "select-input",
                value: String(Math.round(Number(item.value ?? 0))),
                on: {
                  change: (e) => {
                    item.value = Number(e.target.value);
                    item.rawText = e.target.value;
                  },
                },
              },
              m.ordinal_labels.map((lbl, optIdx) =>
                el("option", { value: String(optIdx), text: lbl }, [], doc)
              ),
              doc
            ),
          ],
          doc
        );
      } else if (kind === "duration_sec") {
        controlNode = el(
          "div",
          { className: "field-group" },
          [
            el("label", { className: "field-label", for: valId, text: `${m.name} (mm:ss)` }, [], doc),
            el(
              "input",
              {
                id: valId,
                type: "text",
                className: "text-input tabular-nums",
                placeholder: "mm:ss (e.g., 24:30)",
                value: item.rawText,
                on: {
                  input: (e) => {
                    item.rawText = e.target.value;
                    const parsed = parseDurationMmSs(e.target.value);
                    item.value = parsed;
                  },
                },
              },
              [],
              doc
            ),
          ],
          doc
        );
      } else {
        controlNode = el(
          "div",
          { className: "field-group" },
          [
            el(
              "label",
              {
                className: "field-label",
                for: valId,
                text: m.unit ? `${m.name} (${m.unit})` : m.name,
              },
              [],
              doc
            ),
            el(
              "input",
              {
                id: valId,
                type: "number",
                step: kind === "milestone" ? "1" : "any",
                min: kind === "milestone" ? 0 : undefined,
                className: "text-input tabular-nums",
                value: item.rawText,
                on: {
                  input: (e) => {
                    item.rawText = e.target.value;
                    const parsed = Number(e.target.value);
                    item.value = Number.isFinite(parsed) ? parsed : null;
                  },
                },
              },
              [],
              doc
            ),
          ],
          doc
        );
      }

      blocks.push(
        el(
          "div",
          { className: "card wizard-subcard", dataset: { checkpointMetric: metricId } },
          [
            el(
              "div",
              { className: "card-header" },
              [
                el("h3", { className: "activity-title", text: m.name || "Measure" }, [], doc),
                el(
                  "span",
                  {
                    className: "caption-copy tabular-nums",
                    text: `Target: ${formatMetricValue(m.target, m)}`,
                  },
                  [],
                  doc
                ),
              ],
              doc
            ),
            controlNode,
            !isAutoCumulative
              ? el(
                  "div",
                  { className: "field-group" },
                  [
                    el("label", { className: "field-label", for: noteId, text: "Measurement note (optional)" }, [], doc),
                    el(
                      "input",
                      {
                        id: noteId,
                        type: "text",
                        className: "text-input",
                        maxlength: 300,
                        value: item.note,
                        on: { input: (e) => { item.note = e.target.value; } },
                      },
                      [],
                      doc
                    ),
                  ],
                  doc
                )
              : null,
          ],
          doc
        )
      );
    }

    return el(
      "div",
      { className: "form-stack", dataset: { checkpointStep: "measures" } },
      blocks.length > 0
        ? blocks
        : [el("p", { className: "muted-copy", text: "No measures attached yet. Continue to audit execution." }, [], doc)],
      doc
    );
  }

  function renderStep2Audit() {
    const done = Number(preview.completed_actions ?? preview.diagnostic?.completed_actions ?? 0);
    const minRescued = Number(preview.minimum_rescued_actions ?? preview.diagnostic?.minimum_rescued_actions ?? 0);
    const missed = Number(preview.missed_actions ?? preview.diagnostic?.missed_actions ?? 0);
    const planned = Number(preview.planned_actions ?? preview.diagnostic?.planned_actions ?? 0);
    const left = Math.max(
      0,
      Number(preview.diagnostic?.left_actions ?? planned - done - minRescued - missed)
    );
    const adherencePct = Number(preview.adherence_pct ?? preview.diagnostic?.adherence_pct ?? 0);

    const hotspots = Array.isArray(preview.weekday_miss_hotspots) ? preview.weekday_miss_hotspots : [];
    const overdueTasks = linkedTasks.filter(
      (t) => t && t.status === "todo" && (t.due_date || t.planned_date) && (t.due_date || t.planned_date) < localDate
    );

    const execRow = {
      goal_id: goalId,
      goal_title: goal.title || preview.goal_title || "Objective",
      planned_actions: planned,
      completed_actions: done,
      minimum_rescued_actions: minRescued,
      missed_actions: missed,
      left_actions: left,
      adherence_pct: adherencePct,
      verdict: preview.diagnostic?.verdict || "getting_started",
    };

    return el(
      "div",
      { className: "form-stack", dataset: { checkpointStep: "audit" } },
      [
        el(
          "div",
          { className: "stats-grid execution-reality-grid" },
          [
            ["Done", String(done)],
            ["2-min", String(minRescued)],
            ["Missed", String(missed)],
            ["Left", String(left)],
          ].map(([lbl, val]) =>
            el(
              "div",
              { className: "stat-tile" },
              [
                el("span", { className: "stat-tile__label", text: lbl }, [], doc),
                el("span", { className: "stat-tile__value tabular-nums", text: val }, [], doc),
              ],
              doc
            )
          ),
          doc
        ),
        el(
          "p",
          {
            className: "muted-copy tabular-nums",
            text: `Weighted adherence: ${formatPercent(adherencePct)} (${preview.window_start_date || ""} to ${preview.window_end_date || localDate})`,
          },
          [],
          doc
        ),
        el("div", { className: "chart-slot" }, [renderObjectiveExecutionChart(doc, [execRow])], doc),
        linkedActivities.length > 0
          ? el(
              "div",
              { className: "field-group" },
              [
                el("span", { className: "field-label", text: "Per-habit breakdown" }, [], doc),
                el(
                  "ul",
                  {},
                  linkedActivities.map((act) =>
                    el(
                      "li",
                      { className: "switch-row" },
                      [
                        el("span", { className: "task-title", text: act.title || "Habit" }, [], doc),
                        el(
                          "span",
                          {
                            className: "badge-chip tabular-nums",
                            text: `7d ${act.consistency_7d_pct ?? 0}% · ${act.current_streak ?? 0} streak`,
                          },
                          [],
                          doc
                        ),
                      ],
                      doc
                    )
                  ),
                  doc
                ),
              ],
              doc
            )
          : null,
        overdueTasks.length > 0
          ? el(
              "div",
              { className: "field-group" },
              [
                el("span", { className: "field-label", text: "Overdue milestone tasks" }, [], doc),
                el(
                  "ul",
                  {},
                  overdueTasks.map((t) =>
                    el(
                      "li",
                      { className: "switch-row" },
                      [
                        el("span", { className: "task-title", text: t.title }, [], doc),
                        el("span", { className: "badge-chip badge-chip--warning tabular-nums", text: t.due_date || t.planned_date || "" }, [], doc),
                      ],
                      doc
                    )
                  ),
                  doc
                ),
              ],
              doc
            )
          : null,
        el(
          "div",
          { className: "field-group" },
          [
            el("span", { className: "field-label", text: "Weekday miss hotspots" }, [], doc),
            hotspots.length > 0
              ? el(
                  "div",
                  { className: "pill-row" },
                  hotspots.map((h) =>
                    el(
                      "span",
                      {
                        className: "badge-chip badge-chip--warning tabular-nums",
                        text: `${h.weekday_label || h.weekday}: ${h.miss_rate_pct}% missed (${h.missed}/${h.planned})`,
                      },
                      [],
                      doc
                    )
                  ),
                  doc
                )
              : el("p", { className: "caption-copy", text: "No weekday miss hotspots detected." }, [], doc),
          ],
          doc
        ),
      ],
      doc
    );
  }

  function renderStep3Diagnosis() {
    const diag = preview.diagnostic || { verdict: "getting_started" };
    const badge = formatVerdictBadge(diag.verdict, tone);
    const primaryEntry = metricEntries[0] || null;
    const primaryMetric = primaryEntry?.metric || null;
    const expectedCurve =
      primaryEntry?.expected_curve ||
      (primaryMetric && goalView.expected_curve ? goalView.expected_curve[primaryMetric.metric_id] : null);

    return el(
      "div",
      { className: "form-stack", dataset: { checkpointStep: "diagnosis" } },
      [
        el(
          "div",
          { className: "card wizard-subcard", dataset: { verdict: diag.verdict || "getting_started" } },
          [
            el(
              "div",
              { className: "card-header" },
              [
                el("span", { className: badge.badgeClass, text: diag.label || badge.label }, [], doc),
                diag.projected_completion_date
                  ? el(
                      "span",
                      {
                        className: "badge-chip badge-chip--info tabular-nums",
                        text: `Projected ETA: ${diag.projected_completion_date}`,
                      },
                      [],
                      doc
                    )
                  : null,
              ],
              doc
            ),
            el("p", { className: "muted-copy", text: diag.summary || badge.summary }, [], doc),
          ],
          doc
        ),
        activePhase
          ? el(
              "div",
              {
                className: preview.phase_transition_warning
                  ? "card wizard-subcard phase-warning-card"
                  : "card wizard-subcard",
                dataset: { phaseTransitionWarning: preview.phase_transition_warning ? "true" : "false" },
              },
              [
                el(
                  "div",
                  { className: "card-header" },
                  [
                    el("span", { className: "field-label", text: `Active phase: ${activePhase.title}` }, [], doc),
                    el(
                      "span",
                      { className: "caption-copy tabular-nums", text: `${activePhase.start_date} → ${activePhase.end_date}` },
                      [],
                      doc
                    ),
                  ],
                  doc
                ),
                preview.phase_transition_warning
                  ? el(
                      "p",
                      {
                        className: "badge-chip badge-chip--warning badge-chip--wrap",
                        text: "Entering a new phase below 70% adherence — consider selecting Extend Current Phase (+7 or +14 days) in Step 4.",
                      },
                      [],
                      doc
                    )
                  : null,
              ],
              doc
            )
          : null,
        primaryMetric
          ? el(
              "div",
              { className: "chart-slot" },
              [
                renderMeasurementChart(
                  doc,
                  primaryMetric,
                  primaryEntry.measurements || [],
                  goal,
                  {
                    expectedCurve,
                    checkpoints: priorCheckpoints,
                  }
                ),
              ],
              doc
            )
          : null,
      ],
      doc
    );
  }

  function renderStep4Adjustments() {
    const chips = CHECKPOINT_ADJUSTMENT_CATALOG.map((spec) => {
      const isSelected = selectedActions.has(spec.action);
      const isRecommended = suggestedSet.has(spec.action);
      return el(
        "button",
        {
          type: "button",
          role: "switch",
          className: isSelected ? "pill-btn pill-btn--compact is-active" : "pill-btn pill-btn--compact",
          text: isRecommended ? `${spec.label} (Recommended)` : spec.label,
          attrs: { "aria-checked": isSelected ? "true" : "false" },
          dataset: { adjustmentAction: spec.action },
          on: {
            click: () => {
              if (spec.action === "keep_plan") {
                selectedActions.clear();
                selectedActions.add("keep_plan");
              } else {
                selectedActions.delete("keep_plan");
                if (selectedActions.has(spec.action)) {
                  selectedActions.delete(spec.action);
                  if (selectedActions.size === 0) selectedActions.add("keep_plan");
                } else {
                  selectedActions.add(spec.action);
                }
              }
              render();
            },
          },
        },
        [],
        doc
      );
    });

    const detailControls = [];

    if (
      linkedActivities.length > 0 &&
      (selectedActions.has("shrink_targets") ||
        selectedActions.has("adjust_frequency") ||
        selectedActions.has("add_if_then"))
    ) {
      detailControls.push(
        el(
          "div",
          { className: "field-group" },
          [
            el("label", { className: "field-label", for: "chk-adj-activity", text: "Target habit" }, [], doc),
            el(
              "select",
              {
                id: "chk-adj-activity",
                className: "select-input",
                value: adjustmentParams.activity_id,
                on: { change: (e) => { adjustmentParams.activity_id = e.target.value; } },
              },
              linkedActivities.map((a) =>
                el("option", { value: a.activity_id, text: a.title || a.activity_id }, [], doc)
              ),
              doc
            ),
          ],
          doc
        )
      );
    }

    if (selectedActions.has("extend_phase")) {
      detailControls.push(
        el(
          "div",
          { className: "card wizard-subcard", dataset: { adjustmentConfig: "extend_phase" } },
          [
            el(
              "div",
              { className: "field-group" },
              [
                el("label", { className: "field-label", for: "chk-extend-days", text: "Extend active phase by" }, [], doc),
                el(
                  "select",
                  {
                    id: "chk-extend-days",
                    className: "select-input",
                    value: String(adjustmentParams.extra_days),
                    on: { change: (e) => { adjustmentParams.extra_days = Number(e.target.value); } },
                  },
                  [
                    el("option", { value: "7", text: "+7 days (+1 week)" }, [], doc),
                    el("option", { value: "14", text: "+14 days (+2 weeks)" }, [], doc),
                  ],
                  doc
                ),
              ],
              doc
            ),
            el(
              "div",
              { className: "switch-row" },
              [
                el(
                  "label",
                  { className: "field-label", for: "chk-shift-target-date", text: "Also shift objective target date" },
                  [],
                  doc
                ),
                el(
                  "input",
                  {
                    id: "chk-shift-target-date",
                    type: "checkbox",
                    checked: Boolean(adjustmentParams.shift_target_date),
                    on: { change: (e) => { adjustmentParams.shift_target_date = Boolean(e.target.checked); } },
                  },
                  [],
                  doc
                ),
              ],
              doc
            ),
          ],
          doc
        )
      );
    }

    if (selectedActions.has("shrink_targets")) {
      detailControls.push(
        el(
          "div",
          { className: "field-group" },
          [
            el("label", { className: "field-label", for: "chk-shrink-target", text: "New session target" }, [], doc),
            el(
              "input",
              {
                id: "chk-shrink-target",
                type: "number",
                min: 1,
                max: 600,
                className: "text-input tabular-nums",
                value: adjustmentParams.shrink_target,
                on: { input: (e) => { adjustmentParams.shrink_target = Number(e.target.value); } },
              },
              [],
              doc
            ),
          ],
          doc
        )
      );
    }

    if (selectedActions.has("adjust_frequency")) {
      detailControls.push(
        el(
          "div",
          { className: "form-row" },
          [
            el(
              "div",
              { className: "field-group" },
              [
                el("label", { className: "field-label", for: "chk-adj-mode", text: "New schedule mode" }, [], doc),
                el(
                  "select",
                  {
                    id: "chk-adj-mode",
                    className: "select-input",
                    value: adjustmentParams.schedule_mode,
                    on: { change: (e) => { adjustmentParams.schedule_mode = e.target.value; } },
                  },
                  [
                    el("option", { value: "times_per_week", text: "Times per week" }, [], doc),
                    el("option", { value: "every_n_days", text: "Every N days" }, [], doc),
                    el("option", { value: "times_per_month", text: "Times per month" }, [], doc),
                  ],
                  doc
                ),
              ],
              doc
            ),
            el(
              "div",
              { className: "field-group" },
              [
                el("label", { className: "field-label", for: "chk-adj-freq", text: "New frequency target" }, [], doc),
                el(
                  "input",
                  {
                    id: "chk-adj-freq",
                    type: "number",
                    min: 1,
                    max: 31,
                    className: "text-input tabular-nums",
                    value: adjustmentParams.frequency_target,
                    on: { input: (e) => { adjustmentParams.frequency_target = Number(e.target.value); } },
                  },
                  [],
                  doc
                ),
              ],
              doc
            ),
          ],
          doc
        )
      );
    }

    if (selectedActions.has("add_if_then")) {
      detailControls.push(
        el(
          "div",
          { className: "form-row" },
          [
            el(
              "div",
              { className: "field-group" },
              [
                el("label", { className: "field-label", for: "chk-it-trigger", text: "If (obstacle trigger)" }, [], doc),
                el(
                  "input",
                  {
                    id: "chk-it-trigger",
                    type: "text",
                    className: "text-input",
                    maxlength: 120,
                    value: adjustmentParams.if_then_trigger,
                    on: { input: (e) => { adjustmentParams.if_then_trigger = e.target.value; } },
                  },
                  [],
                  doc
                ),
              ],
              doc
            ),
            el(
              "div",
              { className: "field-group" },
              [
                el("label", { className: "field-label", for: "chk-it-action", text: "Then (backup action)" }, [], doc),
                el(
                  "input",
                  {
                    id: "chk-it-action",
                    type: "text",
                    className: "text-input",
                    maxlength: 160,
                    value: adjustmentParams.if_then_action,
                    on: { input: (e) => { adjustmentParams.if_then_action = e.target.value; } },
                  },
                  [],
                  doc
                ),
              ],
              doc
            ),
          ],
          doc
        )
      );
    }

    if (selectedActions.has("add_corrective_task")) {
      detailControls.push(
        el(
          "div",
          { className: "form-row" },
          [
            el(
              "div",
              { className: "field-group" },
              [
                el("label", { className: "field-label", for: "chk-task-title", text: "Corrective task title" }, [], doc),
                el(
                  "input",
                  {
                    id: "chk-task-title",
                    type: "text",
                    className: "text-input",
                    maxlength: 160,
                    value: adjustmentParams.task_title,
                    on: { input: (e) => { adjustmentParams.task_title = e.target.value; } },
                  },
                  [],
                  doc
                ),
              ],
              doc
            ),
            el(
              "div",
              { className: "field-group" },
              [
                el("label", { className: "field-label", for: "chk-task-due", text: "Task due date" }, [], doc),
                el(
                  "input",
                  {
                    id: "chk-task-due",
                    type: "date",
                    className: "text-input tabular-nums",
                    value: adjustmentParams.task_due_date,
                    on: { input: (e) => { adjustmentParams.task_due_date = e.target.value; } },
                  },
                  [],
                  doc
                ),
              ],
              doc
            ),
          ],
          doc
        )
      );
    }

    if (selectedActions.has("extend_target_date")) {
      detailControls.push(
        el(
          "div",
          { className: "field-group" },
          [
            el("label", { className: "field-label", for: "chk-new-target-date", text: "New target date" }, [], doc),
            el(
              "input",
              {
                id: "chk-new-target-date",
                type: "date",
                className: "text-input tabular-nums",
                value: adjustmentParams.new_target_date,
                on: { input: (e) => { adjustmentParams.new_target_date = e.target.value; } },
              },
              [],
              doc
            ),
          ],
          doc
        )
      );
    }

    return el(
      "div",
      { className: "form-stack", dataset: { checkpointStep: "adjustments" } },
      [
        el("span", { className: "field-label", text: "Select 1-tap adjustments" }, [], doc),
        el("div", { className: "pill-row" }, chips, doc),
        ...detailControls,
        el(
          "div",
          { className: "field-group" },
          [
            el("label", { className: "field-label", for: "chk-reflection-note", text: "Reflection note (optional)" }, [], doc),
            el(
              "textarea",
              {
                id: "chk-reflection-note",
                className: "text-input",
                rows: 2,
                maxlength: 600,
                placeholder: "What worked well since your last check-in?",
                value: reflectionNote,
                on: { input: (e) => { reflectionNote = e.target.value; } },
              },
              [],
              doc
            ),
          ],
          doc
        ),
        el(
          "div",
          { className: "field-group" },
          [
            el("label", { className: "field-label", for: "chk-obstacle-note", text: "Main obstacle (optional)" }, [], doc),
            el(
              "textarea",
              {
                id: "chk-obstacle-note",
                className: "text-input",
                rows: 2,
                maxlength: 400,
                placeholder: "Where did misses or friction show up?",
                value: obstacleNote,
                on: { input: (e) => { obstacleNote = e.target.value; } },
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
  }

  function render() {
    clearChildren(dialog);

    const stepPills = STEP_SPECS.map((sp) =>
      el(
        "button",
        {
          type: "button",
          className:
            sp.num === currentStep
              ? "pill-btn pill-btn--compact is-active"
              : "pill-btn pill-btn--compact",
          text: sp.label,
          dataset: { checkpointStepNav: sp.id },
          on: {
            click: () => {
              currentStep = sp.num;
              render();
            },
          },
        },
        [],
        doc
      )
    );

    let stepBody = null;
    if (currentStep === 1) stepBody = renderStep1Measures();
    else if (currentStep === 2) stepBody = renderStep2Audit();
    else if (currentStep === 3) stepBody = renderStep3Diagnosis();
    else stepBody = renderStep4Adjustments();

    const statusBanner = statusNotice.text
      ? el(
          "p",
          {
            className:
              statusNotice.kind === "danger"
                ? "badge-chip badge-chip--danger badge-chip--wrap"
                : statusNotice.kind === "success"
                  ? "badge-chip badge-chip--success badge-chip--wrap"
                  : "badge-chip badge-chip--info badge-chip--wrap",
            role: statusNotice.kind === "danger" ? "alert" : "status",
            text: statusNotice.text,
          },
          [],
          doc
        )
      : null;

    const footerButtons = [];
    if (currentStep > 1) {
      footerButtons.push(
        el(
          "button",
          {
            id: "chk-back-btn",
            type: "button",
            className: "pill-btn",
            text: "Back",
            disabled: isSubmitting,
            on: {
              click: () => {
                currentStep = Math.max(1, currentStep - 1);
                render();
              },
            },
          },
          [],
          doc
        )
      );
    }
    if (currentStep < 4) {
      footerButtons.push(
        el(
          "button",
          {
            id: "chk-next-btn",
            type: "button",
            className: "pill-btn pill-btn--primary",
            text: "Next",
            disabled: isSubmitting,
            on: {
              click: () => {
                currentStep = Math.min(4, currentStep + 1);
                render();
              },
            },
          },
          [],
          doc
        )
      );
    } else {
      footerButtons.push(
        el(
          "button",
          {
            id: "chk-submit-btn",
            type: "button",
            className: "pill-btn pill-btn--primary",
            text: "Save Check-in",
            disabled: isSubmitting,
            on: { click: handleSubmit },
          },
          [],
          doc
        )
      );
    }

    dialog.appendChild(
      el(
        "div",
        {
          className: "form-stack checkpoint-modal",
          dataset: {
            modalKind: "checkpoint-review",
            idempotencyKey: sessionIdempotencyKey,
          },
        },
        [
          el(
            "div",
            { className: "sheet-header" },
            [
              el(
                "h2",
                {
                  id: "action-modal-title",
                  className: "card-title",
                  text: `Check-in: ${goal.title || preview.goal_title || "Objective"}`,
                },
                [],
                doc
              ),
              el(
                "button",
                {
                  id: "chk-close-btn",
                  type: "button",
                  className: "icon-pill-btn",
                  text: "Close",
                  ariaLabel: "Close Check-in review",
                  on: { click: closeModal },
                },
                [],
                doc
              ),
            ],
            doc
          ),
          el("div", { className: "pill-row checkpoint-step-bar" }, stepPills, doc),
          statusBanner,
          stepBody,
          el("div", { className: "pill-row checkpoint-footer" }, footerButtons, doc),
        ],
        doc
      )
    );
  }

  render();
  showDialogSafely(dialog);

  return {
    close: closeModal,
    idempotencyKey: sessionIdempotencyKey,
    getPayload: () => buildSubmitPayload(),
    goToStep: (n) => {
      currentStep = Math.max(1, Math.min(4, Number(n) || 1));
      render();
    },
  };
}
