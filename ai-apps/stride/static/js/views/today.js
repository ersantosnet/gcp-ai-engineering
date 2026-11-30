/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Today Screen: Weekly Execution Reality, Due Check-ins, Drift Recovery, Objective-Grouped Habits, Hard Task & Tasks */

import { renderObjectiveExecutionChart } from "../ui/charts.js";
import { clearChildren, el, renderCategoryDot, renderProgressBar } from "../ui/dom.js";
import { renderHelpTip } from "../ui/tooltip.js";
import {
  HARD_TIMER_TARGET_SECONDS,
  elapsedSeconds,
  formatHardTaskPrompt,
  formatHoursAgainstTarget,
  formatMinutesShort,
  formatPercent,
  formatScheduleSummary,
  formatTimerMmSs,
  formatUrgencyBadge,
  isHardTimerComplete,
  remainingTimerSeconds,
  shiftIsoDate,
} from "../ui/format.js";

const DAY_LETTERS = ["M", "T", "W", "T", "F", "S", "S"];
const DAY_NAMES = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
  "Sunday",
];

function resolveWeekdayIndexMondayZero(isoDate, fallbackIdx = 0) {
  if (typeof isoDate === "string" && /^\d{4}-\d{2}-\d{2}$/.test(isoDate)) {
    const [y, m, d] = isoDate.split("-").map(Number);
    const dt = new Date(Date.UTC(y, m - 1, d));
    if (
      !Number.isNaN(dt.getTime()) &&
      dt.getUTCFullYear() === y &&
      dt.getUTCMonth() === m - 1 &&
      dt.getUTCDate() === d
    ) {
      return (dt.getUTCDay() + 6) % 7;
    }
  }
  return ((fallbackIdx % 7) + 7) % 7;
}

function buildGoalTitleMap(today, state) {
  const map = new Map();
  const goalsList = Array.isArray(state?.goalsData?.goals) ? state.goalsData.goals : [];
  for (const item of goalsList) {
    const g = item?.goal || item;
    if (g && g.goal_id && g.title) {
      map.set(g.goal_id, g.title);
    }
  }
  const dueCheckpoints = Array.isArray(today?.due_checkpoints) ? today.due_checkpoints : [];
  for (const cp of dueCheckpoints) {
    if (cp && cp.goal_id && cp.goal_title && !map.has(cp.goal_id)) {
      map.set(cp.goal_id, cp.goal_title);
    }
  }
  const activities = Array.isArray(today?.activities) ? today.activities : [];
  for (const act of activities) {
    if (act && act.goal_id && act.goal_title && !map.has(act.goal_id)) {
      map.set(act.goal_id, act.goal_title);
    }
  }
  return map;
}

function renderFormulaDetails(formulaDisplay, doc) {
  if (!formulaDisplay || !Array.isArray(formulaDisplay.terms)) {
    return null;
  }
  const rows = formulaDisplay.terms.map((term) =>
    el(
      "tr",
      {},
      [
        el("td", { text: term.title || "Activity" }, [], doc),
        el("td", { className: "tabular-nums", text: `${term.weight ?? 15}m` }, [], doc),
        el(
          "td",
          {
            className: "tabular-nums",
            text: `${term.days_met ?? 0} / ${term.days_due ?? 0}`,
          },
          [],
          doc
        ),
      ],
      doc
    )
  );

  return el(
    "details",
    {},
    [
      el(
        "summary",
        {
          className: "caption-copy",
          text: `Discipline formula: ${formulaDisplay.score ?? 0}/100 across ${formulaDisplay.total_weight ?? 0}m weight`,
        },
        [],
        doc
      ),
      el(
        "table",
        { className: "formula-table" },
        [
          el(
            "thead",
            {},
            [
              el(
                "tr",
                {},
                [
                  el("th", { text: "Activity" }, [], doc),
                  el("th", { text: "Weight" }, [], doc),
                  el("th", { text: "7d Met/Due" }, [], doc),
                ],
                doc
              ),
            ],
            doc
          ),
          el("tbody", {}, rows, doc),
        ],
        doc
      ),
    ],
    doc
  );
}

function buildNextBestActionLogPayload(nba, matchedAct, localDate) {
  const kind = matchedAct?.kind || "duration";
  const categoryId = matchedAct?.category_id ?? null;
  if (kind === "avoid") {
    return {
      activity_id: nba.target_id,
      category_id: categoryId,
      minutes: 0,
      outcome: "kept",
      local_date: localDate,
      source: "next_best_action",
      title: matchedAct?.title || nba.title,
    };
  }
  if (kind === "count" || kind === "yes_no") {
    return {
      activity_id: nba.target_id,
      category_id: categoryId,
      minutes: 0,
      count_value: 1,
      outcome: "done",
      local_date: localDate,
      source: "next_best_action",
      title: matchedAct?.title || nba.title,
    };
  }
  const suggestedMin =
    Array.isArray(matchedAct?.quick_increments) && matchedAct.quick_increments.length > 0
      ? Math.max(1, Number(matchedAct.quick_increments[0]) || 15)
      : Math.max(5, Math.min(30, Number(matchedAct?.daily_target) || 15));
  return {
    activity_id: nba.target_id,
    category_id: categoryId,
    minutes: suggestedMin,
    outcome: "logged",
    local_date: localDate,
    source: "next_best_action",
    title: matchedAct?.title || nba.title,
  };
}

function renderExecutionRealityHeroCard(today, activities, tasks, actions, openHelp, doc) {
  const reality = today.execution_reality || {};
  const doneActions = Math.max(0, Math.round(Number(reality.done_actions ?? 0)));
  const minActions = Math.max(0, Math.round(Number(reality.minimum_rescued_actions ?? 0)));
  const missedActions = Math.max(0, Math.round(Number(reality.missed_actions ?? 0)));
  const leftActions = Math.max(0, Math.round(Number(reality.remaining_actions ?? 0)));
  const plannedActions = Math.max(
    0,
    Math.round(
      Number(
        reality.planned_actions ??
          doneActions + minActions + missedActions + leftActions
      )
    )
  );
  const adherencePct = Number.isFinite(Number(reality.adherence_pct))
    ? Math.round(Number(reality.adherence_pct))
    : 0;

  const realityTiles = [
    { label: "Done", value: String(doneActions), cls: "stat-tile stat-tile--done" },
    { label: "2-min", value: String(minActions), cls: "stat-tile stat-tile--minimum" },
    { label: "Missed", value: String(missedActions), cls: "stat-tile stat-tile--missed" },
    { label: "Left", value: String(leftActions), cls: "stat-tile stat-tile--left" },
  ].map((tile) =>
    el(
      "div",
      { className: tile.cls },
      [
        el("span", { className: "stat-tile__label", text: tile.label }, [], doc),
        el("span", { className: "stat-tile__value tabular-nums", text: tile.value }, [], doc),
      ],
      doc
    )
  );

  const chartNode =
    plannedActions > 0
      ? el(
          "div",
          { className: "chart-slot" },
          [
            renderObjectiveExecutionChart(
              doc,
              [
                {
                  goal_id: "weekly_reality",
                  title: "This week",
                  done_actions: doneActions,
                  minimum_rescued_actions: minActions,
                  missed_actions: missedActions,
                  left_actions: leftActions,
                  planned_actions: plannedActions,
                  adherence_pct: adherencePct,
                },
              ],
              { width: 320 }
            ),
          ],
          doc
        )
      : el(
          "p",
          {
            className: "muted-copy",
            text: "No planned actions due yet this week. Start an objective to build your weekly plan.",
          },
          [],
          doc
        );

  const nba =
    reality.next_best_action && typeof reality.next_best_action === "object"
      ? reality.next_best_action
      : null;
  let nbaStrip = null;
  if (nba && nba.title) {
    const matchedAct = activities.find((a) => a.activity_id === nba.target_id) || null;
    const matchedTask = tasks.find((t) => t.task_id === nba.target_id) || null;
    let ctaLabel = "Log action";
    if (nba.kind === "checkpoint") {
      ctaLabel = "Start Check-in";
    } else if (nba.kind === "task") {
      ctaLabel = "Complete task";
    } else if (matchedAct?.kind === "duration") {
      const inc =
        Array.isArray(matchedAct.quick_increments) && matchedAct.quick_increments.length > 0
          ? Math.max(1, Number(matchedAct.quick_increments[0]) || 15)
          : Math.max(5, Math.min(30, Number(matchedAct.daily_target) || 15));
      ctaLabel = `+${inc} min`;
    } else if (matchedAct?.kind === "avoid") {
      ctaLabel = "Mark kept";
    } else if (matchedAct?.kind === "count") {
      ctaLabel = "+1 rep";
    } else {
      ctaLabel = "Mark done";
    }

    nbaStrip = el(
      "div",
      { className: "nba-strip", dataset: { nbaKind: nba.kind || "habit" } },
      [
        el(
          "div",
          { className: "nba-strip__copy" },
          [
            el("span", { className: "badge-chip badge-chip--info", text: "Next best action" }, [], doc),
            el("strong", { className: "nba-strip__title", text: nba.title }, [], doc),
            nba.reason
              ? el("span", { className: "caption-copy", text: nba.reason }, [], doc)
              : null,
          ],
          doc
        ),
        el(
          "button",
          {
            type: "button",
            className: "pill-btn pill-btn--primary pill-btn--compact tabular-nums",
            text: ctaLabel,
            on: {
              click: (evt) => {
                if (nba.kind === "checkpoint" && nba.target_id) {
                  actions?.onOpenCheckpoint?.(nba.target_id, { triggerEl: evt.currentTarget });
                } else if (nba.kind === "task" && nba.target_id) {
                  actions?.onCompleteTask?.(nba.target_id, {
                    actual_minutes: matchedTask?.estimated_minutes || 15,
                    title: nba.title,
                  });
                } else {
                  actions?.onQuickLog?.(
                    buildNextBestActionLogPayload(nba, matchedAct, today.local_date)
                  );
                }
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

  const resolvedScore = today.discipline_score ?? today.formula_display?.score ?? 0;

  return el(
    "article",
    { className: "card card--hero", attrs: { "aria-labelledby": "today-reality-heading" } },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el(
            "div",
            { className: "heading-with-tip" },
            [
              el(
                "h2",
                { id: "today-reality-heading", className: "card-title", text: "Weekly execution reality" },
                [],
                doc
              ),
              renderHelpTip("execution-reality", { onOpenArticle: openHelp }, doc),
            ],
            doc
          ),
          el(
            "span",
            {
              className:
                adherencePct >= 80
                  ? "badge-chip badge-chip--success tabular-nums"
                  : adherencePct >= 60
                    ? "badge-chip badge-chip--info tabular-nums"
                    : "badge-chip badge-chip--warning tabular-nums",
              text: `${adherencePct}% adherence`,
            },
            [],
            doc
          ),
        ],
        doc
      ),
      el(
        "div",
        {
          className: "execution-reality-grid",
          role: "group",
          ariaLabel: "Weekly execution counts: done, 2-min, missed, left",
        },
        realityTiles,
        doc
      ),
      chartNode,
      nbaStrip,
      el("hr", { className: "card-divider" }, [], doc),
      el(
        "div",
        { className: "heading-with-tip" },
        [
          el(
            "span",
            {
              className: "field-label tabular-nums",
              text: `Discipline score: ${resolvedScore}/100`,
            },
            [],
            doc
          ),
          renderHelpTip("discipline-score", { onOpenArticle: openHelp }, doc),
        ],
        doc
      ),
      renderFormulaDetails(today.formula_display, doc),
    ],
    doc
  );
}

function renderDueCheckinsBanner(dueCheckpoints, actions, doc) {
  const list = Array.isArray(dueCheckpoints) ? dueCheckpoints : [];
  if (list.length === 0) {
    return null;
  }
  const rows = list.map((cp) => {
    const overdueDays = Math.max(0, Math.round(Number(cp.days_overdue ?? 0)));
    const dueLabel =
      overdueDays > 0
        ? `${overdueDays}d overdue`
        : cp.next_checkpoint_date
          ? `Due ${cp.next_checkpoint_date}`
          : "Due now";
    return el(
      "div",
      { className: "checkin-banner-row" },
      [
        el(
          "div",
          { className: "checkin-banner-row__copy" },
          [
            el("strong", { className: "activity-title", text: cp.goal_title || "Objective" }, [], doc),
            el(
              "span",
              {
                className: "caption-copy tabular-nums",
                text: cp.active_phase_title
                  ? `${cp.active_phase_title} \u00B7 ${dueLabel}`
                  : dueLabel,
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
            className: "pill-btn pill-btn--primary pill-btn--compact",
            text: "Start Check-in",
            dataset: { checkpointGoalId: cp.goal_id || "" },
            on: {
              click: (evt) =>
                actions?.onOpenCheckpoint?.(cp.goal_id, { triggerEl: evt.currentTarget }),
            },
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
    { className: "card card--callout due-checkins-banner", attrs: { "aria-label": "Due objective check-ins" } },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el("h2", { className: "card-title", text: "Check-ins due" }, [], doc),
          el(
            "span",
            { className: "badge-chip badge-chip--info tabular-nums", text: `${list.length} due` },
            [],
            doc
          ),
        ],
        doc
      ),
      el("div", { className: "form-stack" }, rows, doc),
    ],
    doc
  );
}

function renderDriftRecoveryBanner(today, activities, actions, doc) {
  const reality = today.execution_reality || {};
  const isDriftActive =
    reality.drift_alert_active === true || reality.drift_alert === true;
  const isRecoveryActive = reality.recovery_active === true;

  if (isDriftActive) {
    const adherencePct = Math.round(Number(reality.adherence_pct ?? 0));
    const thresholdPct = Math.round(Number(reality.drift_threshold_pct ?? 60));
    return el(
      "article",
      { className: "card card--callout drift-alert-banner", role: "status" },
      [
        el(
          "div",
          { className: "card-header" },
          [
            el("h2", { className: "card-title", text: "Weekly rhythm drifted" }, [], doc),
            el(
              "span",
              {
                className: "badge-chip badge-chip--warning tabular-nums",
                text: `${adherencePct}% vs ${thresholdPct}% floor`,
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
            className: "muted-copy",
            text: "Heavy weeks happen. Reset friction with a calm 7-day Recovery where 2-minute starters count as full adherence.",
          },
          [],
          doc
        ),
        el(
          "div",
          { className: "pill-row" },
          [
            el(
              "button",
              {
                type: "button",
                className: "pill-btn pill-btn--primary",
                text: "Start 7-day Recovery",
                on: {
                  click: () =>
                    actions?.onEnterRecovery?.({
                      localDate: today.local_date,
                      activities,
                    }),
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

  if (isRecoveryActive) {
    return el(
      "article",
      { className: "card recovery-active-banner", role: "status" },
      [
        el(
          "div",
          { className: "card-header" },
          [
            el("h2", { className: "card-title", text: "7-day Recovery active" }, [], doc),
            el("span", { className: "badge-chip badge-chip--info", text: "2-min = full credit" }, [], doc),
          ],
          doc
        ),
        el(
          "p",
          {
            className: "muted-copy",
            text: "Keep showing up with your 2-minute starters this week to protect your rhythm with zero penalty.",
          },
          [],
          doc
        ),
      ],
      doc
    );
  }

  return null;
}

function renderHardTaskCard(hardTask, tone, nowMs, actions, openHelp, doc) {
  if (!hardTask) {
    return null;
  }
  const startedAt = hardTask.hard_timer_started_at;
  const completedAt = hardTask.hard_timer_completed_at;
  const elapsed = startedAt ? elapsedSeconds(startedAt, nowMs) : 0;
  const remaining = startedAt
    ? remainingTimerSeconds(startedAt, nowMs, HARD_TIMER_TARGET_SECONDS)
    : HARD_TIMER_TARGET_SECONDS;
  const timerDone =
    Boolean(completedAt) ||
    (Boolean(startedAt) && isHardTimerComplete(startedAt, nowMs, HARD_TIMER_TARGET_SECONDS));

  const controls = [];
  if (!startedAt && !completedAt) {
    controls.push(
      el(
        "button",
        {
          type: "button",
          className: "pill-btn pill-btn--primary",
          text: "Start 10-min timer",
          on: { click: () => actions?.onHardTimer?.(hardTask.task_id, "start") },
        },
        [],
        doc
      )
    );
  } else if (!completedAt) {
    controls.push(
      el(
        "button",
        {
          type: "button",
          className: timerDone ? "pill-btn pill-btn--primary tabular-nums" : "pill-btn tabular-nums",
          text: timerDone
            ? `Finish 10-min sprint (${formatTimerMmSs(elapsed)} elapsed)`
            : `Timer ${formatTimerMmSs(remaining)} left — Finish sprint`,
          on: { click: () => actions?.onHardTimer?.(hardTask.task_id, "finish") },
        },
        [],
        doc
      )
    );
  }

  controls.push(
    el(
      "button",
      {
        type: "button",
        className: "pill-btn",
        text: "Complete task (2x pts)",
        on: {
          click: () =>
            actions?.onCompleteTask?.(hardTask.task_id, {
              actual_minutes: hardTask.estimated_minutes || 30,
              title: hardTask.title,
            }),
        },
      },
      [],
      doc
    )
  );

  return el(
    "article",
    { className: "card card--callout" },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el(
            "div",
            { className: "heading-with-tip" },
            [
              el("h2", { className: "card-title", text: `Hard task: ${hardTask.title}` }, [], doc),
              renderHelpTip("hard-task-timer", { onOpenArticle: openHelp }, doc),
            ],
            doc
          ),
          el("span", { className: "badge-chip badge-chip--warning", text: "2x points" }, [], doc),
        ],
        doc
      ),
      el("p", { className: "muted-copy tabular-nums", text: formatHardTaskPrompt(hardTask, tone) }, [], doc),
      el("div", { className: "pill-row" }, controls, doc),
    ],
    doc
  );
}

function renderDueMeasurementCards(dueList, localDate, actions, doc) {
  if (!Array.isArray(dueList) || dueList.length === 0) {
    return null;
  }
  const rows = dueList.map((dm, idx) => {
    const safeMetricId = String(dm.metric_id || idx).replace(/[^a-zA-Z0-9_-]/g, "");
    const inputId = `today-due-metric-${safeMetricId}-${idx}`;
    const valInput = el(
      "input",
      {
        id: inputId,
        type: "number",
        step: "any",
        required: true,
        className: "text-input tabular-nums",
        placeholder: `Value (${dm.unit || ""})`,
        ariaLabel: `${dm.metric_name} value in ${dm.unit || "units"}`,
      },
      [],
      doc
    );
    return el(
      "form",
      {
        className: "form-stack",
        on: {
          submit: (e) => {
            e.preventDefault();
            const raw = String(valInput.value ?? "").trim();
            if (!raw) return;
            const v = Number(raw);
            if (!Number.isFinite(v)) return;
            actions?.onLogMeasurement?.(dm.metric_id, {
              value: v,
              local_date: localDate,
            });
          },
        },
      },
      [
        el(
          "div",
          { className: "card-header" },
          [
            el("h3", { className: "activity-title", text: `${dm.goal_title}: ${dm.metric_name}` }, [], doc),
            el("span", { className: "badge-chip badge-chip--info", text: `${dm.cadence} due` }, [], doc),
          ],
          doc
        ),
        el(
          "div",
          { className: "form-row" },
          [
            valInput,
            el("button", { type: "submit", className: "pill-btn pill-btn--primary", text: "Record result" }, [], doc),
          ],
          doc
        ),
      ],
      doc
    );
  });

  return el(
    "article",
    { className: "card" },
    [
      el("h2", { className: "card-title", text: "Measurements due today" }, [], doc),
      ...rows,
    ],
    doc
  );
}

function renderMissTwiceBadge(act, doc) {
  if (act.rescued_miss_twice_today === true) {
    return el("span", { className: "badge-chip badge-chip--success", text: "Chain rescued" }, [], doc);
  }
  if (act.at_risk_of_miss_twice === true) {
    return el("span", { className: "badge-chip badge-chip--warning", text: "Never miss twice" }, [], doc);
  }
  return null;
}

function renderHabitMetadataBadges(act, localDate, doc) {
  const badges = [];
  if (act.phase_title) {
    badges.push(el("span", { className: "badge-chip", text: act.phase_title }, [], doc));
  }
  if (act.urgency_state) {
    const urg = formatUrgencyBadge(
      act.urgency_state,
      act.days_left_in_window,
      act.unrecoverable_misses
    );
    badges.push(el("span", { className: urg.badgeClass, text: urg.label }, [], doc));
  }
  const mode = act.schedule_mode || "fixed_days";
  if (mode !== "fixed_days") {
    const winDone = Math.max(0, Math.round(Number(act.window_done ?? 0)));
    const winTarget = Math.max(
      1,
      Math.round(Number(act.window_target ?? act.frequency_target ?? 1))
    );
    badges.push(
      el(
        "span",
        { className: "badge-chip tabular-nums", text: `${winDone}/${winTarget} window` },
        [],
        doc
      )
    );
  }
  if (
    typeof act.recovery_until_date === "string" &&
    act.recovery_until_date &&
    (!localDate || act.recovery_until_date >= localDate)
  ) {
    badges.push(
      el("span", { className: "badge-chip badge-chip--info", text: "Recovery" }, [], doc)
    );
  }
  if (Number(act.identity_votes_total ?? 0) > 0) {
    badges.push(
      el(
        "span",
        {
          className: "badge-chip tabular-nums",
          text: `${Math.round(Number(act.identity_votes_total))} reps`,
        },
        [],
        doc
      )
    );
  }
  const missTwice = renderMissTwiceBadge(act, doc);
  if (missTwice) {
    badges.push(missTwice);
  }
  return badges;
}

function renderIfThenCallout(act, doc) {
  const plans = Array.isArray(act.surfaced_if_then_plans) ? act.surfaced_if_then_plans : [];
  const valid = plans.filter((p) => p && (p.trigger || p.action));
  if (valid.length === 0) {
    return null;
  }
  return el(
    "div",
    { className: "if-then-callout", role: "note" },
    [
      el("strong", { className: "if-then-callout__label", text: "Backup plan" }, [], doc),
      ...valid.map((plan) =>
        el(
          "p",
          {
            className: "if-then-callout__rule",
            text: `If ${plan.trigger || "plans shift"} \u2192 ${plan.action || "use 2-min starter"}`,
          },
          [],
          doc
        )
      ),
    ],
    doc
  );
}

function renderBuildCueLine(act, doc) {
  const segments = [
    act.schedule_mode && act.schedule_mode !== "fixed_days" ? formatScheduleSummary(act) : "",
    act.cue_time ? `Cue ${act.cue_time}` : "",
    act.cue_location ? String(act.cue_location) : "",
    act.stack_after_label ? `After ${act.stack_after_label}` : "",
    act.reward_bundle ? `Pair: ${act.reward_bundle}` : "",
    act.identity_statement ? `Identity: ${act.identity_statement}` : "",
  ].filter(Boolean);
  if (segments.length === 0) {
    return null;
  }
  return el(
    "p",
    { className: "activity-cue muted-copy", text: segments.join(" \u00B7 ") },
    [],
    doc
  );
}

function renderCheerStripCard(recentCheers, doc) {
  if (!Array.isArray(recentCheers) || recentCheers.length === 0) {
    return null;
  }
  const rows = recentCheers.slice(0, 3).map((c) =>
    el(
      "li",
      { className: "cheer-row" },
      [
        el(
          "span",
          {
            className: "muted-copy",
            text: `${c.sender_display_name || "Member"}: ${c.label || "Cheered your consistency"}`,
          },
          [],
          doc
        ),
        c.local_date
          ? el("span", { className: "sender-pill tabular-nums", text: c.local_date }, [], doc)
          : null,
      ],
      doc
    )
  );
  return el(
    "article",
    { className: "card cheer-strip-card", ariaLabel: "Household cheers" },
    [
      el("h2", { className: "card-title", text: "Household cheers" }, [], doc),
      el("ul", { className: "cheer-list" }, rows, doc),
    ],
    doc
  );
}

function renderActivityQuickLogCard(act, localDate, activeTimers, nowMs, actions, doc) {
  const kind = act.kind || "duration";
  const color = act.category_color || "#6C9E78";
  const categoryId = act.category_id ?? null;
  const activeStartIso = activeTimers && activeTimers[act.activity_id];
  const metaBadges = renderHabitMetadataBadges(act, localDate, doc);
  const ifThenCallout = renderIfThenCallout(act, doc);

  if (kind === "avoid") {
    const outcomeBadge =
      act.today_outcome === "kept"
        ? "Kept today"
        : act.today_outcome === "slip"
          ? "Slip logged"
          : `${act.current_streak ?? 0}d streak`;
    const badgeClass =
      act.today_outcome === "slip"
        ? "badge-chip badge-chip--danger tabular-nums"
        : "badge-chip badge-chip--self tabular-nums";
    const keptRatioBadge =
      Number(act.avoid_days_due ?? 0) > 0
        ? el(
            "span",
            {
              className: "badge-chip tabular-nums",
              text: `${act.avoid_days_kept ?? 0}/${act.avoid_days_due ?? 0} kept`,
            },
            [],
            doc
          )
        : null;

    return el(
      "article",
      { className: "card activity-card", dataset: { activityId: act.activity_id || "" } },
      [
        el(
          "div",
          { className: "card-header" },
          [
            el("h3", { className: "activity-title", text: act.title }, [], doc),
            el(
              "div",
              { className: "top-bar__badges" },
              [...metaBadges, keptRatioBadge, el("span", { className: badgeClass, text: outcomeBadge }, [], doc)],
              doc
            ),
          ],
          doc
        ),
        act.friction_plan
          ? el("p", { className: "activity-cue muted-copy", text: `Swap: ${act.friction_plan}` }, [], doc)
          : null,
        ifThenCallout,
        el(
          "div",
          { className: "pill-row" },
          [
            el(
              "button",
              {
                type: "button",
                className: act.today_outcome === "kept" ? "pill-btn is-active" : "pill-btn",
                text: "Kept",
                on: {
                  click: () =>
                    actions?.onQuickLog?.({
                      activity_id: act.activity_id,
                      category_id: categoryId,
                      minutes: 0,
                      outcome: "kept",
                      local_date: localDate,
                      source: "quick_card",
                      title: act.title,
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
                className: "pill-btn pill-btn--danger",
                text: "Log slip",
                on: {
                  click: () =>
                    actions?.onQuickLog?.({
                      activity_id: act.activity_id,
                      category_id: categoryId,
                      minutes: 0,
                      outcome: "slip",
                      local_date: localDate,
                      source: "quick_card",
                      title: act.title,
                    }),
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

  const cueLine = renderBuildCueLine(act, doc);

  if (kind === "count" || kind === "yes_no") {
    const target = Math.max(1, Number(act.daily_target || 1));
    const countLogged = Number(act.logged_today_count || (act.is_met_today ? target : 0));
    const pct = Math.min(100, Math.round((countLogged / target) * 100));
    const unitSuffix = act.target_unit ? ` ${act.target_unit}` : "";
    const pills = [
      el(
        "button",
        {
          type: "button",
          className: "pill-btn pill-btn--primary",
          text: kind === "count" ? "+1" : "Done",
          on: {
            click: () =>
              actions?.onQuickLog?.({
                activity_id: act.activity_id,
                category_id: categoryId,
                minutes: 0,
                count_value: 1,
                outcome: "done",
                local_date: localDate,
                source: "quick_card",
                title: act.title,
              }),
          },
        },
        [],
        doc
      ),
    ];
    if (act.minimum_version) {
      pills.push(
        el(
          "button",
          {
            type: "button",
            className: "pill-btn",
            text: `2-min: ${act.minimum_version}`,
            on: {
              click: () =>
                actions?.onQuickLog?.({
                  activity_id: act.activity_id,
                  category_id: categoryId,
                  minutes: 2,
                  outcome: "minimum",
                  local_date: localDate,
                  source: "quick_card",
                  title: act.title,
                }),
            },
          },
          [],
          doc
        )
      );
    }

    return el(
      "article",
      { className: "card activity-card", dataset: { activityId: act.activity_id || "" } },
      [
        el(
          "div",
          { className: "card-header" },
          [
            el(
              "h3",
              {
                className: "activity-title tabular-nums",
                text:
                  kind === "count"
                    ? `${act.title} — ${countLogged} / ${target}${unitSuffix}`
                    : act.title,
              },
              [],
              doc
            ),
            el(
              "div",
              { className: "top-bar__badges" },
              [
                ...metaBadges,
                el(
                  "span",
                  { className: "activity-pct tabular-nums", text: act.is_met_today ? "Done" : formatPercent(pct) },
                  [],
                  doc
                ),
              ],
              doc
            ),
          ],
          doc
        ),
        cueLine,
        ifThenCallout,
        renderProgressBar({ value: countLogged, max: target, color }, doc),
        el("div", { className: "pill-row" }, pills, doc),
      ],
      doc
    );
  }

  const targetMin = Math.max(1, Number(act.daily_target || 60));
  const loggedMin = Math.max(0, Number(act.logged_today_minutes || 0));
  const pct = Math.min(100, Math.round((loggedMin / targetMin) * 100));
  const increments =
    Array.isArray(act.quick_increments) && act.quick_increments.length > 0
      ? act.quick_increments
      : [15, 30];
  const remainingMin = Math.max(5, targetMin - loggedMin);

  const pills = increments.map((inc) =>
    el(
      "button",
      {
        type: "button",
        className: "pill-btn tabular-nums",
        text: `+${inc} min`,
        on: {
          click: () =>
            actions?.onQuickLog?.({
              activity_id: act.activity_id,
              category_id: categoryId,
              minutes: Number(inc),
              outcome: "logged",
              local_date: localDate,
              source: "quick_card",
              title: act.title,
            }),
        },
      },
      [],
      doc
    )
  );

  pills.push(
    el(
      "button",
      {
        type: "button",
        className: "pill-btn",
        text: "Done",
        on: {
          click: () =>
            actions?.onQuickLog?.({
              activity_id: act.activity_id,
              category_id: categoryId,
              minutes: remainingMin,
              outcome: "done",
              local_date: localDate,
              source: "quick_card",
              title: act.title,
            }),
        },
      },
      [],
      doc
    )
  );

  if (act.minimum_version && !act.is_met_today) {
    pills.push(
      el(
        "button",
        {
          type: "button",
          className: "pill-btn",
          text: `2-min: ${act.minimum_version}`,
          title: act.minimum_version,
          on: {
            click: () =>
              actions?.onQuickLog?.({
                activity_id: act.activity_id,
                category_id: categoryId,
                minutes: 2,
                outcome: "minimum",
                local_date: localDate,
                source: "quick_card",
                title: act.title,
              }),
          },
        },
        [],
        doc
      )
    );
  }

  if (activeStartIso) {
    const timerSec = elapsedSeconds(activeStartIso, nowMs);
    const timerMin = Math.max(1, Math.round(timerSec / 60));
    pills.push(
      el(
        "button",
        {
          type: "button",
          className: "pill-btn pill-btn--primary tabular-nums",
          text: `Stop & log (${formatTimerMmSs(timerSec)})`,
          on: {
            click: () =>
              actions?.onStopActivityTimer?.(act, activeStartIso, timerMin, localDate),
          },
        },
        [],
        doc
      )
    );
  } else {
    pills.push(
      el(
        "button",
        {
          type: "button",
          className: "pill-btn",
          text: "Timer",
          on: { click: () => actions?.onStartActivityTimer?.(act.activity_id) },
        },
        [],
        doc
      )
    );
  }

  pills.push(
    el(
      "button",
      {
        type: "button",
        className: "pill-btn pill-btn--compact",
        text: "Calendar",
        on: {
          click: (evt) =>
            actions?.onOpenCalendar?.({
              title: act.title,
              date: localDate,
              startHhmm: act.cue_time || "09:00",
              minutes: remainingMin,
              activityId: act.activity_id,
              triggerEl: evt.currentTarget,
            }),
        },
      },
      [],
      doc
    )
  );

  return el(
    "article",
    { className: "card activity-card", dataset: { activityId: act.activity_id || "" } },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el(
            "h3",
            {
              className: "activity-title tabular-nums",
              text: `${act.title} — ${formatMinutesShort(loggedMin)} / ${targetMin} min`,
            },
            [],
            doc
          ),
          el(
            "div",
            { className: "top-bar__badges" },
            [
              ...metaBadges,
              el("span", { className: "activity-pct tabular-nums", text: formatPercent(pct) }, [], doc),
            ],
            doc
          ),
        ],
        doc
      ),
      cueLine,
      ifThenCallout,
      renderProgressBar({ value: loggedMin, max: targetMin, color }, doc),
      el("div", { className: "pill-row" }, pills, doc),
    ],
    doc
  );
}

function groupActivitiesByObjective(activities, goalTitleMap) {
  const goalGroups = new Map();
  const general = [];
  for (const act of activities) {
    if (!act) continue;
    if (act.goal_id) {
      if (!goalGroups.has(act.goal_id)) {
        goalGroups.set(act.goal_id, {
          goalId: act.goal_id,
          title: goalTitleMap.get(act.goal_id) || "Objective",
          items: [],
        });
      }
      goalGroups.get(act.goal_id).items.push(act);
    } else {
      general.push(act);
    }
  }
  const ordered = [...goalGroups.values()];
  if (general.length > 0) {
    ordered.push({
      goalId: null,
      title: "General habits",
      items: general,
    });
  }
  return ordered;
}

function renderTasksCard(today, categories, activeGoals, goalTitleMap, actions, openHelp, includeHardTaskTip, doc) {
  const tasks = Array.isArray(today.tasks) ? today.tasks : [];
  const localDate = today.local_date || "2026-11-22";

  const rows = tasks.map((task) => {
    const isDone = task.status === "done";
    const isOverdue = !isDone && typeof task.due_date === "string" && task.due_date && task.due_date < localDate;
    const titleChildren = [
      el(
        "span",
        { className: isDone ? "task-title is-done" : "task-title", text: task.title },
        [],
        doc
      ),
    ];
    if (task.phase_label) {
      titleChildren.push(
        el("span", { className: "badge-chip", text: task.phase_label }, [], doc)
      );
    } else if (task.goal_id && goalTitleMap.has(task.goal_id)) {
      titleChildren.push(
        el("span", { className: "badge-chip", text: goalTitleMap.get(task.goal_id) }, [], doc)
      );
    }
    if (isOverdue) {
      titleChildren.push(
        el("span", { className: "badge-chip badge-chip--danger", text: "Overdue" }, [], doc)
      );
    }
    if (task.sender_name) {
      titleChildren.push(
        el("span", { className: "sender-pill", text: `from ${task.sender_name}` }, [], doc)
      );
    }
    if (task.carry_over_count > 0) {
      titleChildren.push(
        el(
          "span",
          {
            className: "badge-chip badge-chip--warning tabular-nums",
            text: `carried ${task.carry_over_count}x`,
          },
          [],
          doc
        )
      );
    }

    const rowActions = [renderCategoryDot(task.category_color || "#2F66D0", 11, doc)];
    if (!isDone) {
      rowActions.push(
        el(
          "button",
          {
            type: "button",
            className: "icon-pill-btn",
            text: "Later",
            ariaLabel: `Postpone ${task.title}`,
            on: {
              click: (evt) =>
                actions?.onPromptPostponeTask?.(
                  task,
                  shiftIsoDate(localDate, 1),
                  evt.currentTarget
                ),
            },
          },
          [],
          doc
        ),
        el(
          "button",
          {
            type: "button",
            className: "icon-pill-btn",
            text: "Cal",
            ariaLabel: `Time-block ${task.title} on calendar`,
            on: {
              click: (evt) =>
                actions?.onOpenCalendar?.({
                  title: task.title,
                  date: task.planned_date || localDate,
                  minutes: task.estimated_minutes || 30,
                  taskId: task.task_id,
                  triggerEl: evt.currentTarget,
                }),
            },
          },
          [],
          doc
        )
      );
    }

    return el(
      "li",
      { className: "task-row" },
      [
        el(
          "button",
          {
            type: "button",
            className: isDone ? "task-check-btn is-done" : "task-check-btn",
            disabled: isDone,
            ariaLabel: isDone ? `${task.title} completed` : `Complete ${task.title}`,
            attrs: { "aria-pressed": isDone ? "true" : "false" },
            on: {
              click: () => {
                if (!isDone) {
                  actions?.onCompleteTask?.(task.task_id, {
                    actual_minutes: task.estimated_minutes || 15,
                    title: task.title,
                  });
                }
              },
            },
          },
          [
            el(
              "span",
              { className: "task-check-disc", text: isDone ? "✓" : "", attrs: { "aria-hidden": "true" } },
              [],
              doc
            ),
          ],
          doc
        ),
        el("div", { className: "task-title-wrap" }, titleChildren, doc),
        el("div", { className: "task-actions" }, rowActions, doc),
      ],
      doc
    );
  });

  const catList = (Array.isArray(categories) ? categories : []).filter(
    (c) => c && c.category_id && !c.archived
  );
  const goalList = (Array.isArray(activeGoals) ? activeGoals : []).filter(
    (g) => g && g.goal_id && g.status !== "archived"
  );
  const defaultCatVal = catList[0]?.category_id || "";
  const defaultGoalVal = !defaultCatVal && goalList.length > 0 ? goalList[0].goal_id : "";

  const titleInput = el(
    "input",
    {
      id: "today-task-title",
      type: "text",
      className: "text-input",
      placeholder: "Add a task (link an objective or life area)",
      required: true,
      ariaLabel: "New task title",
    },
    [],
    doc
  );
  const catSelect = el(
    "select",
    {
      id: "today-task-category",
      className: "select-input",
      value: defaultCatVal,
      ariaLabel: "Task life area (optional)",
    },
    [
      el("option", { value: "", text: "No life area (optional)", selected: defaultCatVal === "" }, [], doc),
      ...catList.map((c) =>
        el(
          "option",
          { value: c.category_id, text: c.name, selected: c.category_id === defaultCatVal },
          [],
          doc
        )
      ),
    ],
    doc
  );
  const goalSelect = el(
    "select",
    {
      id: "today-task-goal",
      className: "select-input",
      value: defaultGoalVal,
      ariaLabel: "Task objective (optional)",
    },
    [
      el("option", { value: "", text: "No objective (optional)", selected: defaultGoalVal === "" }, [], doc),
      ...goalList.map((g) =>
        el(
          "option",
          { value: g.goal_id, text: g.title || g.goal_id, selected: g.goal_id === defaultGoalVal },
          [],
          doc
        )
      ),
    ],
    doc
  );
  const minInput = el(
    "input",
    {
      id: "today-task-minutes",
      type: "number",
      className: "text-input tabular-nums",
      min: 5,
      max: 480,
      value: 30,
      ariaLabel: "Estimated minutes",
    },
    [],
    doc
  );
  let hardFlag = false;
  const hardToggle = el(
    "button",
    {
      type: "button",
      role: "switch",
      className: "switch-btn",
      text: "Hard: Off",
      attrs: { "aria-checked": "false" },
      on: {
        click: () => {
          hardFlag = !hardFlag;
          hardToggle.setAttribute("aria-checked", hardFlag ? "true" : "false");
          hardToggle.textContent = hardFlag ? "Hard: 2x" : "Hard: Off";
        },
      },
    },
    [],
    doc
  );
  const formNote = el(
    "p",
    { className: "caption-copy", text: "", hidden: true },
    [],
    doc
  );

  const addForm = el(
    "form",
    {
      className: "form-stack",
      on: {
        submit: (e) => {
          e.preventDefault();
          const trimmed = titleInput.value.trim();
          const chosenCat = catSelect.value || null;
          const chosenGoal = goalSelect.value || null;
          if (!trimmed) return;
          if (!chosenCat && !chosenGoal) {
            formNote.textContent = "Choose an objective or a life area to attach this task.";
            formNote.hidden = false;
            return;
          }
          formNote.hidden = true;
          actions?.onCreateTask?.({
            title: trimmed,
            category_id: chosenCat,
            goal_id: chosenGoal,
            planned_date: localDate,
            due_date: localDate,
            estimated_minutes: Math.max(5, Number(minInput.value) || 30),
            is_hard_task: hardFlag,
          });
          titleInput.value = "";
        },
      },
    },
    [
      titleInput,
      el("div", { className: "form-row" }, [goalSelect, catSelect], doc),
      el(
        "div",
        { className: "form-row" },
        [
          minInput,
          hardToggle,
          el("button", { type: "submit", className: "pill-btn pill-btn--primary", text: "Add task" }, [], doc),
        ],
        doc
      ),
      formNote,
    ],
    doc
  );

  return el(
    "article",
    { className: "card" },
    [
      includeHardTaskTip
        ? el(
            "div",
            { className: "heading-with-tip" },
            [
              el("h2", { className: "card-title", text: "Tasks due today" }, [], doc),
              renderHelpTip("hard-task-timer", { onOpenArticle: openHelp }, doc),
            ],
            doc
          )
        : el("h2", { className: "card-title", text: "Tasks due today" }, [], doc),
      rows.length > 0
        ? el("ul", { className: "task-list" }, rows, doc)
        : el("p", { className: "muted-copy", text: "No open tasks scheduled for today." }, [], doc),
      el("hr", { className: "card-divider" }, [], doc),
      addForm,
    ],
    doc
  );
}

function renderConsistencyCards(activities, doc) {
  const withStrip = (Array.isArray(activities) ? activities : []).filter(
    (a) => a.consistency_7d && typeof a.consistency_7d === "object"
  );
  return withStrip.map((act, cardIdx) => {
    const c7 = act.consistency_7d;
    const strip =
      Array.isArray(c7.week_strip) && c7.week_strip.length === 7
        ? c7.week_strip
        : DAY_LETTERS.map((_, i) => ({
            status: i < (c7.days_met || 0) ? "met" : "pending",
          }));

    const circles = strip.map((slot, dayIdx) => {
      const status = slot.status || "pending";
      const wdIdx = resolveWeekdayIndexMondayZero(slot.date, dayIdx);
      const dayName = DAY_NAMES[wdIdx];
      const dayLetter = DAY_LETTERS[wdIdx];
      const cls =
        status === "met"
          ? "day-circle day-circle--met"
          : status === "not_due"
            ? "day-circle day-circle--not-due"
            : "day-circle day-circle--pending";
      const opts = {
        type: "button",
        className: cls,
        ariaLabel: slot.date
          ? `${dayName} (${slot.date}): ${status.replace("_", " ")}`
          : `${dayName}: ${status.replace("_", " ")}`,
      };
      if (cardIdx === 0 && dayIdx === 6) {
        opts.id = "sunday-consistency-circle";
      }
      return el(
        "button",
        opts,
        [el("span", { className: "day-circle__disc", text: dayLetter }, [], doc)],
        doc
      );
    });

    const targetWeekMin = Number(act.daily_target || 0) * Number(c7.days_due || 7);
    const loggedWeekMin =
      c7.logged_minutes !== undefined
        ? Number(c7.logged_minutes)
        : Number(c7.days_met || 0) * Number(act.daily_target || 0);

    return el(
      "article",
      { className: "card" },
      [
        el(
          "div",
          { className: "card-header" },
          [
            el(
              "h2",
              {
                className: "card-title tabular-nums",
                text: `${act.title}: ${c7.days_met ?? 0} of ${c7.days_due ?? 7} days`,
              },
              [],
              doc
            ),
            act.kind === "duration"
              ? el(
                  "span",
                  {
                    className: "card-subtitle tabular-nums",
                    text: formatHoursAgainstTarget(loggedWeekMin, targetWeekMin),
                  },
                  [],
                  doc
                )
              : el(
                  "span",
                  {
                    className: "card-subtitle tabular-nums",
                    text: `${c7.pct ?? 0}%`,
                  },
                  [],
                  doc
                ),
          ],
          doc
        ),
        el(
          "div",
          { className: "week-strip", role: "group", ariaLabel: `${act.title} 7-day consistency` },
          circles,
          doc
        ),
      ],
      doc
    );
  });
}

export function renderTodayView(
  container,
  {
    data,
    state,
    actions,
    onOpenHelp,
    onOpenArticle,
    nowMs = Date.now(),
    doc = globalThis.document,
  } = {}
) {
  if (!container) {
    return;
  }
  clearChildren(container);
  const today = data || {};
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
  const tone =
    state?.user?.tone || state?.meData?.user?.tone || today.user?.tone || "balanced";
  const activities = Array.isArray(today.activities) ? today.activities : [];
  const tasks = Array.isArray(today.tasks) ? today.tasks : [];
  const categories = state?.meData?.categories?.length ? state.meData.categories : [];
  const activeGoals = (Array.isArray(state?.goalsData?.goals) ? state.goalsData.goals : [])
    .map((item) => item?.goal || item)
    .filter((g) => g && g.goal_id && g.status !== "archived");
  const goalTitleMap = buildGoalTitleMap(today, state);
  const groupedHabits = groupActivitiesByObjective(activities, goalTitleMap);

  const habitNodes =
    groupedHabits.length > 0
      ? groupedHabits.map((group) =>
          el(
            "section",
            {
              className: "habit-group",
              dataset: { goalGroup: group.goalId || "general" },
            },
            [
              el(
                "div",
                { className: "habit-group__header" },
                [
                  el("span", { className: "habit-group__title", text: group.title }, [], doc),
                  el(
                    "span",
                    {
                      className: "caption-copy tabular-nums",
                      text: `${group.items.length} ${group.items.length === 1 ? "habit" : "habits"}`,
                    },
                    [],
                    doc
                  ),
                ],
                doc
              ),
              ...group.items.map((act) =>
                renderActivityQuickLogCard(
                  act,
                  today.local_date,
                  state?.activeActivityTimers,
                  nowMs,
                  actions,
                  doc
                )
              ),
            ],
            doc
          )
        )
      : [
          el(
            "article",
            { className: "card" },
            [
              el(
                "p",
                {
                  className: "muted-copy",
                  text: "No habits scheduled yet. Launch the Objective Wizard to turn your first goal into daily habits.",
                },
                [],
                doc
              ),
              el(
                "div",
                { className: "pill-row" },
                [
                  el(
                    "button",
                    {
                      type: "button",
                      className: "pill-btn pill-btn--primary",
                      text: "Create your first objective",
                      on: {
                        click: (evt) =>
                          actions?.onOpenWizard?.({ triggerEl: evt.currentTarget }),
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
        ];

  const primaryCol = [
    renderDueCheckinsBanner(today.due_checkpoints, actions, doc),
    renderDriftRecoveryBanner(today, activities, actions, doc),
    renderHardTaskCard(today.hard_task, tone, nowMs, actions, openHelp, doc),
    renderDueMeasurementCards(today.due_measurements, today.local_date, actions, doc),
    el(
      "div",
      { className: "heading-with-tip" },
      [
        el("h2", { className: "section-heading", text: "Today's habits" }, [], doc),
        renderHelpTip("quick-logging", { onOpenArticle: openHelp }, doc),
      ],
      doc
    ),
    ...habitNodes,
  ];

  const secondaryCol = [
    renderCheerStripCard(today.recent_cheers, doc),
    renderTasksCard(
      today,
      categories,
      activeGoals,
      goalTitleMap,
      actions,
      openHelp,
      !today.hard_task,
      doc
    ),
    ...renderConsistencyCards(activities, doc),
  ];

  container.appendChild(
    el(
      "div",
      { className: "today-grid" },
      [
        renderExecutionRealityHeroCard(today, activities, tasks, actions, openHelp, doc),
        el("div", { className: "today-col-primary" }, primaryCol, doc),
        el("div", { className: "today-col-secondary" }, secondaryCol, doc),
      ],
      doc
    )
  );
}
