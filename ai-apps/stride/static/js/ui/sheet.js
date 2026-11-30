/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Accessible <dialog> Sheets: Two-Tap '+' Quick Log, Postpone/Decline Reasons, Calendar Block & Delete Account */

import { clearChildren, el, setSafeAttr } from "./dom.js";
import { POSTPONE_REASONS, shiftIsoDate } from "./format.js";
import { closeActiveHelpPopover, renderHelpTip } from "./tooltip.js";

function showDialogSafely(dialog) {
  if (!dialog) {
    return;
  }
  if (typeof dialog.showModal === "function" && !dialog.open) {
    try {
      dialog.showModal();
      return;
    } catch (_err) {
      /* fallback for detached/test nodes */
    }
  }
  dialog.open = true;
  setSafeAttr(dialog, "open", "");
}

function closeDialogSafely(dialog, triggerEl = null) {
  if (!dialog) {
    return;
  }
  closeActiveHelpPopover(dialog.ownerDocument || globalThis.document, {
    restoreFocus: false,
  });
  if (typeof dialog.close === "function" && dialog.open) {
    dialog.close();
  }
  dialog.open = false;
  if (typeof dialog.removeAttribute === "function") {
    dialog.removeAttribute("open");
  }
  if (triggerEl && typeof triggerEl.focus === "function") {
    triggerEl.focus();
  }
}

function attachBackdropClose(dialog, triggerEl = null) {
  if (!dialog || dialog.dataset.backdropBound === "true") {
    return;
  }
  dialog.dataset.backdropBound = "true";
  dialog.addEventListener("click", (evt) => {
    if (evt.target === dialog) {
      closeDialogSafely(dialog, triggerEl);
    }
  });
  dialog.addEventListener("close", () => {
    closeActiveHelpPopover(dialog.ownerDocument || globalThis.document, {
      restoreFocus: false,
    });
  });
}

export function closeActiveSheet(doc = globalThis.document) {
  if (!doc) {
    return;
  }
  closeActiveHelpPopover(doc, { restoreFocus: false });
  for (const id of ["quick-log-sheet", "action-modal"]) {
    const dlg = doc.getElementById(id);
    if (dlg && (dlg.open || dlg.hasAttribute("open"))) {
      closeDialogSafely(dlg);
    }
  }
}

/* 1. Two-Tap '+' Quick Log Bottom Sheet (Tap 1 opens with due habit selected; Tap 2 submits; Life Area optional) */
export function openQuickLogSheet(
  {
    activities = [],
    tasks = [],
    categories = [],
    localDate = "2026-11-22",
    onSubmitLog = async () => {},
    onOpenHelp = null,
    onOpenArticle = null,
    actions = null,
    triggerEl = null,
  } = {},
  doc = globalThis.document
) {
  const dialog = doc?.getElementById("quick-log-sheet");
  if (!dialog) {
    return null;
  }
  const openHelpCb =
    onOpenHelp || onOpenArticle || actions?.onOpenHelp || actions?.onOpenArticle;
  attachBackdropClose(dialog, triggerEl);
  closeActiveHelpPopover(doc, { restoreFocus: false });
  clearChildren(dialog);

  const activeActivities = (Array.isArray(activities) ? activities : []).filter((a) => a && !a.archived);
  const openTasks = (Array.isArray(tasks) ? tasks : []).filter(
    (t) => t && t.task_id && t.status === "todo"
  );
  const activeCategories = (Array.isArray(categories) ? categories : []).filter(
    (c) => c && c.category_id && !c.archived
  );
  const firstUnfinished =
    activeActivities.find((a) => !a.is_met_today) || activeActivities[0] || null;

  let selectedMode = firstUnfinished
    ? "activity"
    : openTasks.length > 0
      ? "task"
      : "category";
  let selectedActivityId = firstUnfinished ? firstUnfinished.activity_id : "";
  let selectedTaskId = openTasks[0]?.task_id || "";
  let selectedCategoryId =
    firstUnfinished?.category_id ||
    activeActivities[0]?.category_id ||
    activeCategories[0]?.category_id ||
    "";
  let selectedDate = localDate;

  const dateChoices = [
    { label: "Today", value: localDate },
    { label: "Yesterday (late)", value: shiftIsoDate(localDate, -1) },
    { label: "2d ago (0 pts)", value: shiftIsoDate(localDate, -2) },
  ];

  const actionsContainer = el("div", { className: "form-stack" }, [], doc);

  const submitAndClose = async (payload) => {
    closeDialogSafely(dialog, triggerEl);
    await onSubmitLog({
      ...payload,
      local_date: selectedDate,
      source: "log_sheet",
    });
  };

  const rebuildQuickButtons = () => {
    clearChildren(actionsContainer);
    const act =
      selectedMode === "activity"
        ? activeActivities.find((a) => a.activity_id === selectedActivityId) || null
        : null;
    const task =
      selectedMode === "task"
        ? openTasks.find((t) => t.task_id === selectedTaskId) || null
        : null;

    if (act) {
      selectedCategoryId = act.category_id || "";
      const actCatId = act.category_id || null;
      const kind = act.kind || "duration";

      if (kind === "avoid") {
        actionsContainer.appendChild(
          el(
            "div",
            { className: "pill-row" },
            [
              el(
                "button",
                {
                  type: "button",
                  className: "pill-btn pill-btn--primary",
                  text: "Kept today",
                  on: {
                    click: () =>
                      submitAndClose({
                        activity_id: act.activity_id,
                        category_id: actCatId,
                        minutes: 0,
                        outcome: "kept",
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
                      submitAndClose({
                        activity_id: act.activity_id,
                        category_id: actCatId,
                        minutes: 0,
                        outcome: "slip",
                        title: act.title,
                      }),
                  },
                },
                [],
                doc
              ),
            ],
            doc
          )
        );
        return;
      }

      if (kind === "yes_no" || kind === "count") {
        const btns = [
          el(
            "button",
            {
              type: "button",
              className: "pill-btn pill-btn--primary",
              text: kind === "count" ? "+1 count" : "Done",
              on: {
                click: () =>
                  submitAndClose({
                    activity_id: act.activity_id,
                    category_id: actCatId,
                    minutes: 0,
                    count_value: 1,
                    outcome: "done",
                    title: act.title,
                  }),
              },
            },
            [],
            doc
          ),
        ];
        if (act.minimum_version) {
          btns.push(
            el(
              "button",
              {
                type: "button",
                className: "pill-btn",
                text: `2-min: ${act.minimum_version}`,
                on: {
                  click: () =>
                    submitAndClose({
                      activity_id: act.activity_id,
                      category_id: actCatId,
                      minutes: 2,
                      outcome: "minimum",
                      title: act.title,
                    }),
                },
              },
              [],
              doc
            )
          );
        }
        actionsContainer.appendChild(el("div", { className: "pill-row" }, btns, doc));
        return;
      }

      const increments =
        Array.isArray(act.quick_increments) && act.quick_increments.length > 0
          ? act.quick_increments
          : [15, 30, 60];
      const remainingMin = Math.max(
        5,
        Number(act.daily_target || 30) - Number(act.logged_today_minutes || 0)
      );

      const quickBtns = increments.map((inc, idx) =>
        el(
          "button",
          {
            type: "button",
            className: idx === 0 ? "pill-btn pill-btn--primary tabular-nums" : "pill-btn tabular-nums",
            text: `+${inc} min`,
            on: {
              click: () =>
                submitAndClose({
                  activity_id: act.activity_id,
                  category_id: actCatId,
                  minutes: Number(inc),
                  outcome: "logged",
                  title: act.title,
                }),
            },
          },
          [],
          doc
        )
      );

      quickBtns.push(
        el(
          "button",
          {
            type: "button",
            className: "pill-btn",
            text: "Done",
            on: {
              click: () =>
                submitAndClose({
                  activity_id: act.activity_id,
                  category_id: actCatId,
                  minutes: remainingMin,
                  outcome: "done",
                  title: act.title,
                }),
            },
          },
          [],
          doc
        )
      );

      if (act.minimum_version) {
        quickBtns.push(
          el(
            "button",
            {
              type: "button",
              className: "pill-btn",
              text: `2-min: ${act.minimum_version}`,
              on: {
                click: () =>
                  submitAndClose({
                    activity_id: act.activity_id,
                    category_id: actCatId,
                    minutes: 2,
                    outcome: "minimum",
                    title: act.title,
                  }),
              },
            },
            [],
            doc
          )
        );
      }

      actionsContainer.appendChild(el("div", { className: "pill-row" }, quickBtns, doc));
    } else if (task) {
      const taskCatId = task.category_id || null;
      const estMin = Math.max(5, Number(task.estimated_minutes) || 30);
      const taskBtns = [15, 30].map((inc, idx) =>
        el(
          "button",
          {
            type: "button",
            className: idx === 0 ? "pill-btn pill-btn--primary tabular-nums" : "pill-btn tabular-nums",
            text: `+${inc} min`,
            on: {
              click: () =>
                submitAndClose({
                  task_id: task.task_id,
                  category_id: taskCatId,
                  minutes: inc,
                  outcome: "logged",
                  title: task.title,
                }),
            },
          },
          [],
          doc
        )
      );
      taskBtns.push(
        el(
          "button",
          {
            type: "button",
            className: "pill-btn",
            text: `Done (${estMin}m)`,
            on: {
              click: () =>
                submitAndClose({
                  task_id: task.task_id,
                  category_id: taskCatId,
                  minutes: estMin,
                  outcome: "done",
                  title: task.title,
                }),
            },
          },
          [],
          doc
        )
      );
      actionsContainer.appendChild(el("div", { className: "pill-row" }, taskBtns, doc));
    } else if (selectedCategoryId) {
      const catBtns = [15, 30, 60].map((inc, idx) =>
        el(
          "button",
          {
            type: "button",
            className: idx === 0 ? "pill-btn pill-btn--primary tabular-nums" : "pill-btn tabular-nums",
            text: `+${inc} min`,
            on: {
              click: () =>
                submitAndClose({
                  category_id: selectedCategoryId,
                  minutes: inc,
                  outcome: "logged",
                  title: "Life area block",
                }),
            },
          },
          [],
          doc
        )
      );
      actionsContainer.appendChild(el("div", { className: "pill-row" }, catBtns, doc));
    } else {
      actionsContainer.appendChild(
        el(
          "p",
          {
            className: "muted-copy",
            text: "Create a habit or objective first, or add an optional Life Area in Me.",
          },
          [],
          doc
        )
      );
      return;
    }

    const customInput = el(
      "input",
      {
        id: "qlog-custom-minutes",
        type: "number",
        className: "text-input tabular-nums",
        min: 1,
        max: 720,
        value: 20,
        ariaLabel: "Custom minutes to log",
      },
      [],
      doc
    );
    const customForm = el(
      "form",
      {
        className: "form-row",
        on: {
          submit: (e) => {
            e.preventDefault();
            const mins = Math.max(1, Math.min(720, Math.round(Number(customInput.value) || 15)));
            const actCurrent =
              selectedMode === "activity"
                ? activeActivities.find((a) => a.activity_id === selectedActivityId)
                : null;
            const taskCurrent =
              selectedMode === "task"
                ? openTasks.find((t) => t.task_id === selectedTaskId)
                : null;
            if (!actCurrent && !taskCurrent && !selectedCategoryId) {
              return;
            }
            submitAndClose({
              ...(actCurrent ? { activity_id: actCurrent.activity_id } : {}),
              ...(taskCurrent ? { task_id: taskCurrent.task_id } : {}),
              category_id: actCurrent
                ? actCurrent.category_id || null
                : taskCurrent
                  ? taskCurrent.category_id || null
                  : selectedCategoryId || null,
              minutes: mins,
              outcome: "logged",
              title: actCurrent
                ? actCurrent.title
                : taskCurrent
                  ? taskCurrent.title
                  : "Custom block",
            });
          },
        },
      },
      [
        customInput,
        el(
          "button",
          { type: "submit", className: "pill-btn", text: "Log custom min" },
          [],
          doc
        ),
      ],
      doc
    );
    actionsContainer.appendChild(customForm);
  };

  const clearAllTargetActive = () => {
    for (const b of activityRow.children) b.classList.remove("is-active");
    for (const b of taskRow.children) b.classList.remove("is-active");
    for (const b of categoryRow.children) b.classList.remove("is-active");
  };

  const activityPills = activeActivities.map((act) =>
    el(
      "button",
      {
        type: "button",
        className:
          selectedMode === "activity" && act.activity_id === selectedActivityId
            ? "pill-btn is-active"
            : "pill-btn",
        text: act.title,
        dataset: { quickLogActivity: act.activity_id },
        on: {
          click: (evt) => {
            selectedMode = "activity";
            selectedActivityId = act.activity_id;
            selectedCategoryId = act.category_id || "";
            clearAllTargetActive();
            evt.currentTarget.classList.add("is-active");
            rebuildQuickButtons();
          },
        },
      },
      [],
      doc
    )
  );
  const activityRow = el("div", { className: "pill-row" }, activityPills, doc);

  const taskPills = openTasks.map((task) =>
    el(
      "button",
      {
        type: "button",
        className:
          selectedMode === "task" && task.task_id === selectedTaskId
            ? "pill-btn is-active"
            : "pill-btn",
        text: task.title,
        dataset: { quickLogTask: task.task_id },
        on: {
          click: (evt) => {
            selectedMode = "task";
            selectedTaskId = task.task_id;
            selectedCategoryId = task.category_id || "";
            clearAllTargetActive();
            evt.currentTarget.classList.add("is-active");
            rebuildQuickButtons();
          },
        },
      },
      [],
      doc
    )
  );
  const taskRow = el("div", { className: "pill-row" }, taskPills, doc);

  const categoryPills = activeCategories.map((cat) =>
    el(
      "button",
      {
        type: "button",
        className:
          selectedMode === "category" && cat.category_id === selectedCategoryId
            ? "pill-btn is-active"
            : "pill-btn",
        text: cat.name,
        dataset: { quickLogCategory: cat.category_id },
        on: {
          click: (evt) => {
            selectedMode = "category";
            selectedCategoryId = cat.category_id;
            clearAllTargetActive();
            evt.currentTarget.classList.add("is-active");
            rebuildQuickButtons();
          },
        },
      },
      [],
      doc
    )
  );
  const categoryRow = el("div", { className: "pill-row" }, categoryPills, doc);

  const dateRow = el(
    "div",
    { className: "pill-row" },
    dateChoices.map((dc, idx) =>
      el(
        "button",
        {
          type: "button",
          className: idx === 0 ? "pill-btn is-active" : "pill-btn",
          text: dc.label,
          on: {
            click: (evt) => {
              selectedDate = dc.value;
              for (const b of dateRow.children) b.classList.remove("is-active");
              evt.currentTarget.classList.add("is-active");
            },
          },
        },
        [],
        doc
      )
    ),
    doc
  );

  rebuildQuickButtons();

  dialog.appendChild(
    el(
      "div",
      { className: "form-stack" },
      [
        el(
          "div",
          { className: "sheet-header" },
          [
            el(
              "div",
              { className: "heading-with-tip" },
              [
                el("h2", { id: "log-sheet-title", className: "card-title", text: "Quick log" }, [], doc),
                renderHelpTip(
                  "quick-logging",
                  {
                    align: "start",
                    onOpenArticle: (articleId) => {
                      closeDialogSafely(dialog, null);
                      if (typeof openHelpCb === "function") {
                        openHelpCb(articleId);
                      }
                    },
                  },
                  doc
                ),
              ],
              doc
            ),
            el(
              "button",
              {
                type: "button",
                className: "icon-pill-btn",
                text: "Close",
                on: { click: () => closeDialogSafely(dialog, triggerEl) },
              },
              [],
              doc
            ),
          ],
          doc
        ),
        activeActivities.length > 0
          ? el("div", { className: "field-group" }, [
              el("span", { className: "field-label", text: "Habit (tap 2 logs immediately)" }, [], doc),
              activityRow,
            ], doc)
          : null,
        openTasks.length > 0
          ? el("div", { className: "field-group" }, [
              el("span", { className: "field-label", text: "Or log effort on a task" }, [], doc),
              taskRow,
            ], doc)
          : null,
        activeCategories.length > 0
          ? el("div", { className: "field-group" }, [
              el("span", { className: "field-label", text: "Or log to an optional life area" }, [], doc),
              categoryRow,
            ], doc)
          : null,
        el("div", { className: "field-group" }, [
          el("span", { className: "field-label", text: "Date (up to 2 days backdated)" }, [], doc),
          dateRow,
        ], doc),
        actionsContainer,
      ],
      doc
    )
  );

  showDialogSafely(dialog);
  return dialog;
}

/* 2. Required Postpone / Decline Reason Sheet */
export function openReasonSheet(
  {
    heading = "Choose a reason",
    subtitle = "Honest reasons turn postponements into clear feedback.",
    includeDatePicker = false,
    defaultToDate = "",
    onSelectReason = async () => {},
    triggerEl = null,
  } = {},
  doc = globalThis.document
) {
  const dialog = doc?.getElementById("action-modal");
  if (!dialog) {
    return null;
  }
  attachBackdropClose(dialog, triggerEl);
  closeActiveHelpPopover(doc, { restoreFocus: false });
  clearChildren(dialog);

  const dateInput = includeDatePicker
    ? el(
        "input",
        {
          id: "reason-move-to-date",
          type: "date",
          className: "text-input",
          value: defaultToDate,
          required: true,
          ariaLabel: "Move to date",
        },
        [],
        doc
      )
    : null;

  const reasonBtns = POSTPONE_REASONS.map((reason) =>
    el(
      "button",
      {
        type: "button",
        className: "pill-btn",
        text: reason.label,
        dataset: { reasonCode: reason.code },
        on: {
          click: async () => {
            const toDate = dateInput ? dateInput.value : defaultToDate;
            closeDialogSafely(dialog, triggerEl);
            await onSelectReason({ reason_code: reason.code, to_date: toDate });
          },
        },
      },
      [],
      doc
    )
  );

  dialog.appendChild(
    el(
      "div",
      { className: "form-stack" },
      [
        el(
          "div",
          { className: "sheet-header" },
          [
            el("h2", { id: "action-modal-title", className: "card-title", text: heading }, [], doc),
            el(
              "button",
              {
                type: "button",
                className: "icon-pill-btn",
                text: "Cancel",
                on: { click: () => closeDialogSafely(dialog, triggerEl) },
              },
              [],
              doc
            ),
          ],
          doc
        ),
        el("p", { className: "muted-copy", text: subtitle }, [], doc),
        dateInput
          ? el("div", { className: "field-group" }, [
              el("label", { className: "field-label", for: "reason-move-to-date", text: "Move to date" }, [], doc),
              dateInput,
            ], doc)
          : null,
        el("div", { className: "form-stack" }, reasonBtns, doc),
      ],
      doc
    )
  );

  showDialogSafely(dialog);
  return dialog;
}

/* 3. Accessible Custom Confirmation & Delete-Account Dialog (Zero native blocking dialogs) */
export function openConfirmDialog(
  {
    heading = "Please verify",
    bodyText = "",
    requireTypedWord = "",
    submitLabel = "Proceed",
    destructive = false,
    onApprove = async () => {},
    triggerEl = null,
  } = {},
  doc = globalThis.document
) {
  const dialog = doc?.getElementById("action-modal");
  if (!dialog) {
    return null;
  }
  attachBackdropClose(dialog, triggerEl);
  closeActiveHelpPopover(doc, { restoreFocus: false });
  clearChildren(dialog);

  const typedInput = requireTypedWord
    ? el(
        "input",
        {
          id: "confirm-typed-word",
          type: "text",
          className: "text-input",
          placeholder: `Type ${requireTypedWord}`,
          ariaLabel: `Type "${requireTypedWord}" to proceed`,
        },
        [],
        doc
      )
    : null;

  const submitBtn = el(
    "button",
    {
      type: "submit",
      className: destructive ? "pill-btn pill-btn--danger-solid" : "pill-btn pill-btn--primary",
      text: submitLabel,
      disabled: Boolean(requireTypedWord),
    },
    [],
    doc
  );

  if (typedInput) {
    typedInput.addEventListener("input", () => {
      submitBtn.disabled = typedInput.value.trim() !== requireTypedWord;
    });
  }

  const form = el(
    "form",
    {
      className: "form-stack",
      on: {
        submit: async (e) => {
          e.preventDefault();
          if (requireTypedWord && typedInput.value.trim() !== requireTypedWord) {
            return;
          }
          const typedVal = typedInput ? typedInput.value.trim() : "";
          closeDialogSafely(dialog, triggerEl);
          await onApprove(typedVal);
        },
      },
    },
    [
      el(
        "div",
        { className: "sheet-header" },
        [
          el("h2", { id: "action-modal-title", className: "card-title", text: heading }, [], doc),
          el(
            "button",
            {
              type: "button",
              className: "icon-pill-btn",
              text: "Cancel",
              on: { click: () => closeDialogSafely(dialog, triggerEl) },
            },
            [],
            doc
          ),
        ],
        doc
      ),
      bodyText ? el("p", { className: "muted-copy", text: bodyText }, [], doc) : null,
      typedInput
        ? el("div", { className: "field-group" }, [
            el("label", { className: "field-label", for: "confirm-typed-word", text: `Type "${requireTypedWord}" to proceed` }, [], doc),
            typedInput,
          ], doc)
        : null,
      el("div", { className: "pill-row" }, [submitBtn], doc),
    ],
    doc
  );

  dialog.appendChild(form);
  showDialogSafely(dialog);
  return dialog;
}

export function openDeleteAccountDialog(
  { onDeleteConfirmed = async () => {}, triggerEl = null } = {},
  doc = globalThis.document
) {
  return openConfirmDialog(
    {
      heading: "Delete account permanently",
      bodyText:
        "Deleting your account permanently removes your categories, time entries, tasks, goals, measurements, and active sessions.",
      requireTypedWord: "DELETE",
      submitLabel: "Delete my account",
      destructive: true,
      onApprove: (typed) => onDeleteConfirmed(typed),
      triggerEl,
    },
    doc
  );
}

/* 4. Stateless Google Calendar Link & RFC 5545 .ics Download Sheet */
export function openCalendarSheet(
  {
    title = "Focus block",
    date = "2026-11-22",
    startHhmm = "09:00",
    minutes = 30,
    taskId = "",
    activityId = "",
    fetchCalendarLink = null,
    triggerEl = null,
  } = {},
  doc = globalThis.document
) {
  const dialog = doc?.getElementById("action-modal");
  if (!dialog) {
    return null;
  }
  attachBackdropClose(dialog, triggerEl);
  closeActiveHelpPopover(doc, { restoreFocus: false });
  clearChildren(dialog);

  const dateInput = el(
    "input",
    { id: "cal-block-date", type: "date", className: "text-input", value: date, ariaLabel: "Date" },
    [],
    doc
  );
  const timeInput = el(
    "input",
    { id: "cal-block-start", type: "time", className: "text-input", value: startHhmm, ariaLabel: "Start" },
    [],
    doc
  );
  const minInput = el(
    "input",
    {
      id: "cal-block-minutes",
      type: "number",
      className: "text-input tabular-nums",
      min: 5,
      max: 480,
      value: minutes,
      ariaLabel: "Minutes",
    },
    [],
    doc
  );

  const gcalAnchor = el(
    "a",
    {
      className: "btn-link btn-link--primary",
      href: "#",
      target: "_blank",
      rel: "noopener noreferrer",
      text: "Add to Google Calendar",
    },
    [],
    doc
  );

  const icsAnchor = el(
    "a",
    {
      className: "btn-link",
      href: "#",
      download: "stride-block.ics",
      text: "Download .ics file",
    },
    [],
    doc
  );

  const buildQueryParams = () => {
    const params = new URLSearchParams({
      title,
      date: dateInput.value || date,
      start_hhmm: timeInput.value || "09:00",
      minutes: String(Math.max(5, Number(minInput.value) || 30)),
    });
    if (taskId) params.set("task_id", taskId);
    if (activityId) params.set("activity_id", activityId);
    return params;
  };

  const buildFallbackCalendarUrl = () => {
    const baseIso = dateInput.value || date;
    const dClean = baseIso.replace(/-/g, "");
    const [hh, mm] = (timeInput.value || "09:00").split(":").map(Number);
    const safeHh = Number.isFinite(hh) && hh >= 0 && hh <= 23 ? hh : 9;
    const safeMm = Number.isFinite(mm) && mm >= 0 && mm <= 59 ? mm : 0;
    const startTotal = safeHh * 60 + safeMm;
    const endTotal = startTotal + Math.max(5, Number(minInput.value) || 30);
    const dayOverflow = Math.floor(endTotal / 1440);
    const endClean = (dayOverflow > 0 ? shiftIsoDate(baseIso, dayOverflow) : baseIso).replace(/-/g, "");
    const ehh = String(Math.floor((endTotal % 1440) / 60)).padStart(2, "0");
    const emm = String(endTotal % 60).padStart(2, "0");
    const shh = String(safeHh).padStart(2, "0");
    const smm = String(safeMm).padStart(2, "0");
    const fallbackGcal = new URL("https://calendar.google.com/calendar/render");
    fallbackGcal.searchParams.set("action", "TEMPLATE");
    fallbackGcal.searchParams.set("text", title);
    fallbackGcal.searchParams.set("dates", `${dClean}T${shh}${smm}00/${endClean}T${ehh}${emm}00`);
    return fallbackGcal.toString();
  };

  const refreshLinks = async () => {
    const params = buildQueryParams();
    const fallbackUrl = buildFallbackCalendarUrl();
    setSafeAttr(icsAnchor, "href", `/api/calendar/ics?${params.toString()}`);
    setSafeAttr(gcalAnchor, "href", fallbackUrl);

    if (typeof fetchCalendarLink === "function") {
      try {
        const res = await fetchCalendarLink(params);
        if (res && typeof res.google_calendar_url === "string") {
          const parsed = new URL(res.google_calendar_url.trim());
          if (
            parsed.protocol === "https:" &&
            parsed.origin === "https://calendar.google.com" &&
            !parsed.username &&
            !parsed.password
          ) {
            setSafeAttr(gcalAnchor, "href", parsed.toString());
            return;
          }
        }
      } catch (_err) {
        /* retain deterministic https://calendar.google.com fallback */
      }
      setSafeAttr(gcalAnchor, "href", fallbackUrl);
    }
  };

  for (const inp of [dateInput, timeInput, minInput]) {
    inp.addEventListener("change", () => {
      refreshLinks();
    });
  }

  dialog.appendChild(
    el(
      "div",
      { className: "form-stack" },
      [
        el(
          "div",
          { className: "sheet-header" },
          [
            el("h2", { id: "action-modal-title", className: "card-title", text: `Time-block: ${title}` }, [], doc),
            el(
              "button",
              {
                type: "button",
                className: "icon-pill-btn",
                text: "Close",
                on: { click: () => closeDialogSafely(dialog, triggerEl) },
              },
              [],
              doc
            ),
          ],
          doc
        ),
        el("p", { className: "muted-copy", text: "Stateless calendar export — zero OAuth calendar permissions required." }, [], doc),
        el(
          "div",
          { className: "form-row" },
          [
            el("div", { className: "field-group" }, [el("label", { className: "field-label", for: "cal-block-date", text: "Date" }, [], doc), dateInput], doc),
            el("div", { className: "field-group" }, [el("label", { className: "field-label", for: "cal-block-start", text: "Start" }, [], doc), timeInput], doc),
            el("div", { className: "field-group" }, [el("label", { className: "field-label", for: "cal-block-minutes", text: "Minutes" }, [], doc), minInput], doc),
          ],
          doc
        ),
        el("div", { className: "pill-row" }, [gcalAnchor, icsAnchor], doc),
      ],
      doc
    )
  );

  refreshLinks();
  showDialogSafely(dialog);
  return dialog;
}
