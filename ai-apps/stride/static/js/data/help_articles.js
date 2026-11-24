/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Stride Help Center Knowledge Base, 30s Video Chapters, and 12 Contextual Popover Specs */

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
  { id: "daily-flow", label: "Pace & logging" },
  { id: "planning", label: "Master plan" },
  { id: "scoring", label: "Score & focus" },
  { id: "goals", label: "Goals & metrics" },
  { id: "family-pwa", label: "Family & iPhone" },
]);

export const HELP_VIDEO_CHAPTERS = deepFreeze([
  {
    id: "chapter-master-plan",
    timeLabel: "0:00",
    startSeconds: 0,
    endSeconds: 4.5,
    title: "Master Plan & Pace",
    caption:
      "Know where your time goes — in real time. Set your 100% Master Plan and spot drift immediately.",
  },
  {
    id: "chapter-two-tap-logging",
    timeLabel: "0:05",
    startSeconds: 4.5,
    endSeconds: 9.5,
    title: "Two-Tap Logging",
    caption:
      "Log daily effort in two taps with cue anchors, habit stacks, 2-min chain rescues, and honest avoid swaps.",
  },
  {
    id: "chapter-beat-procrastination",
    timeLabel: "0:10",
    startSeconds: 9.5,
    endSeconds: 16,
    title: "Beat Procrastination",
    caption:
      "Turn discomfort and excuses into action. A 10-minute start timer breaks inertia; reason chips expose hidden patterns.",
  },
  {
    id: "chapter-effort-to-results",
    timeLabel: "0:16",
    startSeconds: 16,
    endSeconds: 21.5,
    title: "Effort → Results",
    caption:
      "Tie daily discipline and identity votes to measured results across the Plateau of Latent Potential.",
  },
  {
    id: "chapter-family-privacy",
    timeLabel: "0:22",
    startSeconds: 21.5,
    endSeconds: 26,
    title: "Family & Privacy",
    caption:
      "Plan together and send 1-tap household cheers without losing privacy.",
  },
  {
    id: "chapter-own-your-hours",
    timeLabel: "0:26",
    startSeconds: 26,
    endSeconds: 30,
    title: "Own Your Hours",
    caption: "Stride — Own your hours. Beat your records. Get results.",
  },
]);

export const HELP_ARTICLES = deepFreeze([
  {
    id: "pace-and-core-loop",
    title: "Real-Time Pace & Catch-Up Loop",
    category: "daily-flow",
    summary:
      "Compare logged minutes against expected progress across your active day window and act on one concrete catch-up step.",
    whyItMatters:
      "Waiting until bedtime to review your day is too late to recover lost hours, whereas a live pace check spots drift while you can still act.",
    howToSteps: [
      "Set your local IANA timezone and active day window (07:00–22:00 by default) in Me so expected minutes scale smoothly across waking hours.",
      "Check the Today so far stacked bar to compare logged category minutes against expected progress and remaining unlogged time.",
      "Tap the single suggested catch-up pill on Today whenever you fall behind to log effort directly into your largest-deficit category.",
      "Pick Supportive, Balanced, or Direct copy tone in Me; phrasing adapts while every logged, expected, and deficit number stays identical.",
    ],
    formulaOrExample:
      "Elapsed fraction = clamp((now - 07:00) / (22:00 - 07:00), 0, 1). Example on a 10h (600m) daily budget at 14:30 (50% elapsed): Expected = 300m. With 240m logged, Deficit = 60m (360m unlogged), and Stride names one concrete next step from your largest-deficit category (prioritizing an open daily hard task, unfinished due habit, or open task).",
    keywords: [
      "pace",
      "catch-up",
      "active window",
      "07:00",
      "14:30",
      "22:00",
      "expected minutes",
      "deficit",
      "today so far",
      "tone",
      "supportive",
      "balanced",
      "direct",
      "core loop",
    ],
    videoChapterSeconds: 0,
  },
  {
    id: "quick-logging-and-honesty",
    title: "Two-Tap Quick Logging, 2-Min Minimums & Honesty Rules",
    category: "daily-flow",
    summary:
      "Log daily effort in two taps with custom minute pills, streak-saving 2-minute minimums, honest avoid-habit slips, and 2-day backdating.",
    whyItMatters:
      "Habit tracking lasts when logging takes two taps on strong days and stays honest without inflating scores on rough days.",
    howToSteps: [
      "Tap +15 min, +30 min, +60 min, or Done on Today — or open the bottom + sheet to pick an activity and increment in two taps.",
      "Tap the 2-min minimum pill on exhausting days to keep your activity streak alive (+2 pts) and rescue Never miss twice without faking full-target completion.",
      "On avoid habits (such as No refined sugar), tap Kept once per day (+15 pts, repeat taps deduplicate) or tap Log slip to record a reset honestly.",
      "Backdate missed logs up to 2 days in the + sheet, or tap Undo on the toast banner right after logging to reverse minutes, points, and identity votes.",
    ],
    formulaOrExample:
      "2-min minimum: counts as a streak hit (+2 pts floor) while keeping is_met = false so 7d/30d consistency, Discipline Score, and the +20 all-due-met bonus stay uninflated. Avoid habit: Kept = max 1 entry/day (0m, +15 pts); Log slip = 0m, 0 pts, reverses any same-day Kept, and hard-resets the streak (never bridged by a freeze). Backdating: Today (0d) = full pts; Yesterday (-1d) = logged late + full pts; 2 days ago (-2d) = logged late + 0 pts; 3+ days ago or future = HTTP 422.",
    keywords: [
      "quick log",
      "two-tap",
      "+15m",
      "+30m",
      "+60m",
      "2-min minimum",
      "minimum",
      "avoid",
      "kept",
      "log slip",
      "slip",
      "backdate",
      "logged late",
      "yesterday",
      "undo",
      "timer",
      "idempotency",
      "honesty",
    ],
    videoChapterSeconds: 4.5,
  },
  {
    id: "master-plan-and-capacity",
    title: "100% Master Time Budget, Capacity Strip & Sunday Review",
    category: "planning",
    summary:
      "Split tracked daily hours across categories summing to 100%, surface unlogged drift, flag overloaded weekdays, and recalibrate every Sunday.",
    whyItMatters:
      "An unbounded to-do list hides overcommitment, whereas a 100% zero-sum budget and explicit unlogged bar expose trade-offs before the week starts.",
    howToSteps: [
      "Open Plan → Daily time budget, set tracked hours per day (10h / 600m default; seeded 40/30/20/10 split), and make category shares total 100%.",
      "Check the Monday – Sunday capacity strip to spot any weekday where scheduled duration habits plus planned tasks exceed your daily budget.",
      "Toggle Today, This week, Last 7 days, This month, and Last 30 days on Plan vs actual & unlogged time to inspect planned, logged, and unlogged bars.",
      "Complete the 5-minute Sunday weekly review with the 4-tile 7-day digest, Goldilocks target adjustments, Wins, Misses, and One adjustment for next week.",
    ],
    formulaOrExample:
      "10h/day = 600m daily budget (Core work 40% = 240m, Housekeeping 30% = 180m, Self-improvement 20% = 120m, Other 10% = 60m; non-100% totals return HTTP 422). Unlogged = max(0, Period Budget - Total Logged). Weekday Committed = sum(scheduled duration habit targets) + sum(non-archived task estimates); Overloaded when Committed > Daily Budget (e.g., 630m > 600m).",
    keywords: [
      "master plan",
      "time budget",
      "100%",
      "unlogged",
      "capacity strip",
      "overloaded",
      "monday",
      "sunday",
      "weekly review",
      "wins",
      "misses",
      "categories",
      "plan vs actual",
    ],
    videoChapterSeconds: 0,
  },
  {
    id: "consistency-score-and-points",
    title: "Discipline Score (0–100), Consistency, Streaks & Points",
    category: "scoring",
    summary:
      "See the exact weighted formula behind your 0–100 Discipline Score, trailing 7d/30d consistency, 1-day streak freezes, and target-capped points.",
    whyItMatters:
      "Reproducible formulas and daily point caps reward steady daily follow-through rather than marathon binge-logging.",
    howToSteps: [
      "Expand Discipline formula at the bottom of the Today hero card anytime to inspect each due habit's minute weight and 7-day met/due ratio.",
      "Track 7d % and 30d % consistency (days met / days due from creation date forward); habits younger than 7 days are never penalized for pre-creation days.",
      "Count on your streak freeze (1 available by default, up to 5) to bridge one missed past due day automatically; avoid-habit slips are never bridged.",
      "Open Me to check your Level (250 pts per level), 30-day chain grid, ScoreEvent ledger parity check, and 7 Personal Records.",
    ],
    formulaOrExample:
      "Discipline Score = round_half_up(100 * sum(w_i * (days_met_i / days_due_i)) / sum(w_i)), where w_i = daily_target minutes for duration habits and 15m for count, yes/no, or avoid habits. Example: Gym (w=60m, 5/6 due days met) + No refined sugar (w=15m, 6/7 due days met) = 100 * (50 + 12.86) / 75 = 84/100. Points: 1 pt/min capped at daily_target (300m logged on a 60m target = 60 pts), 15 pts check/avoid, +10 pts task, +20 pts hard task (2x), +20 pts all-due-met daily bonus, 250 pts/level.",
    keywords: [
      "discipline score",
      "0-100",
      "consistency",
      "7-day",
      "30-day",
      "days met",
      "days due",
      "weight",
      "15m",
      "points",
      "cap",
      "streak",
      "streak freeze",
      "level",
      "250",
      "personal records",
      "all-due-met",
    ],
    videoChapterSeconds: 26,
  },
  {
    id: "hard-task-and-reasons",
    title: "Daily Hard Task, 10-Minute Courage Timer & Postpone Reasons",
    category: "scoring",
    summary:
      "Break resistance on one daily hard task with a timestamp-tracked 10-minute sprint, 2x points (20 pts), carry-over counts, and 5 honest delay reasons.",
    whyItMatters:
      "Procrastination thrives on vague discomfort; starting a 10-minute sprint or naming the exact reason you delay turns avoidance into clear feedback.",
    howToSteps: [
      "Flag at most one uncomfortable task per day as your Daily Hard Task (Hard: 2x) when creating or scheduling tasks on Today.",
      "Tap Start 10-min timer to launch a tick-free 600-second sprint calculated from UTC timestamps, staying accurate even when your phone sleeps.",
      "Tap Finish 10-min sprint once 10:00 elapses to earn +10 bonus points right away, then tap Complete task (2x pts) to earn the remaining +10 points.",
      "When tapping Later to move a task, pick one of the 5 required honest reasons; Stride increments the carry-over count and updates your 100% breakdown on Me.",
    ],
    formulaOrExample:
      "Hard-task 2x cap = 20 pts total (vs. 10 pts standard task): 10-min timer (>= 600s) awards +10 pts start_timer_bonus + +10 pts task_complete = 20 pts; completing directly without the timer awards +10 pts task_complete + +10 pts hard_task_bonus = 20 pts (never 30 pts). Required postpone/decline reasons (Hamilton largest-remainder sum = 100%): Avoiding discomfort, Distracted, Underestimated time, Low energy, Real emergency.",
    keywords: [
      "hard task",
      "10-min timer",
      "10-minute",
      "600s",
      "courage timer",
      "2x points",
      "20 pts",
      "carry-over",
      "postpone",
      "later",
      "reasons",
      "avoiding discomfort",
      "distracted",
      "underestimated time",
      "low energy",
      "real emergency",
    ],
    videoChapterSeconds: 9.5,
  },
  {
    id: "goals-and-measurements",
    title: "Effort-Linked Goals, Outcome Metrics & Check-In Cadence",
    category: "goals",
    summary:
      "Connect daily habits (including avoid rules) to identity statements, increasing or decreasing numeric targets, due check-in cards, and SVG measurement trend charts.",
    whyItMatters:
      "Daily effort stays motivating when you watch your 7-day and 30-day habit consistency and identity votes move a real outcome line toward target.",
    howToSteps: [
      "Open Goals → Create goal linked to effort, enter your title, why, target date, and optional identity statement, and select the daily effort or avoid habits that drive the outcome.",
      "Add a metric with unit, direction (increase or decrease), baseline, target, valid min/max bounds, and check-in cadence.",
      "Enter new readings on the Measurements due today card on Today whenever your daily (1d), weekly (7d), every-two-weeks (14d), or monthly (30d) cadence is due.",
      "Inspect your SVG trend line, identity vote counter, and 5-state momentum signal beside each linked habit's 7d %, 30d %, and streak badges on Goals.",
    ],
    formulaOrExample:
      "Progress % (clamped 0–100, half-up nearest integer): Increase = round_half_up(100 * (latest - baseline) / (target - baseline)); Decrease = round_half_up(100 * (baseline - latest) / (baseline - target)). Example (decreasing weight): Baseline 74.0 kg -> Latest 71.2 kg toward Target 68.0 kg = (2.8 / 6.0) * 100 = 46.67% -> 47%. Valid bounds enforced (out-of-range or future dates return HTTP 422); cadences = 1d, 7d, 14d, 30d.",
    keywords: [
      "goals",
      "metrics",
      "measurements",
      "outcome",
      "trend",
      "cadence",
      "daily",
      "weekly",
      "every two weeks",
      "biweekly",
      "monthly",
      "increase",
      "decrease",
      "baseline",
      "target",
      "47%",
      "linked effort",
    ],
    videoChapterSeconds: 16,
  },
  {
    id: "family-and-privacy",
    title: "Family Task Requests, Counter-Proposals & Privacy Boundaries",
    category: "family-pwa",
    summary:
      "Collaborate on household task requests and 1-tap cheers without hijacking each other's schedules, while keeping personal measurements, scores, and logs private by default.",
    whyItMatters:
      "Household teamwork stays healthy when the recipient chooses how requests enter their budget and personal struggle or health metrics remain opt-in.",
    howToSteps: [
      "Create a household on Family (admin role) and invite members by email (always masked), then send task requests or 1-tap preset cheers to members who share summary stats.",
      "In Your task request inbox, select your own active category and planned date before tapping Accept into plan (accepting without a category returns HTTP 422).",
      "Tap Counter-propose date when that day's capacity is full, or tap Decline and pick one of the 5 required honest reason codes.",
      "Open Me → Household sharing controls to manage the 4 default-ON summary totals and 5 opt-in personal fields, export your JSON data, or delete your account.",
    ],
    formulaOrExample:
      "Recipient on-time rate = round_half_up(100 * completed_on_or_before_deadline / evaluated_accepted_requests). Privacy & fairness defaults on Me: 4 Default ON = points & level (capped at 1 pt/min up to daily_target), activity streaks (1-day default freeze), today plan-vs-actual totals, and status of tasks sent to you; 5 Opt-In OFF (omitted from family responses unless enabled) = body/goal measurements, personal task titles, raw time entries, 0–100 Discipline Score, and postpone-reason breakdown.",
    keywords: [
      "family",
      "household",
      "task request",
      "inbox",
      "accept",
      "counter-propose",
      "decline",
      "on-time rate",
      "privacy",
      "sharing",
      "opt-in",
      "default on",
      "points cap",
      "streak freeze",
      "export",
      "delete account",
    ],
    videoChapterSeconds: 21.5,
  },
  {
    id: "iphone-pwa-and-reminders",
    title: "iPhone Home Screen PWA, Offline Outbox, Reminders & Calendar",
    category: "family-pwa",
    summary:
      "Install Stride on your iPhone Home Screen, queue quick logs offline, set quiet-hours reminders, and block calendar time with zero OAuth calendar scopes.",
    whyItMatters:
      "Daily logging has to work offline in two taps, stay silent during sleep hours, and protect calendar privacy without broad third-party permissions.",
    howToSteps: [
      "In iPhone Safari (iOS 16.4+ over HTTPS), tap Share → Add to Home Screen and open Stride from the Home Screen icon for standalone mode and Web Push.",
      "Tap quick-log pills normally while offline; entries queue in the IndexedDB offline outbox and replay in FIFO order on reconnect with idempotency keys.",
      "In Me → Preferences, set quiet hours (22:00–07:00 default) and tap Enable Web Push reminders (or enable Email fallback) for morning, midday, and evening nudges.",
      "Tap Calendar (or Cal) on any habit or task to open a stateless Google Calendar template link (pre-filled from cue_time when set) or download an RFC 5545 .ics file with zero Calendar OAuth scopes.",
    ],
    formulaOrExample:
      "Quiet hours evaluate local half-open interval [quiet_start, quiet_end): with default 22:00–07:00, reminders at 22:00 or 23:00 are suppressed, while 07:00 and 08:00 deliver (setting start == end disables quiet hours). Offline outbox: FIFO replay deduplicated per (user_id, idempotency_key) so 3 queued offline logs replayed twice create 3 entries, never 6.",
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
    ],
    videoChapterSeconds: 26,
  },
  {
    id: "habit-playbook",
    title: "Habit Playbook: Cues, Stacking, Identity & Momentum",
    category: "daily-flow",
    summary:
      "How cue anchors, habit stacking, 2-minute rescues, identity votes, Goldilocks resizing, and plateau signals work together.",
    whyItMatters:
      "Small daily actions cast votes for who you are becoming, and rescuing a missed day immediately keeps compounding intact long before lagging outcome metrics move.",
    howToSteps: [
      "Open Plan → Activities & daily schedules, expand Optional cue, habit stack & swap, and set a cue time, location, stacked habit, reward bundle, or healthy swap.",
      "When an activity shows Never miss twice on Today, tap its 2-min button or log a full session to rescue the chain, cast an identity vote, and trigger your next stacked habit from the toast.",
      "Check Goals for 30-day identity votes and the Plateau of Latent Potential indicator, and use Plan's Sunday review digest to apply 1-tap Goldilocks target adjustments.",
    ],
    formulaOrExample:
      "Cue + Stack: After [Current Habit] at [Time / Place], I will [2-Minute Starter]\nNever Miss Twice: Prior due day missed/slip + Today met or 2-min -> Chain rescued\nGoldilocks 14d Resize: <50% consistency -> 0.75x target | >=90% + 5d streak -> 1.10x target\nPlateau of Latent Potential: >=75% 14d effort + <25% metric progress -> Stay the course",
    keywords: [
      "habits",
      "cue",
      "stack",
      "stacking",
      "identity",
      "votes",
      "never miss twice",
      "chain rescued",
      "goldilocks",
      "plateau",
      "friction",
      "swap",
      "cheers",
    ],
    videoChapterSeconds: 4.5,
  },
]);

export const HELP_TOOLTIP_LIST = deepFreeze([
  {
    topicId: "discipline-score",
    label: "Discipline Score (0–100)",
    body: "Measures your trailing 7-day habit consistency (days met divided by days due) on a reproducible 0–100 scale. Duration habits are weighted by their daily target minutes, while count, yes/no, and avoid habits each carry a 15-minute weight.",
    articleId: "consistency-score-and-points",
  },
  {
    topicId: "pace-and-catch-up",
    label: "Today's Pace & Catch-Up Step",
    body: "Compares your logged minutes so far against expected progress across your active window (07:00–22:00 by default). When you fall behind, Stride names one concrete next step from the category with the largest deficit.",
    articleId: "pace-and-core-loop",
  },
  {
    topicId: "hard-task-timer",
    label: "Daily Hard Task & 10-Min Timer",
    body: "Flag one uncomfortable task per day to track carry-over days and earn 20 points total (2x a standard 10-point task). Finishing the timestamp-based 10-minute courage timer banks the first +10 bonus points right away, and completing the task adds the remaining +10 points.",
    articleId: "hard-task-and-reasons",
  },
  {
    topicId: "quick-logging",
    label: "Quick Log (2-Min Minimum, Avoid & Late Rules)",
    body: "A 2-min minimum keeps your streak alive on rough days without inflating your 7-day consistency score, while avoid habits record one Kept per day (+15 pts) or an honest Log slip that resets the streak. Backdating yesterday earns full points, 2 days ago logs late at 0 points, and 3+ days ago is blocked.",
    articleId: "quick-logging-and-honesty",
  },
  {
    topicId: "capacity-strip",
    label: "Monday–Sunday Capacity Strip",
    body: "Sums scheduled duration-activity targets and planned task estimates for each weekday from Monday through Sunday. Any day where committed minutes strictly exceed your daily tracked-hours budget is flagged as overloaded before the week begins.",
    articleId: "master-plan-and-capacity",
  },
  {
    topicId: "master-time-budget",
    label: "100% Master Time Budget & Unlogged Bar",
    body: "Splits your daily tracked hours (10 hours / 600 minutes by default) across active categories that must total 100%. Remaining unlogged minutes stay visible as an explicit neutral bar so untracked drift cannot hide.",
    articleId: "master-plan-and-capacity",
  },
  {
    topicId: "sunday-weekly-review",
    label: "5-Minute Sunday Weekly Review",
    body: "Records your week's Wins, Misses, and One adjustment for next week so Monday starts calibrated. Saving the review can also apply updated 100% category allocations in one step.",
    articleId: "master-plan-and-capacity",
  },
  {
    topicId: "outcome-metrics",
    label: "Effort-Linked Outcome Metrics & Cadence",
    body: "Links daily effort and avoid habits (such as Gym and No refined sugar) directly to increasing or decreasing numeric targets. Check-in cards appear on Today whenever a metric's daily (1d), weekly (7d), every-two-weeks (14d), or monthly (30d) cadence comes due.",
    articleId: "goals-and-measurements",
  },
  {
    topicId: "task-requests",
    label: "Task Requests & Counter-Proposals",
    body: "Accepting a household request requires choosing your own active category and planned date so others cannot silently overload your week. When capacity is full, counter-propose a better date or decline with one of the 5 honest reason codes.",
    articleId: "family-and-privacy",
  },
  {
    topicId: "points-freezes-sharing",
    label: "Points Cap, Streak Freezes & Sharing Rules",
    body: "Duration points cap at each activity's daily target (logging 300 min on a 60-min target earns 60 pts), and your default 1-day streak freeze bridges one missed due day (never an avoid-habit slip). Household sharing enables 4 summary totals by default while keeping measurements, task titles, raw logs, discipline score, and postpone reasons opt-in only.",
    articleId: "family-and-privacy",
  },
  {
    topicId: "cue-stack-and-swap",
    label: "Cue, Habit Stack & Swap",
    body: "Pair a build habit with a specific time, place, or existing habit so logging the anchor offers a 1-tap prompt for the next routine. For avoid habits, write a low-friction swap plan to make the healthier choice easier in the moment.",
    articleId: "habit-playbook",
  },
  {
    topicId: "identity-and-plateau",
    label: "Identity Votes & Plateau Signal",
    body: "Every completed or 2-minute habit session casts an identity vote toward linked goals. When 14-day effort stays strong while outcome metrics lag, the Plateau of Latent Potential badge reminds you that results are quietly compounding.",
    articleId: "habit-playbook",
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
