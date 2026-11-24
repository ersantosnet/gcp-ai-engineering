/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Pure Formatting, Tick-Free Timestamp Timer Math, and Numeric-Invariant 3-Tone Copy */

export const HARD_TIMER_TARGET_SECONDS = 600;
export const VALID_TONES = ["supportive", "balanced", "direct"];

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
