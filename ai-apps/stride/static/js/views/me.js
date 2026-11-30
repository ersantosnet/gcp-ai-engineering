/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Me Screen: Points/Level/Ledger Check, 7 Personal Records, 7d/30d Consistency, Reason Breakdown, Sharing & Ownership */

import { renderChainGrid30d } from "../ui/charts.js";
import { clearChildren, el, renderCategoryDot, renderProgressBar } from "../ui/dom.js";
import {
  VALID_TONES,
  formatPoints,
  formatPostponeReasonLabel,
} from "../ui/format.js";
import { renderHelpTip } from "../ui/tooltip.js";

const PR_LABELS = [
  ["best_day_points", "Best day (pts)", null],
  ["best_week_points", "Best week (pts)", null],
  ["longest_activity_streak", "Longest streak (d)", null],
  ["most_weekly_activity_minutes", "Most min / week", "most_minutes_week_activity"],
  ["longest_all_targets_met_run", "All-due-met run (d)", "longest_all_targets_run"],
  ["best_discipline_score", "Best discipline", null],
  ["longest_no_postpone_run", "No-postpone run (d)", null],
];

const SHARING_FIELDS = [
  ["share_points", "Share points & level (default ON)"],
  ["share_streaks", "Share activity streaks (default ON)"],
  ["share_execution_summary", "Share weekly execution summary (default ON)"],
  ["share_sent_task_status", "Share status of tasks sent to me (default ON)"],
  ["share_measurements", "Share body & goal measurements (opt-in)"],
  ["share_task_titles", "Share personal task titles (opt-in)"],
  ["share_time_entries", "Share raw time entries (opt-in)"],
  ["share_discipline_score", "Share 0–100 discipline score (opt-in)"],
  ["share_postpone_reasons", "Share postpone-reason breakdown (opt-in)"],
];

const CATEGORY_PRESET_COLORS = [
  { hex: "#2F66D0", label: "Core Blue" },
  { hex: "#E09B2D", label: "Warm Amber" },
  { hex: "#6C9E78", label: "Calm Sage" },
  { hex: "#D15F3B", label: "Terracotta" },
  { hex: "#7A4B9E", label: "Plum" },
  { hex: "#1E7A7A", label: "Deep Teal" },
];

function createSwitchRow(label, initialValue, onChange, doc) {
  let active = Boolean(initialValue);
  const btn = el(
    "button",
    {
      type: "button",
      role: "switch",
      className: "switch-btn",
      text: active ? "On" : "Off",
      ariaLabel: label,
      attrs: { "aria-checked": active ? "true" : "false" },
      on: {
        click: () => {
          active = !active;
          btn.setAttribute("aria-checked", active ? "true" : "false");
          btn.textContent = active ? "On" : "Off";
          onChange(active);
        },
      },
    },
    [],
    doc
  );
  return el(
    "div",
    { className: "switch-row" },
    [el("span", { className: "muted-copy", text: label }, [], doc), btn],
    doc
  );
}

function renderSummaryAndRecordsCard(me, doc) {
  const user = me.user || {};
  const totalPts = Number(me.total_points || 0);
  const ledgerCheck = Number(me.score_events_total_check ?? totalPts);
  const ledgerMatches = totalPts === ledgerCheck;
  const records = me.personal_records || {};

  const recordTiles = PR_LABELS.map(([key, label, fallbackKey]) => {
    const rawVal =
      records[key] ?? (fallbackKey ? records[fallbackKey] : undefined);
    const display =
      rawVal && typeof rawVal === "object"
        ? `${rawVal.value ?? 0}`
        : `${rawVal ?? 0}`;
    return el(
      "div",
      { className: "stat-tile" },
      [
        el("span", { className: "stat-tile__label", text: label }, [], doc),
        el("span", { className: "stat-tile__value tabular-nums", text: display }, [], doc),
      ],
      doc
    );
  });

  return el(
    "article",
    { className: "card span-full" },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el(
            "h2",
            {
              className: "card-title",
              text: `${user.name || "Member"} (${user.email_masked || "masked"})`,
            },
            [],
            doc
          ),
          el(
            "span",
            {
              className: ledgerMatches
                ? "badge-chip badge-chip--success tabular-nums"
                : "badge-chip badge-chip--warning tabular-nums",
              text: `Level ${me.level ?? 1} · ${formatPoints(totalPts)}`,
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
          className: "caption-copy tabular-nums",
          text: `Discipline score: ${me.discipline_score ?? 0}/100 · Next level at ${formatPoints(me.next_level_points ?? 250)} · Ledger check: ${ledgerCheck} pts`,
        },
        [],
        doc
      ),
      el("h3", { className: "activity-title", text: "Personal records" }, [], doc),
      el("div", { className: "stats-grid" }, recordTiles, doc),
    ],
    doc
  );
}

function renderConsistencyAndStreaksCard(me, doc) {
  const c7 = Array.isArray(me.consistency_7d) ? me.consistency_7d : [];
  const c30 = Array.isArray(me.consistency_30d) ? me.consistency_30d : [];
  const c30Map = new Map(c30.map((item) => [item.activity_id || item.title, item]));
  const streaks = Array.isArray(me.streaks) ? me.streaks : [];
  const streakMap = new Map(streaks.map((s) => [s.activity_id || s.title, s]));
  const chain30d = Array.isArray(me.chain_30d) ? me.chain_30d : [];
  const hasDelta =
    typeof me.consistency_7d_delta_pct === "number" &&
    Number.isFinite(me.consistency_7d_delta_pct);

  let deltaBadge = null;
  if (hasDelta) {
    const d = Math.trunc(me.consistency_7d_delta_pct);
    deltaBadge = el(
      "span",
      {
        className:
          d >= 0
            ? "badge-chip badge-chip--success tabular-nums"
            : "badge-chip tabular-nums",
        text: d >= 0 ? `+${d}% vs prior 7d` : `${d}% vs prior 7d`,
      },
      [],
      doc
    );
  }

  const rows = c7.map((item) => {
    const key = item.activity_id || item.title;
    const m30 = c30Map.get(key) || {};
    const st = streakMap.get(key) || {};
    return el(
      "li",
      { className: "switch-row" },
      [
        el("span", { text: item.title || "Activity" }, [], doc),
        el(
          "span",
          {
            className: "badge-chip tabular-nums",
            text: `7d ${item.days_met ?? 0}/${item.days_due ?? 7} · 30d ${m30.days_met ?? 0}/${m30.days_due ?? 30} · ${st.current_streak ?? 0}d`,
          },
          [],
          doc
        ),
      ],
      doc
    );
  });

  const chainSection =
    chain30d.length > 0
      ? [
          el(
            "div",
            { className: "chart-slot" },
            [renderChainGrid30d(chain30d, { doc }, doc)],
            doc
          ),
          el(
            "div",
            { className: "chain-legend" },
            [
              el(
                "span",
                { className: "chain-legend__item" },
                [
                  el("span", { className: "chain-swatch chain-swatch--met" }, [], doc),
                  el("span", { text: "Met" }, [], doc),
                ],
                doc
              ),
              el(
                "span",
                { className: "chain-legend__item" },
                [
                  el("span", { className: "chain-swatch chain-swatch--minimum" }, [], doc),
                  el("span", { text: "2-min rescue" }, [], doc),
                ],
                doc
              ),
              el(
                "span",
                { className: "chain-legend__item" },
                [
                  el("span", { className: "chain-swatch chain-swatch--missed" }, [], doc),
                  el("span", { text: "Missed / slip" }, [], doc),
                ],
                doc
              ),
              el(
                "span",
                { className: "chain-legend__item" },
                [
                  el("span", { className: "chain-swatch chain-swatch--rest" }, [], doc),
                  el("span", { text: "Rest / pending" }, [], doc),
                ],
                doc
              ),
            ],
            doc
          ),
        ]
      : [];

  return el(
    "article",
    { className: "card" },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el("h2", { className: "card-title", text: "7-day & 30-day consistency" }, [], doc),
          deltaBadge,
        ],
        doc
      ),
      ...chainSection,
      rows.length > 0
        ? el("ul", {}, rows, doc)
        : el("p", { className: "muted-copy", text: "Log activities to build trailing 7d and 30d consistency." }, [], doc),
    ],
    doc
  );
}

function renderReasonBreakdownCard(me, doc) {
  const breakdown = Array.isArray(me.postpone_reason_breakdown)
    ? me.postpone_reason_breakdown
    : [];

  const items = breakdown.map((b) =>
    el(
      "div",
      { className: "field-group" },
      [
        el(
          "div",
          { className: "card-header" },
          [
            el("span", { className: "field-label", text: formatPostponeReasonLabel(b.reason_code) }, [], doc),
            el("span", { className: "caption-copy tabular-nums", text: `${b.count ?? 0} (${b.percent ?? 0}%)` }, [], doc),
          ],
          doc
        ),
        renderProgressBar({ value: Number(b.percent || 0), max: 100, color: "#D15F3B" }, doc),
      ],
      doc
    )
  );

  return el(
    "article",
    { className: "card" },
    [
      el("h2", { className: "card-title", text: "Postpone & decline reasons" }, [], doc),
      items.length > 0
        ? el("div", { className: "form-stack" }, items, doc)
        : el("p", { className: "muted-copy", text: "Zero postponements recorded so far." }, [], doc),
    ],
    doc
  );
}

function renderHelpLauncherCard(openHelp, doc) {
  return el(
    "article",
    { className: "card span-full" },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el("h2", { className: "card-title", text: "Help Center" }, [], doc),
          el("span", { className: "badge-chip badge-chip--info", text: "9 guides" }, [], doc),
        ],
        doc
      ),
      el(
        "p",
        {
          className: "muted-copy",
          text: "Search all 9 Stride guides covering phased objectives, flexible schedules, check-ins, 2×2 diagnosis, If-Then recovery, selective family privacy, and iPhone PWA setup.",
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
              id: "me-open-help-btn",
              type: "button",
              className: "pill-btn pill-btn--primary pill-btn--compact",
              text: "Open Help Center",
              on: {
                click: () => {
                  if (typeof openHelp === "function") {
                    openHelp(null);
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
}

function renderSettingsAndSharingCard(me, actions, openHelp, doc) {
  const user = me.user || {};
  const serverSharing = me.sharing || {};
  const initialExecShare =
    typeof serverSharing.share_execution_summary === "boolean"
      ? serverSharing.share_execution_summary
      : typeof serverSharing.share_plan_vs_actual === "boolean"
        ? serverSharing.share_plan_vs_actual
        : true;
  const sharingDraft = {
    share_points: serverSharing.share_points !== false,
    share_streaks: serverSharing.share_streaks !== false,
    share_execution_summary: initialExecShare,
    share_sent_task_status: serverSharing.share_sent_task_status !== false,
    share_measurements: serverSharing.share_measurements === true,
    share_task_titles: serverSharing.share_task_titles === true,
    share_time_entries: serverSharing.share_time_entries === true,
    share_discipline_score: serverSharing.share_discipline_score === true,
    share_postpone_reasons: serverSharing.share_postpone_reasons === true,
  };

  let soundEnabled = user.sound_enabled !== false;
  let motionEnabled = user.motion_enabled !== false;
  let weeklyDigestEnabled =
    (user.weekly_accountability_digest ?? me.weekly_accountability_digest) !== false;
  const initialChannels = Array.isArray(user.reminder_channels)
    ? user.reminder_channels
    : ["web_push"];
  let pushChannelEnabled = initialChannels.includes("web_push");
  let emailChannelEnabled = initialChannels.includes("email");

  const normHhmm = (val, fallback) =>
    typeof val === "string" && /^\d{2}:\d{2}/.test(val.trim())
      ? val.trim().slice(0, 5)
      : fallback;

  const currentTheme = user.theme || "light";
  const currentTone = user.tone || "balanced";
  const rawCap = user.weekly_capacity_hours ?? me.weekly_capacity_hours;
  const initialCapValue =
    rawCap !== null && rawCap !== undefined && Number.isFinite(Number(rawCap))
      ? String(Number(rawCap))
      : "";
  const rawDrift = user.drift_alert_threshold_pct ?? me.drift_alert_threshold_pct ?? 60;
  const initialDriftValue = Number.isFinite(Number(rawDrift))
    ? Math.max(0, Math.min(100, Math.round(Number(rawDrift))))
    : 60;

  const themeSelect = el(
    "select",
    {
      id: "me-theme-select",
      className: "select-input",
      value: currentTheme,
      ariaLabel: "App theme",
    },
    ["light", "dark", "system"].map((th) =>
      el(
        "option",
        { value: th, text: `Theme: ${th}`, selected: currentTheme === th },
        [],
        doc
      )
    ),
    doc
  );

  const toneSelect = el(
    "select",
    {
      id: "me-tone-select",
      className: "select-input",
      value: currentTone,
      ariaLabel: "Copy tone",
    },
    VALID_TONES.map((t) =>
      el(
        "option",
        { value: t, text: `Tone: ${t}`, selected: currentTone === t },
        [],
        doc
      )
    ),
    doc
  );

  const tzInput = el(
    "input",
    {
      id: "me-timezone-input",
      type: "text",
      className: "text-input",
      value: user.timezone || "UTC",
      ariaLabel: "IANA Timezone",
    },
    [],
    doc
  );

  const weeklyCapInput = el(
    "input",
    {
      id: "me-weekly-capacity",
      type: "number",
      className: "text-input tabular-nums",
      min: 1,
      max: 112,
      step: "0.5",
      value: initialCapValue,
      placeholder: "Optional (1–112)",
      ariaLabel: "Weekly capacity (hours)",
    },
    [],
    doc
  );
  const driftThresholdInput = el(
    "input",
    {
      id: "me-drift-threshold",
      type: "number",
      className: "text-input tabular-nums",
      min: 0,
      max: 100,
      step: 1,
      value: initialDriftValue,
      ariaLabel: "Drift alert threshold (%)",
    },
    [],
    doc
  );
  const quietStartInput = el(
    "input",
    {
      id: "me-quiet-start",
      type: "time",
      className: "text-input",
      value: normHhmm(user.quiet_hours_start, "22:00"),
      ariaLabel: "Quiet hours start",
    },
    [],
    doc
  );
  const quietEndInput = el(
    "input",
    {
      id: "me-quiet-end",
      type: "time",
      className: "text-input",
      value: normHhmm(user.quiet_hours_end, "07:00"),
      ariaLabel: "Quiet hours end",
    },
    [],
    doc
  );

  const sharingRows = SHARING_FIELDS.map(([field, label]) =>
    createSwitchRow(
      label,
      sharingDraft[field],
      (val) => {
        sharingDraft[field] = val;
      },
      doc
    )
  );

  return el(
    "article",
    { className: "card span-full" },
    [
      el(
        "div",
        { className: "heading-with-tip" },
        [
          el("h2", { className: "card-title", text: "Preferences & privacy sharing" }, [], doc),
          renderHelpTip("points-freezes-sharing", { onOpenArticle: openHelp }, doc),
        ],
        doc
      ),
      el(
        "form",
        {
          className: "form-stack",
          on: {
            submit: (e) => {
              e.preventDefault();
              const reminderChannels = [];
              if (pushChannelEnabled) reminderChannels.push("web_push");
              if (emailChannelEnabled) reminderChannels.push("email");
              const rawCapStr = String(weeklyCapInput.value ?? "").trim();
              const parsedCap = rawCapStr === "" ? null : Number(rawCapStr);
              const weeklyCapacityHours =
                parsedCap !== null && Number.isFinite(parsedCap)
                  ? Math.max(1, Math.min(112, parsedCap))
                  : null;
              const rawDriftNum = Number(driftThresholdInput.value);
              const driftAlertThresholdPct = Number.isFinite(rawDriftNum)
                ? Math.max(0, Math.min(100, Math.round(rawDriftNum)))
                : 60;
              actions?.onSaveSettings?.({
                theme: themeSelect.value || currentTheme,
                tone: toneSelect.value || currentTone,
                timezone: tzInput.value.trim() || "UTC",
                weekly_capacity_hours: weeklyCapacityHours,
                drift_alert_threshold_pct: driftAlertThresholdPct,
                weekly_accountability_digest: weeklyDigestEnabled,
                quiet_hours_start: normHhmm(quietStartInput.value, "22:00"),
                quiet_hours_end: normHhmm(quietEndInput.value, "07:00"),
                reminder_channels: reminderChannels,
                sound_enabled: soundEnabled,
                motion_enabled: motionEnabled,
                share_execution_summary: sharingDraft.share_execution_summary,
                sharing: { ...sharingDraft },
              });
            },
          },
        },
        [
          el("div", { className: "form-row" }, [themeSelect, toneSelect, tzInput], doc),
          el(
            "div",
            { className: "form-row" },
            [
              el(
                "div",
                { className: "field-group" },
                [
                  el("label", { className: "field-label", for: "me-weekly-capacity", text: "Weekly capacity (hours)" }, [], doc),
                  weeklyCapInput,
                ],
                doc
              ),
              el(
                "div",
                { className: "field-group" },
                [
                  el("label", { className: "field-label", for: "me-drift-threshold", text: "Drift alert threshold (%)" }, [], doc),
                  driftThresholdInput,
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
              el("div", { className: "field-group" }, [el("label", { className: "field-label", for: "me-quiet-start", text: "Quiet hours start" }, [], doc), quietStartInput], doc),
              el("div", { className: "field-group" }, [el("label", { className: "field-label", for: "me-quiet-end", text: "Quiet hours end" }, [], doc), quietEndInput], doc),
            ],
            doc
          ),
          createSwitchRow(
            "Weekly accountability digest (Sunday summary)",
            weeklyDigestEnabled,
            (v) => {
              weeklyDigestEnabled = v;
            },
            doc
          ),
          createSwitchRow(
            "Web Push reminders (morning, midday, evening)",
            pushChannelEnabled,
            (v) => {
              pushChannelEnabled = v;
            },
            doc
          ),
          createSwitchRow(
            "Email reminders (SMTP fallback)",
            emailChannelEnabled,
            (v) => {
              emailChannelEnabled = v;
            },
            doc
          ),
          createSwitchRow(
            "Celebration chime sound",
            soundEnabled,
            (v) => {
              soundEnabled = v;
            },
            doc
          ),
          createSwitchRow(
            "Celebration confetti motion",
            motionEnabled,
            (v) => {
              motionEnabled = v;
            },
            doc
          ),
          el("h3", { className: "activity-title", text: "Household sharing controls" }, [], doc),
          ...sharingRows,
          el(
            "div",
            { className: "pill-row" },
            [
              el("button", { type: "submit", className: "pill-btn pill-btn--primary", text: "Save settings" }, [], doc),
              el(
                "button",
                {
                  type: "button",
                  className: "pill-btn",
                  text: "Enable Web Push reminders",
                  on: { click: () => actions?.onEnablePush?.() },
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
}

function renderCategoriesAndAccountCard(me, actions, doc) {
  const categories = (Array.isArray(me.categories) ? me.categories : []).filter(
    (c) => !c.archived
  );
  const nameInput = el(
    "input",
    {
      id: "me-category-name",
      type: "text",
      className: "text-input",
      placeholder: "New life area name",
      required: true,
      ariaLabel: "New life area name",
    },
    [],
    doc
  );
  const colorSelect = el(
    "select",
    {
      id: "me-category-color",
      className: "select-input",
      value: CATEGORY_PRESET_COLORS[0].hex,
      ariaLabel: "Life area color",
    },
    CATEGORY_PRESET_COLORS.map((c) => el("option", { value: c.hex, text: c.label }, [], doc)),
    doc
  );

  return el(
    "div",
    { className: "span-full checkins-grid" },
    [
      el(
        "article",
        { className: "card" },
        [
          el("h2", { className: "card-title", text: "Life areas (optional tags)" }, [], doc),
          el(
            "ul",
            {},
            categories.map((cat) =>
              el(
                "li",
                { className: "switch-row" },
                [
                  el(
                    "div",
                    { className: "legend-item" },
                    [renderCategoryDot(cat.color, 11, doc), el("span", { text: cat.name }, [], doc)],
                    doc
                  ),
                ],
                doc
              )
            ),
            doc
          ),
          el(
            "form",
            {
              className: "form-row",
              on: {
                submit: (e) => {
                  e.preventDefault();
                  if (!nameInput.value.trim()) return;
                  actions?.onSaveCategory?.({
                    name: nameInput.value.trim(),
                    color: colorSelect.value,
                    icon: "tag",
                  });
                  nameInput.value = "";
                },
              },
            },
            [
              nameInput,
              colorSelect,
              el("button", { type: "submit", className: "pill-btn pill-btn--primary", text: "Add life area" }, [], doc),
            ],
            doc
          ),
        ],
        doc
      ),
      el(
        "article",
        { className: "card" },
        [
          el("h2", { className: "card-title", text: "Data ownership & session" }, [], doc),
          el(
            "p",
            {
              className: "muted-copy",
              text: "Download a full JSON archive of your data, sign out of this device, or permanently erase your account.",
            },
            [],
            doc
          ),
          el(
            "div",
            { className: "form-stack" },
            [
              el(
                "button",
                {
                  type: "button",
                  className: "pill-btn",
                  text: "Export my data (JSON)",
                  on: { click: () => actions?.onExportData?.() },
                },
                [],
                doc
              ),
              el(
                "button",
                {
                  type: "button",
                  className: "pill-btn",
                  text: "Sign out",
                  on: { click: () => actions?.onLogout?.() },
                },
                [],
                doc
              ),
              el(
                "button",
                {
                  type: "button",
                  className: "pill-btn pill-btn--danger",
                  text: "Delete my account",
                  on: { click: (evt) => actions?.onPromptDeleteAccount?.(evt.currentTarget) },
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
}

export function renderMeView(
  container,
  { data, actions, onOpenHelp, onOpenArticle, doc = globalThis.document } = {}
) {
  if (!container) {
    return;
  }
  clearChildren(container);
  const me = data || {};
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

  container.appendChild(
    el(
      "div",
      { className: "me-grid" },
      [
        renderSummaryAndRecordsCard(me, doc),
        renderConsistencyAndStreaksCard(me, doc),
        renderReasonBreakdownCard(me, doc),
        renderHelpLauncherCard(openHelp, doc),
        renderSettingsAndSharingCard(me, actions, openHelp, doc),
        renderCategoriesAndAccountCard(me, actions, doc),
      ],
      doc
    )
  );
}
