/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Check-ins Hub: Due/Upcoming Checkpoints Queue, 4-Period Execution Reality, Weekday Miss Hotspots, Sunday Review + Day-Placement & History */

import { VALID_CHECKINS_PERIODS, renderObjectiveExecutionChart } from "../ui/charts.js";
import { clearChildren, el } from "../ui/dom.js";
import {
  WEEKDAY_SHORT_LABELS,
  formatPercent,
  formatPostponeReasonLabel,
  formatScheduleSummary,
  formatVerdictBadge,
  parseQuickIncrements,
  shiftIsoDate,
} from "../ui/format.js";
import { renderHelpTip } from "../ui/tooltip.js";

const CHECKINS_PERIOD_LABELS = {
  this_week: "This week",
  last_7_days: "7d",
  last_14_days: "14d",
  last_30_days: "30d",
};

function isDocumentLike(candidate) {
  return Boolean(candidate && typeof candidate.createElement === "function");
}

function renderCheckpointsQueueCard(dueItems, upcomingItems, actions, openHelp, doc) {
  const dueRows = dueItems.map((item) => {
    const overdueText =
      Number(item.days_overdue) > 0
        ? `${item.days_overdue}d overdue`
        : "Due today";
    return el(
      "li",
      { className: "switch-row checkin-queue-row checkin-queue-row--due", dataset: { dueGoalId: item.goal_id } },
      [
        el(
          "div",
          { className: "field-group" },
          [
            el("span", { className: "task-title", text: item.goal_title || item.goal_id }, [], doc),
            el(
              "div",
              { className: "pill-row" },
              [
                el("span", { className: "badge-chip badge-chip--danger tabular-nums", text: overdueText }, [], doc),
                item.active_phase_title
                  ? el("span", { className: "badge-chip badge-chip--info", text: item.active_phase_title }, [], doc)
                  : null,
                el("span", { className: "caption-copy tabular-nums", text: item.next_checkpoint_date || "" }, [], doc),
              ],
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
            dataset: { action: "start-checkin", goalId: item.goal_id },
            on: {
              click: (e) =>
                actions?.onOpenCheckpoint?.(item.goal_id, { triggerEl: e.currentTarget }),
            },
          },
          [],
          doc
        ),
      ],
      doc
    );
  });

  const upcomingRows = upcomingItems.map((item) =>
    el(
      "li",
      { className: "switch-row checkin-queue-row", dataset: { upcomingGoalId: item.goal_id } },
      [
        el(
          "div",
          { className: "field-group" },
          [
            el("span", { className: "task-title", text: item.goal_title || item.goal_id }, [], doc),
            el(
              "div",
              { className: "pill-row" },
              [
                item.active_phase_title
                  ? el("span", { className: "badge-chip", text: item.active_phase_title }, [], doc)
                  : null,
                el("span", { className: "caption-copy tabular-nums", text: `Next: ${item.next_checkpoint_date || ""}` }, [], doc),
              ],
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
            text: "Check in early",
            dataset: { action: "early-checkin", goalId: item.goal_id },
            on: {
              click: (e) =>
                actions?.onOpenCheckpoint?.(item.goal_id, { triggerEl: e.currentTarget }),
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
    { className: "card span-full checkins-queue-card", dataset: { section: "checkpoints-queue" } },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el(
            "div",
            { className: "heading-with-tip" },
            [
              el("h2", { className: "card-title", text: "Due & upcoming checkpoints" }, [], doc),
              renderHelpTip("checkpoints-and-diagnosis", { onOpenArticle: openHelp }, doc),
            ],
            doc
          ),
          dueItems.length > 0
            ? el(
                "span",
                { className: "badge-chip badge-chip--danger tabular-nums", text: `${dueItems.length} due now` },
                [],
                doc
              )
            : el("span", { className: "badge-chip badge-chip--success", text: "All caught up" }, [], doc),
        ],
        doc
      ),
      dueRows.length > 0
        ? el("ul", { className: "task-list" }, dueRows, doc)
        : el("p", { className: "muted-copy", text: "No overdue objective checkpoints right now." }, [], doc),
      upcomingRows.length > 0
        ? el(
            "div",
            { className: "field-group" },
            [
              el("span", { className: "field-label", text: "Upcoming" }, [], doc),
              el("ul", { className: "task-list" }, upcomingRows, doc),
            ],
            doc
          )
        : null,
    ],
    doc
  );
}

function renderExecutionRealityCard(rows, selectedPeriod, tone, actions, openHelp, doc) {
  let totalDone = 0;
  let totalMin = 0;
  let totalMissed = 0;
  let totalLeft = 0;
  for (const r of rows) {
    totalDone += Number(r?.completed_actions ?? 0);
    totalMin += Number(r?.minimum_rescued_actions ?? 0);
    totalMissed += Number(r?.missed_actions ?? 0);
    totalLeft += Number(r?.left_actions ?? 0);
  }

  const periodButtons = VALID_CHECKINS_PERIODS.map((period) =>
    el(
      "button",
      {
        type: "button",
        className: period === selectedPeriod ? "pill-btn pill-btn--compact is-active" : "pill-btn pill-btn--compact",
        text: CHECKINS_PERIOD_LABELS[period] || period,
        dataset: { checkinsPeriod: period },
        on: {
          click: () => {
            const cb = actions?.onSelectCheckinsPeriod || actions?.onSelectPeriod;
            cb?.(period);
          },
        },
      },
      [],
      doc
    )
  );

  const objectiveRows = rows.map((row) => {
    const badge = formatVerdictBadge(row.verdict, tone);
    return el(
      "li",
      { className: "switch-row", dataset: { executionGoalId: row.goal_id } },
      [
        el(
          "div",
          { className: "field-group" },
          [
            el("span", { className: "task-title", text: row.goal_title || "Objective" }, [], doc),
            el(
              "span",
              {
                className: "caption-copy tabular-nums",
                text: `${row.completed_actions ?? 0} done · ${row.minimum_rescued_actions ?? 0} 2-min · ${row.missed_actions ?? 0} missed · ${row.left_actions ?? 0} left`,
              },
              [],
              doc
            ),
          ],
          doc
        ),
        el(
          "div",
          { className: "pill-row" },
          [
            el("span", { className: badge.badgeClass, text: badge.label }, [], doc),
            el("span", { className: "badge-chip tabular-nums", text: formatPercent(row.adherence_pct) }, [], doc),
          ],
          doc
        ),
      ],
      doc
    );
  });

  return el(
    "article",
    { className: "card span-full checkins-execution-card", dataset: { section: "execution-reality" } },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el(
            "div",
            { className: "heading-with-tip" },
            [
              el("h2", { className: "card-title", text: "Cross-objective execution reality" }, [], doc),
              renderHelpTip("if-then-and-recovery", { onOpenArticle: openHelp }, doc),
            ],
            doc
          ),
          el("div", { className: "pill-row" }, periodButtons, doc),
        ],
        doc
      ),
      el(
        "div",
        { className: "stats-grid execution-reality-grid" },
        [
          ["Done", String(totalDone)],
          ["2-min", String(totalMin)],
          ["Missed", String(totalMissed)],
          ["Left", String(totalLeft)],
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
      ),
      el("div", { className: "chart-slot" }, [renderObjectiveExecutionChart(doc, rows)], doc),
      objectiveRows.length > 0
        ? el("ul", { className: "task-list" }, objectiveRows, doc)
        : el("p", { className: "muted-copy", text: "Create an objective with linked habits to track execution reality." }, [], doc),
    ],
    doc
  );
}

function renderHotspotsCard(hotspots, doc) {
  return el(
    "article",
    { className: "card checkins-hotspots-card", dataset: { section: "weekday-hotspots" } },
    [
      el("h2", { className: "card-title", text: "Weekday miss hotspots" }, [], doc),
      hotspots.length > 0
        ? el(
            "ul",
            { className: "task-list" },
            hotspots.map((h) =>
              el(
                "li",
                { className: "switch-row", dataset: { hotspotWeekday: String(h.weekday) } },
                [
                  el("span", { className: "task-title", text: h.weekday_label || WEEKDAY_SHORT_LABELS[h.weekday] || "" }, [], doc),
                  el(
                    "span",
                    {
                      className: "badge-chip badge-chip--warning tabular-nums",
                      text: `${h.miss_rate_pct ?? 0}% missed (${h.missed ?? 0}/${h.planned ?? 0})`,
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
        : el("p", { className: "muted-copy", text: "No weekday miss hotspots in this period." }, [], doc),
    ],
    doc
  );
}

function goldilocksButtonLabel(rule) {
  if (rule === "extend_phase") return "Extend phase (+1 wk)";
  if (rule === "enter_recovery") return "Start 7-day recovery";
  if (rule === "add_minimum") return "Add 2-min starter";
  if (rule === "level_up") return "Level up target";
  return "Apply resize";
}

function renderSundayReviewCard(data, todayIso, actions, openHelp, doc) {
  const latest = data.latest_weekly_review;
  const weekStart = data.week_start_date || latest?.week_start_date || "2026-11-16";
  const digest = data.review_digest && typeof data.review_digest === "object" ? data.review_digest : null;
  const goldilocksItems = Array.isArray(data.goldilocks_suggestions)
    ? data.goldilocks_suggestions.slice(0, 3)
    : [];
  const flexibleHabits = Array.isArray(data.flexible_habits) ? data.flexible_habits : [];

  const digestGrid = digest
    ? el(
        "div",
        { className: "stats-grid review-digest-grid" },
        [
          ["On-pace days (7d)", String(digest.on_pace_days_7d ?? 0)],
          ["Chains rescued (7d)", String(digest.chains_rescued_7d ?? 0)],
          ["Identity votes (7d)", String(digest.identity_votes_7d ?? 0)],
          [
            "Top delay reason",
            digest.top_postpone_reason ? formatPostponeReasonLabel(digest.top_postpone_reason) : "None",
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

  const goldilocksList =
    goldilocksItems.length > 0
      ? el(
          "div",
          { className: "goldilocks-list", dataset: { section: "goldilocks-suggestions" } },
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
                    text: goldilocksButtonLabel(s.rule),
                    dataset: {
                      goldilocksActivity: s.activity_id || "",
                      goldilocksRule: s.rule || "",
                    },
                    on: {
                      click: () => {
                        if (s.rule === "extend_phase" && s.goal_id && s.phase_id) {
                          actions?.onExtendPhase?.(s.goal_id, {
                            phase_id: s.phase_id,
                            extra_days: 7,
                            shift_target_date: true,
                          });
                          return;
                        }
                        if (s.rule === "enter_recovery") {
                          if (typeof actions?.onEnterRecovery === "function") {
                            actions.onEnterRecovery(s);
                            return;
                          }
                          actions?.onSaveActivity?.({
                            activity_id: s.activity_id,
                            title: s.title,
                            kind: s.kind || "duration",
                            daily_target: Math.max(1, Number(s.current_target) || 1),
                            recovery_until_date: shiftIsoDate(todayIso, 6),
                          });
                          return;
                        }
                        actions?.onSaveActivity?.({
                          activity_id: s.activity_id,
                          title: s.title,
                          kind: s.kind || "duration",
                          daily_target:
                            s.rule === "add_minimum"
                              ? Math.max(1, Number(s.current_target) || 1)
                              : Math.max(1, Number(s.suggested_target) || 1),
                          quick_increments: parseQuickIncrements("", s.kind || "duration"),
                          ...(s.rule === "add_minimum"
                            ? {
                                minimum_version:
                                  s.suggested_minimum_version ||
                                  `2-min starter: ${s.title}`.slice(0, 80).trimEnd(),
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

  /* Optional Sunday Day-Placement for flexible habits (A-10) */
  const placementMap = new Map();
  for (const act of flexibleHabits) {
    if (!act?.activity_id) continue;
    const initDays = Array.isArray(act.planned_week_days)
      ? act.planned_week_days.filter((d) => Number.isInteger(d) && d >= 0 && d <= 6)
      : [];
    placementMap.set(act.activity_id, new Set(initDays));
  }

  const dayPlacementBlock =
    flexibleHabits.length > 0
      ? el(
          "div",
          { className: "form-stack sunday-placement-block", dataset: { section: "sunday-day-placement" } },
          [
            el("h3", { className: "activity-title", text: "Optional Sunday day-placement (flexible habits)" }, [], doc),
            el(
              "p",
              {
                className: "caption-copy",
                text: "Pick which days you plan to fit flexible sessions next week. Reminders follow your chosen days.",
              },
              [],
              doc
            ),
            ...flexibleHabits.map((act) => {
              const chosenSet = placementMap.get(act.activity_id) || new Set();
              return el(
                "div",
                { className: "field-group", dataset: { flexibleHabitId: act.activity_id } },
                [
                  el(
                    "span",
                    {
                      className: "field-label",
                      text: `${act.title} (${formatScheduleSummary(act)})`,
                    },
                    [],
                    doc
                  ),
                  el(
                    "div",
                    { className: "pill-row" },
                    WEEKDAY_SHORT_LABELS.map((lbl, wdIdx) => {
                      const active = chosenSet.has(wdIdx);
                      const btn = el(
                        "button",
                        {
                          type: "button",
                          role: "switch",
                          className: active
                            ? "pill-btn pill-btn--compact is-active"
                            : "pill-btn pill-btn--compact",
                          text: lbl,
                          attrs: { "aria-checked": active ? "true" : "false" },
                          dataset: {
                            placementActivity: act.activity_id,
                            weekday: String(wdIdx),
                          },
                          on: {
                            click: () => {
                              if (chosenSet.has(wdIdx)) {
                                chosenSet.delete(wdIdx);
                                btn.classList.remove("is-active");
                                btn.setAttribute("aria-checked", "false");
                              } else {
                                chosenSet.add(wdIdx);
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
                    }),
                    doc
                  ),
                ],
                doc
              );
            }),
          ],
          doc
        )
      : null;

  const winsInput = el(
    "textarea",
    {
      id: "checkins-review-wins",
      className: "text-input",
      rows: 2,
      maxlength: 1000,
      placeholder: "What went right across your objectives this week?",
      value: latest?.wins_note || "",
    },
    [],
    doc
  );
  const missesInput = el(
    "textarea",
    {
      id: "checkins-review-misses",
      className: "text-input",
      rows: 2,
      maxlength: 1000,
      placeholder: "Where did friction or missed actions show up?",
      value: latest?.misses_note || "",
    },
    [],
    doc
  );
  const adjustInput = el(
    "textarea",
    {
      id: "checkins-review-adjustment",
      className: "text-input",
      rows: 2,
      maxlength: 1000,
      placeholder: "One concrete adjustment for next week",
      value: latest?.adjustment_note || "",
    },
    [],
    doc
  );

  return el(
    "article",
    { className: "card span-full checkins-weekly-review-card", dataset: { section: "sunday-weekly-review" } },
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
      dayPlacementBlock,
      el(
        "form",
        {
          className: "form-stack",
          on: {
            submit: (e) => {
              e.preventDefault();
              const plannedDaysPayload = {};
              for (const [aid, daySet] of placementMap.entries()) {
                plannedDaysPayload[aid] = Array.from(daySet).sort((a, b) => a - b);
              }
              const saveFn = actions?.onSaveWeeklyReview || actions?.onSubmitWeeklyReview;
              saveFn?.({
                week_start_date: weekStart,
                wins_note: winsInput.value.trim(),
                misses_note: missesInput.value.trim(),
                adjustment_note: adjustInput.value.trim(),
                planned_week_days_by_activity:
                  Object.keys(plannedDaysPayload).length > 0 ? plannedDaysPayload : null,
              });
            },
          },
        },
        [
          el(
            "div",
            { className: "field-group" },
            [el("label", { className: "field-label", for: "checkins-review-wins", text: "Wins" }, [], doc), winsInput],
            doc
          ),
          el(
            "div",
            { className: "field-group" },
            [el("label", { className: "field-label", for: "checkins-review-misses", text: "Misses" }, [], doc), missesInput],
            doc
          ),
          el(
            "div",
            { className: "field-group" },
            [
              el("label", { className: "field-label", for: "checkins-review-adjustment", text: "One adjustment for next week" }, [], doc),
              adjustInput,
            ],
            doc
          ),
          el(
            "button",
            { type: "submit", className: "pill-btn pill-btn--primary", text: "Save weekly review" },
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

function renderCheckpointHistoryCard(recentCheckpoints, goalTitleById, tone, doc) {
  return el(
    "article",
    { className: "card checkins-history-card", dataset: { section: "checkpoint-history" } },
    [
      el("h2", { className: "card-title", text: "Checkpoint history" }, [], doc),
      recentCheckpoints.length > 0
        ? el(
            "ul",
            { className: "task-list" },
            recentCheckpoints.map((cp) => {
              const badge = formatVerdictBadge(cp.verdict, tone);
              const title = goalTitleById.get(cp.goal_id) || cp.goal_id || "Objective";
              const adjustments = Array.isArray(cp.adjustments_applied) ? cp.adjustments_applied : [];
              return el(
                "li",
                { className: "form-stack checkpoint-history-item", dataset: { checkpointId: cp.checkpoint_id || "" } },
                [
                  el(
                    "div",
                    { className: "card-header" },
                    [
                      el("span", { className: "task-title", text: `${title} · ${cp.local_date || ""}` }, [], doc),
                      el(
                        "div",
                        { className: "pill-row" },
                        [
                          el("span", { className: badge.badgeClass, text: badge.label }, [], doc),
                          el("span", { className: "badge-chip tabular-nums", text: formatPercent(cp.adherence_pct) }, [], doc),
                        ],
                        doc
                      ),
                    ],
                    doc
                  ),
                  el(
                    "p",
                    {
                      className: "caption-copy tabular-nums",
                      text: `${cp.completed_actions ?? 0} done · ${cp.minimum_rescued_actions ?? 0} 2-min · ${cp.missed_actions ?? 0} missed`,
                    },
                    [],
                    doc
                  ),
                  cp.reflection_note
                    ? el("p", { className: "muted-copy", text: cp.reflection_note }, [], doc)
                    : null,
                  adjustments.length > 0
                    ? el(
                        "div",
                        { className: "pill-row" },
                        adjustments.map((adj) => el("span", { className: "badge-chip", text: adj }, [], doc)),
                        doc
                      )
                    : null,
                ],
                doc
              );
            }),
            doc
          )
        : el("p", { className: "muted-copy", text: "Completed objective check-ins will appear here." }, [], doc),
    ],
    doc
  );
}

export function renderCheckinsView(containerOrDoc, stateOrOpts = {}, maybeActions = {}) {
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
    data = state.checkinsData || state.checkins || state;
    actions = maybeActions && typeof maybeActions === "object" ? maybeActions : {};
  } else {
    container = containerOrDoc;
    const opts = stateOrOpts && typeof stateOrOpts === "object" ? stateOrOpts : {};
    doc = opts.doc || container?.ownerDocument || globalThis.document;
    state = opts.state || {};
    data = opts.data || state.checkinsData || state.checkins || {};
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

  const selectedPeriod = data.period || state.checkinsPeriod || "this_week";
  const tone = state?.user?.tone || state?.todayData?.user?.tone || "balanced";
  const todayIso = state?.todayData?.local_date || state?.today?.local_date || data.week_start_date || "2026-11-22";

  const dueItems = Array.isArray(data.due_checkpoints) ? data.due_checkpoints : [];
  const upcomingItems = Array.isArray(data.upcoming_checkpoints) ? data.upcoming_checkpoints : [];
  const executionRows = Array.isArray(data.objective_execution) ? data.objective_execution : [];
  const hotspots = Array.isArray(data.weekday_miss_hotspots) ? data.weekday_miss_hotspots : [];
  const recentCheckpoints = Array.isArray(data.recent_checkpoints) ? data.recent_checkpoints : [];

  const goalTitleById = new Map();
  for (const r of executionRows) {
    if (r?.goal_id && r?.goal_title) goalTitleById.set(r.goal_id, r.goal_title);
  }
  for (const item of [...dueItems, ...upcomingItems]) {
    if (item?.goal_id && item?.goal_title) goalTitleById.set(item.goal_id, item.goal_title);
  }
  const goalsList = state?.goalsData?.goals || state?.goals?.goals || [];
  for (const g of goalsList) {
    if (g?.goal?.goal_id && g?.goal?.title) goalTitleById.set(g.goal.goal_id, g.goal.title);
  }

  const grid = el(
    "div",
    { className: "checkins-grid" },
    [
      renderCheckpointsQueueCard(dueItems, upcomingItems, actions, openHelp, doc),
      renderExecutionRealityCard(executionRows, selectedPeriod, tone, actions, openHelp, doc),
      renderHotspotsCard(hotspots, doc),
      renderCheckpointHistoryCard(recentCheckpoints, goalTitleById, tone, doc),
      renderSundayReviewCard(data, todayIso, actions, openHelp, doc),
    ],
    doc
  );

  if (container) {
    clearChildren(container);
    container.appendChild(grid);
  }
  return grid;
}
