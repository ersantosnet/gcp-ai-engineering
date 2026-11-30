/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Pure Formatting, Tick-Free Timestamp Timer Math, Measure Formatters & Numeric-Invariant 3-Tone Copy */

export const HARD_TIMER_TARGET_SECONDS = 600;
export const VALID_TONES = ["supportive", "balanced", "direct"];
export const WEEKDAY_SHORT_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
export const CHECK_HABIT_WEIGHT_MINUTES = 15;

export const VALID_VERDICTS = [
  "achieved",
  "getting_started",
  "working_on_track",
  "working_behind_pace",
  "plateau_early",
  "plan_adjustment_needed",
  "ahead_despite_gaps",
  "execution_gap",
];

export const VALID_URGENCY_STATES = [
  "met_window",
  "urgent_must_do_today",
  "behind_window",
  "flexible_open",
  "due_today",
  "not_due",
];

export const POSTPONE_REASONS = [
  { code: "avoiding_discomfort", label: "Avoiding discomfort" },
  { code: "distracted", label: "Distracted" },
  { code: "underestimated_time", label: "Underestimated time" },
  { code: "low_energy", label: "Low energy" },
  { code: "real_emergency", label: "Real emergency" },
];

const REASON_LABEL_MAP = new Map(POSTPONE_REASONS.map((r) => [r.code, r.label]));

function normalizeTone(tone) {
  return VALID_TONES.includes(tone) ? tone : "balanced";
}

function safeNonNegNumber(value, fallback = 0) {
  const num = Number(value);
  if (!Number.isFinite(num) || num < 0) {
    return fallback;
  }
  return num;
}

function formatCleanNumber(value) {
  const num = Number(value);
  if (!Number.isFinite(num)) {
    return "0";
  }
  if (Math.abs(num - Math.round(num)) < 1e-6) {
    return String(Math.round(num));
  }
  return String(Math.round(num * 100) / 100);
}

export function elapsedSeconds(startedAtIso, nowMs = Date.now()) {
  if (!startedAtIso || typeof startedAtIso !== "string") {
    return 0;
  }
  const startMs = Date.parse(startedAtIso);
  if (!Number.isFinite(startMs) || !Number.isFinite(nowMs)) {
    return 0;
  }
  return Math.max(0, Math.floor((nowMs - startMs) / 1000));
}

export const computeElapsedSeconds = elapsedSeconds;

function normalizeTimerTargetSeconds(targetSeconds) {
  const num = typeof targetSeconds === "number" ? targetSeconds : Number(targetSeconds);
  if (!Number.isFinite(num) || num <= 0 || targetSeconds === null || targetSeconds === "") {
    return HARD_TIMER_TARGET_SECONDS;
  }
  return Math.max(1, Math.floor(num));
}

export function remainingTimerSeconds(
  startedAtIso,
  nowMs = Date.now(),
  targetSeconds = HARD_TIMER_TARGET_SECONDS
) {
  const safeTarget = normalizeTimerTargetSeconds(targetSeconds);
  return Math.max(0, safeTarget - elapsedSeconds(startedAtIso, nowMs));
}

export function isHardTimerComplete(
  startedAtIso,
  nowMs = Date.now(),
  targetSeconds = HARD_TIMER_TARGET_SECONDS
) {
  const safeTarget = normalizeTimerTargetSeconds(targetSeconds);
  if (!startedAtIso || typeof startedAtIso !== "string") {
    return false;
  }
  const startMs = Date.parse(startedAtIso);
  if (!Number.isFinite(startMs) || !Number.isFinite(nowMs)) {
    return false;
  }
  return elapsedSeconds(startedAtIso, nowMs) >= safeTarget;
}

export function formatTimerMmSs(seconds) {
  const total = Math.floor(safeNonNegNumber(seconds, 0));
  const mins = Math.floor(total / 60);
  const secs = total % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function formatDurationSecMmSs(seconds) {
  if (seconds === null || seconds === undefined || seconds === "") {
    return "0:00";
  }
  const num = Number(seconds);
  if (!Number.isFinite(num) || num < 0) {
    return "0:00";
  }
  const total = Math.round(num);
  const mins = Math.floor(total / 60);
  const secs = total % 60;
  return `${mins}:${String(secs).padStart(2, "0")}`;
}

export function parseDurationMmSs(text) {
  if (typeof text === "number") {
    return Number.isFinite(text) && text >= 0 ? Math.round(text) : null;
  }
  if (typeof text !== "string") {
    return null;
  }
  const trimmed = text.trim();
  if (!trimmed) {
    return null;
  }
  const match = /^(\d{1,4}):([0-5]\d)$/.exec(trimmed);
  if (!match) {
    return null;
  }
  const mins = Number.parseInt(match[1], 10);
  const secs = Number.parseInt(match[2], 10);
  if (!Number.isFinite(mins) || !Number.isFinite(secs)) {
    return null;
  }
  return mins * 60 + secs;
}

export function formatOrdinalValue(value, ordinalLabels = []) {
  if (value === null || value === undefined || value === "") {
    return "—";
  }
  const num = Number(value);
  if (!Number.isFinite(num)) {
    return "—";
  }
  const labels = Array.isArray(ordinalLabels) ? ordinalLabels : [];
  const idx = Math.round(num);
  if (labels.length > 0 && idx >= 0 && idx < labels.length) {
    const label = String(labels[idx] ?? "").trim();
    if (label) {
      return label;
    }
  }
  return formatCleanNumber(num);
}

export function formatMetricValue(value, metric = {}) {
  if (value === null || value === undefined || value === "") {
    return "—";
  }
  const num = Number(value);
  if (!Number.isFinite(num)) {
    return "—";
  }
  const kind = metric?.measure_kind || "number";
  if (kind === "duration_sec") {
    return formatDurationSecMmSs(num);
  }
  if (kind === "ordinal") {
    return formatOrdinalValue(num, metric?.ordinal_labels || []);
  }
  const unit = typeof metric?.unit === "string" && metric.unit.trim() ? ` ${metric.unit.trim()}` : "";
  if (kind === "milestone") {
    return `${Math.round(num)}${unit}`;
  }
  if (kind === "cumulative") {
    const rounded = Math.abs(num - Math.round(num)) < 1e-6 ? String(Math.round(num)) : (Math.round(num * 10) / 10).toFixed(1);
    return `${rounded}${unit}`;
  }
  return `${formatCleanNumber(num)}${unit}`;
}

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

export function formatMinutes(minutes) {
  const m = Math.round(safeNonNegNumber(minutes, 0));
  if (m < 60) {
    return `${m} min`;
  }
  const h = Math.floor(m / 60);
  const rem = m % 60;
  return `${h}h ${rem}m`;
}

export function formatMinutesShort(minutes) {
  const m = Math.round(safeNonNegNumber(minutes, 0));
  return `${m} min`;
}

export function formatHoursAgainstTarget(loggedMin, targetMin) {
  const loggedHours = (safeNonNegNumber(loggedMin, 0) / 60).toFixed(1);
  const targetHours = (safeNonNegNumber(targetMin, 0) / 60).toFixed(1);
  return `${loggedHours} h / ${targetHours} h`;
}

export const formatHoursPair = formatHoursAgainstTarget;

export function formatWeeklyCapacityRatio(plannedHours, capacityHours = null) {
  const planned = safeNonNegNumber(plannedHours, 0).toFixed(1);
  const capNum = capacityHours === null || capacityHours === undefined || capacityHours === ""
    ? null
    : Number(capacityHours);
  if (capNum !== null && Number.isFinite(capNum) && capNum > 0) {
    return `${planned} h / ${capNum.toFixed(1)} h/wk`;
  }
  return `${planned} h/wk planned`;
}

export function computeHabitWeeklyMinutes(habit = {}) {
  if (!habit || habit.archived || habit.habit_state === "paused") {
    return 0;
  }
  const kind = habit.kind || "duration";
  const targetUnit = String(habit.target_unit || "").trim().toLowerCase();
  const isTimeBased = kind === "duration" || targetUnit === "minutes";
  const sessionMinutes = isTimeBased
    ? Math.max(1, Math.round(safeNonNegNumber(habit.daily_target, 30)))
    : CHECK_HABIT_WEIGHT_MINUTES;

  const mode = habit.schedule_mode || "fixed_days";
  const days = Array.isArray(habit.schedule_days) ? habit.schedule_days : [0, 1, 2, 3, 4, 5, 6];
  const freq = Number(habit.frequency_target);

  if (mode === "times_per_week") {
    const sessions = Number.isFinite(freq) && freq > 0 ? Math.min(7, Math.round(freq)) : Math.max(1, days.length);
    return sessions * sessionMinutes;
  }
  if (mode === "every_n_days") {
    const interval = Number.isFinite(freq) && freq >= 2 ? Math.round(freq) : 2;
    return Math.round((7 / interval) * sessionMinutes);
  }
  if (mode === "times_per_month") {
    const monthly = Number.isFinite(freq) && freq > 0 ? Math.round(freq) : 4;
    return Math.round(((monthly * 12) / 52) * sessionMinutes);
  }
  return days.length * sessionMinutes;
}

export function formatScheduleSummary(activity = {}) {
  const mode = activity?.schedule_mode || "fixed_days";
  const kind = activity?.kind || "duration";
  const dailyTarget = Math.max(1, Math.round(safeNonNegNumber(activity?.daily_target, 1)));
  const unit = typeof activity?.target_unit === "string" && activity.target_unit.trim()
    ? activity.target_unit.trim()
    : "";

  let targetPart = "";
  if (kind === "duration") {
    targetPart = `${dailyTarget} min`;
  } else if (kind === "count") {
    targetPart = unit ? `${dailyTarget} ${unit}` : `${dailyTarget}x`;
  } else if (kind === "avoid") {
    targetPart = "Avoid";
  } else {
    targetPart = "Check-in";
  }

  let rhythmPart = "";
  if (mode === "times_per_week") {
    const n = Math.max(1, Math.min(7, Math.round(safeNonNegNumber(activity?.frequency_target, 3))));
    rhythmPart = `${n}x / week`;
  } else if (mode === "every_n_days") {
    const n = Math.max(2, Math.min(30, Math.round(safeNonNegNumber(activity?.frequency_target, 2))));
    rhythmPart = `Every ${n} days`;
  } else if (mode === "times_per_month") {
    const n = Math.max(1, Math.min(31, Math.round(safeNonNegNumber(activity?.frequency_target, 4))));
    rhythmPart = `${n}x / month`;
  } else {
    const rawDays = Array.isArray(activity?.schedule_days) ? activity.schedule_days : [];
    const sorted = [...new Set(rawDays.filter((d) => Number.isInteger(d) && d >= 0 && d <= 6))].sort(
      (a, b) => a - b
    );
    if (sorted.length === 7 || sorted.length === 0) {
      rhythmPart = "Daily";
    } else {
      rhythmPart = sorted.map((d) => WEEKDAY_SHORT_LABELS[d]).join(", ");
    }
  }

  return `${rhythmPart} · ${targetPart}`;
}

const VERDICT_SPEC_MAP = {
  achieved: {
    badgeClass: "badge-chip badge-chip--success",
    supportive: {
      label: "Objective achieved",
      summary: "Target reached with steady execution. Shift key habits into maintenance.",
    },
    balanced: {
      label: "Objective achieved",
      summary: "Target hit. Move core habits into maintenance mode.",
    },
    direct: {
      label: "Target reached",
      summary: "Target achieved. Switch habits to maintenance.",
    },
  },
  getting_started: {
    badgeClass: "badge-chip",
    supportive: {
      label: "Building early rhythm",
      summary: "Log a few more planned sessions to unlock a full pace diagnosis.",
    },
    balanced: {
      label: "Getting started",
      summary: "Gather more completed reps before evaluating pace.",
    },
    direct: {
      label: "Early baseline",
      summary: "Insufficient sample for diagnosis; complete initial reps.",
    },
  },
  working_on_track: {
    badgeClass: "badge-chip badge-chip--success",
    supportive: {
      label: "Working on track",
      summary: "Strong execution and steady measurable progress. Keep your cadence steady.",
    },
    balanced: {
      label: "Working & on track",
      summary: "Execution and measured results are both on pace. Stay the course.",
    },
    direct: {
      label: "On track",
      summary: "Adherence and pace meet target. Hold current plan.",
    },
  },
  working_behind_pace: {
    badgeClass: "badge-chip badge-chip--info",
    supportive: {
      label: "Consistent, slower pace",
      summary: "You are showing up reliably and moving forward. Nudge weekly volume or extend your target date.",
    },
    balanced: {
      label: "Working, behind pace",
      summary: "Solid execution with positive movement below target slope. Adjust volume or timeline.",
    },
    direct: {
      label: "Behind target pace",
      summary: "High adherence, slow velocity. Increase volume or shift deadline.",
    },
  },
  plateau_early: {
    badgeClass: "badge-chip badge-chip--info",
    supportive: {
      label: "Steady effort, results lagging",
      summary: "Your consistency is strong while early results build during the expected lag window.",
    },
    balanced: {
      label: "Early lag window",
      summary: "Execution is on track inside the expected lag window. Keep steady until more check-ins land.",
    },
    direct: {
      label: "Lag window active",
      summary: "High adherence within lag window. Hold plan until next checkpoint.",
    },
  },
  plan_adjustment_needed: {
    badgeClass: "badge-chip badge-chip--warning",
    supportive: {
      label: "Strong effort — refine plan",
      summary: "Your discipline is solid, yet results stayed flat. Adjust the plan strategy instead of pushing harder.",
    },
    balanced: {
      label: "Plan adjustment needed",
      summary: "High execution with flat outcomes across check-ins. Update habits, intensity, or strategy.",
    },
    direct: {
      label: "Adjust plan strategy",
      summary: "Adherence high, outcome flat. Change plan parameters now.",
    },
  },
  ahead_despite_gaps: {
    badgeClass: "badge-chip badge-chip--info",
    supportive: {
      label: "Moving ahead despite misses",
      summary: "Results are on pace even with missed sessions. Simplify your plan around the habits that matter most.",
    },
    balanced: {
      label: "Ahead despite gaps",
      summary: "Outcome is on pace despite low adherence. Trim non-essential habits to stay sustainable.",
    },
    direct: {
      label: "Results ahead of adherence",
      summary: "On pace with missed actions. Simplify plan and lock core habits.",
    },
  },
  execution_gap: {
    badgeClass: "badge-chip badge-chip--danger",
    supportive: {
      label: "Execution gap — shrink to restart",
      summary: "Planned actions are being missed. Use a 7-day recovery reset, lighter targets, or extend your phase.",
    },
    balanced: {
      label: "Execution gap",
      summary: "Adherence is below target. Shrink targets, adjust frequency, extend phase, or enter recovery.",
    },
    direct: {
      label: "Missed planned actions",
      summary: "Adherence below threshold. Cut scope, lower target, or start recovery.",
    },
  },
};

export function formatVerdictBadge(verdict = "getting_started", tone = "balanced") {
  const t = normalizeTone(tone);
  const key = Object.hasOwn(VERDICT_SPEC_MAP, verdict) ? verdict : "getting_started";
  const spec = VERDICT_SPEC_MAP[key];
  const copy = spec[t] || spec.balanced;
  return {
    verdict: key,
    label: copy.label,
    summary: copy.summary,
    badgeClass: spec.badgeClass,
  };
}

export function formatUrgencyBadge(
  urgencyState = "not_due",
  daysLeft = 0,
  unrecoverableMisses = 0
) {
  const state = VALID_URGENCY_STATES.includes(urgencyState) ? urgencyState : "not_due";
  const safeDays = Math.max(0, Math.round(safeNonNegNumber(daysLeft, 0)));
  const safeMisses = Math.max(0, Math.round(safeNonNegNumber(unrecoverableMisses, 0)));

  if (state === "met_window") {
    return {
      state,
      label: "Window met",
      badgeClass: "badge-chip badge-chip--success",
    };
  }
  if (state === "urgent_must_do_today") {
    return {
      state,
      label: safeDays > 1 ? `Must do today (${safeDays}d left)` : "Must do today",
      badgeClass: "badge-chip badge-chip--danger",
    };
  }
  if (state === "behind_window") {
    return {
      state,
      label: safeMisses > 0 ? `Behind (${safeMisses} missed)` : "Behind schedule",
      badgeClass: "badge-chip badge-chip--warning",
    };
  }
  if (state === "flexible_open") {
    return {
      state,
      label: safeDays > 0 ? `Flexible · ${safeDays}d left` : "Flexible window",
      badgeClass: "badge-chip badge-chip--info",
    };
  }
  if (state === "due_today") {
    return {
      state,
      label: "Due today",
      badgeClass: "badge-chip badge-chip--info",
    };
  }
  return {
    state: "not_due",
    label: "Rest day",
    badgeClass: "badge-chip",
  };
}

export function formatPoints(points, includeUnit = true) {
  const n = Math.round(Number.isFinite(Number(points)) ? Number(points) : 0);
  const formatted = new Intl.NumberFormat("en-US").format(n);
  return includeUnit ? `${formatted} pts` : formatted;
}

export function formatPercent(pct) {
  const n = Number(pct);
  if (!Number.isFinite(n)) {
    return "0%";
  }
  return `${Math.round(n)}%`;
}

export function formatDisplayDate(isoDate) {
  if (typeof isoDate !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(isoDate)) {
    return "Today";
  }
  const [y, m, d] = isoDate.split("-").map(Number);
  const utcDate = new Date(Date.UTC(y, m - 1, d));
  if (
    Number.isNaN(utcDate.getTime()) ||
    utcDate.getUTCFullYear() !== y ||
    utcDate.getUTCMonth() !== m - 1 ||
    utcDate.getUTCDate() !== d
  ) {
    return isoDate;
  }
  return new Intl.DateTimeFormat("en-US", {
    weekday: "long",
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  }).format(utcDate);
}

export function shiftIsoDate(isoDate, deltaDays) {
  if (typeof isoDate !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(isoDate)) {
    return isoDate || "";
  }
  const [y, m, d] = isoDate.split("-").map(Number);
  const next = new Date(Date.UTC(y, m - 1, d + Math.trunc(Number(deltaDays) || 0)));
  const ny = next.getUTCFullYear();
  const nm = String(next.getUTCMonth() + 1).padStart(2, "0");
  const nd = String(next.getUTCDate()).padStart(2, "0");
  return `${ny}-${nm}-${nd}`;
}

export function formatPaceHeadline(pace, tone = "balanced") {
  const t = normalizeTone(tone);
  const p = pace && typeof pace === "object" ? pace : {};
  const status = p.status || "on_pace";
  const step = p.catch_up_step && typeof p.catch_up_step === "object" ? p.catch_up_step : null;

  const deficit = Math.round(
    safeNonNegNumber(p.deficitMinutes ?? p.deficit_minutes, 0)
  );
  const logged = Math.round(
    safeNonNegNumber(p.loggedMinutes ?? p.logged_minutes, 0)
  );
  const expected = Math.round(
    safeNonNegNumber(p.expectedMinutes ?? p.expected_minutes, 0)
  );
  const categoryName =
    p.categoryName ||
    (step && step.category_name) ||
    "your plan";
  const catchUpTitle =
    p.catchUpTitle ||
    (step && step.title) ||
    "";
  const suggestedMinutes = Math.round(
    safeNonNegNumber(p.suggestedMinutes ?? (step && step.suggested_minutes), 0)
  );

  if (status === "behind" && catchUpTitle && suggestedMinutes > 0) {
    if (t === "supportive") {
      return `You're ${deficit} min behind on ${categoryName} — a gentle +${suggestedMinutes} min on ${catchUpTitle} gets your rhythm moving.`;
    }
    if (t === "direct") {
      return `${categoryName} deficit: ${deficit} min. Log +${suggestedMinutes} min on ${catchUpTitle} now.`;
    }
    return `Behind on ${categoryName} by ${deficit} min. Next step: +${suggestedMinutes} min on ${catchUpTitle}.`;
  }

  if (status === "behind") {
    if (t === "supportive") {
      return `You're ${deficit} min behind pace (${logged} / ${expected} min logged) — choose one small block next.`;
    }
    if (t === "direct") {
      return `Pace deficit: ${deficit} min (${logged} / ${expected} min logged).`;
    }
    return `Behind pace by ${deficit} min (${logged} / ${expected} min logged).`;
  }

  if (t === "supportive") {
    return `Right on pace with ${logged} / ${expected} min logged so far — steady effort adds up.`;
  }
  if (t === "direct") {
    return `On pace. ${logged} / ${expected} min logged.`;
  }
  return `On pace: ${logged} / ${expected} min logged so far.`;
}

export const formatPaceCopy = formatPaceHeadline;

export function formatPraiseCopy(input = {}, tone = "balanced") {
  const t = normalizeTone(tone);
  const title = input.title || "Activity";
  const pts = Math.round(
    safeNonNegNumber(input.pointsAwarded ?? input.points_awarded, 0)
  );
  const streak = Math.round(
    safeNonNegNumber(input.streakDays ?? input.streak_days, 0)
  );

  if (t === "supportive") {
    return `Great consistency on ${title}: +${pts} pts earned and a ${streak} day streak going strong.`;
  }
  if (t === "direct") {
    return `${title}: +${pts} pts, ${streak} day streak.`;
  }
  return `Logged ${title}: +${pts} pts earned, ${streak} day streak.`;
}

export function formatLogPraise(evt = {}, tone = "balanced") {
  const t = normalizeTone(tone);
  const title = evt.title || "Activity";
  const minutes = Math.round(safeNonNegNumber(evt.minutes, 0));
  const pts = Math.round(safeNonNegNumber(evt.points_awarded ?? evt.pointsAwarded, 0));
  const tot = Math.round(safeNonNegNumber(evt.total_points ?? evt.totalPoints, 0));
  const outcome = evt.outcome || "logged";

  if (outcome === "slip") {
    if (t === "supportive") {
      return `Logged slip on ${title} (+${pts} pts, ${tot} pts total). Honest tracking starts your next streak.`;
    }
    if (t === "direct") {
      return `${title}: slip logged (+${pts} pts, ${tot} pts total). Streak reset.`;
    }
    return `Slip recorded on ${title} (+${pts} pts, ${tot} pts total). Streak reset.`;
  }

  if (minutes > 0) {
    if (t === "supportive") {
      return `Nice work on ${title}: +${minutes} min logged (+${pts} pts, ${tot} pts total).`;
    }
    if (t === "direct") {
      return `${title}: +${minutes} min, +${pts} pts (${tot} pts total).`;
    }
    return `Logged +${minutes} min on ${title} (+${pts} pts, ${tot} pts total).`;
  }

  if (t === "supportive") {
    return `Checked in ${title} (+${pts} pts, ${tot} pts total) — way to keep the chain alive.`;
  }
  if (t === "direct") {
    return `${title} recorded: +${pts} pts (${tot} pts total).`;
  }
  return `Completed ${title} (+${pts} pts, ${tot} pts total).`;
}

export function formatHardTaskPrompt(task = {}, tone = "balanced") {
  const t = normalizeTone(tone);
  const carry = Math.round(safeNonNegNumber(task.carry_over_count ?? task.carryOverCount, 0));
  const targetMin = Math.round(safeNonNegNumber(task.timerMinutes ?? 10, 10));

  if (t === "supportive") {
    return `Carried over ${carry}x — start a gentle ${targetMin} min focus sprint for double points.`;
  }
  if (t === "direct") {
    return `Carried over ${carry}x. Run ${targetMin} min start timer for double points.`;
  }
  return `Carried over ${carry}x. Finish a ${targetMin} min start timer for double points.`;
}

export function formatPostponeReasonLabel(code) {
  if (REASON_LABEL_MAP.has(code)) {
    return REASON_LABEL_MAP.get(code);
  }
  return String(code || "Other").replace(/_/g, " ");
}
