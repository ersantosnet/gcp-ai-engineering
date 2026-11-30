/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Stride Help Center Knowledge Base (9 Guides) & 11 Contextual Popover Specs */

function deepFreeze(value) {
  if (value && typeof value === "object" && !Object.isFrozen(value)) {
    Object.freeze(value);
    for (const key of Object.keys(value)) {
      deepFreeze(value[key]);
    }
  }
  return value;
}

export const HELP_CATEGORIES = deepFreeze([
  { id: "all", label: "All guides" },
  { id: "objectives", label: "Objectives & phases" },
  { id: "daily-flow", label: "Today & logging" },
  { id: "checkins", label: "Check-ins & diagnosis" },
  { id: "scoring", label: "Recovery & score" },
  { id: "family-pwa", label: "Family & PWA" },
]);

export const HELP_ARTICLES = deepFreeze([
  {
    id: "objectives-and-phases",
    title: "Goal Breakdown, Starter Blueprints & Multi-Stage Phases",
    category: "objectives",
    summary:
      "Turn mid- and long-term ambitions into ordered date-driven phases, 5 measure kinds, habits, and milestone tasks with zero retroactive score drift.",
    whyItMatters:
      "Long goals fail when week one demands race-day intensity; staged phases ramp targets gradually while preserving past weeks as immutable history.",
    howToSteps: [
      "Open Objectives and tap + New Objective (or pick one of the 6 starter blueprints such as Lose Weight Sustainably, Eat Better Every Week, Build a Gym Habit, Run a Marathon, Learn a New Profession, or Learn a New Language) to launch the 5-step Objective Architect.",
      "Optionally tap Draft with AI when enabled by your deployment; an inline disclosure explains that your short goal summary (up to 500 chars) is sent only to draft a plan, never auto-saves without review, and falls back to starter blueprints if unavailable.",
      "Choose 1 to 5 measures across 5 kinds — number (kg, cm), duration_sec (mm:ss pace), ordinal (A1–C2 levels), milestone (0/1 or completed stages), or cumulative (auto-summed hours, minutes, counts, or sessions from linked habits) — and review the live required weekly rate.",
      "Define up to 8 non-overlapping Goal Phases with date ranges, phase metric sub-targets, and per-phase habit overrides; automatic date switching adjusts future weeks cleanly, and 1-tap Extend Current Phase shifts active and upcoming phases without altering finished weeks.",
    ],
    formulaOrExample:
      "Health & fitness blueprints carry a clear notice: General educational guidance — not medical advice. Automatic phase switching resolves each day against the phase active on that date (for example, Marathon Base 3x/wk 30m in Feb -> Build 4x/wk 50m in Mar -> Peak -> Taper), prorating mid-week transitions with round_half_up so historical adherence never shifts retroactively.",
    keywords: [
      "objectives",
      "goal breakdown",
      "wizard",
      "objective architect",
      "blueprints",
      "phases",
      "multi-stage",
      "extend current phase",
      "ai planner",
      "ai draft",
      "measure kinds",
      "duration_sec",
      "mm:ss",
      "ordinal",
      "milestone",
      "cumulative",
      "health disclaimer",
      "taper",
    ],
  },
  {
    id: "flexible-frequencies-and-urgency",
    title: "Flexible Frequencies, Anti-Cramming Caps & Today Urgency",
    category: "daily-flow",
    summary:
      "Schedule habits as fixed days, times per week, every N days, or times per month with anti-cramming caps, 6 Today urgency badges, and weekly execution reality.",
    whyItMatters:
      "Real schedules shift across the week; flexible quotas let you hit 3x/week on any days while preventing last-day cramming and surfacing urgency before a window closes.",
    howToSteps: [
      "Pick any of 4 recurrence modes when creating or editing a habit: fixed_days (specific weekdays), times_per_week (1–7 sessions/week), every_n_days (rolling cycle from cycle_anchor_date), or times_per_month (1–31 sessions/month).",
      "Check the Weekly execution reality hero on Today to see Done, 2-min, Missed, and Left counts separately alongside your SVG execution bar and a single Next Best Action.",
      "Watch the 6 urgency chips on Today habit cards — Done for window (met_window), Must do today (urgent_must_do_today), Behind window (behind_window), Flexible open (flexible_open), Due today (due_today), and Not due (not_due) — so flexible targets never sneak up on Sunday night.",
      "Adjust a habit's schedule or target at a Checkpoint or in Objectives anytime; Stride appends an immutable effective-dated FrequencyRule so past weeks remain graded under the rules that applied then.",
    ],
    formulaOrExample:
      "Anti-cramming rule: every habit earns at most 1 credit per calendar day and caps period credit at its period target (logging 3 runs on Sunday counts as 1 session, not 3). Urgency math for 3x/week with 1 completed and 2 days left in the week: remaining_needed (2) == remaining_days (2) -> urgent_must_do_today. First-period creation prorates proportionally with ceil.",
    keywords: [
      "flexible",
      "frequencies",
      "fixed_days",
      "times_per_week",
      "every_n_days",
      "times_per_month",
      "anti-cramming",
      "urgency",
      "urgent_must_do_today",
      "behind_window",
      "met_window",
      "flexible_open",
      "done 2-min missed left",
      "execution reality",
      "frequency rule",
      "next best action",
    ],
  },
  {
    id: "checkins-and-diagnosis",
    title: "Check-ins, 2×2 Execution vs. Outcome Diagnosis & Sunday Review",
    category: "checkins",
    summary:
      "Separate execution consistency from outcome results with scheduled Checkpoints, a 70% execution cutoff, 8-state 2×2 verdicts, piecewise Expected Pace, and Sunday day placement.",
    whyItMatters:
      "Changing a solid plan when habits were skipped wastes effort, while repeating an ineffective plan at 90% consistency stalls results; the 2×2 diagnosis tells you which lever to pull.",
    howToSteps: [
      "Open Check-ins (or tap Start Check-in on a Today due banner) to run the 4-step Checkpoint modal: Record Measures, review your Done / 2-min / Missed audit and weekday miss hotspots, inspect your 2×2 verdict and projected finish date, and apply 1-tap adjustments (+15 bonus pts, idempotent save).",
      "Schedule each objective's checkpoint cadence (weekly, every_two_weeks, monthly, or custom_days) snapped to your preferred checkpoint_weekday (Sunday default).",
      "Compare your recorded measurements against the dashed piecewise Expected Pace line across Goal Phases (including taper dips) and the OLS projected ETA on Objectives.",
      "Complete the 5-minute Sunday weekly review on Check-ins to capture Wins, Friction, and One adjustment, apply 1-tap target or phase suggestions, and optionally place flexible habits onto specific weekdays (planned_week_days) for reminders and calendar exports.",
    ],
    formulaOrExample:
      "2×2 Diagnosis (70% default execution cutoff, -10% pace tolerance; identical numbers across Supportive, Balanced, and Direct tones): >=70% execution & on pace -> on_track; <70% execution & on pace -> ahead_despite_gaps; <70% execution & behind pace -> execution_gap; >=70% execution & behind within expected lag -> early_lag_keep_going; >=70% execution & behind after >=2 checkpoints past lag -> plan_adjustment_needed; plus getting_started, achieved, and paused.",
    keywords: [
      "check-ins",
      "checkpoints",
      "2x2",
      "diagnosis",
      "verdict",
      "70%",
      "expected pace",
      "piecewise",
      "ols",
      "eta",
      "sunday review",
      "planned_week_days",
      "day placement",
      "hotspots",
      "on_track",
      "execution_gap",
      "plan_adjustment_needed",
      "ahead_despite_gaps",
      "early_lag_keep_going",
      "tone",
    ],
  },
  {
    id: "if-then-and-recovery",
    title: "If-Then Obstacle Plans, 7-Day Recovery Reset & Habit Maturity",
    category: "scoring",
    summary:
      "Pre-commit up to 3 If-Then backup plans per habit, protect momentum with 2-minute rescues and calm 7-day Recovery Resets, and track habit maturity reps with zero evening close-out pop-ups.",
    whyItMatters:
      "Naming a concrete fallback before friction hits makes follow-through automatic, and a structured recovery week prevents one tough stretch from turning into abandonment.",
    howToSteps: [
      "Add up to 3 If-Then obstacle plans (If [obstacle], then [tiny backup]) in Wizard Step 5 or when editing a habit; Stride automatically surfaces your matching backup plan on Today whenever a habit is at risk or behind.",
      "When weekly execution drops below your drift threshold (60% default, editable in Me), tap Start 7-day Recovery on the calm Today banner or inside a Checkpoint — zero shaming copy and zero forced evening habit close-out prompts.",
      "During an active 7-day Recovery Reset, logging the 2-minute minimum counts as 1.0 full adherence (instead of the normal 0.5 weight) while keeping your 1.0 streak alive; you can also pause an objective penalty-free during travel or illness.",
      "Track habit maturity reps toward the ~66-rep automaticity benchmark and graduate steady routines into maintenance mode during a Checkpoint; use cues, habit stacks, and healthy swaps to lower daily friction.",
    ],
    formulaOrExample:
      "2-min minimum weights: Normal week = 0.5 adherence weight, 1.0 streak weight, +2 pts floor, always shown separately as Done · 2-min · Missed · Left. Active 7-day Recovery Reset (local_date <= recovery_until_date) = 1.0 adherence weight and 1.0 streak weight. Never Miss Twice: prior due day missed + today done or 2-min -> Chain rescued. Zero evening close-out prompt: daily logging stays <= 2 taps.",
    keywords: [
      "if-then",
      "obstacle plan",
      "recovery",
      "7-day recovery",
      "0.5",
      "1.0",
      "drift alert",
      "60%",
      "habit maturity",
      "66 reps",
      "maintenance",
      "never miss twice",
      "chain rescued",
      "cue",
      "stacking",
      "swap",
      "no evening close-out",
      "zero shaming",
    ],
  },
  {
    id: "weekly-capacity-and-life-areas",
    title: "Weekly Commitment, Optional Capacity Guardrail & Life Areas",
    category: "objectives",
    summary:
      "Keep weekly habit and milestone load realistic with one optional weekly capacity ceiling and optional Life Areas — no rigid 100%-sum daily clock required.",
    whyItMatters:
      "Overcommitting hours quietly guarantees misses by Wednesday, while a soft weekly ceiling warns you early without forcing every waking hour into a rigid daily pie chart.",
    howToSteps: [
      "Open Me -> Preferences & privacy sharing and optionally set Weekly capacity ceiling (1 to 112 hours/week), or leave it blank to track commitment with no ceiling.",
      "Review the Weekly commitment bar at the top of Objectives and in Wizard Step 5 to compare Existing + New weekly hours against your ceiling; exceeding the ceiling shows a soft amber warning while still allowing you to save.",
      "Organize objectives, habits, and tasks with optional Life Areas (such as Health, Career, Home, or Personal) managed in Me -> Life Areas, or leave Life Area unset when an objective speaks for itself.",
      "Adjust commitment cleanly at any time by trimming frequency targets, pausing a secondary objective, or extending a phase rather than deleting progress.",
    ],
    formulaOrExample:
      "Weekly commitment math: weekly_commitment_minutes() sums each active habit's scheduled sessions per week (duration habits use target minutes; count, yes/no, and avoid check-style habits normalize to 15 minutes per session) plus current-week milestone task estimates. Example: 3x 45m runs (135m) + 5x 15m check habits (75m) + 90m milestone tasks = 300m = 5.0 h/wk.",
    keywords: [
      "weekly commitment",
      "weekly capacity",
      "capacity guardrail",
      "weekly_capacity_hours",
      "15m",
      "life areas",
      "categories",
      "optional category",
      "soft warning",
      "overload",
      "no 100% budget",
    ],
  },
  {
    id: "family-and-privacy",
    title: "Selective Family Accountability, Task Requests & Privacy",
    category: "family-pwa",
    summary:
      "Keep every objective private by default, share selected objectives with your household for 1-tap cheers and Sunday digests, and coordinate respectful task requests.",
    whyItMatters:
      "Accountability works best when you control exactly which goals are shared, personal health numbers stay opt-in, and household requests never hijack your schedule.",
    howToSteps: [
      "Every new objective defaults to Private (visibility = private) so it never leaves your personal views, /api/family payloads, or household digests unless you explicitly switch it to Share with Family.",
      "For shared household objectives, Family displays the active phase, adherence %, 2×2 verdict, and streak; actual outcome measurements remain hidden unless you separately enable Share measurements with household on that objective.",
      "Send 1-tap cheers and supportive nudges (6 preset codes: streak, consistency, milestone, keep_going, checkin_nudge, phase_milestone — deduplicated 1/day/pair with zero free-text chat) and receive an optional Sunday morning Weekly Household Accountability Digest covering shared objectives only.",
      "Use Your task request inbox on Family to accept household tasks onto your chosen date (with an optional Life Area or Objective link), counter-propose a better date, or decline with one of the 5 honest reason codes.",
    ],
    formulaOrExample:
      "Privacy defaults: Goal.visibility = private; Goal.share_measurements_with_household = false. Household sharing controls on Me: Default ON = points & level, streaks, weekly execution summary (share_execution_summary), and status of tasks sent to you; Opt-In OFF = raw measurements, personal task titles, raw time entries, 0–100 Discipline Score, and postpone-reason breakdown. Recipient on-time rate = round_half_up(100 * completed_on_or_before_deadline / evaluated_accepted_requests).",
    keywords: [
      "family",
      "household",
      "private",
      "selective accountability",
      "shared objectives",
      "share_measurements_with_household",
      "cheers",
      "nudges",
      "checkin_nudge",
      "phase_milestone",
      "sunday digest",
      "task request",
      "inbox",
      "counter-propose",
      "decline",
      "privacy",
      "sharing",
    ],
  },
  {
    id: "quick-logging-and-honesty",
    title: "Two-Tap Quick Logging, 2-Min Minimums & Honesty Rules",
    category: "daily-flow",
    summary:
      "Log habits and tasks in one to two taps with custom increments, honest 2-minute rescues, avoid-habit slip resets, 2-day backdating, and instant Undo.",
    whyItMatters:
      "Consistency tracking sticks when daily logging takes two taps on good days and stays honest without inflating full-target scores on rough days.",
    howToSteps: [
      "Tap +15m, +30m, +60m, +1, or Done directly on Today habit cards — or open the bottom + Quick-Log sheet to log any habit, complete a task, or log optional Life Area effort in two taps.",
      "Tap the 2-min rescue button on tough days to protect your streak (+2 pts floor) while recording 0.5 adherence normally (or 1.0 during a 7-day Recovery Reset) without faking full completion.",
      "On avoid habits (such as No refined sugar), tap Kept once per day (+15 pts; repeat taps deduplicate cleanly) or tap Log slip to record a reset honestly.",
      "Backdate missed logs up to 2 days in the + sheet, or tap Undo on the toast banner right after logging to reverse minutes, points, rollups, and stacked-habit prompts immediately.",
    ],
    formulaOrExample:
      "Avoid habit rules: Kept = max 1 entry/day (0m, +15 pts); Log slip = 0m, 0 pts, reverses same-day Kept, and hard-resets the streak (never bridged by a freeze). Backdating rules: Today (0d) = full pts; Yesterday (-1d) = logged late + full pts; 2 days ago (-2d) = logged late + 0 pts; 3+ days ago or future dates = HTTP 422. Stacked habits show a 1-tap Next action on the toast after logging the anchor.",
    keywords: [
      "quick log",
      "two-tap",
      "+15m",
      "+30m",
      "+60m",
      "2-min",
      "minimum",
      "yes/no",
      "avoid",
      "kept",
      "log slip",
      "slip",
      "backdate",
      "-1d",
      "-2d",
      "logged late",
      "undo",
      "honesty",
      "idempotency",
    ],
  },
  {
    id: "discipline-score-and-hard-task",
    title: "Discipline Score (0–100), Daily Hard Task & 10-Min Timer",
    category: "scoring",
    summary:
      "Inspect the exact 0–100 Discipline Score formula, target-capped points, 1-day streak freezes, the timestamp-based 10-minute Hard Task timer, and 5 postpone reasons.",
    whyItMatters:
      "Transparent weights reward steady weekly execution instead of marathon binge-logging, while a 10-minute start sprint breaks procrastination on the hardest task of the day.",
    howToSteps: [
      "Expand Discipline formula inside the Today hero card anytime to inspect each scheduled habit's weight and 7-day adherence ratio, and open Me for your 30-day chain grid, Level (250 pts/level), and 7 Personal Records.",
      "Flag at most one uncomfortable task per day as your Daily Hard Task (Hard: 2x) to track carry-over days and cap its total reward at 20 points.",
      "Tap Start 10-min timer to launch a tick-free 600-second sprint computed from UTC timestamps so it stays accurate even when your phone sleeps; finishing 10:00 banks +10 bonus points right away, and completing the task adds the remaining +10 points.",
      "When tapping Later on a task, pick one of the 5 required honest postpone reasons so Me can display your exact 100% delay breakdown.",
    ],
    formulaOrExample:
      "Discipline Score = round_half_up(100 * sum(w_i * adherence_i) / sum(w_i)), where w_i = target minutes for duration habits and 15m for count, yes/no, or avoid habits (0.5 normal / 1.0 recovery credit for 2-min rescues). Points: 1 pt/min capped at daily target, +15 pts check/avoid/checkpoint, +10 pts task, +20 pts hard task (2x cap, never 30), +20 pts all-due-met daily bonus, 250 pts/level. Streak freeze: 1 default (up to 5), bridges one missed build day (never an avoid slip). 5 postpone reasons (Hamilton sum = 100%): Avoiding discomfort, Distracted, Underestimated time, Low energy, Real emergency.",
    keywords: [
      "discipline score",
      "0-100",
      "consistency",
      "days met/due",
      "weight",
      "15m",
      "points",
      "cap",
      "checkpoint bonus",
      "streak freeze",
      "level",
      "250",
      "hard task",
      "10-min timer",
      "10-minute",
      "600s",
      "2x points",
      "20 pts",
      "postpone",
      "reasons",
    ],
  },
  {
    id: "pwa-offline-and-security",
    title: "iPhone Home Screen PWA, Offline Queue, Calendar & Data Ownership",
    category: "family-pwa",
    summary:
      "Install Stride on your iPhone Home Screen, queue quick logs offline, configure quiet-hours reminders, export stateless Calendar blocks, and export or erase your data anytime.",
    whyItMatters:
      "Daily habits require two-tap offline reliability, quiet sleep hours, zero broad calendar OAuth permissions, and full ownership of your personal records.",
    howToSteps: [
      "In iPhone Safari (iOS 16.4+ over HTTPS), tap Share -> Add to Home Screen and launch Stride from the icon for standalone PWA mode and Web Push notifications.",
      "Log habits normally while offline; quick logs queue safely in the IndexedDB offline outbox (zero credentials stored) and replay in FIFO order with idempotency keys once connectivity returns.",
      "In Me -> Preferences, set quiet hours (22:00–07:00 default) and enable Web Push (VAPID) or Email fallback for morning, midday, and evening nudges plus optional Sunday household accountability digests (zero evening habit close-out prompts).",
      "Tap Calendar on any habit or task to open a stateless Google Calendar link (pre-filled from cue_time or planned_week_days) or download an RFC 5545 .ics file, and use Me -> Export JSON or Delete account for complete data portability and cascading erasure.",
    ],
    formulaOrExample:
      "Quiet hours evaluate local half-open interval [quiet_start, quiet_end): with default 22:00–07:00, nudges at 22:00–06:59 are suppressed while 07:00+ deliver (setting start == end disables quiet hours). Offline outbox: FIFO replay deduplicated per (user_id, idempotency_key) so 3 queued offline logs replayed twice create 3 entries, never 6. Service Worker cache: stride-pwa-v4 (strict /api/* network bypass).",
    keywords: [
      "iphone",
      "ios",
      "safari",
      "pwa",
      "add to home screen",
      "offline",
      "outbox",
      "indexeddb",
      "reminders",
      "web push",
      "vapid",
      "email",
      "quiet hours",
      "22:00",
      "07:00",
      "calendar",
      "ics",
      "google calendar",
      "export",
      "delete account",
      "security",
      "stride-pwa-v4",
    ],
  },
]);

export const HELP_TOOLTIP_LIST = deepFreeze([
  {
    topicId: "execution-reality",
    label: "Weekly Execution Reality & Urgency",
    body: "Tracks your week's scheduled actions separately as Done, 2-min, Missed, and Left across all 4 recurrence modes while surfacing one concrete Next Best Action. When adherence drops below your drift threshold (60% default), Stride offers a calm 7-day Recovery Reset with zero shaming.",
    articleId: "flexible-frequencies-and-urgency",
  },
  {
    topicId: "discipline-score",
    label: "Discipline Score (0–100)",
    body: "Summarizes your weighted 7-day habit adherence on a reproducible 0–100 scale, weighting duration habits by target minutes and count, yes/no, or avoid habits at 15 minutes. Normal 2-minute rescues credit 0.5 toward adherence (1.0 during an active 7-day Recovery Reset) and 1.0 toward streaks.",
    articleId: "discipline-score-and-hard-task",
  },
  {
    topicId: "hard-task-timer",
    label: "Daily Hard Task & 10-Min Timer",
    body: "Flag one uncomfortable task per day to track carry-over days and earn 20 points total (2x a standard 10-point task). Finishing the timestamp-based 10-minute start timer banks the first +10 bonus points right away, and completing the task adds the remaining +10 points.",
    articleId: "discipline-score-and-hard-task",
  },
  {
    topicId: "quick-logging",
    label: "Two-Tap Quick Log, 2-Min Rescues & Honesty",
    body: "Log habits in two taps with zero blocking daily prompts; 2-min rescues protect your streak (0.5 normal or 1.0 recovery adherence) while avoid habits record one Kept per day (+15 pts) or an honest Log slip. Backdating yesterday earns full points, 2 days ago logs late at 0 points, and 3+ days ago is blocked.",
    articleId: "quick-logging-and-honesty",
  },
  {
    topicId: "objectives-and-phases",
    label: "Objectives, Starter Blueprints & Phases",
    body: "Organize mid- and long-term goals into date-driven Goal Phases, 5 measure kinds (number, mm:ss duration, ordinal, milestone, cumulative), habits, and milestone tasks via starter blueprints or the 5-step Objective Architect. Automatic phase transitions keep completed weeks immutable, and you can extend the active phase in one tap.",
    articleId: "objectives-and-phases",
  },
  {
    topicId: "weekly-capacity",
    label: "Weekly Commitment & Optional Capacity",
    body: "Sums your active weekly habit targets (counting check-style habits at 15 minutes each) plus current-week milestone tasks against your optional weekly capacity ceiling in Me. Unlike a rigid 100% daily clock, exceeding the ceiling shows a soft warning without blocking saves.",
    articleId: "weekly-capacity-and-life-areas",
  },
  {
    topicId: "checkpoints-and-diagnosis",
    label: "Checkpoints & 2×2 Execution vs. Outcome Diagnosis",
    body: "Scheduled Checkpoints combine your execution adherence (70% default cutoff) with piecewise Expected Pace to show an 8-state 2×2 diagnosis and OLS projected finish date. Apply 1-tap adjustments like Extend Current Phase, frequency edits, or 7-day Recovery (+15 pts) without distorting past weeks.",
    articleId: "checkins-and-diagnosis",
  },
  {
    topicId: "if-then-and-recovery",
    label: "If-Then Plans, 2-Min Weight & 7-Day Recovery",
    body: "Pair habits with up to 3 If-Then backup plans that surface automatically on Today when you fall behind, and activate a 7-day Recovery Reset whenever adherence drifts below 60%. Normal 2-min rescues count 0.5 toward adherence (1.0 in recovery) and always display separately from full completions.",
    articleId: "if-then-and-recovery",
  },
  {
    topicId: "sunday-weekly-review",
    label: "5-Minute Sunday Review & Day Placement",
    body: "Capture the week's wins, friction, and one concrete adjustment while applying 1-tap target or phase suggestions. Optionally assign flexible times-per-week habits to preferred weekdays so reminders and calendar exports align with your week.",
    articleId: "checkins-and-diagnosis",
  },
  {
    topicId: "task-requests",
    label: "Selective Household Accountability & Task Requests",
    body: "Every objective defaults to Private, and opting into household sharing reveals phase, adherence, and optional measurements for 1-tap cheers and Sunday digests. Accepting a household task request lets you pick your own date and optional Life Area or Objective, counter-propose, or decline honestly.",
    articleId: "family-and-privacy",
  },
  {
    topicId: "points-freezes-sharing",
    label: "Capacity, Drift Threshold, Points & Privacy Controls",
    body: "Set your optional weekly capacity ceiling, drift alert threshold (60% default), Sunday accountability digest, and household sharing toggles while keeping private objectives hidden. Points cap at each habit's target (+15 pts per checkpoint), and your 1-day streak freeze bridges one missed build day (never an avoid slip).",
    articleId: "family-and-privacy",
  },
]);

export const HELP_TOOLTIPS = deepFreeze(
  Object.fromEntries(HELP_TOOLTIP_LIST.map((spec) => [spec.topicId, spec]))
);

const ARTICLE_BY_ID = new Map(HELP_ARTICLES.map((article) => [article.id, article]));
const TOOLTIP_BY_TOPIC = new Map(HELP_TOOLTIP_LIST.map((spec) => [spec.topicId, spec]));

function normalizeSearchText(text) {
  return String(text || "")
    .toLowerCase()
    .replace(/[\u2010-\u2015\u2212\uFE63\uFF0D-]/g, " ")
    .replace(/[,.;?!'"\u2018-\u201F/()[\]{}]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

const ARTICLE_SEARCH_INDEX = new Map(
  HELP_ARTICLES.map((article) => {
    const rawCombined = [
      article.id,
      article.title,
      article.category,
      article.summary,
      article.whyItMatters,
      article.howToSteps.join(" "),
      article.formulaOrExample,
      article.keywords.join(" "),
    ]
      .join(" ")
      .toLowerCase();
    return [
      article.id,
      {
        raw: rawCombined,
        normalized: normalizeSearchText(rawCombined),
      },
    ];
  })
);

export function getHelpArticleById(articleId) {
  if (typeof articleId !== "string" || !articleId) {
    return null;
  }
  return ARTICLE_BY_ID.get(articleId) || null;
}

export function getHelpTooltip(topicId) {
  if (typeof topicId !== "string" || !topicId) {
    return null;
  }
  return TOOLTIP_BY_TOPIC.get(topicId) || null;
}

export function filterHelpArticles(options = {}) {
  let rawQuery = "";
  let rawCategory = "all";

  if (typeof options === "string") {
    rawQuery = options;
  } else if (options && typeof options === "object") {
    rawQuery = typeof options.query === "string" ? options.query : "";
    rawCategory =
      typeof options.category === "string" && options.category.trim()
        ? options.category.trim().toLowerCase()
        : "all";
  }

  const trimmedLowerQuery = rawQuery.trim().toLowerCase();
  const normalizedTokens = normalizeSearchText(rawQuery)
    .split(" ")
    .filter(Boolean);

  return HELP_ARTICLES.filter((article) => {
    if (rawCategory !== "all" && article.category !== rawCategory) {
      return false;
    }
    if (!trimmedLowerQuery) {
      return true;
    }
    const entry = ARTICLE_SEARCH_INDEX.get(article.id);
    if (!entry) {
      return false;
    }
    if (entry.raw.includes(trimmedLowerQuery)) {
      return true;
    }
    return (
      normalizedTokens.length > 0 &&
      normalizedTokens.every((tok) => entry.normalized.includes(tok))
    );
  });
}
