/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Family Screen: Privacy-Scoped Member Cards, Shared Objectives Feed, 6 Cheer Codes, TaskRequest Inbox & Admin Invites */

import { clearChildren, el } from "../ui/dom.js";
import {
  formatMetricValue,
  formatPoints,
  formatPostponeReasonLabel,
  formatVerdictBadge,
} from "../ui/format.js";
import { renderHelpTip } from "../ui/tooltip.js";

const CHEER_OPTIONS = [
  { code: "streak", label: "Cheer streak" },
  { code: "consistency", label: "Steady pace" },
  { code: "milestone", label: "Nice milestone" },
  { code: "keep_going", label: "Keep going" },
  { code: "checkin_nudge", label: "Check-in nudge" },
  { code: "phase_milestone", label: "Phase milestone" },
];

function renderSharedObjectivesFeed(member, tone, doc) {
  if (!Object.hasOwn(member, "shared_objectives") || !Array.isArray(member.shared_objectives)) {
    return null;
  }
  const visible = member.shared_objectives.filter(
    (obj) => obj && typeof obj === "object" && obj.visibility !== "private"
  );
  if (visible.length === 0) {
    return null;
  }

  const cards = visible.map((obj) => {
    const verdictInfo = formatVerdictBadge(obj.verdict || "getting_started", tone);
    const verdictText = obj.verdict_label || verdictInfo.label;
    const adherencePct = Math.round(Number(obj.adherence_pct ?? 0));
    const done = Math.max(0, Math.round(Number(obj.completed_actions ?? 0)));
    const minRescued = Math.max(0, Math.round(Number(obj.minimum_rescued_actions ?? 0)));
    const missed = Math.max(0, Math.round(Number(obj.missed_actions ?? 0)));

    const badges = [
      obj.active_phase_title
        ? el("span", { className: "badge-chip", text: obj.active_phase_title }, [], doc)
        : null,
      el("span", { className: verdictInfo.badgeClass, text: verdictText }, [], doc),
      obj.due_checkpoint === true
        ? el("span", { className: "badge-chip badge-chip--warning", text: "Check-in due" }, [], doc)
        : null,
    ];

    const streakVal = Number(obj.current_streak ?? obj.best_streak ?? 0);
    if (streakVal > 0) {
      badges.push(
        el("span", { className: "stat-pill tabular-nums", text: `${streakVal}d streak` }, [], doc)
      );
    }

    let measurementNodes = null;
    if (
      Object.hasOwn(obj, "measurements") &&
      Array.isArray(obj.measurements) &&
      obj.measurements.length > 0
    ) {
      const mParts = obj.measurements
        .map((m) => {
          const val = m.latest_value ?? m.value;
          const formatted = formatMetricValue(val, m);
          const name = m.metric_name || m.name || "Measure";
          return `${name}: ${formatted}`;
        })
        .filter(Boolean);
      if (mParts.length > 0) {
        measurementNodes = el(
          "p",
          {
            className: "caption-copy tabular-nums",
            text: `Shared measures: ${mParts.join(" \u00B7 ")}`,
          },
          [],
          doc
        );
      }
    }

    return el(
      "li",
      {
        className: "shared-objective-card",
        dataset: { sharedGoalId: obj.goal_id || "" },
      },
      [
        el(
          "div",
          { className: "card-header" },
          [
            el("strong", { className: "activity-title", text: obj.title || "Shared objective" }, [], doc),
            el("span", { className: "badge-chip badge-chip--info tabular-nums", text: `${adherencePct}%` }, [], doc),
          ],
          doc
        ),
        el("div", { className: "pill-row" }, badges, doc),
        el(
          "p",
          {
            className: "caption-copy tabular-nums",
            text: `${done} done \u00B7 ${minRescued} 2-min \u00B7 ${missed} missed`,
          },
          [],
          doc
        ),
        measurementNodes,
      ],
      doc
    );
  });

  return el(
    "div",
    { className: "shared-objectives-feed" },
    [
      el("h4", { className: "field-label", text: "Shared objectives" }, [], doc),
      el("ul", { className: "shared-objectives-list" }, cards, doc),
    ],
    doc
  );
}

function renderMemberCard(member, tone, actions, doc) {
  const chips = [];

  if (Object.hasOwn(member, "points") || Object.hasOwn(member, "total_points")) {
    const pts = member.total_points ?? member.points ?? 0;
    chips.push(
      el("span", { className: "stat-pill tabular-nums", text: formatPoints(pts) }, [], doc)
    );
  }
  if (Object.hasOwn(member, "streak_days") || Object.hasOwn(member, "streaks")) {
    const st =
      typeof member.streak_days === "number"
        ? `${member.streak_days}d streak`
        : Array.isArray(member.streaks) && member.streaks[0]
          ? `${member.streaks[0].current_streak ?? 0}d streak`
          : null;
    if (st) {
      chips.push(el("span", { className: "stat-pill tabular-nums", text: st }, [], doc));
    }
  }
  /* Strict privacy check: render opt-in fields ONLY when explicitly present in server payload */
  if (Object.hasOwn(member, "discipline_score") && typeof member.discipline_score === "number") {
    chips.push(
      el(
        "span",
        { className: "badge-chip badge-chip--info tabular-nums", text: `Discipline ${member.discipline_score}/100` },
        [],
        doc
      )
    );
  }

  let cheerRow = null;
  if (member.can_cheer === true) {
    if (member.cheered_today === true) {
      chips.push(
        el("span", { className: "badge-chip badge-chip--success", text: "Cheered today" }, [], doc)
      );
    }
    cheerRow = el(
      "div",
      { className: "pill-row cheer-pill-row" },
      CHEER_OPTIONS.map((opt) =>
        el(
          "button",
          {
            type: "button",
            className: "pill-chip",
            text: opt.label,
            disabled: member.cheered_today === true,
            dataset: {
              cheerCode: opt.code,
              recipientId: member.user_id || "",
            },
            on: {
              click: () =>
                actions?.onSendCheer?.({
                  recipient_user_id: member.user_id,
                  cheer_code: opt.code,
                  recipient_name: member.name || "Member",
                }),
            },
          },
          [],
          doc
        )
      ),
      doc
    );
  }

  const details = [];
  if (Object.hasOwn(member, "execution_summary") && member.execution_summary) {
    const ex = member.execution_summary;
    const done = Math.max(0, Math.round(Number(ex.done_actions ?? ex.completed_actions ?? 0)));
    const min = Math.max(0, Math.round(Number(ex.minimum_rescued_actions ?? 0)));
    const missed = Math.max(0, Math.round(Number(ex.missed_actions ?? 0)));
    const left = Math.max(0, Math.round(Number(ex.left_actions ?? ex.remaining_actions ?? 0)));
    const pct = Math.round(Number(ex.adherence_pct ?? 0));
    details.push(
      el(
        "p",
        {
          className: "muted-copy tabular-nums",
          text: `Weekly execution: ${done} done \u00B7 ${min} 2-min \u00B7 ${missed} missed \u00B7 ${left} left (${pct}%)`,
        },
        [],
        doc
      )
    );
  }
  const sharedFeed = renderSharedObjectivesFeed(member, tone, doc);
  if (sharedFeed) {
    details.push(sharedFeed);
  }
  if (Object.hasOwn(member, "task_titles") && Array.isArray(member.task_titles) && member.task_titles.length > 0) {
    details.push(
      el("p", { className: "caption-copy", text: `Shared tasks: ${member.task_titles.join(", ")}` }, [], doc)
    );
  }
  if (Object.hasOwn(member, "measurements") && Array.isArray(member.measurements) && member.measurements.length > 0) {
    details.push(
      el("p", { className: "caption-copy tabular-nums", text: `Shared measurements: ${member.measurements.length} recorded` }, [], doc)
    );
  }
  if (Object.hasOwn(member, "postpone_reasons") && Array.isArray(member.postpone_reasons) && member.postpone_reasons.length > 0) {
    const top = member.postpone_reasons[0];
    details.push(
      el(
        "p",
        {
          className: "caption-copy",
          text: `Top postpone reason: ${formatPostponeReasonLabel(top.reason_code)} (${top.percent ?? 0}%)`,
        },
        [],
        doc
      )
    );
  }

  return el(
    "article",
    { className: "card" },
    [
      el(
        "div",
        { className: "card-header" },
        [
          el("h3", { className: "card-title", text: member.name || "Member" }, [], doc),
          member.role
            ? el("span", { className: "badge-chip", text: member.role }, [], doc)
            : null,
        ],
        doc
      ),
      chips.length > 0 ? el("div", { className: "pill-row" }, chips, doc) : null,
      ...details,
      cheerRow,
    ],
    doc
  );
}

function renderRecentCheersCard(recentCheers, doc) {
  if (!Array.isArray(recentCheers) || recentCheers.length === 0) {
    return null;
  }
  const rows = recentCheers.slice(0, 5).map((c) => {
    const header = c.recipient_display_name
      ? `${c.sender_display_name || "Member"} \u2192 ${c.recipient_display_name}: ${c.label || "Cheered consistency"}`
      : `${c.sender_display_name || "Member"}: ${c.label || "Cheered consistency"}`;
    return el(
      "li",
      { className: "cheer-row" },
      [
        el("span", { className: "muted-copy", text: header }, [], doc),
        c.local_date
          ? el("span", { className: "sender-pill tabular-nums", text: c.local_date }, [], doc)
          : null,
      ],
      doc
    );
  });

  return el(
    "article",
    { className: "card" },
    [
      el("h2", { className: "card-title", text: "Recent household cheers" }, [], doc),
      el("ul", { className: "cheer-list" }, rows, doc),
    ],
    doc
  );
}

function renderInboxCard(inboxRequests, categories, activeGoals, localDate, actions, openHelp, doc) {
  const pending = (Array.isArray(inboxRequests) ? inboxRequests : []).filter(
    (r) => r.status === "pending" || r.status === "counter_proposed"
  );

  const catList = (Array.isArray(categories) ? categories : []).filter(
    (c) => c && c.category_id && !c.archived
  );
  const goalList = (Array.isArray(activeGoals) ? activeGoals : []).filter(
    (g) => g && g.goal_id && g.status !== "archived"
  );

  const items = pending.map((req, idx) => {
    const defaultCatId =
      catList.some((c) => c.category_id === req.suggested_category_id)
        ? req.suggested_category_id
        : "";
    const safeId = String(req.request_id || idx).replace(/[^a-zA-Z0-9_-]/g, "");

    const catSelect = el(
      "select",
      {
        id: `family-inbox-cat-${safeId}-${idx}`,
        className: "select-input",
        value: defaultCatId,
        ariaLabel: `Choose life area for ${req.title} (optional)`,
      },
      [
        el("option", { value: "", text: "No life area (optional)", selected: defaultCatId === "" }, [], doc),
        ...catList.map((c) =>
          el(
            "option",
            {
              value: c.category_id,
              text: c.name,
              selected: c.category_id === defaultCatId,
            },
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
        id: `family-inbox-goal-${safeId}-${idx}`,
        className: "select-input",
        value: "",
        ariaLabel: `Link objective for ${req.title} (optional)`,
      },
      [
        el("option", { value: "", text: "No objective (optional)", selected: true }, [], doc),
        ...goalList.map((g) =>
          el(
            "option",
            { value: g.goal_id, text: g.title || g.goal_id },
            [],
            doc
          )
        ),
      ],
      doc
    );
    const dateInput = el(
      "input",
      {
        id: `family-inbox-date-${safeId}-${idx}`,
        type: "date",
        className: "text-input",
        value: req.suggested_date || localDate,
        ariaLabel: `Planned date for ${req.title}`,
      },
      [],
      doc
    );

    return el(
      "div",
      { className: "form-stack" },
      [
        el(
          "div",
          { className: "card-header" },
          [
            el("h3", { className: "activity-title", text: req.title }, [], doc),
            el(
              "span",
              {
                className: "sender-pill tabular-nums",
                text: `from ${req.sender_name || "Family"} · ${req.estimated_minutes || 15}m`,
              },
              [],
              doc
            ),
          ],
          doc
        ),
        req.notes ? el("p", { className: "muted-copy", text: req.notes }, [], doc) : null,
        el("div", { className: "form-row" }, [catSelect, goalSelect, dateInput], doc),
        el(
          "div",
          { className: "pill-row" },
          [
            el(
              "button",
              {
                type: "button",
                className: "pill-btn pill-btn--primary",
                text: "Accept into plan",
                on: {
                  click: () => {
                    actions?.onDecideRequest?.(req.request_id, {
                      decision: "accept",
                      category_id: catSelect.value || null,
                      goal_id: goalSelect.value || null,
                      planned_date: dateInput.value || localDate,
                    });
                  },
                },
              },
              [],
              doc
            ),
            el(
              "button",
              {
                type: "button",
                className: "pill-btn",
                text: "Counter-propose date",
                on: {
                  click: () =>
                    actions?.onDecideRequest?.(req.request_id, {
                      decision: "counter_propose",
                      counter_proposed_date: dateInput.value || localDate,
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
                text: "Decline",
                on: {
                  click: (evt) =>
                    actions?.onPromptDeclineRequest?.(req.request_id, req.title, evt.currentTarget),
                },
              },
              [],
              doc
            ),
          ],
          doc
        ),
        el("hr", { className: "card-divider" }, [], doc),
      ],
      doc
    );
  });

  return el(
    "article",
    { className: "card" },
    [
      el(
        "div",
        { className: "heading-with-tip" },
        [
          el("h2", { className: "card-title", text: "Your task request inbox" }, [], doc),
          renderHelpTip("task-requests", { onOpenArticle: openHelp }, doc),
        ],
        doc
      ),
      items.length > 0
        ? el("div", { className: "form-stack" }, items, doc)
        : el("p", { className: "muted-copy", text: "Your inbox is clear." }, [], doc),
    ],
    doc
  );
}

function renderSendRequestCard(members, viewerUserId, localDate, actions, doc) {
  const recipients = (Array.isArray(members) ? members : []).filter(
    (m) => m.user_id && m.user_id !== viewerUserId
  );
  if (recipients.length === 0) {
    return el(
      "article",
      { className: "card" },
      [
        el("h2", { className: "card-title", text: "Send a task request" }, [], doc),
        el("p", { className: "muted-copy", text: "Invite another household member to send collaborative task requests." }, [], doc),
      ],
      doc
    );
  }

  const recipientSelect = el(
    "select",
    {
      id: "family-request-recipient",
      className: "select-input",
      value: recipients[0]?.user_id || "",
      ariaLabel: "Recipient member",
    },
    recipients.map((m) => el("option", { value: m.user_id, text: m.name || m.user_id }, [], doc)),
    doc
  );
  const titleInput = el(
    "input",
    {
      id: "family-request-title",
      type: "text",
      className: "text-input",
      placeholder: "Task title (e.g., Book dentist)",
      required: true,
      ariaLabel: "Task request title",
    },
    [],
    doc
  );
  const minInput = el(
    "input",
    {
      id: "family-request-minutes",
      type: "number",
      className: "text-input tabular-nums",
      min: 5,
      max: 480,
      value: 20,
      ariaLabel: "Estimated minutes",
    },
    [],
    doc
  );
  const dateInput = el(
    "input",
    {
      id: "family-request-date",
      type: "date",
      className: "text-input",
      value: localDate,
      ariaLabel: "Suggested date",
    },
    [],
    doc
  );

  return el(
    "article",
    { className: "card" },
    [
      el("h2", { className: "card-title", text: "Send a task request" }, [], doc),
      el(
        "form",
        {
          className: "form-stack",
          on: {
            submit: (e) => {
              e.preventDefault();
              if (!titleInput.value.trim() || !recipientSelect.value) return;
              actions?.onSendRequest?.({
                recipient_user_id: recipientSelect.value,
                title: titleInput.value.trim(),
                estimated_minutes: Math.max(5, Number(minInput.value) || 20),
                suggested_date: dateInput.value || localDate,
              });
              titleInput.value = "";
            },
          },
        },
        [
          recipientSelect,
          titleInput,
          el("div", { className: "form-row" }, [minInput, dateInput], doc),
          el("button", { type: "submit", className: "pill-btn pill-btn--primary", text: "Send request" }, [], doc),
        ],
        doc
      ),
    ],
    doc
  );
}

function renderSentRequestsCard(sentRequests, doc) {
  const list = Array.isArray(sentRequests) ? sentRequests : [];
  const rows = list.map((sr) => {
    const status = sr.sender_status || "pending";
    const cls =
      status === "done"
        ? "badge-chip badge-chip--success"
        : status === "overdue"
          ? "badge-chip badge-chip--danger"
          : "badge-chip badge-chip--info";
    return el(
      "li",
      { className: "switch-row" },
      [
        el(
          "div",
          {},
          [
            el("span", { className: "task-title", text: sr.title }, [], doc),
            el(
              "p",
              {
                className: "caption-copy tabular-nums",
                text: sr.counter_proposed_date
                  ? `Counter-proposed: ${sr.counter_proposed_date} (${sr.estimated_minutes}m)`
                  : `Suggested: ${sr.suggested_date} (${sr.estimated_minutes}m)`,
              },
              [],
              doc
            ),
          ],
          doc
        ),
        el("span", { className: cls, text: status }, [], doc),
      ],
      doc
    );
  });

  return el(
    "article",
    { className: "card" },
    [
      el("h2", { className: "card-title", text: "Tasks you sent" }, [], doc),
      rows.length > 0
        ? el("ul", {}, rows, doc)
        : el("p", { className: "muted-copy", text: "No sent requests yet." }, [], doc),
    ],
    doc
  );
}

function renderAdminInviteCard(invitations, actions, doc) {
  const emailInput = el(
    "input",
    {
      id: "family-invite-email",
      type: "email",
      className: "text-input",
      placeholder: "partner@example.org",
      required: true,
      ariaLabel: "Household member email",
    },
    [],
    doc
  );
  const roleSelect = el(
    "select",
    {
      id: "family-invite-role",
      className: "select-input",
      value: "member",
      ariaLabel: "Invitation role",
    },
    [
      el("option", { value: "member", text: "Member" }, [], doc),
      el("option", { value: "admin", text: "Admin" }, [], doc),
    ],
    doc
  );

  const inviteList = (Array.isArray(invitations) ? invitations : []).map((inv) =>
    el(
      "li",
      { className: "switch-row" },
      [
        el("span", { text: inv.email_masked || inv.invited_email_masked || "Invited member" }, [], doc),
        el("span", { className: "badge-chip", text: inv.status || "pending" }, [], doc),
      ],
      doc
    )
  );

  return el(
    "article",
    { className: "card" },
    [
      el("h2", { className: "card-title", text: "Invite household member" }, [], doc),
      inviteList.length > 0 ? el("ul", {}, inviteList, doc) : null,
      el(
        "form",
        {
          className: "form-row",
          on: {
            submit: (e) => {
              e.preventDefault();
              if (!emailInput.value.trim()) return;
              actions?.onInviteMember?.({
                email: emailInput.value.trim(),
                role: roleSelect.value,
              });
              emailInput.value = "";
            },
          },
        },
        [
          emailInput,
          roleSelect,
          el("button", { type: "submit", className: "pill-btn pill-btn--primary", text: "Send invite" }, [], doc),
        ],
        doc
      ),
    ],
    doc
  );
}

export function renderFamilyView(
  container,
  { data, state, actions, onOpenHelp, onOpenArticle, doc = globalThis.document } = {}
) {
  if (!container) {
    return;
  }
  clearChildren(container);
  const family = data || {};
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
  const localDate = state?.todayData?.local_date || "2026-11-22";
  const viewerId = state?.user?.user_id || state?.todayData?.user?.user_id || "";
  const tone =
    state?.user?.tone || state?.meData?.user?.tone || state?.todayData?.user?.tone || "balanced";
  const rawCategories = state?.meData?.categories?.length ? state.meData.categories : [];
  const categories = rawCategories.filter((c) => c && c.category_id && !c.archived);
  const activeGoals = (Array.isArray(state?.goalsData?.goals) ? state.goalsData.goals : [])
    .map((item) => item?.goal || item)
    .filter((g) => g && g.goal_id && g.status !== "archived");

  if (!family.household) {
    const nameInput = el(
      "input",
      {
        id: "family-household-name",
        type: "text",
        className: "text-input",
        placeholder: "Household name (e.g., Santos Home)",
        required: true,
        ariaLabel: "Household name",
      },
      [],
      doc
    );
    container.appendChild(
      el(
        "article",
        { className: "card" },
        [
          el(
            "div",
            { className: "heading-with-tip" },
            [
              el("h2", { className: "card-title", text: "Create your household" }, [], doc),
              renderHelpTip("task-requests", { onOpenArticle: openHelp }, doc),
            ],
            doc
          ),
          el(
            "p",
            {
              className: "muted-copy",
              text: "Each person keeps their private objectives and chooses which goals or stats to share, while collaborating via respectful task requests.",
            },
            [],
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
                  actions?.onCreateHousehold?.({ name: nameInput.value.trim() });
                },
              },
            },
            [
              nameInput,
              el("button", { type: "submit", className: "pill-btn pill-btn--primary", text: "Create household" }, [], doc),
            ],
            doc
          ),
        ],
        doc
      )
    );
    return;
  }

  const members = Array.isArray(family.members) ? family.members : [];
  container.appendChild(
    el(
      "div",
      { className: "family-grid" },
      [
        el(
          "article",
          { className: "card span-full" },
          [
            el(
              "div",
              { className: "card-header" },
              [
                el("h2", { className: "card-title", text: family.household.name || "Household" }, [], doc),
                el(
                  "div",
                  { className: "pill-row" },
                  [
                    family.role
                      ? el("span", { className: "badge-chip", text: `Role: ${family.role}` }, [], doc)
                      : null,
                    typeof family.my_on_time_rate_pct === "number"
                      ? el(
                          "span",
                          {
                            className: "badge-chip badge-chip--success tabular-nums",
                            text: `On-time rate: ${family.my_on_time_rate_pct}%`,
                          },
                          [],
                          doc
                        )
                      : null,
                  ],
                  doc
                ),
              ],
              doc
            ),
            el(
              "div",
              { className: "member-grid" },
              members.map((m) => renderMemberCard(m, tone, actions, doc)),
              doc
            ),
          ],
          doc
        ),
        renderRecentCheersCard(family.recent_cheers, doc),
        renderInboxCard(family.inbox_requests, categories, activeGoals, localDate, actions, openHelp, doc),
        renderSendRequestCard(members, viewerId, localDate, actions, doc),
        renderSentRequestsCard(family.sent_requests, doc),
        family.role === "admin"
          ? renderAdminInviteCard(family.invitations, actions, doc)
          : null,
      ],
      doc
    )
  );
}
