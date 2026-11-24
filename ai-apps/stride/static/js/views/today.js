/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Today Screen: Pace & Catch-Up, Hard-Task 10-Min Timer, Quick-Log Cards, Tasks, Due Metrics & 7-Day Strips */

import { renderStackedPaceBar } from "../ui/charts.js";
import { clearChildren, el, renderCategoryDot, renderProgressBar } from "../ui/dom.js";
import { renderHelpTip } from "../ui/tooltip.js";
import {
  HARD_TIMER_TARGET_SECONDS,
  elapsedSeconds,
  formatHardTaskPrompt,
  formatHoursAgainstTarget,
  formatMinutesShort,
  formatPaceHeadline,
  formatPercent,
  formatTimerMmSs,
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

function renderPaceHeroCard(today, tone, actions, openHelp, doc) {
  const pace = today.pace || {};
  const categories = Array.isArray(pace.categories) ? pace.categories : [];
  const legendItems = categories.map((cat) =>
    el(
      "li",
      { className: "legend-item" },
      [
        renderCategoryDot(cat.color || "#2F66D0", 11, doc),
        el(
          "span",
          {},
          [
            `${cat.name} `,
            el("strong", { className: "tabular-nums", text: `${Math.round(Number(cat.percent || 0))}%` }, [], doc),
            el(
              "span",
              {
                className: "caption-copy tabular-nums",
                text: ` (${Math.round(Number(cat.logged_minutes || 0))}/${Math.round(Number(cat.planned_daily_minutes || 0))}m)`,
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

  const unloggedMin = Math.max(0, Math.round(Number(pace.unlogged_minutes || 0)));
  legendItems.push(
    el(
      "li",
      { className: "legend-item" },
      [
        el("span", { className: "legend-swatch swatch--unlogged", attrs: { "aria-hidden": "true" } }, [], doc),
        el(
          "span",
          {},
          [
            "Unlogged ",
            el("strong", { className: "tabular-nums", text: `${unloggedMin}m` }, [], doc),
          ],
          doc
        ),
      ],
      doc
    )
  );

  const step = pace.catch_up_step;
  let catchUpBtn = null;
  if (step && step.title) {
    const stepMin = Math.max(5, Math.round(Number(step.suggested_minutes || 15)));
    catchUpBtn = el(
      "button",
      {
        type: "button",
        className: "pill-btn pill-btn--primary pill-btn--compact tabular-nums",
        text: `+${stepMin} min ${step.title}`,
        on: {
          click: () => {
            if (step.target_type === "task" && step.target_id) {
              actions?.onCompleteTask?.(step.target_id, { actual_minutes: stepMin, title: step.title });
            } else {
              actions?.onQuickLog?.({
                ...(step.target_type === "activity" && step.target_id
                  ? { activity_id: step.target_id }
                  : {}),
                category_id: step.category_id,
                minutes: stepMin,
                outcome: "logged",
                local_date: today.local_date,
                source: "catch_up",
                title: step.title,
              });
            }
          },
        },
      },
      [],
      doc
    );
  }

  const resolvedScore =
    today.discipline_score ?? today.formula_display?.score ?? 0;

  return el(
    "article",
    { className: "card card--hero", attrs: { "aria-labelledby": "today-sofar-heading" } },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el(
            "div",
            { className: "heading-with-tip" },
            [
              el("h2", { id: "today-sofar-heading", className: "card-title", text: "Today so far" }, [], doc),
              renderHelpTip("pace-and-catch-up", { onOpenArticle: openHelp }, doc),
            ],
            doc
          ),
          el("span", { className: "card-subtitle", text: "Planned vs actual" }, [], doc),
        ],
        doc
      ),
      el("div", { className: "chart-slot" }, [renderStackedPaceBar(pace, { doc }, doc)], doc),
      el("ul", { className: "category-legend", ariaLabel: "Time budget categories" }, legendItems, doc),
      el("hr", { className: "card-divider" }, [], doc),
      el(
        "div",
        { className: "pace-footer" },
        [
          el("p", { className: "pace-copy tabular-nums", text: formatPaceHeadline(pace, tone) }, [], doc),
          catchUpBtn,
        ],
        doc
      ),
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

function renderDueMeasurementPrompts(dueList, localDate, actions, doc) {
  if (!Array.isArray(dueList) || dueList.length === 0) {
    return null;
  }
  const rows = dueList.map((dm) => {
    const valInput = el(
      "input",
      {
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

function renderBuildCueLine(act, doc) {
  const segments = [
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
  const activeStartIso = activeTimers && activeTimers[act.activity_id];
  const missTwiceBadge = renderMissTwiceBadge(act, doc);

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
      { className: "card activity-card" },
      [
        el(
          "div",
          { className: "card-header" },
          [
            el("h3", { className: "activity-title", text: act.title }, [], doc),
            el(
              "div",
              { className: "top-bar__badges" },
              [missTwiceBadge, keptRatioBadge, el("span", { className: badgeClass, text: outcomeBadge }, [], doc)],
              doc
            ),
          ],
          doc
        ),
        act.friction_plan
          ? el("p", { className: "activity-cue muted-copy", text: `Swap: ${act.friction_plan}` }, [], doc)
          : null,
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
                      category_id: act.category_id,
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
                      category_id: act.category_id,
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
                category_id: act.category_id,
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
                  category_id: act.category_id,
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
      { className: "card activity-card" },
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
                    ? `${act.title} — ${countLogged} / ${target}`
                    : act.title,
              },
              [],
              doc
            ),
            el(
              "div",
              { className: "top-bar__badges" },
              [
                missTwiceBadge,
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
              category_id: act.category_id,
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
              category_id: act.category_id,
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
                category_id: act.category_id,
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
    { className: "card activity-card" },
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
            [missTwiceBadge, el("span", { className: "activity-pct tabular-nums", text: formatPercent(pct) }, [], doc)],
            doc
          ),
        ],
        doc
      ),
      cueLine,
      renderProgressBar({ value: loggedMin, max: targetMin, color }, doc),
      el("div", { className: "pill-row" }, pills, doc),
    ],
    doc
  );
}

function renderTasksCard(today, categories, actions, openHelp, includeHardTaskTip, doc) {
  const tasks = Array.isArray(today.tasks) ? today.tasks : [];
  const localDate = today.local_date || "2026-11-22";

  const rows = tasks.map((task) => {
    const isDone = task.status === "done";
    const titleChildren = [
      el(
        "span",
        { className: isDone ? "task-title is-done" : "task-title", text: task.title },
        [],
        doc
      ),
    ];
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

  const rawCatList =
    Array.isArray(categories) && categories.length > 0
      ? categories
      : (today.pace?.categories || []).map((c) => ({
          category_id: c.category_id,
          name: c.name,
          archived: Boolean(c.archived),
        }));
  const catList = rawCatList.filter((c) => c && c.category_id && !c.archived);

  const titleInput = el(
    "input",
    {
      id: "today-task-title",
      type: "text",
      className: "text-input",
      placeholder: "Add a task (category required)",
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
      required: true,
      value: catList[0]?.category_id || "",
      ariaLabel: "Task category",
    },
    catList.map((c) => el("option", { value: c.category_id, text: c.name }, [], doc)),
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

  const addForm = el(
    "form",
    {
      className: "form-stack",
      on: {
        submit: (e) => {
          e.preventDefault();
          const trimmed = titleInput.value.trim();
          if (!trimmed || !catSelect.value) return;
          actions?.onCreateTask?.({
            title: trimmed,
            category_id: catSelect.value,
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
      el(
        "div",
        { className: "form-row" },
        [
          catSelect,
          minInput,
          hardToggle,
          el("button", { type: "submit", className: "pill-btn pill-btn--primary", text: "Add task" }, [], doc),
        ],
        doc
      ),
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

    const targetWeekMin = (Number(act.daily_target || 0) * Number(c7.days_due || 7));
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
  const categories =
    (state?.meData?.categories?.length ? state.meData.categories : null) ||
    (state?.planData?.categories?.length ? state.planData.categories : null) ||
    [];

  const primaryCol = [
    renderHardTaskCard(today.hard_task, tone, nowMs, actions, openHelp, doc),
    renderDueMeasurementPrompts(today.due_measurements, today.local_date, actions, doc),
    el(
      "div",
      { className: "heading-with-tip" },
      [
        el("h2", { className: "section-heading", text: "Quick log" }, [], doc),
        renderHelpTip("quick-logging", { onOpenArticle: openHelp }, doc),
      ],
      doc
    ),
    ...(activities.length > 0
      ? activities.map((act) =>
          renderActivityQuickLogCard(
            act,
            today.local_date,
            state?.activeActivityTimers,
            nowMs,
            actions,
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
                  text: "No activities scheduled yet. Create your first activity in the Plan tab.",
                },
                [],
                doc
              ),
            ],
            doc
          ),
        ]),
  ];

  const secondaryCol = [
    renderCheerStripCard(today.recent_cheers, doc),
    renderTasksCard(today, categories, actions, openHelp, !today.hard_task, doc),
    ...renderConsistencyCards(activities, doc),
  ];

  container.appendChild(
    el(
      "div",
      { className: "today-grid" },
      [
        renderPaceHeroCard(today, tone, actions, openHelp, doc),
        el("div", { className: "today-col-primary" }, primaryCol, doc),
        el("div", { className: "today-col-secondary" }, secondaryCol, doc),
      ],
      doc
    )
  );
}
