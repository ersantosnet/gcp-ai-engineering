/* ============================================================================
 * StrideAI — Hardened Frontend Controller (static/app.js)
 * Enforces mandatory-secure-web-skills & .gemini/rules/04-cloudtop-and-ui-standards.md:
 * - Zero innerHTML / outerHTML / document.write / insertAdjacentHTML
 * - Zero localStorage / sessionStorage token storage (uses HttpOnly __Host- cookie + in-memory CSRF)
 * - Zero native blocking dialogs (window.alert, window.confirm, window.prompt)
 * ============================================================================ */

const APP_STATE = {
  csrfToken: "",
  currentUser: null,
  activeTab: "today",
  dashboard: null
};

function makeEl(tag, className, text) {
  const el = document.createElement(tag);
  if (className) {
    el.className = className;
  }
  if (text !== undefined && text !== null) {
    el.textContent = String(text);
  }
  return el;
}

function showToast(message) {
  const container = document.getElementById("toast-region");
  if (!container) {
    return;
  }
  const banner = makeEl("div", "toast-banner", message);
  banner.setAttribute("role", "status");
  container.appendChild(banner);
  window.setTimeout(() => {
    if (banner.parentNode) {
      banner.parentNode.removeChild(banner);
    }
  }, 4200);
}

async function apiRequest(path, method = "GET", bodyObj = null) {
  const headers = { Accept: "application/json" };
  if (method === "POST") {
    headers["Content-Type"] = "application/json";
    if (APP_STATE.csrfToken) {
      headers["X-CSRF-Token"] = APP_STATE.csrfToken;
    }
  }
  const opts = {
    method,
    headers,
    credentials: "same-origin"
  };
  if (bodyObj !== null) {
    opts.body = JSON.stringify(bodyObj);
  }
  const resp = await fetch(path, opts);
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.detail || `Request failed (${resp.status})`);
  }
  return data;
}

async function bootstrapSession(userId = "user_alex") {
  try {
    const sess = await apiRequest(`/api/v1/auth/session?user_id=${encodeURIComponent(userId)}`, "POST", {});
    APP_STATE.csrfToken = sess.csrf_token;
    APP_STATE.currentUser = sess.user;
    await refreshDashboard();
    showToast(`Signed in as ${sess.user.display_name} (${sess.user.email_masked})`);
  } catch (err) {
    showToast(`Auth error: ${err.message}`);
  }
}

async function refreshDashboard() {
  const data = await apiRequest("/api/v1/dashboard", "GET");
  APP_STATE.dashboard = data;
  renderHeaderBadges();
  renderMainView();
}

function renderHeaderBadges() {
  const d = APP_STATE.dashboard;
  if (!d) {
    return;
  }
  const inboxCountEl = document.getElementById("inbox-badge-count");
  if (inboxCountEl) {
    inboxCountEl.textContent = String(d.pending_inbox.length);
  }
  const finopsEl = document.getElementById("finops-meter");
  if (finopsEl) {
    finopsEl.textContent = `GCP Free Tier • Est. $${d.finops_summary.projected_monthly_usd}/mo (94% Flash-Lite Savings)`;
  }
}

function switchTab(tabName) {
  APP_STATE.activeTab = tabName;
  document.querySelectorAll("[data-tab]").forEach((btn) => {
    if (btn.getAttribute("data-tab") === tabName) {
      btn.classList.add("active");
    } else {
      btn.classList.remove("active");
    }
  });
  renderMainView();
}

function renderMainView() {
  const root = document.getElementById("main-view-container");
  if (!root || !APP_STATE.dashboard) {
    return;
  }
  root.replaceChildren();

  const d = APP_STATE.dashboard;
  const tab = APP_STATE.activeTab;

  if (tab === "today") {
    root.appendChild(buildTasksSection(d.tasks, d.slippage_alerts));
    root.appendChild(buildGoalsSection(d.goals));
  } else if (tab === "habits") {
    root.appendChild(buildHabitsSection(d.habit_radar));
  } else if (tab === "maintenance") {
    root.appendChild(buildMaintenanceSection(d.maintenance_radar));
  } else if (tab === "inbox") {
    root.appendChild(buildCollaborativeInboxSection(d.pending_inbox, d.invite_links));
  }
}

function buildTasksSection(tasks, slippage) {
  const sec = makeEl("section", "section-block");
  const hdr = makeEl("div", "section-header");
  hdr.appendChild(makeEl("h2", "section-title", "Today's Focus & Action Stream"));
  hdr.appendChild(
    makeEl(
      "span",
      "section-meta",
      `${tasks.length} active tasks • ${slippage.procrastinated_count} snooze alert`
    )
  );
  sec.appendChild(hdr);

  const list = makeEl("div", "item-list");
  tasks.forEach((t) => {
    const card = makeEl("article", "item-card");
    const top = makeEl("div", "item-top");
    top.appendChild(makeEl("h3", "item-title", t.title));
    const prioBadge = makeEl(
      "span",
      t.priority === "p1_must_do" ? "badge badge-terracotta" : "badge badge-sage",
      t.priority === "p1_must_do" ? "P1 Must-Do" : "P2 Important"
    );
    top.appendChild(prioBadge);
    card.appendChild(top);

    if (t.notes) {
      card.appendChild(makeEl("p", "item-notes", t.notes));
    }

    const tags = makeEl("div", "tag-row");
    tags.appendChild(makeEl("span", "badge", `Category: ${t.category}`));
    tags.appendChild(makeEl("span", "badge", `Due: ${t.due_date}${t.due_time ? " @ " + t.due_time : ""}`));
    tags.appendChild(makeEl("span", "badge", `${t.estimated_minutes}m • ${t.energy_level} energy`));
    if (t.snooze_count >= 3) {
      tags.appendChild(
        makeEl("span", "badge badge-amber", `Snoozed ${t.snooze_count}x — AI Micro-Steps Ready`)
      );
    }
    if (t.gcal_event_id) {
      tags.appendChild(makeEl("span", "badge badge-sage", "Synced to Google Calendar"));
    }
    card.appendChild(tags);

    if (Array.isArray(t.sub_steps) && t.sub_steps.length > 0) {
      const stepsBox = makeEl("div", "item-notes");
      t.sub_steps.forEach((stepText) => {
        stepsBox.appendChild(makeEl("div", "", `• ${stepText}`));
      });
      card.appendChild(stepsBox);
    }

    const actions = makeEl("div", "action-row");
    const doneBtn = makeEl("button", "btn btn-primary", "Complete Task");
    doneBtn.addEventListener("click", async () => {
      await apiRequest(`/api/v1/tasks/${encodeURIComponent(t.task_id)}/complete`, "POST", {});
      showToast(`Completed '${t.title}'!`);
      await refreshDashboard();
    });
    actions.appendChild(doneBtn);

    if (t.snooze_count >= 2 || (!t.sub_steps || t.sub_steps.length === 0)) {
      const splitBtn = makeEl("button", "btn btn-amber", "AI 10-Min Micro-Steps");
      splitBtn.addEventListener("click", async () => {
        await apiRequest(`/api/v1/tasks/${encodeURIComponent(t.task_id)}/breakdown`, "POST", {});
        showToast("Decomposed task into three 10-minute starter micro-steps!");
        await refreshDashboard();
      });
      actions.appendChild(splitBtn);
    }

    const gcalBtn = makeEl("button", "btn", "Time-Block on Google Calendar");
    gcalBtn.addEventListener("click", async () => {
      const res = await apiRequest(
        `/api/v1/tasks/${encodeURIComponent(t.task_id)}/calendar-sync`,
        "POST",
        { start_time_hhmm: t.due_time || "09:30" }
      );
      showToast(`Synced to Google Calendar (${res.gcal_event_id})`);
      await refreshDashboard();
    });
    actions.appendChild(gcalBtn);

    card.appendChild(actions);
    list.appendChild(card);
  });

  sec.appendChild(list);
  return sec;
}

function buildGoalsSection(goals) {
  const sec = makeEl("section", "section-block");
  const hdr = makeEl("div", "section-header");
  hdr.appendChild(makeEl("h2", "section-title", "Long-Term Life Goals & Why Anchors"));
  sec.appendChild(hdr);

  const list = makeEl("div", "item-list");
  goals.forEach((g) => {
    const card = makeEl("article", "item-card");
    const top = makeEl("div", "item-top");
    top.appendChild(makeEl("h3", "item-title", g.title));
    top.appendChild(makeEl("span", "badge badge-sage", `${g.progress_pct}% Progress`));
    card.appendChild(top);
    card.appendChild(makeEl("p", "item-notes", `Why it matters: "${g.why_it_matters}"`));
    list.appendChild(card);
  });
  sec.appendChild(list);
  return sec;
}

function buildHabitsSection(habitRadar) {
  const sec = makeEl("section", "section-block");
  const hdr = makeEl("div", "section-header");
  hdr.appendChild(makeEl("h2", "section-title", "Habit Discipline Studio & 'Never Miss Twice'"));
  hdr.appendChild(
    makeEl(
      "span",
      "section-meta",
      `30d Consistency: ${habitRadar.average_30d_consistency_pct}%`
    )
  );
  sec.appendChild(hdr);

  const list = makeEl("div", "item-list");
  habitRadar.habits.forEach((h) => {
    const card = makeEl("article", "item-card");
    const top = makeEl("div", "item-top");
    top.appendChild(makeEl("h3", "item-title", h.title));
    const streakBadge = makeEl(
      "span",
      h.never_miss_twice_warning ? "badge badge-terracotta" : "badge badge-sage",
      h.never_miss_twice_warning
        ? `Never Miss Twice Alert! (${h.current_streak}d streak)`
        : `${h.current_streak}-Day Streak (Best: ${h.best_streak}d)`
    );
    top.appendChild(streakBadge);
    card.appendChild(top);

    card.appendChild(
      makeEl(
        "p",
        "item-notes",
        `Cue Anchor: ${h.anchor_habit} • 2-Min MVE Downshift: ${h.minimum_viable_effort}`
      )
    );

    const actions = makeEl("div", "action-row");
    const fullBtn = makeEl("button", "btn btn-primary", "Log Full Habit");
    fullBtn.addEventListener("click", async () => {
      const res = await apiRequest(`/api/v1/habits/${encodeURIComponent(h.habit_id)}/checkin`, "POST", {
        effort_tier: "full",
        energy_level: "high",
        note: "Completed full session"
      });
      showToast(res.coach_message);
      await refreshDashboard();
    });
    actions.appendChild(fullBtn);

    const mveBtn = makeEl("button", "btn btn-amber", "Log 2-Min MVE (Low Energy Rescue)");
    mveBtn.addEventListener("click", async () => {
      const res = await apiRequest(`/api/v1/habits/${encodeURIComponent(h.habit_id)}/checkin`, "POST", {
        effort_tier: "minimum_viable",
        energy_level: "low",
        note: "2-Minute Minimum Viable Effort downshift"
      });
      showToast(res.coach_message);
      await refreshDashboard();
    });
    actions.appendChild(mveBtn);

    card.appendChild(actions);
    list.appendChild(card);
  });
  sec.appendChild(list);
  return sec;
}

function buildMaintenanceSection(maintenanceRadar) {
  const sec = makeEl("section", "section-block");
  const hdr = makeEl("div", "section-header");
  hdr.appendChild(makeEl("h2", "section-title", "Home, Vehicle & Health Maintenance Cadence"));
  const sweepBtn = makeEl("button", "btn btn-primary", "Run Horizon Sweep Now");
  sweepBtn.addEventListener("click", async () => {
    const res = await apiRequest("/api/v1/maintenance/sweep", "POST", {});
    showToast(`Maintenance sweep spawned ${res.newly_spawned_count} due task(s).`);
    await refreshDashboard();
  });
  hdr.appendChild(sweepBtn);
  sec.appendChild(hdr);

  const list = makeEl("div", "item-list");
  maintenanceRadar.forEach((m) => {
    const card = makeEl("article", "item-card");
    const top = makeEl("div", "item-top");
    top.appendChild(makeEl("h3", "item-title", m.title));
    const badgeClass =
      m.urgency_state === "overdue"
        ? "badge badge-terracotta"
        : m.urgency_state === "due_soon"
        ? "badge badge-amber"
        : "badge badge-sage";
    top.appendChild(makeEl("span", badgeClass, `${m.urgency_state.toUpperCase()} • Due ${m.next_due_date}`));
    card.appendChild(top);

    card.appendChild(
      makeEl(
        "p",
        "item-notes",
        `Every ${m.interval_days} days • Checklist: ${(m.instructions_checklist || []).join(" -> ")}`
      )
    );

    const actions = makeEl("div", "action-row");
    const doneBtn = makeEl("button", "btn btn-primary", "Mark Done & Reset Rolling Timer");
    doneBtn.addEventListener("click", async () => {
      const res = await apiRequest(
          `/api/v1/maintenance/${encodeURIComponent(m.tracker_id)}/complete`,
          "POST",
          {}
      );
      showToast(res.coach_message);
      await refreshDashboard();
    });
    actions.appendChild(doneBtn);
    card.appendChild(actions);
    list.appendChild(card);
  });
  sec.appendChild(list);
  return sec;
}

function buildCollaborativeInboxSection(pendingInbox, inviteLinks) {
  const sec = makeEl("section", "section-block");
  const hdr = makeEl("div", "section-header");
  hdr.appendChild(makeEl("h2", "section-title", "Collaborative Task Approval Inbox"));
  const shareBtn = makeEl("button", "btn btn-primary", "+ Simulate Partner/Friend Task Proposal");
  shareBtn.addEventListener("click", () => {
    const dlg = document.getElementById("propose-task-modal");
    if (dlg && typeof dlg.showModal === "function") {
      dlg.showModal();
    }
  });
  hdr.appendChild(shareBtn);
  sec.appendChild(hdr);

  const list = makeEl("div", "item-list");
  if (pendingInbox.length === 0) {
    list.appendChild(
      makeEl("div", "item-card", "No pending collaborative requests—your inbox is clear!")
    );
  }
  pendingInbox.forEach((req) => {
    const card = makeEl("article", "item-card");
    const top = makeEl("div", "item-top");
    top.appendChild(makeEl("h3", "item-title", req.title));
    top.appendChild(makeEl("span", "badge badge-amber", `From: ${req.sender_name} (${req.sender_identity_masked})`));
    card.appendChild(top);

    card.appendChild(makeEl("p", "item-notes", req.description));
    card.appendChild(makeEl("p", "item-notes", `AI Workload Check: ${req.workload_conflict_summary}`));

    const actions = makeEl("div", "action-row");
    const acceptBtn = makeEl("button", "btn btn-primary", `Accept (${req.suggested_due_date})`);
    acceptBtn.addEventListener("click", async () => {
      await apiRequest(`/api/v1/inbox/${encodeURIComponent(req.request_id)}/decide`, "POST", {
        decision: "accept",
        override_due_date: null,
        response_note: "Accepted into my focus schedule!"
      });
      showToast(`Accepted '${req.title}' and added to your To-Do list.`);
      await refreshDashboard();
    });
    actions.appendChild(acceptBtn);

    const deferBtn = makeEl("button", "btn btn-amber", "Accept & Schedule Tomorrow (2026-10-18)");
    deferBtn.addEventListener("click", async () => {
      await apiRequest(`/api/v1/inbox/${encodeURIComponent(req.request_id)}/decide`, "POST", {
        decision: "accept",
        override_due_date: "2026-10-18",
        response_note: "Accepted and scheduled for tomorrow."
      });
      showToast(`Accepted '${req.title}' for 2026-10-18.`);
      await refreshDashboard();
    });
    actions.appendChild(deferBtn);

    const declineBtn = makeEl("button", "btn btn-terracotta", "Decline Politely");
    declineBtn.addEventListener("click", async () => {
      await apiRequest(`/api/v1/inbox/${encodeURIComponent(req.request_id)}/decide`, "POST", {
        decision: "decline",
        override_due_date: null,
        response_note: "At capacity today—let's revisit next week."
      });
      showToast(`Declined request '${req.title}'.`);
      await refreshDashboard();
    });
    actions.appendChild(declineBtn);

    card.appendChild(actions);
    list.appendChild(card);
  });

  if (Array.isArray(inviteLinks) && inviteLinks.length > 0) {
    const linkCard = makeEl("article", "item-card");
    linkCard.appendChild(makeEl("h3", "item-title", "Active Capability Share Links (SHA-256 Hashed)"));
    inviteLinks.forEach((lnk) => {
      linkCard.appendChild(
        makeEl(
          "p",
          "item-notes",
          `${lnk.label} • Uses: ${lnk.use_count}/${lnk.max_uses_per_day}/day • Active: ${lnk.active}`
        )
      );
    });
    list.appendChild(linkCard);
  }

  sec.appendChild(list);
  return sec;
}

async function sendCoachPrompt(promptText) {
  if (!promptText || !promptText.trim()) {
    return;
  }
  const chatLog = document.getElementById("coach-chat-log");
  if (chatLog) {
    chatLog.appendChild(makeEl("div", "chat-bubble user", promptText));
  }
  try {
    const res = await apiRequest("/api/v1/coach/chat", "POST", {
      message: promptText
    });
    if (chatLog) {
      const bubble = makeEl(
        "div",
        "chat-bubble coach",
        `[${res.routing.selected_model} • $${res.routing.estimated_cost_usd}]\n${res.reply}`
      );
      chatLog.appendChild(bubble);
      chatLog.scrollTop = chatLog.scrollHeight;
    }
    await refreshDashboard();
  } catch (err) {
    showToast(`Coach error: ${err.message}`);
  }
}

function wireEventListeners() {
  document.querySelectorAll("[data-tab]").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.getAttribute("data-tab")));
  });

  const personaSelect = document.getElementById("persona-switcher");
  if (personaSelect) {
    personaSelect.addEventListener("change", (ev) => {
      bootstrapSession(ev.target.value);
    });
  }

  const quickCaptureBtn = document.getElementById("quick-capture-submit");
  const quickCaptureInput = document.getElementById("quick-capture-input");
  if (quickCaptureBtn && quickCaptureInput) {
    const submitQuickCapture = async () => {
      const raw = quickCaptureInput.value.trim();
      if (!raw) {
        return;
      }
      try {
        await apiRequest("/api/v1/tasks/quick-capture", "POST", { text: raw });
        quickCaptureInput.value = "";
        showToast(`Captured task: '${raw}'`);
        await refreshDashboard();
      } catch (err) {
        showToast(`Task capture error: ${err.message}`);
      }
    };
    quickCaptureBtn.addEventListener("click", submitQuickCapture);
    quickCaptureInput.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") {
        ev.preventDefault();
        submitQuickCapture();
      }
    });
  }

  const voiceBtn = document.getElementById("voice-capture-btn");
  if (voiceBtn && quickCaptureInput) {
    voiceBtn.addEventListener("click", () => {
      const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SpeechRec) {
        quickCaptureInput.value = "Do 20 minutes of mobility stretching after work today";
        showToast("Populated sample voice dictation (Web Speech API fallback).");
        return;
      }
      const rec = new SpeechRec();
      rec.lang = "en-US";
      rec.onresult = (event) => {
        if (event.results && event.results[0] && event.results[0][0]) {
          quickCaptureInput.value = event.results[0][0].transcript;
        }
      };
      rec.start();
      showToast("Listening for voice task capture...");
    });
  }

  document.querySelectorAll("[data-coach-prompt]").forEach((chip) => {
    chip.addEventListener("click", () => {
      sendCoachPrompt(chip.getAttribute("data-coach-prompt"));
    });
  });

  const coachSendBtn = document.getElementById("coach-send-btn");
  const coachInput = document.getElementById("coach-chat-input");
  if (coachSendBtn && coachInput) {
    const submitCoachInput = () => {
      const val = coachInput.value.trim();
      if (!val) {
        return;
      }
      coachInput.value = "";
      sendCoachPrompt(val);
    };
    coachSendBtn.addEventListener("click", submitCoachInput);
    coachInput.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") {
        ev.preventDefault();
        submitCoachInput();
      }
    });
  }

  const proposeForm = document.getElementById("propose-task-form");
  const proposeModal = document.getElementById("propose-task-modal");
  const closeProposeBtn = document.getElementById("close-propose-modal");
  if (closeProposeBtn && proposeModal) {
    closeProposeBtn.addEventListener("click", () => proposeModal.close());
  }
  if (proposeForm && proposeModal) {
    proposeForm.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const senderName = document.getElementById("prop-sender-name").value.trim();
      const senderEmail = document.getElementById("prop-sender-email").value.trim();
      const title = document.getElementById("prop-title").value.trim();
      const desc = document.getElementById("prop-desc").value.trim();
      const due = document.getElementById("prop-due").value.trim() || "2026-10-18";

      try {
        await apiRequest("/api/v1/public/share/stride-family-invite-2026/propose", "POST", {
          sender_name: senderName || "Sam Rivera",
          sender_email: senderEmail || "sam@example.com",
          title,
          description: desc,
          suggested_due_date: due,
          urgency: "normal"
        });
        proposeModal.close();
        showToast("Submitted task proposal into Pending Approval Inbox!");
        await refreshDashboard();
      } catch (err) {
        showToast(`Proposal error: ${err.message}`);
      }
    });
  }

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/static/sw.js").catch(() => {});
  }
}

document.addEventListener("DOMContentLoaded", () => {
  wireEventListeners();
  bootstrapSession("user_alex");
});
