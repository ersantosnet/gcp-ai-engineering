/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* 5-Step Guided Objective Architect Modal: Phased Blueprints, Optional AI Draft, 5 Measure Kinds, 4-Mode Habits & Capacity Check */

import { clearChildren, el, setSafeAttr } from "../ui/dom.js";
import {
  WEEKDAY_SHORT_LABELS,
  computeHabitWeeklyMinutes,
  formatDurationSecMmSs,
  formatMetricValue,
  formatWeeklyCapacityRatio,
  parseDurationMmSs,
  parseQuickIncrements,
  shiftIsoDate,
} from "../ui/format.js";
import { closeActiveHelpPopover } from "../ui/tooltip.js";

export const HEALTH_DISCLAIMER =
  "General educational guidance — not medical advice. Consult a qualified healthcare professional before starting or changing nutrition or exercise routines.";

export const AI_DRAFT_PRIVACY_DISCLOSURE =
  "Sends only your short goal text (max 500 chars) to draft a plan; nothing is saved until you confirm.";

export const STARTER_BLUEPRINT_CATALOG = Object.freeze([
  {
    blueprint_id: "weight_loss",
    title: "Lose Weight Sustainably",
    tagline: "Steady nutrition habits, daily movement, and progressive training across 3 phases.",
    default_weeks: 16,
    phase_titles: ["Baseline Rhythm", "Steady Deficit", "Maintenance Lock-In"],
    disclaimer: HEALTH_DISCLAIMER,
    default_visibility: "private",
  },
  {
    blueprint_id: "eat_better",
    title: "Eat Better Every Week",
    tagline: "Build repeatable home-cooked meals and reduce refined sugar across 3 phases.",
    default_weeks: 12,
    phase_titles: ["Prep Foundation", "Balanced Plate", "Sustainable Routine"],
    disclaimer: HEALTH_DISCLAIMER,
    default_visibility: "private",
  },
  {
    blueprint_id: "gym_habit",
    title: "Build a Gym Habit",
    tagline: "Lock in showing up first, then ramp strength sessions progressively.",
    default_weeks: 12,
    phase_titles: ["Habit Lock-In 2x/wk", "Foundation 3x/wk", "Progression 4x/wk"],
    disclaimer: HEALTH_DISCLAIMER,
    default_visibility: "private",
  },
  {
    blueprint_id: "run_marathon",
    title: "Run a Marathon",
    tagline: "Four-stage endurance buildup with built-in race-week taper.",
    default_weeks: 20,
    phase_titles: ["Base", "Build", "Peak", "Taper"],
    disclaimer: HEALTH_DISCLAIMER,
    default_visibility: "private",
  },
  {
    blueprint_id: "new_profession",
    title: "Learn a New Profession",
    tagline: "Structured study hours, portfolio milestones, and interview prep.",
    default_weeks: 24,
    phase_titles: ["Foundations", "Portfolio Projects", "Interview Prep"],
    disclaimer: "",
    default_visibility: "private",
  },
  {
    blueprint_id: "new_language",
    title: "Learn a New Language",
    tagline: "Daily listening, spaced vocab reps, and conversational practice.",
    default_weeks: 26,
    phase_titles: ["A1 Core", "A2 Conversation", "B1 Fluency"],
    disclaimer: "",
    default_visibility: "private",
  },
]);

const STEP_SPECS = [
  { id: "start", num: 0, label: "Start" },
  { id: "objective", num: 1, label: "1. Objective" },
  { id: "metrics", num: 2, label: "2. Measures" },
  { id: "cadence", num: 3, label: "3. Rhythm" },
  { id: "plan", num: 4, label: "4. Phases & Habits" },
  { id: "safeguards", num: 5, label: "5. Safeguards" },
];

function isDocumentLike(candidate) {
  return Boolean(candidate && typeof candidate.createElement === "function");
}

function parseIsoDayCount(startIso, targetIso) {
  if (
    typeof startIso !== "string" ||
    typeof targetIso !== "string" ||
    !/^\d{4}-\d{2}-\d{2}$/.test(startIso) ||
    !/^\d{4}-\d{2}-\d{2}$/.test(targetIso)
  ) {
    return 0;
  }
  const [sy, sm, sd] = startIso.split("-").map(Number);
  const [ty, tm, td] = targetIso.split("-").map(Number);
  const startMs = Date.UTC(sy, sm - 1, sd);
  const targetMs = Date.UTC(ty, tm - 1, td);
  if (!Number.isFinite(startMs) || !Number.isFinite(targetMs)) {
    return 0;
  }
  return Math.max(0, Math.round((targetMs - startMs) / 86400000));
}

export function computeWizardWeeklyPreview(
  draft = {},
  existingWeeklyMinutes = 0,
  weeklyCapacityHours = null
) {
  const habits = Array.isArray(draft?.habits) ? draft.habits : [];
  const tasks = Array.isArray(draft?.tasks) ? draft.tasks : [];
  const metrics = Array.isArray(draft?.metrics) ? draft.metrics : [];

  let newHabitMinutes = 0;
  for (const h of habits) {
    newHabitMinutes += computeHabitWeeklyMinutes(h);
  }

  let newTaskMinutes = 0;
  const startIso = draft?.start_date || "";
  const weekEndIso = startIso ? shiftIsoDate(startIso, 6) : "";
  for (const t of tasks) {
    if (!t || !String(t.title || "").trim()) continue;
    const due = t.planned_date || t.due_date || "";
    const inFirstWeek =
      (Number.isFinite(Number(t.due_offset_days)) && Number(t.due_offset_days) <= 6) ||
      (due && startIso && weekEndIso && due >= startIso && due <= weekEndIso);
    if (inFirstWeek) {
      newTaskMinutes += Math.max(1, Math.round(Number(t.estimated_minutes) || 30));
    }
  }

  const existingMin = Math.max(0, Math.round(Number(existingWeeklyMinutes) || 0));
  const newMin = newHabitMinutes + newTaskMinutes;
  const totalMin = existingMin + newMin;

  const existingHours = Math.round((existingMin / 60) * 10) / 10;
  const newHours = Math.round((newMin / 60) * 10) / 10;
  const totalHours = Math.round((totalMin / 60) * 10) / 10;

  const capNum =
    weeklyCapacityHours === null || weeklyCapacityHours === undefined || weeklyCapacityHours === ""
      ? null
      : Number(weeklyCapacityHours);
  const capacityHours = capNum !== null && Number.isFinite(capNum) && capNum > 0 ? capNum : null;
  const capacityMin = capacityHours !== null ? Math.round(capacityHours * 60) : null;
  const overCapacity = capacityMin !== null && totalMin > capacityMin;
  const overByMinutes = overCapacity ? totalMin - capacityMin : 0;
  const overByHours = Math.round((overByMinutes / 60) * 10) / 10;

  const totalDays = parseIsoDayCount(draft?.start_date, draft?.target_date);
  const weeks = totalDays > 0 ? totalDays / 7 : 0;
  const requiredWeeklyRates = metrics.map((m, idx) => {
    const base = Number(m?.baseline);
    const tgt = Number(m?.target);
    const dir = m?.direction === "decrease" ? "decrease" : "increase";
    let rate = null;
    if (weeks > 0 && Number.isFinite(base) && Number.isFinite(tgt)) {
      const delta = dir === "increase" ? tgt - base : base - tgt;
      if (delta > 0) {
        rate = Math.round((delta / weeks) * 100) / 100;
      } else {
        rate = 0;
      }
    }
    const kind = m?.measure_kind || "number";
    const unit = m?.unit || "";
    let rateText = "Set baseline, target, and dates";
    if (rate !== null) {
      if (kind === "duration_sec") {
        rateText = `${formatDurationSecMmSs(rate)} / week`;
      } else if (kind === "ordinal") {
        rateText = `${rate} level${rate === 1 ? "" : "s"} / week`;
      } else {
        rateText = `${rate}${unit ? ` ${unit}` : ""} / week`;
      }
    }
    return {
      index: idx,
      metricName: m?.name || `Measure ${idx + 1}`,
      measureKind: kind,
      unit,
      requiredWeeklyRate: rate,
      rateText,
    };
  });

  return {
    existingMinutes: existingMin,
    newHabitMinutes,
    newTaskMinutes,
    newMinutes: newMin,
    totalMinutes: totalMin,
    existingHours,
    newHours,
    totalHours,
    capacityHours,
    overCapacity,
    overByMinutes,
    overByHours,
    requiredWeeklyRates,
  };
}

function makeDefaultDraft(localDate = "2026-11-22") {
  const startDate = /^\d{4}-\d{2}-\d{2}$/.test(localDate) ? localDate : "2026-11-22";
  const targetDate = shiftIsoDate(startDate, 84);
  return {
    title: "",
    why: "",
    identity_statement: "",
    start_date: startDate,
    target_date: targetDate,
    category_id: "",
    blueprint_id: null,
    visibility: "private",
    share_measurements_with_household: false,
    checkpoint_cadence: "weekly",
    checkpoint_interval_days: 7,
    checkpoint_weekday: 6,
    expected_lag_days: 14,
    disclaimer: "",
    scaling_notes: [],
    metrics: [
      {
        name: "",
        unit: "units",
        measure_kind: "number",
        direction: "increase",
        baseline: 0,
        target: 10,
        cadence: "weekly",
        ordinal_labels: ["A1", "A2", "B1", "B2", "C1", "C2"],
        cumulative_source_field: "minutes",
      },
    ],
    phases: [],
    habits: [],
    tasks: [],
  };
}

function normalizeDraftFromServer(rawDraft, fallbackStartDate) {
  const base = makeDefaultDraft(fallbackStartDate);
  if (!rawDraft || typeof rawDraft !== "object") {
    return base;
  }
  const metrics =
    Array.isArray(rawDraft.metrics) && rawDraft.metrics.length > 0
      ? rawDraft.metrics.slice(0, 5).map((m) => ({
          metric_id: m.metric_id || undefined,
          name: m.name || "",
          unit: m.unit || (m.measure_kind === "duration_sec" ? "sec" : "units"),
          measure_kind: m.measure_kind || "number",
          direction: m.direction === "decrease" ? "decrease" : "increase",
          baseline: Number.isFinite(Number(m.baseline)) ? Number(m.baseline) : 0,
          target: Number.isFinite(Number(m.target)) ? Number(m.target) : 10,
          cadence: m.cadence || "weekly",
          ordinal_labels:
            Array.isArray(m.ordinal_labels) && m.ordinal_labels.length >= 2
              ? [...m.ordinal_labels]
              : ["A1", "A2", "B1", "B2", "C1", "C2"],
          source_activity_titles: Array.isArray(m.source_activity_titles)
            ? [...m.source_activity_titles]
            : [],
          cumulative_source_field: m.cumulative_source_field || "minutes",
        }))
      : base.metrics;

  const phases = Array.isArray(rawDraft.phases)
    ? rawDraft.phases.slice(0, 8).map((p, idx) => {
        const targets = Array.isArray(p.metric_targets)
          ? p.metric_targets.map((t) => ({
              metric_name: t.metric_name || "",
              target_value: Number(t.target_value ?? 0),
            }))
          : p.metric_targets && typeof p.metric_targets === "object"
            ? Object.entries(p.metric_targets).map(([k, v]) => ({
                metric_name: k,
                target_value: Number(v),
              }))
            : [];
        return {
          phase_id: p.phase_id || undefined,
          title: p.title || `Phase ${idx + 1}`,
          start_date: p.start_date || rawDraft.start_date || base.start_date,
          end_date: p.end_date || rawDraft.target_date || base.target_date,
          sort_order: Number.isFinite(Number(p.sort_order)) ? Number(p.sort_order) : idx,
          metric_targets: targets,
          habit_overrides: Array.isArray(p.habit_overrides) ? [...p.habit_overrides] : [],
        };
      })
    : [];

  const habits = Array.isArray(rawDraft.habits)
    ? rawDraft.habits.slice(0, 12).map((h) => ({
        activity_id: h.activity_id || undefined,
        title: h.title || "",
        category_id: h.category_id || "",
        kind: h.kind || "duration",
        daily_target: Math.max(1, Number(h.daily_target) || 30),
        target_unit: h.target_unit || "",
        schedule_mode: h.schedule_mode || "fixed_days",
        frequency_target:
          h.frequency_target !== undefined && h.frequency_target !== null
            ? Number(h.frequency_target)
            : h.schedule_mode === "times_per_week"
              ? 3
              : h.schedule_mode === "every_n_days"
                ? 2
                : h.schedule_mode === "times_per_month"
                  ? 4
                  : null,
        schedule_days:
          Array.isArray(h.schedule_days) && h.schedule_days.length > 0
            ? [...h.schedule_days]
            : [0, 1, 2, 3, 4, 5, 6],
        quick_increments: Array.isArray(h.quick_increments)
          ? [...h.quick_increments]
          : parseQuickIncrements("", h.kind || "duration"),
        minimum_version: h.minimum_version || "",
        cue_time: h.cue_time || "",
        cue_location: h.cue_location || "",
        stack_after_text: h.stack_after_text || "",
        friction_plan: h.friction_plan || "",
        if_then_plans: Array.isArray(h.if_then_plans)
          ? h.if_then_plans.slice(0, 3).map((p) => ({
              trigger: p.trigger || "",
              action: p.action || "",
            }))
          : [],
        scales_with_availability: h.scales_with_availability !== false,
      }))
    : [];

  const tasks = Array.isArray(rawDraft.tasks)
    ? rawDraft.tasks.slice(0, 15).map((t) => ({
        title: t.title || "",
        notes: t.notes || "",
        due_date: t.due_date || "",
        planned_date: t.planned_date || "",
        due_offset_days:
          t.due_offset_days !== undefined && t.due_offset_days !== null
            ? Number(t.due_offset_days)
            : null,
        estimated_minutes: Math.max(1, Number(t.estimated_minutes) || 30),
        phase_id: t.phase_id || undefined,
        phase_label: t.phase_label || "",
        is_hard_task: Boolean(t.is_hard_task),
      }))
    : [];

  return {
    ...base,
    title: rawDraft.title || "",
    why: rawDraft.why || "",
    identity_statement: rawDraft.identity_statement || "",
    start_date: rawDraft.start_date || base.start_date,
    target_date: rawDraft.target_date || base.target_date,
    category_id: rawDraft.category_id || "",
    blueprint_id: rawDraft.blueprint_id || null,
    visibility: rawDraft.visibility === "household" ? "household" : "private",
    share_measurements_with_household:
      rawDraft.visibility === "household" && Boolean(rawDraft.share_measurements_with_household),
    checkpoint_cadence: rawDraft.checkpoint_cadence || "weekly",
    checkpoint_interval_days: Math.max(1, Number(rawDraft.checkpoint_interval_days) || 7),
    checkpoint_weekday:
      Number.isInteger(Number(rawDraft.checkpoint_weekday)) &&
      Number(rawDraft.checkpoint_weekday) >= 0 &&
      Number(rawDraft.checkpoint_weekday) <= 6
        ? Number(rawDraft.checkpoint_weekday)
        : 6,
    expected_lag_days: Math.max(0, Number(rawDraft.expected_lag_days ?? 14)),
    disclaimer: rawDraft.disclaimer || "",
    scaling_notes: Array.isArray(rawDraft.scaling_notes) ? [...rawDraft.scaling_notes] : [],
    metrics,
    phases,
    habits,
    tasks,
  };
}

function buildCommitPayload(draft) {
  const cleanedMetrics = (draft.metrics || [])
    .filter((m) => m && String(m.name || "").trim())
    .slice(0, 5)
    .map((m) => {
      const kind = m.measure_kind || "number";
      const labels =
        kind === "ordinal"
          ? (Array.isArray(m.ordinal_labels) ? m.ordinal_labels : [])
              .map((s) => String(s || "").trim())
              .filter(Boolean)
          : [];
      return {
        ...(m.metric_id ? { metric_id: m.metric_id } : {}),
        name: String(m.name).trim(),
        unit: String(m.unit || (kind === "duration_sec" ? "sec" : "units")).trim(),
        measure_kind: kind,
        direction: m.direction === "decrease" ? "decrease" : "increase",
        baseline: Number(m.baseline),
        target: Number(m.target),
        cadence: m.cadence || "weekly",
        ordinal_labels: labels,
        source_activity_titles: Array.isArray(m.source_activity_titles)
          ? m.source_activity_titles.filter(Boolean)
          : [],
        cumulative_source_field: m.cumulative_source_field || "minutes",
      };
    });

  const cleanedPhases = (draft.phases || [])
    .filter((p) => p && String(p.title || "").trim())
    .slice(0, 8)
    .map((p, idx) => ({
      ...(p.phase_id ? { phase_id: p.phase_id } : {}),
      title: String(p.title).trim(),
      start_date: p.start_date || draft.start_date,
      end_date: p.end_date || draft.target_date,
      sort_order: idx,
      metric_targets: (Array.isArray(p.metric_targets) ? p.metric_targets : [])
        .filter((t) => t && String(t.metric_name || "").trim() && Number.isFinite(Number(t.target_value)))
        .map((t) => ({
          metric_name: String(t.metric_name).trim(),
          target_value: Number(t.target_value),
        })),
      habit_overrides: Array.isArray(p.habit_overrides) ? p.habit_overrides : [],
    }));

  const cleanedHabits = (draft.habits || [])
    .filter((h) => h && String(h.title || "").trim())
    .slice(0, 12)
    .map((h) => {
      const mode = h.schedule_mode || "fixed_days";
      const kind = h.kind || "duration";
      const isCheck = kind === "yes_no" || kind === "avoid";
      const days =
        Array.isArray(h.schedule_days) && h.schedule_days.length > 0
          ? [...new Set(h.schedule_days.filter((d) => Number.isInteger(d) && d >= 0 && d <= 6))].sort(
              (a, b) => a - b
            )
          : [0, 1, 2, 3, 4, 5, 6];
      const freq =
        mode === "fixed_days"
          ? null
          : mode === "times_per_week"
            ? Math.max(1, Math.min(7, Math.round(Number(h.frequency_target) || 3)))
            : mode === "every_n_days"
              ? Math.max(2, Math.min(30, Math.round(Number(h.frequency_target) || 2)))
              : Math.max(1, Math.min(31, Math.round(Number(h.frequency_target) || 4)));

      const validIfThen = (Array.isArray(h.if_then_plans) ? h.if_then_plans : [])
        .filter((p) => p && String(p.trigger || "").trim() && String(p.action || "").trim())
        .slice(0, 3)
        .map((p) => ({
          trigger: String(p.trigger).trim(),
          action: String(p.action).trim(),
        }));

      return {
        ...(h.activity_id ? { activity_id: h.activity_id } : {}),
        title: String(h.title).trim(),
        category_id: h.category_id || draft.category_id || null,
        kind,
        daily_target: isCheck ? 1 : Math.max(1, Math.round(Number(h.daily_target) || 30)),
        target_unit: String(h.target_unit || "").trim(),
        schedule_mode: mode,
        frequency_target: freq,
        schedule_days: days,
        quick_increments:
          kind === "duration"
            ? Array.isArray(h.quick_increments) && h.quick_increments.length > 0
              ? h.quick_increments
              : [15, 30, 60]
            : kind === "count"
              ? [1]
              : [],
        minimum_version: kind === "avoid" ? "" : String(h.minimum_version || "").trim(),
        cue_time: kind === "avoid" ? null : String(h.cue_time || "").trim() || null,
        cue_location: kind === "avoid" ? "" : String(h.cue_location || "").trim(),
        stack_after_text: kind === "avoid" ? "" : String(h.stack_after_text || "").trim(),
        friction_plan: kind === "avoid" ? String(h.friction_plan || "").trim() : "",
        if_then_plans: validIfThen,
        scales_with_availability: h.scales_with_availability !== false,
      };
    });

  const cleanedTasks = (draft.tasks || [])
    .filter((t) => t && String(t.title || "").trim())
    .slice(0, 15)
    .map((t) => ({
      title: String(t.title).trim(),
      notes: String(t.notes || "").trim(),
      due_date: t.due_date || null,
      planned_date: t.planned_date || null,
      due_offset_days:
        t.due_offset_days !== undefined && t.due_offset_days !== null
          ? Number(t.due_offset_days)
          : null,
      estimated_minutes: Math.max(1, Math.min(480, Math.round(Number(t.estimated_minutes) || 30))),
      ...(t.phase_id ? { phase_id: t.phase_id } : {}),
      phase_label: String(t.phase_label || "").trim(),
      category_id: draft.category_id || null,
      is_hard_task: Boolean(t.is_hard_task),
    }));

  const visibility = draft.visibility === "household" ? "household" : "private";
  return {
    title: String(draft.title || "").trim(),
    why: String(draft.why || "").trim(),
    identity_statement: String(draft.identity_statement || "").trim(),
    start_date: draft.start_date || null,
    target_date: draft.target_date || null,
    category_id: draft.category_id || null,
    blueprint_id: draft.blueprint_id || null,
    visibility,
    share_measurements_with_household:
      visibility === "household" && Boolean(draft.share_measurements_with_household),
    checkpoint_cadence: draft.checkpoint_cadence || "weekly",
    checkpoint_interval_days: Math.max(1, Math.min(90, Math.round(Number(draft.checkpoint_interval_days) || 7))),
    checkpoint_weekday: Math.max(0, Math.min(6, Math.round(Number(draft.checkpoint_weekday ?? 6)))),
    expected_lag_days: Math.max(0, Math.min(180, Math.round(Number(draft.expected_lag_days ?? 14)))),
    disclaimer: String(draft.disclaimer || "").trim(),
    scaling_notes: Array.isArray(draft.scaling_notes) ? draft.scaling_notes : [],
    metrics: cleanedMetrics,
    phases: cleanedPhases,
    habits: cleanedHabits,
    tasks: cleanedTasks,
  };
}

function showDialogSafely(dialog) {
  if (!dialog) return;
  if (typeof dialog.showModal === "function" && !dialog.open) {
    try {
      dialog.showModal();
      return;
    } catch (_err) {
      /* fallback for MemoryDocument / detached test nodes */
    }
  }
  dialog.open = true;
  setSafeAttr(dialog, "open", "");
}

export function openObjectiveWizard(docOrOpts, maybeOpts = {}) {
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
  const localDate = options.localDate || "2026-11-22";
  const categories = Array.isArray(options.categories)
    ? options.categories.filter((c) => c && !c.archived)
    : [];
  const blueprints =
    Array.isArray(options.blueprints) && options.blueprints.length > 0
      ? options.blueprints
      : STARTER_BLUEPRINT_CATALOG;
  const aiPlannerEnabled = options.aiPlannerEnabled === true;
  const existingWeeklyMinutes = Number(
    options.existingWeeklyMinutes ?? options.weeklyCapacity?.total_committed_minutes ?? 0
  );
  const weeklyCapacityHours =
    options.weeklyCapacityHours !== undefined
      ? options.weeklyCapacityHours
      : options.weeklyCapacity?.weekly_capacity_hours ?? null;

  let currentStep = options.initialStep !== undefined ? Number(options.initialStep) : 0;
  let targetWeeks = 12;
  let availabilityDays = 4;
  let aiGoalText = "";
  let statusNotice = { kind: "", text: "", fallbackBlueprints: [] };
  let isBusy = false;
  let closed = false;
  let draft = options.initialDraft
    ? normalizeDraftFromServer(options.initialDraft, localDate)
    : makeDefaultDraft(localDate);

  const onEscapeKey = (evt) => {
    if (evt && (evt.key === "Escape" || evt.key === "Esc")) {
      if (typeof evt.preventDefault === "function") {
        evt.preventDefault();
      }
      closeWizard();
    }
  };

  const onBackdropClick = (evt) => {
    if (evt && evt.target === dialog) {
      closeWizard();
    }
  };

  const onCancelEvt = (evt) => {
    if (typeof evt?.preventDefault === "function") {
      evt.preventDefault();
    }
    closeWizard();
  };

  function closeWizard() {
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

  async function applyBlueprint(blueprintId) {
    const bp = blueprints.find((b) => b.blueprint_id === blueprintId) || null;
    statusNotice = { kind: "", text: "", fallbackBlueprints: [] };
    if (typeof options.onCustomizeBlueprint === "function") {
      isBusy = true;
      render();
      try {
        const res = await options.onCustomizeBlueprint(blueprintId, {
          start_date: draft.start_date || localDate,
          target_weeks: targetWeeks,
          availability_days_per_week: availabilityDays,
        });
        if (res && res.draft) {
          draft = normalizeDraftFromServer(res.draft, localDate);
          if (res.disclaimer) draft.disclaimer = res.disclaimer;
          if (Array.isArray(res.scaling_notes)) draft.scaling_notes = [...res.scaling_notes];
        } else if (bp) {
          draft = makeDefaultDraft(localDate);
          draft.blueprint_id = bp.blueprint_id;
          draft.title = bp.title;
          draft.disclaimer = bp.disclaimer || "";
          draft.target_date = shiftIsoDate(draft.start_date, targetWeeks * 7);
        }
        currentStep = 1;
      } catch (err) {
        statusNotice = {
          kind: "danger",
          text: err?.message || "Could not customize blueprint. Try again or start a custom objective.",
          fallbackBlueprints: [],
        };
      } finally {
        isBusy = false;
        render();
      }
      return;
    }

    if (bp) {
      draft = makeDefaultDraft(localDate);
      draft.blueprint_id = bp.blueprint_id;
      draft.title = bp.title;
      draft.why = bp.tagline || "";
      draft.disclaimer = bp.disclaimer || "";
      draft.target_date = shiftIsoDate(draft.start_date, (bp.default_weeks || targetWeeks) * 7);
      if (Array.isArray(bp.phase_titles) && bp.phase_titles.length > 0) {
        const phaseSpan = Math.max(7, Math.floor((targetWeeks * 7) / bp.phase_titles.length));
        draft.phases = bp.phase_titles.map((title, idx) => {
          const pStart = shiftIsoDate(draft.start_date, idx * phaseSpan);
          const pEnd =
            idx === bp.phase_titles.length - 1
              ? draft.target_date
              : shiftIsoDate(draft.start_date, (idx + 1) * phaseSpan - 1);
          return {
            title,
            start_date: pStart,
            end_date: pEnd,
            sort_order: idx,
            metric_targets: [],
            habit_overrides: [],
          };
        });
      }
    }
    currentStep = 1;
    render();
  }

  async function runAiDraft() {
    const trimmed = String(aiGoalText || "").trim();
    if (!trimmed) {
      statusNotice = {
        kind: "warning",
        text: "Enter a short objective description (up to 500 characters) before drafting.",
        fallbackBlueprints: [],
      };
      render();
      return;
    }
    if (typeof options.onDraftWithAi !== "function") {
      statusNotice = {
        kind: "warning",
        text: "AI drafting is not configured in this view. Choose a starter blueprint below.",
        fallbackBlueprints: blueprints.slice(0, 3),
      };
      render();
      return;
    }
    isBusy = true;
    statusNotice = { kind: "info", text: "Drafting structured plan...", fallbackBlueprints: [] };
    render();
    try {
      const res = await options.onDraftWithAi({
        user_goal: trimmed.slice(0, 500),
        target_weeks: targetWeeks,
        availability_days_per_week: availabilityDays,
      });
      if (res && res.draft) {
        draft = normalizeDraftFromServer(res.draft, localDate);
        if (res.disclaimer) draft.disclaimer = res.disclaimer;
        const remainingNote =
          Number.isFinite(Number(res.remaining_requests_today))
            ? ` (${res.remaining_requests_today} drafts left today)`
            : "";
        statusNotice = {
          kind: "success",
          text: `Draft ready for your review${remainingNote}. Nothing is saved until Step 5.`,
          fallbackBlueprints: [],
        };
        currentStep = 1;
      }
    } catch (err) {
      const status = Number(err?.status || 0);
      const fallback =
        err?.payload?.fallback_blueprints ||
        err?.detail?.fallback_blueprints ||
        (status === 503 ? blueprints.slice(0, 3) : []);
      if (status === 503) {
        statusNotice = {
          kind: "warning",
          text: err?.message || "Optional AI drafting is currently unavailable. Pick a matching blueprint instead.",
          fallbackBlueprints: Array.isArray(fallback) ? fallback : [],
        };
      } else if (status === 429) {
        statusNotice = {
          kind: "warning",
          text: err?.message || "Daily AI draft limit reached. You can still use any phased blueprint or custom plan.",
          fallbackBlueprints: [],
        };
      } else {
        statusNotice = {
          kind: "danger",
          text: err?.message || "AI draft request failed. Try again or pick a starter blueprint.",
          fallbackBlueprints: [],
        };
      }
    } finally {
      isBusy = false;
      render();
    }
  }

  function validateStepBeforeCommit() {
    if (!String(draft.title || "").trim()) {
      return "Step 1: Enter an objective title before creating your plan.";
    }
    const validMetrics = (draft.metrics || []).filter((m) => m && String(m.name || "").trim());
    if (validMetrics.length === 0) {
      return "Step 2: Add at least one measure with a name.";
    }
    for (const m of validMetrics) {
      if (!Number.isFinite(Number(m.baseline)) || !Number.isFinite(Number(m.target))) {
        return `Step 2: Measure "${m.name}" requires valid baseline and target values.`;
      }
      if (m.direction === "increase" && Number(m.target) <= Number(m.baseline)) {
        return `Step 2: For "${m.name}" (increase), target must be greater than baseline.`;
      }
      if (m.direction === "decrease" && Number(m.target) >= Number(m.baseline)) {
        return `Step 2: For "${m.name}" (decrease), target must be less than baseline.`;
      }
      if (m.measure_kind === "ordinal" && (!Array.isArray(m.ordinal_labels) || m.ordinal_labels.length < 2)) {
        return `Step 2: Ordinal measure "${m.name}" requires at least 2 level labels.`;
      }
    }
    return "";
  }

  async function commitPlan() {
    const validationErr = validateStepBeforeCommit();
    if (validationErr) {
      statusNotice = { kind: "danger", text: validationErr, fallbackBlueprints: [] };
      render();
      return;
    }
    const payload = buildCommitPayload(draft);
    if (typeof options.onCommitPlan !== "function") {
      closeWizard();
      return;
    }
    isBusy = true;
    statusNotice = { kind: "info", text: "Saving objective plan...", fallbackBlueprints: [] };
    render();
    try {
      await options.onCommitPlan(payload);
      closeWizard();
    } catch (err) {
      isBusy = false;
      statusNotice = {
        kind: "danger",
        text: err?.message || "Could not save objective plan. Please check fields and try again.",
        fallbackBlueprints: [],
      };
      render();
    }
  }

  function renderStatusBanner() {
    if (!statusNotice.text) return null;
    const cls =
      statusNotice.kind === "danger"
        ? "wizard-status badge-chip--danger"
        : statusNotice.kind === "warning"
          ? "wizard-status badge-chip--warning"
          : statusNotice.kind === "success"
            ? "wizard-status badge-chip--success"
            : "wizard-status badge-chip--info";
    return el(
      "div",
      {
        className: cls,
        role: statusNotice.kind === "danger" ? "alert" : "status",
        dataset: { wizardStatus: statusNotice.kind || "info" },
      },
      [
        el("p", { className: "muted-copy", text: statusNotice.text }, [], doc),
        statusNotice.fallbackBlueprints.length > 0
          ? el(
              "div",
              { className: "pill-row" },
              statusNotice.fallbackBlueprints.map((fb) =>
                el(
                  "button",
                  {
                    type: "button",
                    className: "pill-btn pill-btn--compact",
                    text: `Use ${fb.title || fb.blueprint_id}`,
                    on: { click: () => applyBlueprint(fb.blueprint_id) },
                  },
                  [],
                  doc
                )
              ),
              doc
            )
          : null,
      ],
      doc
    );
  }

  function renderStartStep() {
    const weeksInput = el(
      "input",
      {
        id: "wiz-bp-weeks",
        type: "number",
        min: 2,
        max: 104,
        className: "text-input tabular-nums",
        value: targetWeeks,
        on: {
          input: (e) => {
            const v = Number(e.target.value);
            if (Number.isFinite(v) && v >= 2 && v <= 104) targetWeeks = Math.round(v);
          },
        },
      },
      [],
      doc
    );
    const daysInput = el(
      "input",
      {
        id: "wiz-bp-days",
        type: "number",
        min: 1,
        max: 7,
        className: "text-input tabular-nums",
        value: availabilityDays,
        on: {
          input: (e) => {
            const v = Number(e.target.value);
            if (Number.isFinite(v) && v >= 1 && v <= 7) availabilityDays = Math.round(v);
          },
        },
      },
      [],
      doc
    );

    const bpCards = blueprints.map((bp) =>
      el(
        "article",
        {
          className: "card wizard-blueprint-card",
          dataset: { blueprintCard: bp.blueprint_id },
        },
        [
          el("h3", { className: "activity-title", text: bp.title || bp.blueprint_id }, [], doc),
          bp.tagline ? el("p", { className: "caption-copy", text: bp.tagline }, [], doc) : null,
          Array.isArray(bp.phase_titles) && bp.phase_titles.length > 0
            ? el(
                "div",
                { className: "pill-row phase-chip-row" },
                bp.phase_titles.map((pt) =>
                  el("span", { className: "badge-chip", text: pt }, [], doc)
                ),
                doc
              )
            : null,
          bp.disclaimer
            ? el(
                "p",
                {
                  className: "badge-chip badge-chip--warning badge-chip--wrap wizard-disclaimer",
                  text: bp.disclaimer,
                },
                [],
                doc
              )
            : null,
          el(
            "button",
            {
              type: "button",
              className: "pill-btn pill-btn--primary pill-btn--compact",
              text: `Use ${bp.title}`,
              disabled: isBusy,
              dataset: { blueprintSelect: bp.blueprint_id },
              on: { click: () => applyBlueprint(bp.blueprint_id) },
            },
            [],
            doc
          ),
        ],
        doc
      )
    );

    let aiCard = null;
    if (aiPlannerEnabled) {
      const aiInput = el(
        "textarea",
        {
          id: "wiz-ai-goal-text",
          className: "text-input",
          rows: 2,
          maxlength: 500,
          placeholder: "Describe your objective in 1–2 sentences (e.g., Run a half-marathon in 16 weeks, 4 days/week)",
          value: aiGoalText,
          on: {
            input: (e) => {
              aiGoalText = String(e.target.value || "").slice(0, 500);
            },
          },
        },
        [],
        doc
      );
      aiCard = el(
        "section",
        { className: "card wizard-ai-card", dataset: { wizardAiSection: "true" } },
        [
          el("h3", { className: "activity-title", text: "Draft with AI (optional)" }, [], doc),
          el(
            "p",
            {
              className: "caption-copy wizard-ai-disclosure",
              text: AI_DRAFT_PRIVACY_DISCLOSURE,
            },
            [],
            doc
          ),
          el(
            "div",
            { className: "field-group" },
            [
              el(
                "label",
                { className: "field-label", for: "wiz-ai-goal-text", text: "Short objective description" },
                [],
                doc
              ),
              aiInput,
            ],
            doc
          ),
          el(
            "button",
            {
              id: "wiz-ai-draft-btn",
              type: "button",
              className: "pill-btn pill-btn--primary",
              text: "Draft with AI",
              disabled: isBusy,
              on: { click: runAiDraft },
            },
            [],
            doc
          ),
        ],
        doc
      );
    }

    return el(
      "div",
      { className: "form-stack", dataset: { wizardStep: "start" } },
      [
        el(
          "div",
          { className: "form-row" },
          [
            el(
              "div",
              { className: "field-group" },
              [
                el("label", { className: "field-label", for: "wiz-bp-weeks", text: "Target weeks (2–104)" }, [], doc),
                weeksInput,
              ],
              doc
            ),
            el(
              "div",
              { className: "field-group" },
              [
                el(
                  "label",
                  { className: "field-label", for: "wiz-bp-days", text: "Available days / week (1–7)" },
                  [],
                  doc
                ),
                daysInput,
              ],
              doc
            ),
          ],
          doc
        ),
        el("div", { className: "wizard-blueprint-grid" }, bpCards, doc),
        aiCard,
        el(
          "div",
          { className: "pill-row" },
          [
            el(
              "button",
              {
                id: "wiz-custom-btn",
                type: "button",
                className: "pill-btn",
                text: "Custom Objective",
                disabled: isBusy,
                on: {
                  click: () => {
                    draft = makeDefaultDraft(localDate);
                    currentStep = 1;
                    render();
                  },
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
    );
  }

  function renderStep1Objective() {
    const titleInput = el(
      "input",
      {
        id: "wiz-goal-title",
        type: "text",
        className: "text-input",
        maxlength: 140,
        required: true,
        placeholder: "e.g., Lose 6 kg or Run Half-Marathon",
        value: draft.title,
        on: { input: (e) => { draft.title = e.target.value; } },
      },
      [],
      doc
    );
    const whyInput = el(
      "input",
      {
        id: "wiz-goal-why",
        type: "text",
        className: "text-input",
        maxlength: 400,
        placeholder: "Why this objective matters to you",
        value: draft.why,
        on: { input: (e) => { draft.why = e.target.value; } },
      },
      [],
      doc
    );
    const identityInput = el(
      "input",
      {
        id: "wiz-goal-identity",
        type: "text",
        className: "text-input",
        maxlength: 160,
        placeholder: "e.g., I am a consistent runner who protects morning energy",
        value: draft.identity_statement,
        on: { input: (e) => { draft.identity_statement = e.target.value; } },
      },
      [],
      doc
    );
    const startInput = el(
      "input",
      {
        id: "wiz-start-date",
        type: "date",
        className: "text-input tabular-nums",
        value: draft.start_date || localDate,
        on: { input: (e) => { draft.start_date = e.target.value; } },
      },
      [],
      doc
    );
    const targetInput = el(
      "input",
      {
        id: "wiz-target-date",
        type: "date",
        className: "text-input tabular-nums",
        value: draft.target_date || shiftIsoDate(localDate, 84),
        on: { input: (e) => { draft.target_date = e.target.value; } },
      },
      [],
      doc
    );
    const catSelect = el(
      "select",
      {
        id: "wiz-category-id",
        className: "select-input",
        value: draft.category_id || "",
        on: { change: (e) => { draft.category_id = e.target.value; } },
      },
      [
        el("option", { value: "", text: "No life area tag (optional)" }, [], doc),
        ...categories.map((c) =>
          el("option", { value: c.category_id, text: c.name }, [], doc)
        ),
      ],
      doc
    );
    const visSelect = el(
      "select",
      {
        id: "wiz-visibility",
        className: "select-input",
        value: draft.visibility === "household" ? "household" : "private",
        on: {
          change: (e) => {
            draft.visibility = e.target.value === "household" ? "household" : "private";
            if (draft.visibility !== "household") {
              draft.share_measurements_with_household = false;
            }
            render();
          },
        },
      },
      [
        el("option", { value: "private", text: "Private (only me)" }, [], doc),
        el("option", { value: "household", text: "Share with Family for accountability" }, [], doc),
      ],
      doc
    );

    const shareMeasurementsRow =
      draft.visibility === "household"
        ? el(
            "div",
            { className: "switch-row" },
            [
              el(
                "label",
                {
                  className: "field-label",
                  for: "wiz-share-measurements",
                  text: "Share metric measurements with household",
                },
                [],
                doc
              ),
              el(
                "input",
                {
                  id: "wiz-share-measurements",
                  type: "checkbox",
                  checked: Boolean(draft.share_measurements_with_household),
                  on: {
                    change: (e) => {
                      draft.share_measurements_with_household = Boolean(e.target.checked);
                    },
                  },
                },
                [],
                doc
              ),
            ],
            doc
          )
        : null;

    return el(
      "div",
      { className: "form-stack", dataset: { wizardStep: "objective" } },
      [
        draft.disclaimer
          ? el("p", { className: "badge-chip badge-chip--warning badge-chip--wrap", text: draft.disclaimer }, [], doc)
          : null,
        el(
          "div",
          { className: "field-group" },
          [el("label", { className: "field-label", for: "wiz-goal-title", text: "Objective title" }, [], doc), titleInput],
          doc
        ),
        el(
          "div",
          { className: "field-group" },
          [el("label", { className: "field-label", for: "wiz-goal-why", text: "Why it matters" }, [], doc), whyInput],
          doc
        ),
        el(
          "div",
          { className: "field-group" },
          [
            el("label", { className: "field-label", for: "wiz-goal-identity", text: "Identity statement (optional)" }, [], doc),
            identityInput,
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
              [el("label", { className: "field-label", for: "wiz-start-date", text: "Start date" }, [], doc), startInput],
              doc
            ),
            el(
              "div",
              { className: "field-group" },
              [el("label", { className: "field-label", for: "wiz-target-date", text: "Target date" }, [], doc), targetInput],
              doc
            ),
          ],
          doc
        ),
        el(
          "div",
          { className: "field-group" },
          [el("label", { className: "field-label", for: "wiz-category-id", text: "Life area (optional)" }, [], doc), catSelect],
          doc
        ),
        el(
          "div",
          { className: "field-group" },
          [el("label", { className: "field-label", for: "wiz-visibility", text: "Accountability privacy" }, [], doc), visSelect],
          doc
        ),
        shareMeasurementsRow,
      ],
      doc
    );
  }

  function renderStep2Metrics() {
    const ratePreviewContainer = el(
      "div",
      { className: "wizard-rate-preview", dataset: { preview: "weekly-rate" } },
      [],
      doc
    );

    const refreshRatePreview = () => {
      clearChildren(ratePreviewContainer);
      const preview = computeWizardWeeklyPreview(draft, existingWeeklyMinutes, weeklyCapacityHours);
      ratePreviewContainer.appendChild(
        el("span", { className: "field-label", text: "Weekly pace sanity preview" }, [], doc)
      );
      for (const item of preview.requiredWeeklyRates) {
        ratePreviewContainer.appendChild(
          el(
            "p",
            {
              className: "caption-copy tabular-nums",
              text: `${item.metricName}: ${item.rateText}`,
            },
            [],
            doc
          )
        );
      }
    };

    const metricCards = draft.metrics.map((m, idx) => {
      const kind = m.measure_kind || "number";
      const nameId = `wiz-m-${idx}-name`;
      const kindId = `wiz-m-${idx}-kind`;
      const unitId = `wiz-m-${idx}-unit`;
      const dirId = `wiz-m-${idx}-dir`;
      const baseId = `wiz-m-${idx}-base`;
      const tgtId = `wiz-m-${idx}-target`;
      const ordId = `wiz-m-${idx}-ordinals`;
      const cumId = `wiz-m-${idx}-cum-field`;

      const isDuration = kind === "duration_sec";
      const baseValueStr = isDuration ? formatDurationSecMmSs(m.baseline) : String(m.baseline ?? 0);
      const tgtValueStr = isDuration ? formatDurationSecMmSs(m.target) : String(m.target ?? 10);

      const baseInput = el(
        "input",
        {
          id: baseId,
          type: isDuration ? "text" : "number",
          step: isDuration ? undefined : "any",
          className: "text-input tabular-nums",
          placeholder: isDuration ? "mm:ss (e.g., 28:00)" : "Baseline",
          value: baseValueStr,
          on: {
            input: (e) => {
              const parsed = isDuration ? parseDurationMmSs(e.target.value) : Number(e.target.value);
              if (parsed !== null && Number.isFinite(parsed)) {
                m.baseline = parsed;
                refreshRatePreview();
              }
            },
          },
        },
        [],
        doc
      );

      const targetInput = el(
        "input",
        {
          id: tgtId,
          type: isDuration ? "text" : "number",
          step: isDuration ? undefined : "any",
          className: "text-input tabular-nums",
          placeholder: isDuration ? "mm:ss (e.g., 24:00)" : "Target",
          value: tgtValueStr,
          on: {
            input: (e) => {
              const parsed = isDuration ? parseDurationMmSs(e.target.value) : Number(e.target.value);
              if (parsed !== null && Number.isFinite(parsed)) {
                m.target = parsed;
                refreshRatePreview();
              }
            },
          },
        },
        [],
        doc
      );

      return el(
        "div",
        { className: "card wizard-subcard", dataset: { metricIndex: String(idx) } },
        [
          el(
            "div",
            { className: "card-header" },
            [
              el("h3", { className: "activity-title", text: `Measure ${idx + 1}` }, [], doc),
              draft.metrics.length > 1
                ? el(
                    "button",
                    {
                      type: "button",
                      className: "pill-btn pill-btn--compact",
                      text: "Remove",
                      on: {
                        click: () => {
                          draft.metrics.splice(idx, 1);
                          render();
                        },
                      },
                    },
                    [],
                    doc
                  )
                : null,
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
                  el("label", { className: "field-label", for: nameId, text: "Measure name" }, [], doc),
                  el(
                    "input",
                    {
                      id: nameId,
                      type: "text",
                      className: "text-input",
                      placeholder: "e.g., Body weight or 5K time",
                      value: m.name || "",
                      on: {
                        input: (e) => {
                          m.name = e.target.value;
                          refreshRatePreview();
                        },
                      },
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
                  el("label", { className: "field-label", for: kindId, text: "Measure type" }, [], doc),
                  el(
                    "select",
                    {
                      id: kindId,
                      className: "select-input",
                      value: kind,
                      on: {
                        change: (e) => {
                          m.measure_kind = e.target.value;
                          if (m.measure_kind === "duration_sec") {
                            m.unit = "sec";
                            if (!m.baseline) m.baseline = 1680;
                            if (!m.target || m.target === 10) m.target = 1440;
                            m.direction = "decrease";
                          } else if (m.measure_kind === "ordinal") {
                            m.unit = "level";
                            m.direction = "increase";
                            m.baseline = 0;
                            m.target = Math.min(2, (m.ordinal_labels?.length || 2) - 1);
                          }
                          render();
                        },
                      },
                    },
                    [
                      el("option", { value: "number", text: "Number (kg, km, score)" }, [], doc),
                      el("option", { value: "duration_sec", text: "Timed duration (mm:ss)" }, [], doc),
                      el("option", { value: "ordinal", text: "Ordered levels (e.g., A1–C2)" }, [], doc),
                      el("option", { value: "milestone", text: "Milestone count" }, [], doc),
                      el("option", { value: "cumulative", text: "Cumulative from habits" }, [], doc),
                    ],
                    doc
                  ),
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
                  el("label", { className: "field-label", for: unitId, text: "Unit" }, [], doc),
                  el(
                    "input",
                    {
                      id: unitId,
                      type: "text",
                      className: "text-input",
                      value: m.unit || "",
                      on: {
                        input: (e) => {
                          m.unit = e.target.value;
                          refreshRatePreview();
                        },
                      },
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
                  el("label", { className: "field-label", for: dirId, text: "Direction" }, [], doc),
                  el(
                    "select",
                    {
                      id: dirId,
                      className: "select-input",
                      value: m.direction || "increase",
                      on: {
                        change: (e) => {
                          m.direction = e.target.value;
                          refreshRatePreview();
                        },
                      },
                    },
                    [
                      el("option", { value: "increase", text: "Increase toward target" }, [], doc),
                      el("option", { value: "decrease", text: "Decrease toward target" }, [], doc),
                    ],
                    doc
                  ),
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
                      for: baseId,
                      text: isDuration ? "Baseline (mm:ss)" : "Baseline",
                    },
                    [],
                    doc
                  ),
                  baseInput,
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
                      for: tgtId,
                      text: isDuration ? "Target (mm:ss)" : "Target",
                    },
                    [],
                    doc
                  ),
                  targetInput,
                ],
                doc
              ),
            ],
            doc
          ),
          kind === "ordinal"
            ? el(
                "div",
                { className: "field-group" },
                [
                  el(
                    "label",
                    { className: "field-label", for: ordId, text: "Ordinal level labels (comma-separated)" },
                    [],
                    doc
                  ),
                  el(
                    "input",
                    {
                      id: ordId,
                      type: "text",
                      className: "text-input",
                      value: (Array.isArray(m.ordinal_labels) ? m.ordinal_labels : []).join(", "),
                      on: {
                        input: (e) => {
                          m.ordinal_labels = String(e.target.value || "")
                            .split(",")
                            .map((s) => s.trim())
                            .filter(Boolean);
                        },
                      },
                    },
                    [],
                    doc
                  ),
                ],
                doc
              )
            : null,
          kind === "cumulative"
            ? el(
                "div",
                { className: "field-group" },
                [
                  el(
                    "label",
                    { className: "field-label", for: cumId, text: "Cumulative rollup field" },
                    [],
                    doc
                  ),
                  el(
                    "select",
                    {
                      id: cumId,
                      className: "select-input",
                      value: m.cumulative_source_field || "minutes",
                      on: {
                        change: (e) => {
                          m.cumulative_source_field = e.target.value;
                        },
                      },
                    },
                    [
                      el("option", { value: "minutes", text: "Minutes logged" }, [], doc),
                      el("option", { value: "hours", text: "Hours logged" }, [], doc),
                      el("option", { value: "count", text: "Count total" }, [], doc),
                      el("option", { value: "sessions", text: "Completed sessions" }, [], doc),
                    ],
                    doc
                  ),
                ],
                doc
              )
            : null,
        ],
        doc
      );
    });

    refreshRatePreview();

    return el(
      "div",
      { className: "form-stack", dataset: { wizardStep: "metrics" } },
      [
        ...metricCards,
        draft.metrics.length < 5
          ? el(
              "button",
              {
                id: "wiz-add-metric-btn",
                type: "button",
                className: "pill-btn pill-btn--compact",
                text: "+ Add measure (max 5)",
                on: {
                  click: () => {
                    draft.metrics.push({
                      name: "",
                      unit: "units",
                      measure_kind: "number",
                      direction: "increase",
                      baseline: 0,
                      target: 10,
                      cadence: "weekly",
                      ordinal_labels: ["A1", "A2", "B1", "B2"],
                      cumulative_source_field: "minutes",
                    });
                    render();
                  },
                },
              },
              [],
              doc
            )
          : null,
        ratePreviewContainer,
      ],
      doc
    );
  }

  function renderStep3Cadence() {
    const cadenceSelect = el(
      "select",
      {
        id: "wiz-checkpoint-cadence",
        className: "select-input",
        value: draft.checkpoint_cadence || "weekly",
        on: {
          change: (e) => {
            draft.checkpoint_cadence = e.target.value;
            if (draft.checkpoint_cadence === "weekly") draft.checkpoint_interval_days = 7;
            else if (draft.checkpoint_cadence === "every_two_weeks") draft.checkpoint_interval_days = 14;
            else if (draft.checkpoint_cadence === "monthly") draft.checkpoint_interval_days = 30;
            render();
          },
        },
      },
      [
        el("option", { value: "weekly", text: "Weekly" }, [], doc),
        el("option", { value: "every_two_weeks", text: "Every two weeks" }, [], doc),
        el("option", { value: "monthly", text: "Monthly" }, [], doc),
        el("option", { value: "custom_days", text: "Custom interval (days)" }, [], doc),
      ],
      doc
    );

    const weekdaySelect = el(
      "select",
      {
        id: "wiz-checkpoint-weekday",
        className: "select-input",
        value: String(draft.checkpoint_weekday ?? 6),
        on: {
          change: (e) => {
            draft.checkpoint_weekday = Number(e.target.value);
          },
        },
      },
      WEEKDAY_SHORT_LABELS.map((lbl, idx) =>
        el("option", { value: String(idx), text: lbl }, [], doc)
      ),
      doc
    );

    const lagInput = el(
      "input",
      {
        id: "wiz-expected-lag-days",
        type: "number",
        min: 0,
        max: 180,
        className: "text-input tabular-nums",
        value: draft.expected_lag_days ?? 14,
        on: {
          input: (e) => {
            const v = Number(e.target.value);
            if (Number.isFinite(v) && v >= 0 && v <= 180) draft.expected_lag_days = Math.round(v);
          },
        },
      },
      [],
      doc
    );

    return el(
      "div",
      { className: "form-stack", dataset: { wizardStep: "cadence" } },
      [
        el(
          "div",
          { className: "field-group" },
          [
            el("label", { className: "field-label", for: "wiz-checkpoint-cadence", text: "Check-in cadence" }, [], doc),
            cadenceSelect,
          ],
          doc
        ),
        draft.checkpoint_cadence === "custom_days"
          ? el(
              "div",
              { className: "field-group" },
              [
                el(
                  "label",
                  { className: "field-label", for: "wiz-checkpoint-interval", text: "Custom interval (days, 1–90)" },
                  [],
                  doc
                ),
                el(
                  "input",
                  {
                    id: "wiz-checkpoint-interval",
                    type: "number",
                    min: 1,
                    max: 90,
                    className: "text-input tabular-nums",
                    value: draft.checkpoint_interval_days ?? 10,
                    on: {
                      input: (e) => {
                        const v = Number(e.target.value);
                        if (Number.isFinite(v) && v >= 1 && v <= 90) draft.checkpoint_interval_days = Math.round(v);
                      },
                    },
                  },
                  [],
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
            el("label", { className: "field-label", for: "wiz-checkpoint-weekday", text: "Preferred check-in day" }, [], doc),
            weekdaySelect,
          ],
          doc
        ),
        el(
          "div",
          { className: "field-group" },
          [
            el("label", { className: "field-label", for: "wiz-expected-lag-days", text: "Expected result lag (days)" }, [], doc),
            lagInput,
          ],
          doc
        ),
      ],
      doc
    );
  }

  function renderStep4Plan() {
    const primaryMetricName = draft.metrics[0]?.name || "Primary measure";

    const phaseRows = draft.phases.map((p, idx) => {
      const titleId = `wiz-p-${idx}-title`;
      const startId = `wiz-p-${idx}-start`;
      const endId = `wiz-p-${idx}-end`;
      const mtId = `wiz-p-${idx}-mtarget`;
      const existingTarget = Array.isArray(p.metric_targets) && p.metric_targets[0]
        ? p.metric_targets[0].target_value
        : "";
      return el(
        "div",
        { className: "card wizard-subcard", dataset: { phaseIndex: String(idx) } },
        [
          el(
            "div",
            { className: "card-header" },
            [
              el("h4", { className: "activity-title", text: `Phase ${idx + 1}` }, [], doc),
              el(
                "button",
                {
                  type: "button",
                  className: "pill-btn pill-btn--compact",
                  text: "Remove phase",
                  on: {
                    click: () => {
                      draft.phases.splice(idx, 1);
                      render();
                    },
                  },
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
              el("label", { className: "field-label", for: titleId, text: "Phase title" }, [], doc),
              el(
                "input",
                {
                  id: titleId,
                  type: "text",
                  className: "text-input",
                  value: p.title || "",
                  on: { input: (e) => { p.title = e.target.value; } },
                },
                [],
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
                  el("label", { className: "field-label", for: startId, text: "Phase start" }, [], doc),
                  el(
                    "input",
                    {
                      id: startId,
                      type: "date",
                      className: "text-input tabular-nums",
                      value: p.start_date || draft.start_date,
                      on: { input: (e) => { p.start_date = e.target.value; } },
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
                  el("label", { className: "field-label", for: endId, text: "Phase end" }, [], doc),
                  el(
                    "input",
                    {
                      id: endId,
                      type: "date",
                      className: "text-input tabular-nums",
                      value: p.end_date || draft.target_date,
                      on: { input: (e) => { p.end_date = e.target.value; } },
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
          el(
            "div",
            { className: "field-group" },
            [
              el("label", { className: "field-label", for: mtId, text: `End-of-phase target (${primaryMetricName})` }, [], doc),
              el(
                "input",
                {
                  id: mtId,
                  type: "number",
                  step: "any",
                  className: "text-input tabular-nums",
                  placeholder: "Optional sub-target",
                  value: existingTarget === "" ? "" : String(existingTarget),
                  on: {
                    input: (e) => {
                      const raw = String(e.target.value || "").trim();
                      if (!raw) {
                        p.metric_targets = [];
                        return;
                      }
                      const num = Number(raw);
                      if (Number.isFinite(num)) {
                        p.metric_targets = [{ metric_name: primaryMetricName, target_value: num }];
                      }
                    },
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
      );
    });

    const habitRows = draft.habits.map((h, idx) => {
      const titleId = `wiz-h-${idx}-title`;
      const kindId = `wiz-h-${idx}-kind`;
      const modeId = `wiz-h-${idx}-mode`;
      const targetId = `wiz-h-${idx}-target`;
      const freqId = `wiz-h-${idx}-freq`;
      const mode = h.schedule_mode || "fixed_days";
      const daysSet = new Set(Array.isArray(h.schedule_days) ? h.schedule_days : [0, 1, 2, 3, 4, 5, 6]);

      return el(
        "div",
        { className: "card wizard-subcard", dataset: { habitIndex: String(idx) } },
        [
          el(
            "div",
            { className: "card-header" },
            [
              el("h4", { className: "activity-title", text: `Habit ${idx + 1}` }, [], doc),
              el(
                "button",
                {
                  type: "button",
                  className: "pill-btn pill-btn--compact",
                  text: "Remove habit",
                  on: {
                    click: () => {
                      draft.habits.splice(idx, 1);
                      render();
                    },
                  },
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
              el("label", { className: "field-label", for: titleId, text: "Habit title" }, [], doc),
              el(
                "input",
                {
                  id: titleId,
                  type: "text",
                  className: "text-input",
                  placeholder: "e.g., Strength session or 30m Spanish study",
                  value: h.title || "",
                  on: { input: (e) => { h.title = e.target.value; } },
                },
                [],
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
                  el("label", { className: "field-label", for: kindId, text: "Habit kind" }, [], doc),
                  el(
                    "select",
                    {
                      id: kindId,
                      className: "select-input",
                      value: h.kind || "duration",
                      on: {
                        change: (e) => {
                          h.kind = e.target.value;
                          render();
                        },
                      },
                    },
                    [
                      el("option", { value: "duration", text: "Duration (min)" }, [], doc),
                      el("option", { value: "count", text: "Count" }, [], doc),
                      el("option", { value: "yes_no", text: "Yes / No check" }, [], doc),
                      el("option", { value: "avoid", text: "Avoid" }, [], doc),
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
                  el("label", { className: "field-label", for: targetId, text: "Session target" }, [], doc),
                  el(
                    "input",
                    {
                      id: targetId,
                      type: "number",
                      min: 1,
                      max: 600,
                      className: "text-input tabular-nums",
                      value: h.daily_target ?? 30,
                      on: {
                        input: (e) => {
                          const v = Number(e.target.value);
                          if (Number.isFinite(v) && v >= 1) h.daily_target = Math.round(v);
                        },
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
          el(
            "div",
            { className: "form-row" },
            [
              el(
                "div",
                { className: "field-group" },
                [
                  el("label", { className: "field-label", for: modeId, text: "Schedule mode" }, [], doc),
                  el(
                    "select",
                    {
                      id: modeId,
                      className: "select-input",
                      value: mode,
                      on: {
                        change: (e) => {
                          h.schedule_mode = e.target.value;
                          if (h.schedule_mode === "times_per_week" && !h.frequency_target) h.frequency_target = 3;
                          if (h.schedule_mode === "every_n_days" && (!h.frequency_target || h.frequency_target < 2)) {
                            h.frequency_target = 2;
                          }
                          if (h.schedule_mode === "times_per_month" && !h.frequency_target) h.frequency_target = 8;
                          render();
                        },
                      },
                    },
                    [
                      el("option", { value: "fixed_days", text: "Fixed weekdays" }, [], doc),
                      el("option", { value: "times_per_week", text: "Times per week" }, [], doc),
                      el("option", { value: "every_n_days", text: "Every N days" }, [], doc),
                      el("option", { value: "times_per_month", text: "Times per month" }, [], doc),
                    ],
                    doc
                  ),
                ],
                doc
              ),
              mode !== "fixed_days"
                ? el(
                    "div",
                    { className: "field-group" },
                    [
                      el(
                        "label",
                        {
                          className: "field-label",
                          for: freqId,
                          text:
                            mode === "times_per_week"
                              ? "Sessions / week (1–7)"
                              : mode === "every_n_days"
                                ? "Every N days (2–30)"
                                : "Sessions / month (1–31)",
                        },
                        [],
                        doc
                      ),
                      el(
                        "input",
                        {
                          id: freqId,
                          type: "number",
                          min: mode === "every_n_days" ? 2 : 1,
                          max: mode === "times_per_week" ? 7 : mode === "every_n_days" ? 30 : 31,
                          className: "text-input tabular-nums",
                          value: h.frequency_target ?? (mode === "every_n_days" ? 2 : 3),
                          on: {
                            input: (e) => {
                              const v = Number(e.target.value);
                              if (Number.isFinite(v) && v >= 1) h.frequency_target = Math.round(v);
                            },
                          },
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
          ),
          mode === "fixed_days"
            ? el(
                "div",
                { className: "pill-row" },
                WEEKDAY_SHORT_LABELS.map((lbl, wdIdx) =>
                  el(
                    "button",
                    {
                      type: "button",
                      role: "switch",
                      className: daysSet.has(wdIdx)
                        ? "pill-btn pill-btn--compact is-active"
                        : "pill-btn pill-btn--compact",
                      text: lbl,
                      attrs: { "aria-checked": daysSet.has(wdIdx) ? "true" : "false" },
                      on: {
                        click: () => {
                          if (daysSet.has(wdIdx) && daysSet.size > 1) {
                            daysSet.delete(wdIdx);
                          } else {
                            daysSet.add(wdIdx);
                          }
                          h.schedule_days = Array.from(daysSet).sort((a, b) => a - b);
                          render();
                        },
                      },
                    },
                    [],
                    doc
                  )
                ),
                doc
              )
            : null,
        ],
        doc
      );
    });

    const taskRows = draft.tasks.map((t, idx) => {
      const titleId = `wiz-t-${idx}-title`;
      const dueId = `wiz-t-${idx}-due`;
      const minId = `wiz-t-${idx}-min`;
      const phaseId = `wiz-t-${idx}-phase`;
      return el(
        "div",
        { className: "card wizard-subcard", dataset: { taskIndex: String(idx) } },
        [
          el(
            "div",
            { className: "card-header" },
            [
              el("h4", { className: "activity-title", text: `Milestone task ${idx + 1}` }, [], doc),
              el(
                "button",
                {
                  type: "button",
                  className: "pill-btn pill-btn--compact",
                  text: "Remove task",
                  on: {
                    click: () => {
                      draft.tasks.splice(idx, 1);
                      render();
                    },
                  },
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
              el("label", { className: "field-label", for: titleId, text: "Task title" }, [], doc),
              el(
                "input",
                {
                  id: titleId,
                  type: "text",
                  className: "text-input",
                  value: t.title || "",
                  on: { input: (e) => { t.title = e.target.value; } },
                },
                [],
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
                  el("label", { className: "field-label", for: dueId, text: "Due date" }, [], doc),
                  el(
                    "input",
                    {
                      id: dueId,
                      type: "date",
                      className: "text-input tabular-nums",
                      value: t.due_date || draft.start_date,
                      on: { input: (e) => { t.due_date = e.target.value; } },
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
                  el("label", { className: "field-label", for: minId, text: "Est. minutes" }, [], doc),
                  el(
                    "input",
                    {
                      id: minId,
                      type: "number",
                      min: 5,
                      max: 480,
                      className: "text-input tabular-nums",
                      value: t.estimated_minutes ?? 30,
                      on: {
                        input: (e) => {
                          const v = Number(e.target.value);
                          if (Number.isFinite(v) && v >= 1) t.estimated_minutes = Math.round(v);
                        },
                      },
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
                  el("label", { className: "field-label", for: phaseId, text: "Phase label" }, [], doc),
                  el(
                    "input",
                    {
                      id: phaseId,
                      type: "text",
                      className: "text-input",
                      placeholder: "Optional stage",
                      value: t.phase_label || "",
                      on: { input: (e) => { t.phase_label = e.target.value; } },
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
        ],
        doc
      );
    });

    return el(
      "div",
      { className: "form-stack", dataset: { wizardStep: "plan" } },
      [
        el("h3", { className: "activity-title", text: `Phases (${draft.phases.length}/8)` }, [], doc),
        ...phaseRows,
        draft.phases.length < 8
          ? el(
              "button",
              {
                id: "wiz-add-phase-btn",
                type: "button",
                className: "pill-btn pill-btn--compact",
                text: "+ Add phase",
                on: {
                  click: () => {
                    const prevEnd =
                      draft.phases.length > 0
                        ? shiftIsoDate(draft.phases[draft.phases.length - 1].end_date, 1)
                        : draft.start_date;
                    draft.phases.push({
                      title: `Phase ${draft.phases.length + 1}`,
                      start_date: prevEnd,
                      end_date: draft.target_date,
                      sort_order: draft.phases.length,
                      metric_targets: [],
                      habit_overrides: [],
                    });
                    render();
                  },
                },
              },
              [],
              doc
            )
          : null,
        el("h3", { className: "activity-title", text: `Recurring habits (${draft.habits.length}/12)` }, [], doc),
        ...habitRows,
        draft.habits.length < 12
          ? el(
              "button",
              {
                id: "wiz-add-habit-btn",
                type: "button",
                className: "pill-btn pill-btn--compact",
                text: "+ Add habit",
                on: {
                  click: () => {
                    draft.habits.push({
                      title: "",
                      kind: "duration",
                      daily_target: 30,
                      schedule_mode: "times_per_week",
                      frequency_target: 3,
                      schedule_days: [0, 2, 4],
                      quick_increments: [15, 30, 60],
                      minimum_version: "",
                      cue_time: "",
                      cue_location: "",
                      stack_after_text: "",
                      friction_plan: "",
                      if_then_plans: [],
                      scales_with_availability: true,
                    });
                    render();
                  },
                },
              },
              [],
              doc
            )
          : null,
        el("h3", { className: "activity-title", text: `Milestone tasks (${draft.tasks.length}/15)` }, [], doc),
        ...taskRows,
        draft.tasks.length < 15
          ? el(
              "button",
              {
                id: "wiz-add-task-btn",
                type: "button",
                className: "pill-btn pill-btn--compact",
                text: "+ Add milestone task",
                on: {
                  click: () => {
                    draft.tasks.push({
                      title: "",
                      due_date: shiftIsoDate(draft.start_date, 7),
                      estimated_minutes: 30,
                      phase_label: draft.phases[0]?.title || "",
                      is_hard_task: false,
                    });
                    render();
                  },
                },
              },
              [],
              doc
            )
          : null,
      ],
      doc
    );
  }

  function renderStep5Safeguards() {
    const preview = computeWizardWeeklyPreview(draft, existingWeeklyMinutes, weeklyCapacityHours);
    const capText = formatWeeklyCapacityRatio(preview.totalHours, preview.capacityHours);

    const safeguardCards = draft.habits.map((h, hIdx) => {
      const minId = `wiz-sg-${hIdx}-min`;
      const cueTimeId = `wiz-sg-${hIdx}-time`;
      const cueLocId = `wiz-sg-${hIdx}-loc`;
      const stackId = `wiz-sg-${hIdx}-stack`;
      const ifThenPlans = Array.isArray(h.if_then_plans) ? h.if_then_plans : (h.if_then_plans = []);

      return el(
        "div",
        { className: "card wizard-subcard", dataset: { safeguardHabit: String(hIdx) } },
        [
          el("h4", { className: "activity-title", text: h.title || `Habit ${hIdx + 1}` }, [], doc),
          h.kind !== "avoid"
            ? el(
                "div",
                { className: "field-group" },
                [
                  el("label", { className: "field-label", for: minId, text: "2-min bad-day starter" }, [], doc),
                  el(
                    "input",
                    {
                      id: minId,
                      type: "text",
                      className: "text-input",
                      maxlength: 160,
                      placeholder: "e.g., Put on shoes and walk 2 minutes",
                      value: h.minimum_version || "",
                      on: { input: (e) => { h.minimum_version = e.target.value; } },
                    },
                    [],
                    doc
                  ),
                ],
                doc
              )
            : null,
          h.kind !== "avoid"
            ? el(
                "div",
                { className: "form-row" },
                [
                  el(
                    "div",
                    { className: "field-group" },
                    [
                      el("label", { className: "field-label", for: cueTimeId, text: "Cue time" }, [], doc),
                      el(
                        "input",
                        {
                          id: cueTimeId,
                          type: "time",
                          className: "text-input tabular-nums",
                          value: h.cue_time || "",
                          on: { input: (e) => { h.cue_time = e.target.value; } },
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
                      el("label", { className: "field-label", for: cueLocId, text: "Cue location" }, [], doc),
                      el(
                        "input",
                        {
                          id: cueLocId,
                          type: "text",
                          className: "text-input",
                          maxlength: 80,
                          value: h.cue_location || "",
                          on: { input: (e) => { h.cue_location = e.target.value; } },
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
            : null,
          h.kind !== "avoid"
            ? el(
                "div",
                { className: "field-group" },
                [
                  el("label", { className: "field-label", for: stackId, text: "Routine anchor" }, [], doc),
                  el(
                    "input",
                    {
                      id: stackId,
                      type: "text",
                      className: "text-input",
                      maxlength: 100,
                      placeholder: "After morning coffee",
                      value: h.stack_after_text || "",
                      on: { input: (e) => { h.stack_after_text = e.target.value; } },
                    },
                    [],
                    doc
                  ),
                ],
                doc
              )
            : null,
          el("span", { className: "field-label", text: `If-Then obstacle plans (${ifThenPlans.length}/3)` }, [], doc),
          ...ifThenPlans.map((plan, pIdx) => {
            const trigId = `wiz-it-${hIdx}-${pIdx}-trig`;
            const actId = `wiz-it-${hIdx}-${pIdx}-act`;
            return el(
              "div",
              { className: "form-row" },
              [
                el(
                  "div",
                  { className: "field-group" },
                  [
                    el("label", { className: "field-label", for: trigId, text: "If (obstacle)" }, [], doc),
                    el(
                      "input",
                      {
                        id: trigId,
                        type: "text",
                        className: "text-input",
                        maxlength: 120,
                        placeholder: "If work runs past 6pm",
                        value: plan.trigger || "",
                        on: { input: (e) => { plan.trigger = e.target.value; } },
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
                    el("label", { className: "field-label", for: actId, text: "Then (backup action)" }, [], doc),
                    el(
                      "input",
                      {
                        id: actId,
                        type: "text",
                        className: "text-input",
                        maxlength: 160,
                        placeholder: "Then do a 10-minute home circuit",
                        value: plan.action || "",
                        on: { input: (e) => { plan.action = e.target.value; } },
                      },
                      [],
                      doc
                    ),
                  ],
                  doc
                ),
                el(
                  "button",
                  {
                    type: "button",
                    className: "pill-btn pill-btn--compact",
                    text: "Remove",
                    on: {
                      click: () => {
                        ifThenPlans.splice(pIdx, 1);
                        render();
                      },
                    },
                  },
                  [],
                  doc
                ),
              ],
              doc
            );
          }),
          ifThenPlans.length < 3
            ? el(
                "button",
                {
                  type: "button",
                  className: "pill-btn pill-btn--compact",
                  text: "+ Add If-Then plan",
                  dataset: { addIfThen: String(hIdx) },
                  on: {
                    click: () => {
                      ifThenPlans.push({ trigger: "", action: "" });
                      render();
                    },
                  },
                },
                [],
                doc
              )
            : null,
        ],
        doc
      );
    });

    const capacityBar = el(
      "section",
      {
        className: preview.overCapacity
          ? "card wizard-capacity-card wizard-capacity-card--over"
          : "card wizard-capacity-card",
        dataset: { preview: "weekly-capacity", overCapacity: preview.overCapacity ? "true" : "false" },
      },
      [
        el(
          "div",
          { className: "card-header" },
          [
            el("h3", { className: "activity-title", text: "Weekly commitment check" }, [], doc),
            el(
              "span",
              {
                className: preview.overCapacity
                  ? "badge-chip badge-chip--warning tabular-nums"
                  : "badge-chip badge-chip--success tabular-nums",
                text: capText,
              },
              [],
              doc
            ),
          ],
          doc
        ),
        el(
          "p",
          {
            className: "muted-copy tabular-nums",
            text: `Existing ${preview.existingHours.toFixed(1)} h + New ${preview.newHours.toFixed(1)} h = ${preview.totalHours.toFixed(1)} h/wk`,
          },
          [],
          doc
        ),
        preview.overCapacity
          ? el(
              "p",
              {
                className: "badge-chip badge-chip--warning badge-chip--wrap wizard-capacity-warning",
                role: "status",
                text: `Exceeds your ${preview.capacityHours.toFixed(1)} h/wk capacity by ${preview.overByHours.toFixed(1)} h — non-blocking warning. Trim sessions or save anyway.`,
              },
              [],
              doc
            )
          : null,
      ],
      doc
    );

    return el(
      "div",
      { className: "form-stack", dataset: { wizardStep: "safeguards" } },
      [
        draft.scaling_notes.length > 0
          ? el(
              "div",
              { className: "card wizard-subcard" },
              [
                el("h3", { className: "activity-title", text: "Blueprint scaling notes" }, [], doc),
                el(
                  "ul",
                  {},
                  draft.scaling_notes.map((n) => el("li", { className: "caption-copy", text: n }, [], doc)),
                  doc
                ),
              ],
              doc
            )
          : null,
        safeguardCards.length > 0
          ? el("div", { className: "form-stack" }, safeguardCards, doc)
          : el(
              "p",
              {
                className: "muted-copy",
                text: "No recurring habits added yet. You can go back to Step 4 or save your objective now.",
              },
              [],
              doc
            ),
        capacityBar,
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
          dataset: { stepNav: sp.id },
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
    if (currentStep === 0) stepBody = renderStartStep();
    else if (currentStep === 1) stepBody = renderStep1Objective();
    else if (currentStep === 2) stepBody = renderStep2Metrics();
    else if (currentStep === 3) stepBody = renderStep3Cadence();
    else if (currentStep === 4) stepBody = renderStep4Plan();
    else stepBody = renderStep5Safeguards();

    const footerActions = [];
    if (currentStep > 0) {
      footerActions.push(
        el(
          "button",
          {
            id: "wiz-back-btn",
            type: "button",
            className: "pill-btn",
            text: "Back",
            disabled: isBusy,
            on: {
              click: () => {
                currentStep = Math.max(0, currentStep - 1);
                render();
              },
            },
          },
          [],
          doc
        )
      );
    }
    if (currentStep > 0 && currentStep < 5) {
      footerActions.push(
        el(
          "button",
          {
            id: "wiz-next-btn",
            type: "button",
            className: "pill-btn pill-btn--primary",
            text: "Next",
            disabled: isBusy,
            on: {
              click: () => {
                currentStep = Math.min(5, currentStep + 1);
                render();
              },
            },
          },
          [],
          doc
        )
      );
    }
    if (currentStep === 5) {
      footerActions.push(
        el(
          "button",
          {
            id: "wiz-commit-btn",
            type: "button",
            className: "pill-btn pill-btn--primary",
            text: "Create Objective Plan",
            disabled: isBusy,
            on: { click: commitPlan },
          },
          [],
          doc
        )
      );
    }

    dialog.appendChild(
      el(
        "div",
        { className: "form-stack wizard-modal", dataset: { modalKind: "objective-wizard" } },
        [
          el(
            "div",
            { className: "sheet-header" },
            [
              el("h2", { id: "action-modal-title", className: "card-title", text: "Objective Architect" }, [], doc),
              el(
                "button",
                {
                  id: "wiz-close-btn",
                  type: "button",
                  className: "icon-pill-btn",
                  text: "Close",
                  ariaLabel: "Close Objective Architect",
                  on: { click: closeWizard },
                },
                [],
                doc
              ),
            ],
            doc
          ),
          el("div", { className: "pill-row wizard-step-bar" }, stepPills, doc),
          renderStatusBanner(),
          stepBody,
          footerActions.length > 0 ? el("div", { className: "pill-row wizard-footer" }, footerActions, doc) : null,
        ],
        doc
      )
    );
  }

  render();
  showDialogSafely(dialog);

  if (options.initialBlueprintId) {
    applyBlueprint(options.initialBlueprintId);
  }

  return {
    close: closeWizard,
    getDraft: () => buildCommitPayload(draft),
    goToStep: (n) => {
      currentStep = Math.max(0, Math.min(5, Number(n) || 0));
      render();
    },
  };
}
