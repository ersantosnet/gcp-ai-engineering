/* Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) | SPDX-License-Identifier: Apache-2.0 */
/* Phase 0 Standalone Clickable Prototype Controller (Zero backend, zero network requests) */

import { TAB_IDS, hydrateNavIcons } from "./router.js";
import { applyMotionPreference, applyTheme, createStore, resolveEffectiveTheme } from "./store.js";
import { celebrate } from "./ui/celebrate.js";
import { el } from "./ui/dom.js";
import { VALID_TONES, formatDisplayDate, formatLogPraise, formatPoints } from "./ui/format.js";
import {
  closeActiveSheet,
  openCalendarSheet,
  openDeleteAccountDialog,
  openQuickLogSheet,
  openReasonSheet,
} from "./ui/sheet.js";
import { showToast } from "./ui/toast.js";
import { closeActiveHelpPopover } from "./ui/tooltip.js";
import { renderFamilyView } from "./views/family.js";
import { renderGoalsView } from "./views/goals.js";
import { renderHelpView } from "./views/help.js";
import { renderMeView } from "./views/me.js";
import { renderPlanView } from "./views/plan.js";
import { renderTodayView } from "./views/today.js";

function buildInitialChain30d() {
  const statuses = [
    "met",
    "met",
    "minimum",
    "met",
    "met",
    "missed",
    "met",
    "met",
    "met",
    "minimum",
    "met",
    "met",
    "met",
    "missed",
    "met",
    "met",
    "minimum",
    "met",
    "met",
    "met",
    "met",
    "missed",
    "met",
    "met",
    "met",
    "met",
    "met",
    "met",
    "missed",
    "pending",
  ];
  const baseMs = Date.UTC(2026, 9, 24);
  return statuses.map((status, idx) => {
    const dt = new Date(baseMs + idx * 86_400_000);
    const yyyy = dt.getUTCFullYear();
    const mm = String(dt.getUTCMonth() + 1).padStart(2, "0");
    const dd = String(dt.getUTCDate()).padStart(2, "0");
    return { local_date: `${yyyy}-${mm}-${dd}`, status };
  });
}

const PROTO_CHEER_LABELS = {
  streak: "Cheered your streak",
  consistency: "Steady consistency!",
  milestone: "Nice milestone!",
  keep_going: "Keep going — you got this!",
};

let protoEntitySeq = 0;

function nextProtoId(prefix) {
  protoEntitySeq += 1;
  return `${prefix}_${Date.now()}_${String(protoEntitySeq).padStart(4, "0")}`;
}

function compareTuple(aTuple, bTuple) {
  const len = Math.min(aTuple.length, bTuple.length);
  for (let i = 0; i < len; i += 1) {
    if (aTuple[i] < bTuple[i]) return -1;
    if (aTuple[i] > bTuple[i]) return 1;
  }
  return aTuple.length - bTuple.length;
}

function isoWeekdayMondayZero(isoDate) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(isoDate || ""));
  if (!m) return 6;
  const utcDay = new Date(
    Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]))
  ).getUTCDay();
  return (utcDay + 6) % 7;
}

function syncActivityConsistency7dProto(act, todayIso) {
  const c7 = act?.consistency_7d;
  if (!c7 || typeof c7 !== "object") {
    return;
  }
  const createdIso = act.created_local_date || "2026-10-24";
  const sched = Array.isArray(act.schedule_days) ? act.schedule_days : null;
  const todayDue =
    !act.archived &&
    act.due_today !== false &&
    todayIso >= createdIso &&
    (sched === null || sched.includes(isoWeekdayMondayZero(todayIso)));
  const hasSlip = Boolean(act.has_slip_today || act.today_outcome === "slip");
  const hasMinimum = Boolean(
    act.minimum_met_today || act.today_outcome === "minimum"
  );
  const isMetToday = Boolean(act.is_met_today);
  const strip = Array.isArray(c7.week_strip) ? c7.week_strip : [];

  if (strip.length === 7) {
    if (
      !Array.isArray(c7._priorStripStatuses) ||
      c7._priorStripStatuses.length !== 6
    ) {
      c7._priorStripStatuses = strip
        .slice(0, 6)
        .map((s) => s?.status || "pending");
    }
    for (let i = 0; i < 6; i += 1) {
      const slot = strip[i];
      if (!slot) continue;
      const wd = slot.date ? isoWeekdayMondayZero(slot.date) : i;
      const slotDue =
        !act.archived &&
        (!slot.date || slot.date >= createdIso) &&
        (sched === null || sched.includes(wd));
      if (!slotDue) {
        slot.status = "not_due";
      } else {
        const baseStatus = c7._priorStripStatuses[i];
        slot.status = baseStatus === "not_due" ? "missed" : baseStatus;
      }
    }

    const priorDue = strip
      .slice(0, 6)
      .filter((s) => s && s.status !== "not_due").length;
    const priorMet = strip
      .slice(0, 6)
      .filter((s) => s && s.status === "met").length;

    if (strip[6]) {
      if (!todayDue) {
        strip[6].status = "not_due";
      } else if (hasSlip) {
        strip[6].status = "missed";
      } else if (isMetToday || hasMinimum) {
        strip[6].status = "met";
      } else {
        strip[6].status = "pending";
      }
    }

    c7.days_due = priorDue + (todayDue ? 1 : 0);
    c7.days_met = priorMet + (todayDue && isMetToday && !hasSlip ? 1 : 0);
    c7.pct =
      c7.days_due > 0 ? Math.round((c7.days_met / c7.days_due) * 100) : 0;
    return;
  }

  if (typeof c7._priorDaysDue !== "number") {
    const baseDue = Math.max(0, Number(c7.days_due ?? 7));
    const baseMet = Math.max(0, Number(c7.days_met ?? 0));
    const initTodayDue = act.due_today !== false && !act.archived;
    const initTodayMet =
      initTodayDue &&
      Boolean(act.is_met_today) &&
      !Boolean(act.has_slip_today || act.today_outcome === "slip");
    c7._priorDaysDue = Math.max(0, baseDue - (initTodayDue ? 1 : 0));
    c7._priorDaysMet = Math.max(0, baseMet - (initTodayMet ? 1 : 0));
  }
  c7.days_due = c7._priorDaysDue + (todayDue ? 1 : 0);
  c7.days_met = c7._priorDaysMet + (todayDue && isMetToday && !hasSlip ? 1 : 0);
  c7.pct = c7.days_due > 0 ? Math.round((c7.days_met / c7.days_due) * 100) : 0;
}

function diffIsoDays(laterIso, earlierIso) {
  const a = Date.parse(`${laterIso}T00:00:00Z`);
  const b = Date.parse(`${earlierIso}T00:00:00Z`);
  if (!Number.isFinite(a) || !Number.isFinite(b)) return 0;
  return Math.round((a - b) / 86_400_000);
}

function computeActivityDeservedPoints(act) {
  if (!act) return 0;
  const target = Math.max(1, Number(act.daily_target || 1));
  if (act.kind === "duration") {
    return Math.min(target, Math.max(0, Number(act.logged_today_minutes || 0)));
  }
  const hasSlip = Boolean(act.has_slip_today || act.today_outcome === "slip");
  if (hasSlip) {
    return 0;
  }
  if (act.is_met_today) {
    return 15;
  }
  if (act.minimum_met_today || act.today_outcome === "minimum") {
    return 2;
  }
  return 0;
}

function isPositiveEffortTodayProto(act) {
  if (!act || act.archived) return false;
  const hasSlip = Boolean(act.has_slip_today || act.today_outcome === "slip");
  if (act.kind === "avoid") {
    return Boolean(act.is_met_today) && !hasSlip;
  }
  return Boolean(
    act.is_met_today ||
      act.minimum_met_today ||
      act.today_outcome === "minimum" ||
      Number(act.logged_today_minutes || 0) > 0 ||
      Number(act.logged_today_count || 0) > 0
  );
}

function isPositiveEffortOnDateProto(act, targetDateIso, todayIso) {
  if (!act || act.archived) return false;
  if (targetDateIso > todayIso) {
    return false;
  }
  if (targetDateIso === todayIso) {
    const createdIso = act.created_local_date || "2026-10-24";
    return todayIso >= createdIso && isPositiveEffortTodayProto(act);
  }
  const slipDates = Array.isArray(act._extraSlipDates) ? act._extraSlipDates : [];
  if (act.kind === "avoid" && slipDates.includes(targetDateIso)) {
    return false;
  }
  const extraDates = Array.isArray(act._extraVotedDates) ? act._extraVotedDates : [];
  return extraDates.includes(targetDateIso);
}

function getActivityVoteCountsProto(act, todayIso) {
  if (!act || act.archived) {
    return { votes30d: 0, votesTotal: 0 };
  }
  const createdIso = act.created_local_date || "2026-10-24";
  const base30 = Math.max(0, Number(act._baseVotes30d || 0));
  const baseTot = Math.max(0, Number(act._baseVotesTotal || 0));
  const slipSet = new Set(Array.isArray(act._extraSlipDates) ? act._extraSlipDates : []);
  const extraUnique = new Set(
    (Array.isArray(act._extraVotedDates) ? act._extraVotedDates : []).filter(
      (d) =>
        d &&
        d !== todayIso &&
        d <= todayIso &&
        !(act.kind === "avoid" && slipSet.has(d))
    )
  );
  let extra30 = 0;
  let extraTot = 0;
  for (const d of extraUnique) {
    extraTot += 1;
    if (diffIsoDays(todayIso, d) <= 29) {
      extra30 += 1;
    }
  }
  const todayVote =
    todayIso >= createdIso && isPositiveEffortTodayProto(act) ? 1 : 0;
  return {
    votes30d: base30 + extra30 + todayVote,
    votesTotal: baseTot + extraTot + todayVote,
  };
}

function sumActivitiesVoteCountsProto(activities, todayIso) {
  const seen = new Set();
  let votes30d = 0;
  let votesTotal = 0;
  for (const act of activities) {
    if (!act || act.archived || !act.activity_id || seen.has(act.activity_id)) {
      continue;
    }
    seen.add(act.activity_id);
    const cur = getActivityVoteCountsProto(act, todayIso);
    votes30d += cur.votes30d;
    votesTotal += cur.votesTotal;
  }
  return { votes30d, votesTotal };
}

function isGoalLinkedToActivityProto(goalEntry, activityId) {
  const rawIds = goalEntry?.goal?.linked_activity_ids;
  if (Array.isArray(rawIds) && rawIds.includes(activityId)) {
    return true;
  }
  return (
    Array.isArray(goalEntry?.linked_activities) &&
    goalEntry.linked_activities.some((la) => la.activity_id === activityId)
  );
}

function sortActivitiesForTodayProto(activities) {
  const activeList = (Array.isArray(activities) ? activities : []).filter(
    (a) => a && !a.archived
  );
  const activeById = new Map(activeList.map((a) => [a.activity_id, a]));
  const stackLabels = new Map();
  const childrenByParent = new Map();
  const timedRoots = [];
  const untimedRoots = [];

  for (const act of activeList) {
    const rawPid = act.stack_after_activity_id || null;
    let validParentId = null;
    if (rawPid !== null && activeById.has(rawPid) && rawPid !== act.activity_id) {
      stackLabels.set(act.activity_id, activeById.get(rawPid).title || "");
      const seenAncestors = new Set([act.activity_id]);
      let curId = rawPid;
      let hasCycle = false;
      while (curId !== null && activeById.has(curId)) {
        if (seenAncestors.has(curId)) {
          hasCycle = true;
          break;
        }
        seenAncestors.add(curId);
        curId = activeById.get(curId).stack_after_activity_id || null;
      }
      if (!hasCycle) {
        validParentId = rawPid;
      }
    } else {
      stackLabels.set(act.activity_id, act.stack_after_text || "");
    }

    if (validParentId !== null) {
      if (!childrenByParent.has(validParentId)) {
        childrenByParent.set(validParentId, []);
      }
      childrenByParent.get(validParentId).push(act);
    } else if (act.cue_time) {
      timedRoots.push(act);
    } else {
      untimedRoots.push(act);
    }
  }

  timedRoots.sort((a, b) =>
    compareTuple(
      [a.cue_time || "", a.created_local_date || "", a.activity_id || ""],
      [b.cue_time || "", b.created_local_date || "", b.activity_id || ""]
    )
  );
  untimedRoots.sort((a, b) =>
    compareTuple(
      [a.created_local_date || "", a.activity_id || ""],
      [b.created_local_date || "", b.activity_id || ""]
    )
  );
  for (const children of childrenByParent.values()) {
    children.sort((a, b) =>
      compareTuple(
        [a.cue_time ? 0 : 1, a.cue_time || "", a.created_local_date || "", a.activity_id || ""],
        [b.cue_time ? 0 : 1, b.cue_time || "", b.created_local_date || "", b.activity_id || ""]
      )
    );
  }

  const ordered = [];
  const emitted = new Set();
  const emitSubtree = (node) => {
    if (emitted.has(node.activity_id)) return;
    emitted.add(node.activity_id);
    node.stack_after_label =
      stackLabels.get(node.activity_id) ?? (node.stack_after_text || "");
    ordered.push(node);
    for (const child of childrenByParent.get(node.activity_id) || []) {
      emitSubtree(child);
    }
  };

  for (const root of timedRoots) emitSubtree(root);
  for (const root of untimedRoots) emitSubtree(root);
  const fallbacks = [...activeList].sort((a, b) =>
    compareTuple(
      [a.created_local_date || "", a.activity_id || ""],
      [b.created_local_date || "", b.activity_id || ""]
    )
  );
  for (const fb of fallbacks) {
    if (!emitted.has(fb.activity_id)) emitSubtree(fb);
  }
  return ordered;
}

function recomputePrototypeDerived(state) {
  if (!state?.todayData) return state;
  const todayIso = state.todayData.local_date || "2026-11-22";
  const sortedActs = sortActivitiesForTodayProto(state.todayData.activities);
  state.todayData.activities = sortedActs;
  if (state.planData) {
    state.planData.activities = sortedActs;
  }
  const activeById = new Map(sortedActs.map((a) => [a.activity_id, a]));
  const goalsList = Array.isArray(state.goalsData?.goals) ? state.goalsData.goals : [];
  const activeGoals = goalsList.filter(
    (g) => (g?.goal?.status || "active") === "active"
  );

  for (const act of sortedActs) {
    const inheritedGoal = activeGoals.find(
      (g) =>
        isGoalLinkedToActivityProto(g, act.activity_id) &&
        Boolean(g?.goal?.identity_statement)
    );
    act.identity_statement = inheritedGoal
      ? inheritedGoal.goal.identity_statement
      : act.identity_label || "";
  }

  for (const gItem of goalsList) {
    const linkedIds = Array.isArray(gItem?.goal?.linked_activity_ids)
      ? gItem.goal.linked_activity_ids
      : Array.isArray(gItem?.linked_activities)
        ? gItem.linked_activities.map((la) => la.activity_id)
        : [];
    if (gItem?.goal && !Array.isArray(gItem.goal.linked_activity_ids)) {
      gItem.goal.linked_activity_ids = [...linkedIds];
    }
    const prevLinkedMap = new Map(
      (Array.isArray(gItem?.linked_activities) ? gItem.linked_activities : []).map(
        (la) => [la.activity_id, la]
      )
    );
    const activeLinkedActs = [];
    const refreshedLinkedViews = [];
    for (const aid of linkedIds) {
      const act = activeById.get(aid);
      if (!act) continue;
      activeLinkedActs.push(act);
      const prevLa = prevLinkedMap.get(aid);
      refreshedLinkedViews.push({
        activity_id: act.activity_id,
        title: act.title,
        kind: act.kind,
        consistency_7d_pct:
          act.consistency_7d?.pct ?? prevLa?.consistency_7d_pct ?? 0,
        consistency_30d_pct: prevLa?.consistency_30d_pct ?? 0,
        current_streak: act.current_streak ?? prevLa?.current_streak ?? 0,
      });
    }
    gItem.linked_activities = refreshedLinkedViews;
    const { votes30d, votesTotal } = sumActivitiesVoteCountsProto(
      activeLinkedActs,
      todayIso
    );
    gItem.identity_votes_30d = votes30d;
    gItem.identity_votes_total = votesTotal;
  }

  const dueTodayActs = sortedActs.filter((a) => a.due_today !== false);
  const lastChainCell =
    state.meData?.chain_30d?.[state.meData.chain_30d.length - 1];
  if (lastChainCell) {
    if (dueTodayActs.length === 0) {
      lastChainCell.status = "not_due";
    } else if (
      dueTodayActs.some((a) => Boolean(a.has_slip_today || a.today_outcome === "slip"))
    ) {
      lastChainCell.status = "slip";
    } else if (dueTodayActs.every((a) => Boolean(a.is_met_today))) {
      lastChainCell.status = "met";
    } else if (
      dueTodayActs.every((a) =>
        Boolean(
          a.is_met_today || a.minimum_met_today || a.today_outcome === "minimum"
        )
      )
    ) {
      lastChainCell.status = "minimum";
    } else {
      lastChainCell.status = "pending";
    }
  }

  state.todayData.streak_days = sortedActs.reduce(
    (mx, a) => Math.max(mx, Number(a.current_streak || 0)),
    0
  );
  const totalPts = Math.max(0, Math.trunc(Number(state.todayData.total_points || 0)));
  const computedLevel = 1 + Math.floor(totalPts / 250);
  state.todayData.total_points = totalPts;
  state.todayData.level = computedLevel;
  if (state.meData) {
    state.meData.total_points = totalPts;
    state.meData.score_events_total_check = totalPts;
    state.meData.level = computedLevel;
    state.meData.next_level_points = computedLevel * 250;
  }
  const selfMember = state.familyData?.members?.find((m) => m.is_self);
  if (selfMember) {
    selfMember.total_points = totalPts;
    selfMember.streak_days = state.todayData.streak_days;
  }
  return state;
}

function createInitialPrototypeState() {
  const categories = [
    { category_id: "cat_work", name: "Core work", color: "#2F66D0", icon: "briefcase", archived: false },
    { category_id: "cat_house", name: "Housekeeping", color: "#E09B2D", icon: "home", archived: false },
    { category_id: "cat_self", name: "Self-improvement", color: "#6C9E78", icon: "heart", archived: false },
    { category_id: "cat_other", name: "Other", color: "#D15F3B", icon: "compass", archived: false },
  ];

  const initialCheers = [
    {
      cheer_id: "ch_seed_1",
      household_id: "hh_santos",
      sender_user_id: "user_eri",
      sender_display_name: "Eri",
      recipient_user_id: "user_ana",
      recipient_display_name: "Ana",
      cheer_code: "streak",
      label: "Cheered your streak",
      local_date: "2026-11-22",
      created_at: 1795359600.0,
    },
  ];

  const todayData = {
    local_date: "2026-11-22",
    local_time: "14:30",
    user: {
      user_id: "user_ana",
      name: "Ana",
      email_masked: "a***@example.org",
      timezone: "America/Los_Angeles",
      active_window_start: "07:00",
      active_window_end: "22:00",
      quiet_hours_start: "22:00",
      quiet_hours_end: "07:00",
      reminder_channels: ["web_push"],
      tone: "balanced",
      theme: "light",
      sound_enabled: true,
      motion_enabled: true,
    },
    discipline_score: 84,
    formula_display: {
      score: 84,
      total_weight: 75,
      terms: [
        { activity_id: "act_gym", title: "Gym", weight: 60, days_met: 5, days_due: 7 },
        { activity_id: "act_sugar", title: "No refined sugar", weight: 15, days_met: 6, days_due: 7 },
      ],
    },
    pace: {
      status: "behind",
      elapsed_fraction: 0.5,
      expected_minutes: 300,
      logged_minutes: 265,
      deficit_minutes: 35,
      unlogged_minutes: 335,
      categories: [
        { category_id: "cat_work", name: "Core work", color: "#2F66D0", percent: 40, planned_daily_minutes: 240, expected_now_minutes: 120, logged_minutes: 120, deficit_minutes: 0 },
        { category_id: "cat_house", name: "Housekeeping", color: "#E09B2D", percent: 30, planned_daily_minutes: 180, expected_now_minutes: 90, logged_minutes: 80, deficit_minutes: 10 },
        { category_id: "cat_self", name: "Self-improvement", color: "#6C9E78", percent: 20, planned_daily_minutes: 120, expected_now_minutes: 60, logged_minutes: 25, deficit_minutes: 35 },
        { category_id: "cat_other", name: "Other", color: "#D15F3B", percent: 10, planned_daily_minutes: 60, expected_now_minutes: 30, logged_minutes: 40, deficit_minutes: 0 },
      ],
      catch_up_step: {
        category_id: "cat_self",
        category_name: "Self-improvement",
        target_type: "activity",
        target_id: "act_gym",
        title: "Gym",
        suggested_minutes: 15,
      },
    },
    hard_task: {
      task_id: "t2",
      title: "Laundry & closet reset",
      carry_over_count: 2,
      hard_timer_started_at: null,
      hard_timer_completed_at: null,
      estimated_minutes: 30,
      category_id: "cat_house",
    },
    activities: [
      {
        activity_id: "act_gym",
        title: "Gym",
        category_id: "cat_self",
        category_color: "#6C9E78",
        kind: "duration",
        daily_target: 60,
        created_local_date: "2026-10-24",
        logged_today_minutes: 45,
        logged_today_count: 0,
        today_outcome: null,
        is_met_today: false,
        minimum_met_today: false,
        has_slip_today: false,
        had_kept_today: false,
        _hadPriorMiss: true,
        _standingPtsToday: 45,
        _baseVotes30d: 22,
        _baseVotesTotal: 22,
        _extraVotedDates: [],
        _extraSlipDates: [],
        due_today: true,
        schedule_days: [0, 1, 2, 3, 4, 5, 6],
        quick_increments: [15, 30],
        minimum_version: "10 air squats & stretch",
        identity_label: "Healthy runner",
        identity_statement: "I am a runner who protects morning energy",
        cue_time: "07:30",
        cue_location: "Garage rack",
        stack_after_activity_id: null,
        stack_after_text: "Morning coffee",
        stack_after_label: "Morning coffee",
        reward_bundle: "Espresso & upbeat playlist",
        friction_plan: "",
        previous_due_date: "2026-11-21",
        at_risk_of_miss_twice: true,
        rescued_miss_twice_today: false,
        avoid_days_kept: 0,
        avoid_days_due: 0,
        current_streak: 12,
        consistency_7d: {
          days_met: 5,
          days_due: 7,
          pct: 71,
          logged_minutes: 318,
          week_strip: [
            { date: "2026-11-16", status: "met" },
            { date: "2026-11-17", status: "met" },
            { date: "2026-11-18", status: "met" },
            { date: "2026-11-19", status: "met" },
            { date: "2026-11-20", status: "met" },
            { date: "2026-11-21", status: "missed" },
            { date: "2026-11-22", status: "pending" },
          ],
        },
      },
      {
        activity_id: "act_mobility",
        title: "5-min post-gym stretch",
        category_id: "cat_self",
        category_color: "#6C9E78",
        kind: "duration",
        daily_target: 5,
        created_local_date: "2026-10-24",
        logged_today_minutes: 0,
        logged_today_count: 0,
        today_outcome: null,
        is_met_today: false,
        minimum_met_today: false,
        has_slip_today: false,
        had_kept_today: false,
        _hadPriorMiss: false,
        _standingPtsToday: 0,
        _baseVotes30d: 4,
        _baseVotesTotal: 4,
        _extraVotedDates: [],
        _extraSlipDates: [],
        due_today: true,
        schedule_days: [0, 1, 2, 3, 4, 5, 6],
        quick_increments: [5],
        minimum_version: "1 hamstring stretch",
        identity_label: "Supple mover",
        identity_statement: "Supple mover",
        cue_time: "08:30",
        cue_location: "Living room mat",
        stack_after_activity_id: "act_gym",
        stack_after_text: "",
        stack_after_label: "Gym",
        reward_bundle: "",
        friction_plan: "",
        previous_due_date: "2026-11-21",
        at_risk_of_miss_twice: false,
        rescued_miss_twice_today: false,
        avoid_days_kept: 0,
        avoid_days_due: 0,
        current_streak: 4,
      },
      {
        activity_id: "act_sugar",
        title: "No refined sugar",
        category_id: "cat_other",
        category_color: "#D15F3B",
        kind: "avoid",
        daily_target: 1,
        created_local_date: "2026-10-24",
        logged_today_minutes: 0,
        logged_today_count: 0,
        today_outcome: null,
        is_met_today: false,
        minimum_met_today: false,
        has_slip_today: false,
        had_kept_today: false,
        _hadPriorMiss: false,
        _standingPtsToday: 0,
        _baseVotes30d: 25,
        _baseVotesTotal: 25,
        _extraVotedDates: [],
        _extraSlipDates: [],
        due_today: true,
        schedule_days: [0, 1, 2, 3, 4, 5, 6],
        quick_increments: [],
        minimum_version: "",
        identity_label: "Mindful eater",
        identity_statement: "I am a runner who protects morning energy",
        cue_time: null,
        cue_location: "",
        stack_after_activity_id: null,
        stack_after_text: "",
        stack_after_label: "",
        reward_bundle: "",
        friction_plan: "Fruit bowl on counter; sweets in garage bin",
        previous_due_date: "2026-11-21",
        at_risk_of_miss_twice: false,
        rescued_miss_twice_today: false,
        avoid_days_kept: 25,
        avoid_days_due: 30,
        current_streak: 6,
      },
    ],
    tasks: [
      {
        task_id: "t1",
        title: "Deep work: finish report",
        category_id: "cat_work",
        category_color: "#2F66D0",
        due_date: "2026-11-22",
        planned_date: "2026-11-22",
        estimated_minutes: 45,
        status: "done",
        is_hard_task: false,
        carry_over_count: 0,
        sender_name: null,
      },
      {
        task_id: "t2",
        title: "Laundry",
        category_id: "cat_house",
        category_color: "#E09B2D",
        due_date: "2026-11-22",
        planned_date: "2026-11-22",
        estimated_minutes: 30,
        status: "todo",
        is_hard_task: true,
        carry_over_count: 2,
        sender_name: null,
      },
      {
        task_id: "t3",
        title: "Book dentist",
        category_id: "cat_other",
        category_color: "#D15F3B",
        due_date: "2026-11-22",
        planned_date: "2026-11-22",
        estimated_minutes: 15,
        status: "todo",
        is_hard_task: false,
        carry_over_count: 0,
        sender_name: "Eri",
      },
    ],
    due_measurements: [
      {
        metric_id: "met_weight",
        goal_id: "goal_health",
        goal_title: "Lean & energized",
        metric_name: "Morning weight",
        unit: "kg",
        cadence: "weekly",
        last_measured_date: "2026-11-15",
      },
    ],
    recent_cheers: structuredClone(initialCheers),
    inbox_pending_count: 1,
    points_today: 120,
    total_points: 1480,
    _standingAllDueBonusToday: 0,
    level: 6,
    streak_days: 12,
  };

  const planData = {
    period: "today",
    budget: {
      tracked_hours_per_day: 10.0,
      allocations: [
        { category_id: "cat_work", percent: 40 },
        { category_id: "cat_house", percent: 30 },
        { category_id: "cat_self", percent: 20 },
        { category_id: "cat_other", percent: 10 },
      ],
    },
    categories,
    activities: todayData.activities,
    capacity_strip: [
      { date: "2026-11-16", weekday: "Mon", committed_minutes: 540, budget_minutes: 600, overloaded: false },
      { date: "2026-11-17", weekday: "Tue", committed_minutes: 570, budget_minutes: 600, overloaded: false },
      { date: "2026-11-18", weekday: "Wed", committed_minutes: 690, budget_minutes: 600, overloaded: true },
      { date: "2026-11-19", weekday: "Thu", committed_minutes: 510, budget_minutes: 600, overloaded: false },
      { date: "2026-11-20", weekday: "Fri", committed_minutes: 560, budget_minutes: 600, overloaded: false },
      { date: "2026-11-21", weekday: "Sat", committed_minutes: 360, budget_minutes: 600, overloaded: false },
      { date: "2026-11-22", weekday: "Sun", committed_minutes: 330, budget_minutes: 600, overloaded: false },
    ],
    plan_vs_actual: {
      days_in_period: 1,
      total_budget_minutes: 600,
      total_logged_minutes: 265,
      unlogged_minutes: 335,
      categories: [
        { category_id: "cat_work", name: "Core work", color: "#2F66D0", planned_minutes: 240, logged_minutes: 120 },
        { category_id: "cat_house", name: "Housekeeping", color: "#E09B2D", planned_minutes: 180, logged_minutes: 80 },
        { category_id: "cat_self", name: "Self-improvement", color: "#6C9E78", planned_minutes: 120, logged_minutes: 25 },
        { category_id: "cat_other", name: "Other", color: "#D15F3B", planned_minutes: 60, logged_minutes: 40 },
      ],
    },
    week_tasks: todayData.tasks,
    review_digest: {
      on_pace_days_7d: 5,
      chains_rescued_7d: 2,
      identity_votes_7d: 11,
      top_postpone_reason: "underestimated_time",
    },
    goldilocks_suggestions: [
      {
        activity_id: "act_gym",
        title: "Gym",
        kind: "duration",
        rule: "scale_down",
        days_due_14d: 14,
        consistency_14d_pct: 43,
        current_target: 60,
        suggested_target: 45,
        suggested_minimum_version: "",
        summary:
          "43% over 14d — try scaling daily target from 60 to 45 min while building consistency.",
      },
    ],
    latest_weekly_review: {
      week_start_date: "2026-11-16",
      wins_note: "5 of 7 gym days met before noon.",
      misses_note: "Wednesday commitments exceeded 10h budget by 90m.",
      adjustment_note: "Cap Wednesday afternoon meetings at 2h.",
    },
  };

  const goalsData = {
    goals: [
      {
        goal: {
          goal_id: "goal_health",
          title: "Lean & energized for spring 10K",
          why: "Steady energy with the family and pain-free running",
          target_date: "2027-03-15",
          status: "active",
          linked_activity_ids: ["act_gym", "act_sugar"],
          identity_statement: "I am a runner who protects morning energy",
        },
        identity_votes_30d: 48,
        identity_votes_total: 48,
        momentum_signal: {
          state: "compounding",
          label: "Compounding steadily",
          summary: "79% 14d effort consistency and 47% metric progress are compounding together.",
          due_days_14d: 14,
          avg_effort_consistency_14d_pct: 79,
          avg_metric_progress_pct: 47,
        },
        linked_activities: [
          { activity_id: "act_gym", title: "Gym", kind: "duration", consistency_7d_pct: 71, consistency_30d_pct: 77, current_streak: 12 },
          { activity_id: "act_sugar", title: "No refined sugar", kind: "avoid", consistency_7d_pct: 86, consistency_30d_pct: 80, current_streak: 6 },
        ],
        metrics: [
          {
            metric: {
              metric_id: "met_weight",
              goal_id: "goal_health",
              name: "Morning weight",
              unit: "kg",
              direction: "decrease",
              baseline: 74.0,
              target: 68.0,
              cadence: "weekly",
            },
            progress_pct: 47,
            is_due: true,
            latest_value: 71.2,
            measurements: [
              { measurement_id: "m1", value: 74.0, local_date: "2026-11-01" },
              { measurement_id: "m2", value: 72.8, local_date: "2026-11-08" },
              { measurement_id: "m3", value: 71.9, local_date: "2026-11-15" },
              { measurement_id: "m4", value: 71.2, local_date: "2026-11-22" },
            ],
          },
        ],
      },
    ],
  };

  const familyData = {
    household: { household_id: "hh_santos", name: "Ana & Eri Household" },
    role: "admin",
    my_on_time_rate_pct: 88,
    invitations: [],
    members: [
      {
        user_id: "user_ana",
        name: "Ana",
        role: "admin",
        is_self: true,
        total_points: 1480,
        streak_days: 12,
        plan_vs_actual_summary: { logged_minutes: 265, planned_minutes: 600 },
      },
      {
        user_id: "user_eri",
        name: "Eri",
        role: "member",
        is_self: false,
        can_cheer: true,
        cheered_today: false,
        total_points: 1620,
        streak_days: 9,
        plan_vs_actual_summary: { logged_minutes: 310, planned_minutes: 600 },
      },
    ],
    recent_cheers: structuredClone(initialCheers),
    inbox_requests: [
      {
        request_id: "req_1",
        sender_user_id: "user_eri",
        sender_name: "Eri",
        recipient_user_id: "user_ana",
        title: "Review weekend grocery list",
        notes: "Add fruit and oats for Monday breakfasts",
        estimated_minutes: 15,
        suggested_category_id: "cat_house",
        suggested_date: "2026-11-22",
        status: "pending",
      },
    ],
    sent_requests: [
      {
        request_id: "req_2",
        recipient_user_id: "user_eri",
        title: "Pick up dry cleaning",
        estimated_minutes: 20,
        suggested_date: "2026-11-22",
        counter_proposed_date: null,
        sender_status: "scheduled",
      },
    ],
  };

  const meData = {
    user: todayData.user,
    sharing: {
      share_points: true,
      share_streaks: true,
      share_plan_vs_actual: true,
      share_sent_task_status: true,
      share_measurements: false,
      share_task_titles: false,
      share_time_entries: false,
      share_discipline_score: false,
      share_postpone_reasons: false,
    },
    total_points: 1480,
    level: 6,
    next_level_points: 1500,
    discipline_score: 84,
    formula_display: todayData.formula_display,
    score_events_total_check: 1480,
    consistency_7d_delta_pct: 6,
    chain_30d: buildInitialChain30d(),
    consistency_7d: [
      { activity_id: "act_gym", title: "Gym", days_met: 5, days_due: 7 },
      { activity_id: "act_sugar", title: "No refined sugar", days_met: 6, days_due: 7 },
    ],
    consistency_30d: [
      { activity_id: "act_gym", title: "Gym", days_met: 23, days_due: 30 },
      { activity_id: "act_sugar", title: "No refined sugar", days_met: 25, days_due: 30 },
    ],
    streaks: [
      { activity_id: "act_gym", title: "Gym", current_streak: 12 },
      { activity_id: "act_sugar", title: "No refined sugar", current_streak: 6 },
    ],
    personal_records: {
      best_day_points: 165,
      best_week_points: 890,
      longest_activity_streak: 18,
      most_weekly_activity_minutes: 420,
      longest_all_targets_met_run: 9,
      best_discipline_score: 94,
      longest_no_postpone_run: 11,
    },
    postpone_reason_breakdown: [
      { reason_code: "underestimated_time", count: 3, percent: 60 },
      { reason_code: "avoiding_discomfort", count: 1, percent: 20 },
      { reason_code: "low_energy", count: 1, percent: 20 },
    ],
    categories,
  };

  return recomputePrototypeDerived({
    authenticated: true,
    user: todayData.user,
    activeTab: "today",
    previousTab: "today",
    activeHelpArticleId: null,
    selectedPlanPeriod: "today",
    activeActivityTimers: {},
    todayData,
    planData,
    goalsData,
    familyData,
    meData,
  });
}

const TAB_HEADINGS = {
  today: (st) => formatDisplayDate(st.todayData.local_date),
  plan: () => "Master Plan",
  goals: () => "Goals & Results",
  family: () => "Family & Inbox",
  me: () => "Me & Discipline",
  help: () => "Help & 30s Video Guide",
};

export function bootPrototype(doc = globalThis.document, win = globalThis.window) {
  if (!doc || !win) {
    return;
  }
  if (doc.documentElement?.getAttribute("data-proto-booted") === "true") {
    return;
  }
  doc.documentElement?.setAttribute("data-proto-booted", "true");

  hydrateNavIcons(doc);
  const store = createStore(createInitialPrototypeState());

  function ensureHelpPanel() {
    let helpPanel = doc.getElementById("panel-help");
    if (!helpPanel) {
      const host =
        doc.getElementById("panel-me")?.parentNode ||
        doc.getElementById("panel-today")?.parentNode ||
        doc.getElementById("main-content") ||
        doc.querySelector("main") ||
        doc.body;
      if (host) {
        helpPanel = el(
          "section",
          { id: "panel-help", className: "tab-panel", hidden: true },
          [],
          doc
        );
        host.appendChild(helpPanel);
      }
    }
    return helpPanel;
  }

  ensureHelpPanel();

  function syncHeaderAndPanels() {
    const st = store.getState();
    const today = st.todayData;
    closeActiveHelpPopover(doc, { restoreFocus: false });

    const greeting = doc.getElementById("proto-greeting");
    const discPill = doc.getElementById("proto-discipline-pill");
    const streakPill = doc.getElementById("proto-streak-pill");
    const pointsPill = doc.getElementById("proto-points-pill");
    const toneBtn = doc.getElementById("proto-tone-btn");
    const pageHeading = doc.getElementById("page-heading");
    const inboxChip = doc.getElementById("proto-inbox-chip");

    if (greeting) greeting.textContent = `Hi, ${today.user.name}`;
    if (discPill) discPill.textContent = `Score ${today.discipline_score} / 100`;
    if (streakPill) streakPill.textContent = `Streak ${today.streak_days}d`;
    if (pointsPill) pointsPill.textContent = formatPoints(today.total_points);
    if (toneBtn) {
      const t = today.user.tone;
      toneBtn.textContent = t.charAt(0).toUpperCase() + t.slice(1);
    }
    if (pageHeading) {
      const fn = TAB_HEADINGS[st.activeTab] || TAB_HEADINGS.today;
      pageHeading.textContent = fn(st);
    }
    if (inboxChip) {
      if (st.activeTab === "today" && today.inbox_pending_count > 0) {
        inboxChip.textContent = `${today.inbox_pending_count} request`;
        inboxChip.removeAttribute("hidden");
      } else {
        inboxChip.setAttribute("hidden", "");
      }
    }

    const nav = doc.getElementById("primary-nav");
    if (nav) {
      for (const btn of nav.querySelectorAll("[data-tab]")) {
        const isCur =
          st.activeTab !== "help" && btn.getAttribute("data-tab") === st.activeTab;
        btn.classList.toggle("is-active", isCur);
        if (isCur) btn.setAttribute("aria-current", "page");
        else btn.removeAttribute("aria-current");
      }
    }

    const panelMap = {
      today: doc.getElementById("panel-today"),
      plan: doc.getElementById("panel-plan"),
      goals: doc.getElementById("panel-goals"),
      family: doc.getElementById("panel-family"),
      me: doc.getElementById("panel-me"),
      help: ensureHelpPanel(),
    };
    for (const [tabKey, panelEl] of Object.entries(panelMap)) {
      if (!panelEl) continue;
      if (tabKey === st.activeTab) {
        panelEl.hidden = false;
        panelEl.removeAttribute("hidden");
      } else {
        for (const mediaEl of panelEl.querySelectorAll("video")) {
          if (typeof mediaEl.pause === "function") {
            try {
              mediaEl.pause();
            } catch (_err) {
              /* Ignore media pause errors in synthetic DOMs */
            }
          }
        }
        panelEl.hidden = true;
        panelEl.setAttribute("hidden", "");
      }
    }

    if (st.activeTab === "today" && panelMap.today) {
      renderTodayView(panelMap.today, {
        data: st.todayData,
        state: st,
        onOpenHelp: actions.onOpenHelp,
        actions,
        doc,
      });
    } else if (st.activeTab === "plan" && panelMap.plan) {
      renderPlanView(panelMap.plan, {
        data: st.planData,
        state: st,
        onOpenHelp: actions.onOpenHelp,
        actions,
        doc,
      });
    } else if (st.activeTab === "goals" && panelMap.goals) {
      renderGoalsView(panelMap.goals, {
        data: st.goalsData,
        state: st,
        onOpenHelp: actions.onOpenHelp,
        actions,
        doc,
      });
    } else if (st.activeTab === "family" && panelMap.family) {
      renderFamilyView(panelMap.family, {
        data: st.familyData,
        state: st,
        onOpenHelp: actions.onOpenHelp,
        actions,
        doc,
      });
    } else if (st.activeTab === "me" && panelMap.me) {
      renderMeView(panelMap.me, {
        data: st.meData,
        state: st,
        onOpenHelp: actions.onOpenHelp,
        actions,
        doc,
      });
    } else if (st.activeTab === "help" && panelMap.help) {
      renderHelpView(panelMap.help, {
        articleId: st.activeHelpArticleId,
        activeArticleId: st.activeHelpArticleId,
        previousTab: TAB_IDS.includes(st.previousTab) ? st.previousTab : "today",
        onBack: () => actions.onCloseHelp(),
        state: st,
        actions,
        doc,
      });
    }
  }

  function navigateProto(tabId, { articleId = null, focusHeading = false } = {}) {
    const target =
      tabId === "help" ? "help" : TAB_IDS.includes(tabId) ? tabId : "today";
    const prev = store.getState();
    const normalizedArticleId =
      typeof articleId === "string" && articleId.trim().length > 0
        ? articleId.trim()
        : null;

    if (target === "help") {
      const priorTab =
        prev.activeTab !== "help" && TAB_IDS.includes(prev.activeTab)
          ? prev.activeTab
          : TAB_IDS.includes(prev.previousTab)
            ? prev.previousTab
            : "today";
      store.setState({
        activeTab: "help",
        previousTab: priorTab,
        activeHelpArticleId: normalizedArticleId,
      });
    } else {
      store.setState({
        activeTab: target,
        activeHelpArticleId: null,
      });
    }

    syncHeaderAndPanels();
    if (focusHeading) {
      const heading = doc.getElementById("page-heading");
      if (heading && typeof heading.focus === "function") {
        heading.setAttribute("tabindex", "-1");
        heading.focus();
      }
    }
  }

  const actions = {
    onQuickLog: (payload) => {
      const snapshot = structuredClone(store.getState());
      const next = structuredClone(snapshot);
      const todayIso = next.todayData.local_date || "2026-11-22";
      const entryDate = payload.local_date || todayIso;
      const isTodayEntry = entryDate === todayIso;
      const deltaDays = diffIsoDays(todayIso, entryDate);
      const eligibleForPoints = deltaDays >= 0 && deltaDays <= 1;

      const rawMins = Math.max(0, Number(payload.minutes || 0));
      const act = next.todayData.activities.find(
        (a) => a.activity_id === payload.activity_id
      );
      let awarded = 0;
      let netPointsDelta = 0;
      let paceMinsAdded = 0;

      if (act) {
        const prevStanding =
          typeof act._standingPtsToday === "number"
            ? act._standingPtsToday
            : computeActivityDeservedPoints(act);
        const hadPriorMiss = Boolean(
          act._hadPriorMiss ||
            act.at_risk_of_miss_twice ||
            act.rescued_miss_twice_today
        );
        act._hadPriorMiss = hadPriorMiss;

        if (!Array.isArray(act._extraVotedDates)) act._extraVotedDates = [];
        if (!Array.isArray(act._extraSlipDates)) act._extraSlipDates = [];

        if (!isTodayEntry) {
          /* Backdated entry (< todayIso): update vote/slip/avoid history without mutating today's card progress */
          if (act.kind === "avoid") {
            if (payload.outcome === "slip") {
              if (!act._extraSlipDates.includes(entryDate)) {
                act._extraSlipDates.push(entryDate);
              }
              const idx = act._extraVotedDates.indexOf(entryDate);
              if (idx >= 0) {
                act._extraVotedDates.splice(idx, 1);
                act.avoid_days_kept = Math.max(0, Number(act.avoid_days_kept || 0) - 1);
                if (eligibleForPoints) netPointsDelta -= 15;
              }
            } else if (
              payload.outcome === "kept" &&
              !act._extraSlipDates.includes(entryDate) &&
              !act._extraVotedDates.includes(entryDate)
            ) {
              act._extraVotedDates.push(entryDate);
              act.avoid_days_kept = Number(act.avoid_days_kept || 0) + 1;
              if (eligibleForPoints) {
                awarded = 15;
                netPointsDelta = 15;
              }
            }
          } else {
            const hasPositiveBackdate =
              payload.outcome === "minimum" ||
              payload.outcome === "done" ||
              payload.outcome === "logged" ||
              rawMins > 0 ||
              Number(payload.count_value || 0) > 0;
            if (hasPositiveBackdate && !act._extraVotedDates.includes(entryDate)) {
              act._extraVotedDates.push(entryDate);
            }
            if (eligibleForPoints) {
              awarded =
                act.kind === "duration"
                  ? Math.min(
                      Math.max(1, Number(act.daily_target || 1)),
                      payload.outcome === "minimum" && rawMins <= 0 ? 2 : rawMins
                    )
                  : payload.outcome === "minimum"
                    ? 2
                    : act.kind === "yes_no" ||
                        Number(payload.count_value || 1) >=
                          Math.max(1, Number(act.daily_target || 1))
                      ? 15
                      : 0;
              netPointsDelta = awarded;
            }
          }
        } else if (act.kind === "avoid") {
          if (payload.outcome === "slip") {
            const wasMetBeforeSlip =
              Boolean(act.is_met_today) &&
              !Boolean(act.has_slip_today || act.today_outcome === "slip");
            act.has_slip_today = true;
            act.today_outcome = "slip";
            act.is_met_today = false;
            act.current_streak = 0;
            if (wasMetBeforeSlip) {
              act.avoid_days_kept = Math.max(
                0,
                Number(act.avoid_days_kept || 0) - 1
              );
            }
          } else if (payload.outcome === "kept" && !act.had_kept_today) {
            act.had_kept_today = true;
            if (!act.has_slip_today && act.today_outcome !== "slip") {
              act.today_outcome = "kept";
              act.is_met_today = true;
              act.avoid_days_kept = Number(act.avoid_days_kept || 0) + 1;
            }
          }
        } else if (act.kind === "count") {
          if (payload.outcome === "minimum") {
            act.minimum_met_today = true;
            act.today_outcome = "minimum";
            paceMinsAdded = rawMins;
          } else {
            const target = Math.max(1, Number(act.daily_target || 1));
            const incCount =
              payload.count_value !== undefined && payload.count_value !== null
                ? Math.max(1, Number(payload.count_value))
                : payload.outcome === "done"
                  ? target
                  : 1;
            act.logged_today_count = Number(act.logged_today_count || 0) + incCount;
            act.today_outcome = payload.outcome || "done";
            act.is_met_today = act.logged_today_count >= target;
            paceMinsAdded = rawMins;
          }
        } else if (act.kind === "yes_no") {
          if (payload.outcome === "minimum") {
            act.minimum_met_today = true;
            act.today_outcome = "minimum";
            paceMinsAdded = rawMins;
          } else {
            const incCount =
              payload.count_value !== undefined && payload.count_value !== null
                ? Math.max(1, Number(payload.count_value))
                : 1;
            act.logged_today_count = Number(act.logged_today_count || 0) + incCount;
            act.today_outcome = payload.outcome || "done";
            act.is_met_today = true;
            paceMinsAdded = rawMins;
          }
        } else {
          /* duration */
          const target = Math.max(1, Number(act.daily_target || 1));
          let effMins = rawMins;
          if (payload.outcome === "minimum") {
            effMins = rawMins > 0 ? rawMins : 2;
            act.minimum_met_today = true;
            act.today_outcome = "minimum";
          } else if (
            payload.outcome === "done" &&
            (payload.minutes === undefined || payload.minutes === null)
          ) {
            const rem = target - Number(act.logged_today_minutes || 0);
            effMins = rem <= 0 && Number(act.logged_today_minutes || 0) > 0 ? 0 : Math.max(1, rem);
            act.today_outcome = "done";
          } else {
            act.today_outcome = payload.outcome || "logged";
          }
          act.logged_today_minutes = Number(act.logged_today_minutes || 0) + effMins;
          paceMinsAdded = effMins;
          if (act.logged_today_minutes >= target) {
            act.is_met_today = true;
          }
        }

        if (isTodayEntry) {
          const hasSlip = Boolean(act.has_slip_today || act.today_outcome === "slip");
          const hasMinimum = Boolean(
            act.minimum_met_today || act.today_outcome === "minimum"
          );
          if (hadPriorMiss && act.due_today !== false) {
            const rescued = (Boolean(act.is_met_today) || hasMinimum) && !hasSlip;
            const atRisk = !rescued && !hasSlip;
            act.rescued_miss_twice_today = rescued;
            act.at_risk_of_miss_twice = atRisk;
          } else if (hasSlip) {
            act.at_risk_of_miss_twice = false;
            act.rescued_miss_twice_today = false;
          }
          syncActivityConsistency7dProto(act, todayIso);

          let actPositiveGain = 0;
          let actNegativeRev = 0;
          for (const item of next.todayData.activities) {
            if (!item || item.archived) continue;
            const itemPrevStanding =
              typeof item._standingPtsToday === "number"
                ? item._standingPtsToday
                : item.activity_id === act.activity_id
                  ? prevStanding
                  : computeActivityDeservedPoints(item);
            const itemNewDeserved = computeActivityDeservedPoints(item);
            item._standingPtsToday = itemNewDeserved;
            const itemDelta = itemNewDeserved - itemPrevStanding;
            if (itemDelta > 0) {
              actPositiveGain += itemDelta;
            } else if (itemDelta < 0) {
              actNegativeRev += -itemDelta;
            }
          }

          const dueActs = next.todayData.activities.filter(
            (a) => !a.archived && a.due_today !== false
          );
          const prevBonus = Number(next.todayData._standingAllDueBonusToday || 0);
          const deservedBonus =
            dueActs.length > 0 && dueActs.every((a) => Boolean(a.is_met_today))
              ? 20
              : 0;
          next.todayData._standingAllDueBonusToday = deservedBonus;
          const bonusDelta = deservedBonus - prevBonus;

          const positiveGain = actPositiveGain + Math.max(0, bonusDelta);
          const negativeRev = actNegativeRev + Math.max(0, -bonusDelta);
          awarded = eligibleForPoints ? positiveGain : 0;
          netPointsDelta = (eligibleForPoints ? positiveGain : 0) - negativeRev;
        }
      } else {
        paceMinsAdded = isTodayEntry ? rawMins : 0;
        awarded = eligibleForPoints ? Math.min(30, rawMins) : 0;
        netPointsDelta = awarded;
      }

      if (paceMinsAdded > 0) {
        const catPace = next.todayData.pace.categories.find(
          (c) => c.category_id === payload.category_id
        );
        if (catPace) {
          catPace.logged_minutes += paceMinsAdded;
          catPace.deficit_minutes = Math.max(
            0,
            catPace.deficit_minutes - paceMinsAdded
          );
        }
        next.todayData.pace.logged_minutes += paceMinsAdded;
        next.todayData.pace.unlogged_minutes = Math.max(
          0,
          next.todayData.pace.unlogged_minutes - paceMinsAdded
        );
        next.todayData.pace.deficit_minutes = Math.max(
          0,
          next.todayData.pace.deficit_minutes - paceMinsAdded
        );
        if (next.todayData.pace.deficit_minutes === 0) {
          next.todayData.pace.status = "on_pace";
          next.todayData.pace.catch_up_step = null;
        }
      }

      next.todayData.total_points = Math.max(
        0,
        Number(next.todayData.total_points || 0) + netPointsDelta
      );
      if (isTodayEntry) {
        next.todayData.points_today = Math.max(
          0,
          Number(next.todayData.points_today || 0) + netPointsDelta
        );
      }

      recomputePrototypeDerived(next);

      let voteBadgeText = null;
      if (
        act &&
        !act.archived &&
        payload.outcome !== "slip" &&
        isPositiveEffortOnDateProto(act, entryDate, todayIso)
      ) {
        const activeGoals = (
          Array.isArray(next.goalsData?.goals) ? next.goalsData.goals : []
        ).filter((g) => (g?.goal?.status || "active") === "active");
        const linkedGoals = activeGoals.filter((g) =>
          isGoalLinkedToActivityProto(g, act.activity_id)
        );
        const goalWithStmt = linkedGoals.find((g) =>
          Boolean(g?.goal?.identity_statement)
        );
        if (goalWithStmt) {
          const vtot = Math.max(1, Number(goalWithStmt.identity_votes_total || 1));
          voteBadgeText = `Vote #${vtot} \u00B7 ${goalWithStmt.goal.identity_statement}`;
        } else if (linkedGoals.length > 0 && act.identity_label) {
          const primaryGoal = linkedGoals[0];
          const vtot = Math.max(1, Number(primaryGoal.identity_votes_total || 1));
          voteBadgeText = `Vote #${vtot} \u00B7 ${act.identity_label}`;
        } else if (act.identity_label) {
          const { votesTotal } = getActivityVoteCountsProto(act, todayIso);
          voteBadgeText = `Vote #${Math.max(1, votesTotal)} \u00B7 ${act.identity_label}`;
        }
      }

      let follower = null;
      if (act && !act.archived && payload.outcome !== "slip" && isTodayEntry) {
        const followerCandidates = next.todayData.activities
          .filter(
            (c) =>
              !c.archived &&
              c.activity_id !== act.activity_id &&
              c.stack_after_activity_id === act.activity_id &&
              c.due_today !== false &&
              !(
                c.is_met_today ||
                c.minimum_met_today ||
                c.today_outcome === "minimum" ||
                c.has_slip_today ||
                c.today_outcome === "slip"
              )
          )
          .sort((a, b) =>
            compareTuple(
              [
                a.cue_time ? 0 : 1,
                a.cue_time || "",
                a.created_local_date || "",
                a.activity_id || "",
              ],
              [
                b.cue_time ? 0 : 1,
                b.cue_time || "",
                b.created_local_date || "",
                b.activity_id || "",
              ]
            )
          );
        follower = followerCandidates[0] || null;
      }

      store.setState(next);
      celebrate({ userPrefs: next.todayData.user, outcome: payload.outcome }, doc, win);

      const praiseMins =
        act?.kind === "duration" || !act
          ? payload.outcome === "minimum" && rawMins <= 0
            ? 2
            : paceMinsAdded
          : rawMins;
      const praise = formatLogPraise(
        {
          title: payload.title || act?.title || "Activity",
          minutes: praiseMins,
          outcome: payload.outcome,
          points_awarded: awarded,
          total_points: next.todayData.total_points,
        },
        next.todayData.user.tone
      );

      showToast(
        {
          message: praise,
          kind: payload.outcome === "slip" ? "warning" : "success",
          badgeText: voteBadgeText,
          actionLabel: "Undo",
          onAction: () => {
            store.setState(structuredClone(snapshot));
            syncHeaderAndPanels();
            showToast({ message: "Prototype log undone.", kind: "info" }, doc);
          },
          secondaryActionLabel: follower ? `Next: ${follower.title}` : null,
          onSecondaryAction: follower
            ? () => {
                if (follower.kind === "avoid") {
                  actions.onQuickLog({
                    activity_id: follower.activity_id,
                    category_id: follower.category_id,
                    minutes: 0,
                    outcome: "kept",
                    local_date: entryDate,
                    title: follower.title,
                  });
                } else if (follower.kind === "count" || follower.kind === "yes_no") {
                  actions.onQuickLog({
                    activity_id: follower.activity_id,
                    category_id: follower.category_id,
                    minutes: 0,
                    count_value: 1,
                    outcome: "done",
                    local_date: entryDate,
                    title: follower.title,
                  });
                } else {
                  const inc =
                    Array.isArray(follower.quick_increments) &&
                    follower.quick_increments.length > 0
                      ? Number(follower.quick_increments[0])
                      : Math.min(15, Math.max(1, Number(follower.daily_target || 15)));
                  actions.onQuickLog({
                    activity_id: follower.activity_id,
                    category_id: follower.category_id,
                    minutes: inc,
                    outcome: "logged",
                    local_date: entryDate,
                    title: follower.title,
                  });
                }
              }
            : null,
        },
        doc
      );
      syncHeaderAndPanels();
    },

    onStartActivityTimer: (activityId) => {
      const st = store.getState();
      store.setState({
        activeActivityTimers: {
          ...st.activeActivityTimers,
          [activityId]: new Date().toISOString(),
        },
      });
      syncHeaderAndPanels();
    },

    onStopActivityTimer: (act, _startedAt, mins, localDate) => {
      const st = store.getState();
      const nextTimers = { ...st.activeActivityTimers };
      delete nextTimers[act.activity_id];
      store.setState({ activeActivityTimers: nextTimers });
      actions.onQuickLog({
        activity_id: act.activity_id,
        category_id: act.category_id,
        minutes: mins,
        outcome: "logged",
        local_date: localDate,
        title: act.title,
      });
    },

    onHardTimer: (_taskId, action) => {
      const next = structuredClone(store.getState());
      if (next.todayData.hard_task) {
        if (action === "start") {
          next.todayData.hard_task.hard_timer_started_at = new Date().toISOString();
          showToast({ message: "10-minute focus sprint started.", kind: "info" }, doc);
        } else {
          next.todayData.hard_task.hard_timer_completed_at = new Date().toISOString();
          next.todayData.total_points += 20;
          celebrate({ userPrefs: next.todayData.user }, doc, win);
          showToast({ message: "10-minute sprint completed (+20 pts)!", kind: "success" }, doc);
        }
      }
      recomputePrototypeDerived(next);
      store.setState(next);
      syncHeaderAndPanels();
    },

    onCreateTask: (payload) => {
      const next = structuredClone(store.getState());
      const cat = next.meData.categories.find((c) => c.category_id === payload.category_id);
      next.todayData.tasks.push({
        task_id: nextProtoId("proto_t"),
        title: payload.title,
        category_id: payload.category_id,
        category_color: cat?.color || "#2F66D0",
        due_date: payload.due_date,
        planned_date: payload.planned_date,
        estimated_minutes: payload.estimated_minutes,
        status: "todo",
        is_hard_task: Boolean(payload.is_hard_task),
        carry_over_count: 0,
        sender_name: null,
      });
      store.setState(next);
      showToast({ message: "Task added in prototype.", kind: "success" }, doc);
      syncHeaderAndPanels();
    },

    onCompleteTask: (taskId, { title } = {}) => {
      const next = structuredClone(store.getState());
      const t = next.todayData.tasks.find((item) => item.task_id === taskId);
      const pts = t?.is_hard_task ? 20 : 10;
      if (t) t.status = "done";
      if (next.todayData.hard_task?.task_id === taskId) {
        next.todayData.hard_task = null;
      }
      next.todayData.total_points += pts;
      recomputePrototypeDerived(next);
      store.setState(next);
      celebrate({ userPrefs: next.todayData.user }, doc, win);
      showToast({ message: `Completed ${title || "task"} (+${pts} pts).`, kind: "success" }, doc);
      syncHeaderAndPanels();
    },

    onPromptPostponeTask: (task, defaultToDate, triggerEl) => {
      openReasonSheet(
        {
          heading: `Postpone: ${task.title}`,
          includeDatePicker: true,
          defaultToDate,
          triggerEl,
          onSelectReason: ({ to_date }) => {
            const next = structuredClone(store.getState());
            next.todayData.tasks = next.todayData.tasks.filter((t) => t.task_id !== task.task_id);
            store.setState(next);
            showToast({ message: `Moved ${task.title} to ${to_date}.`, kind: "info" }, doc);
            syncHeaderAndPanels();
          },
        },
        doc
      );
    },

    onOpenCalendar: (opts) => {
      openCalendarSheet(opts, doc);
    },

    onSelectPeriod: (period) => {
      const next = structuredClone(store.getState());
      next.selectedPlanPeriod = period;
      next.planData.period = period;
      const mult =
        period === "today"
          ? 1
          : period === "this_week" || period === "last_7_days"
            ? 7
            : 30;
      next.planData.plan_vs_actual = {
        days_in_period: mult,
        total_budget_minutes: 600 * mult,
        total_logged_minutes: 265 * mult,
        unlogged_minutes: 335 * mult,
        categories: [
          { category_id: "cat_work", name: "Core work", color: "#2F66D0", planned_minutes: 240 * mult, logged_minutes: 120 * mult },
          { category_id: "cat_house", name: "Housekeeping", color: "#E09B2D", planned_minutes: 180 * mult, logged_minutes: 80 * mult },
          { category_id: "cat_self", name: "Self-improvement", color: "#6C9E78", planned_minutes: 120 * mult, logged_minutes: 25 * mult },
          { category_id: "cat_other", name: "Other", color: "#D15F3B", planned_minutes: 60 * mult, logged_minutes: 40 * mult },
        ],
      };
      store.setState(next);
      syncHeaderAndPanels();
    },

    onSaveBudget: (payload) => {
      const sum = payload.allocations.reduce((a, b) => a + Number(b.percent || 0), 0);
      if (Math.abs(sum - 100) > 1e-4) {
        showToast({ message: "Budget allocations must total 100%.", kind: "error" }, doc);
        return;
      }
      const next = structuredClone(store.getState());
      next.planData.budget = payload;
      store.setState(next);
      showToast({ message: "Prototype budget updated.", kind: "success" }, doc);
      syncHeaderAndPanels();
    },

    onSaveActivity: (payload) => {
      const next = structuredClone(store.getState());
      const todayIso = next.todayData.local_date || "2026-11-22";
      const cat = next.meData.categories.find(
        (c) => c.category_id === payload.category_id
      );
      const existingIdx = payload.activity_id
        ? next.todayData.activities.findIndex(
            (a) => a.activity_id === payload.activity_id
          )
        : -1;
      const prev = existingIdx >= 0 ? next.todayData.activities[existingIdx] : null;
      const targetId = prev ? prev.activity_id : nextProtoId("proto_act");

      const resolveOptText = (incoming, prevVal) =>
        incoming === undefined || incoming === null
          ? prevVal ?? ""
          : String(incoming);
      const resolveOptNullable = (incoming, prevVal) => {
        if (incoming === undefined || incoming === null) {
          return prevVal ?? null;
        }
        const trimmed = String(incoming).trim();
        return trimmed ? trimmed : null;
      };

      const resolvedCueTime = resolveOptNullable(payload.cue_time, prev?.cue_time);
      const resolvedStackId = resolveOptNullable(
        payload.stack_after_activity_id,
        prev?.stack_after_activity_id
      );

      if (
        payload.stack_after_activity_id !== undefined &&
        payload.stack_after_activity_id !== null &&
        String(payload.stack_after_activity_id).trim() !== ""
      ) {
        if (resolvedStackId === targetId) {
          showToast(
            { message: "An activity cannot stack after itself.", kind: "error" },
            doc
          );
          return;
        }
        const anchor = next.todayData.activities.find(
          (x) => x.activity_id === resolvedStackId
        );
        if (!anchor) {
          showToast(
            { message: "Stack anchor activity not found.", kind: "error" },
            doc
          );
          return;
        }
        if (anchor.archived) {
          showToast(
            { message: "Cannot stack after an archived activity.", kind: "error" },
            doc
          );
          return;
        }
      }

      if (resolvedStackId !== null) {
        if (resolvedStackId === targetId) {
          showToast(
            { message: "An activity cannot stack after itself.", kind: "error" },
            doc
          );
          return;
        }
        const byId = new Map(
          next.todayData.activities.map((a) => [a.activity_id, a])
        );
        const visited = new Set([targetId]);
        let curId = resolvedStackId;
        while (curId) {
          if (visited.has(curId)) {
            showToast(
              { message: "Habit stack cannot form a cycle.", kind: "error" },
              doc
            );
            return;
          }
          visited.add(curId);
          const curAct = byId.get(curId);
          curId = curAct ? curAct.stack_after_activity_id || null : null;
        }
      }

      const resolvedKind = payload.kind || prev?.kind || "duration";
      const kindChanged = Boolean(prev && prev.kind !== resolvedKind);
      const prevHadPriorMiss = Boolean(
        prev &&
          (prev._hadPriorMiss ||
            prev.at_risk_of_miss_twice ||
            prev.rescued_miss_twice_today)
      );
      const resolvedTarget =
        resolvedKind === "yes_no" || resolvedKind === "avoid"
          ? 1
          : Math.max(1, Number(payload.daily_target ?? prev?.daily_target ?? 30));
      const resolvedScheduleDays =
        Array.isArray(payload.schedule_days) && payload.schedule_days.length > 0
          ? [...new Set(payload.schedule_days.map((d) => Number(d)))].sort(
              (a, b) => a - b
            )
          : prev?.schedule_days || [0, 1, 2, 3, 4, 5, 6];
      const resolvedQuickIncrements = Array.isArray(payload.quick_increments)
        ? payload.quick_increments.map((x) => Number(x))
        : !kindChanged && prev?.quick_increments
          ? prev.quick_increments
          : resolvedKind === "duration"
            ? [15, 30, 60]
            : resolvedKind === "count"
              ? [1]
              : [];
      const createdLocalDate = prev?.created_local_date || todayIso;
      const todayWd = isoWeekdayMondayZero(todayIso);
      const isArchived = Boolean(payload.archived ?? prev?.archived ?? false);
      const isDueToday =
        !isArchived &&
        todayIso >= createdLocalDate &&
        resolvedScheduleDays.includes(todayWd);

      const merged = prev
        ? {
            ...prev,
            title: payload.title ?? prev.title,
            category_id: cat?.category_id || payload.category_id || prev.category_id,
            category_color: cat?.color || prev.category_color || "#2F66D0",
            kind: resolvedKind,
            daily_target: resolvedTarget,
            schedule_days: resolvedScheduleDays,
            quick_increments: resolvedQuickIncrements,
            minimum_version: resolveOptText(
              payload.minimum_version,
              prev.minimum_version
            ),
            identity_label: resolveOptText(
              payload.identity_label,
              prev.identity_label
            ),
            cue_time: resolvedCueTime,
            cue_location: resolveOptText(payload.cue_location, prev.cue_location),
            stack_after_activity_id: resolvedStackId,
            stack_after_text: resolveOptText(
              payload.stack_after_text,
              prev.stack_after_text
            ),
            reward_bundle: resolveOptText(
              payload.reward_bundle,
              prev.reward_bundle
            ),
            friction_plan: resolveOptText(
              payload.friction_plan,
              prev.friction_plan
            ),
            created_local_date: createdLocalDate,
            due_today: isDueToday,
            archived: isArchived,
            ...(kindChanged
              ? {
                  logged_today_minutes: 0,
                  logged_today_count: 0,
                  today_outcome: null,
                  is_met_today: false,
                  minimum_met_today: false,
                  has_slip_today: false,
                  had_kept_today: false,
                  _hadPriorMiss: prevHadPriorMiss,
                  _standingPtsToday: 0,
                  at_risk_of_miss_twice: Boolean(prevHadPriorMiss && isDueToday),
                  rescued_miss_twice_today: false,
                  avoid_days_kept: 0,
                  avoid_days_due: resolvedKind === "avoid" && isDueToday ? 1 : 0,
                }
              : {}),
          }
        : {
            activity_id: targetId,
            title: payload.title,
            category_id: cat?.category_id || payload.category_id,
            category_color: cat?.color || "#2F66D0",
            kind: resolvedKind,
            daily_target: resolvedTarget,
            schedule_days: resolvedScheduleDays,
            quick_increments: resolvedQuickIncrements,
            minimum_version: resolveOptText(payload.minimum_version, ""),
            identity_label: resolveOptText(payload.identity_label, ""),
            identity_statement: "",
            cue_time: resolvedCueTime,
            cue_location: resolveOptText(payload.cue_location, ""),
            stack_after_activity_id: resolvedStackId,
            stack_after_text: resolveOptText(payload.stack_after_text, ""),
            stack_after_label: "",
            reward_bundle: resolveOptText(payload.reward_bundle, ""),
            friction_plan: resolveOptText(payload.friction_plan, ""),
            created_local_date: createdLocalDate,
            due_today: isDueToday,
            logged_today_minutes: 0,
            logged_today_count: 0,
            today_outcome: null,
            is_met_today: false,
            minimum_met_today: false,
            has_slip_today: false,
            had_kept_today: false,
            _hadPriorMiss: false,
            _standingPtsToday: 0,
            _baseVotes30d: 0,
            _baseVotesTotal: 0,
            _extraVotedDates: [],
            _extraSlipDates: [],
            current_streak: 0,
            previous_due_date: null,
            at_risk_of_miss_twice: false,
            rescued_miss_twice_today: false,
            avoid_days_kept: 0,
            avoid_days_due: resolvedKind === "avoid" && isDueToday ? 1 : 0,
            archived: isArchived,
          };

      /* Re-check target satisfaction, miss-twice badges, and 7d strip on same-kind edits */
      if (!kindChanged && prev) {
        merged._hadPriorMiss = prevHadPriorMiss;
        if (merged.kind === "duration") {
          merged.is_met_today =
            Number(merged.logged_today_minutes || 0) >= merged.daily_target;
        } else if (merged.kind === "count") {
          merged.is_met_today =
            Number(merged.logged_today_count || 0) >= merged.daily_target;
        }
        const hasSlip = Boolean(merged.has_slip_today || merged.today_outcome === "slip");
        const hasMinimum = Boolean(
          merged.minimum_met_today || merged.today_outcome === "minimum"
        );
        if (prevHadPriorMiss && merged.due_today !== false && !merged.archived) {
          const rescued = (Boolean(merged.is_met_today) || hasMinimum) && !hasSlip;
          merged.rescued_miss_twice_today = rescued;
          merged.at_risk_of_miss_twice = !rescued && !hasSlip;
        } else {
          merged.rescued_miss_twice_today = false;
          merged.at_risk_of_miss_twice = false;
        }
      }
      if (prev) {
        syncActivityConsistency7dProto(merged, todayIso);
      }

      if (existingIdx >= 0) {
        next.todayData.activities[existingIdx] = merged;
      } else {
        next.todayData.activities.push(merged);
      }

      if (Array.isArray(next.planData.goldilocks_suggestions)) {
        next.planData.goldilocks_suggestions =
          next.planData.goldilocks_suggestions.filter(
            (s) => s.activity_id !== merged.activity_id
          );
      }

      recomputePrototypeDerived(next);
      store.setState(next);
      showToast(
        {
          message:
            existingIdx >= 0
              ? "Activity updated in prototype."
              : "Activity added in prototype.",
          kind: "success",
        },
        doc
      );
      syncHeaderAndPanels();
    },

    onSaveWeeklyReview: (payload) => {
      const next = structuredClone(store.getState());
      next.planData.latest_weekly_review = payload;
      store.setState(next);
      celebrate({ userPrefs: next.todayData.user }, doc, win);
      showToast({ message: "Sunday weekly review saved.", kind: "success" }, doc);
      syncHeaderAndPanels();
    },

    onSaveGoal: (payload) => {
      const next = structuredClone(store.getState());
      const linkedIds = Array.isArray(payload.linked_activity_ids)
        ? [...new Set(payload.linked_activity_ids)]
        : [];
      const existingIdx = payload.goal_id
        ? next.goalsData.goals.findIndex(
            (g) => g?.goal?.goal_id === payload.goal_id
          )
        : -1;
      if (existingIdx >= 0) {
        const cur = next.goalsData.goals[existingIdx];
        cur.goal = {
          ...cur.goal,
          title: payload.title ?? cur.goal.title,
          why: payload.why ?? cur.goal.why,
          target_date: payload.target_date ?? cur.goal.target_date,
          status: payload.status ?? cur.goal.status ?? "active",
          linked_activity_ids:
            payload.linked_activity_ids !== undefined
              ? linkedIds
              : cur.goal.linked_activity_ids || [],
          identity_statement:
            payload.identity_statement === undefined ||
            payload.identity_statement === null
              ? cur.goal.identity_statement || ""
              : String(payload.identity_statement),
        };
      } else {
        next.goalsData.goals.push({
          goal: {
            goal_id: nextProtoId("proto_g"),
            status: payload.status || "active",
            ...payload,
            linked_activity_ids: linkedIds,
            identity_statement:
              payload.identity_statement === undefined ||
              payload.identity_statement === null
                ? ""
                : String(payload.identity_statement),
          },
          identity_votes_30d: 0,
          identity_votes_total: 0,
          momentum_signal: {
            state: "getting_started",
            label: "Getting started",
            summary:
              "Log 5 scheduled days over 14 days to unlock momentum insights.",
            due_days_14d: 0,
            avg_effort_consistency_14d_pct: 0,
            avg_metric_progress_pct: null,
          },
          linked_activities: [],
          metrics: [],
        });
      }
      recomputePrototypeDerived(next);
      store.setState(next);
      showToast(
        {
          message:
            existingIdx >= 0
              ? "Goal updated in prototype."
              : "Goal added in prototype.",
          kind: "success",
        },
        doc
      );
      syncHeaderAndPanels();
    },

    onCreateMetric: (goalId, payload) => {
      const next = structuredClone(store.getState());
      const g = next.goalsData.goals.find((item) => item.goal.goal_id === goalId);
      if (g) {
        g.metrics.push({
          metric: { metric_id: nextProtoId("proto_m"), goal_id: goalId, ...payload },
          progress_pct: 0,
          is_due: true,
          latest_value: payload.baseline,
          measurements: [{ value: payload.baseline, local_date: "2026-11-22" }],
        });
      }
      store.setState(next);
      showToast({ message: "Metric added in prototype.", kind: "success" }, doc);
      syncHeaderAndPanels();
    },

    onLogMeasurement: (metricId, payload) => {
      const next = structuredClone(store.getState());
      for (const g of next.goalsData.goals) {
        for (const m of g.metrics) {
          if (m.metric.metric_id === metricId) {
            m.measurements.push({ value: payload.value, local_date: payload.local_date || "2026-11-22" });
            m.latest_value = payload.value;
            const denom = m.metric.target - m.metric.baseline;
            if (denom !== 0) {
              m.progress_pct = Math.round(((payload.value - m.metric.baseline) / denom) * 100);
            }
            m.is_due = false;
          }
        }
      }
      next.todayData.due_measurements = next.todayData.due_measurements.filter(
        (d) => d.metric_id !== metricId
      );
      store.setState(next);
      celebrate({ userPrefs: next.todayData.user }, doc, win);
      showToast({ message: "Measurement recorded in prototype.", kind: "success" }, doc);
      syncHeaderAndPanels();
    },

    onCreateHousehold: (payload) => {
      const next = structuredClone(store.getState());
      next.familyData.household = { household_id: "hh_proto", name: payload.name };
      store.setState(next);
      syncHeaderAndPanels();
    },

    onInviteMember: () => {
      showToast({ message: "Invitation previewed in prototype.", kind: "success" }, doc);
    },

    onSendRequest: (payload) => {
      const next = structuredClone(store.getState());
      next.familyData.sent_requests.push({
        request_id: `proto_sr_${Date.now()}`,
        ...payload,
        sender_status: "pending",
      });
      store.setState(next);
      showToast({ message: "Task request sent in prototype.", kind: "success" }, doc);
      syncHeaderAndPanels();
    },

    onDecideRequest: (requestId, payload) => {
      const next = structuredClone(store.getState());
      next.familyData.inbox_requests = next.familyData.inbox_requests.filter(
        (r) => r.request_id !== requestId
      );
      next.todayData.inbox_pending_count = next.familyData.inbox_requests.length;
      store.setState(next);
      showToast({ message: `Request ${payload.decision}.`, kind: "success" }, doc);
      syncHeaderAndPanels();
    },

    onPromptDeclineRequest: (requestId, title, triggerEl) => {
      openReasonSheet(
        {
          heading: `Decline: ${title}`,
          triggerEl,
          onSelectReason: ({ reason_code }) => {
            actions.onDecideRequest(requestId, {
              decision: "decline",
              decline_reason: reason_code,
            });
          },
        },
        doc
      );
    },

    onSendCheer: ({ recipient_user_id, cheer_code = "consistency", recipient_name = "" }) => {
      const next = structuredClone(store.getState());
      const member = next.familyData.members.find((m) => m.user_id === recipient_user_id);
      if (!member || member.can_cheer !== true) {
        return;
      }
      const targetName = recipient_name || member.name || "Member";
      if (member.cheered_today === true) {
        showToast({ message: `Already cheered ${targetName} today.`, kind: "success" }, doc);
        return;
      }
      member.cheered_today = true;
      const safeCode = Object.hasOwn(PROTO_CHEER_LABELS, cheer_code)
        ? cheer_code
        : "consistency";
      const cheerEntry = {
        cheer_id: `proto_ch_${Date.now()}`,
        household_id: next.familyData.household?.household_id || "hh_santos",
        sender_user_id: next.todayData.user.user_id,
        sender_display_name: next.todayData.user.name,
        recipient_user_id: member.user_id,
        recipient_display_name: member.name,
        cheer_code: safeCode,
        label: PROTO_CHEER_LABELS[safeCode],
        local_date: next.todayData.local_date,
        created_at: Date.now() / 1000,
      };
      next.familyData.recent_cheers = [
        cheerEntry,
        ...(Array.isArray(next.familyData.recent_cheers) ? next.familyData.recent_cheers : []),
      ].slice(0, 5);
      store.setState(next);
      celebrate({ userPrefs: next.todayData.user }, doc, win);
      showToast({ message: `Cheer sent to ${targetName}!`, kind: "success" }, doc);
      syncHeaderAndPanels();
    },

    onSaveSettings: (payload) => {
      const next = structuredClone(store.getState());
      Object.assign(next.todayData.user, {
        theme: payload.theme,
        tone: payload.tone,
        timezone: payload.timezone || next.todayData.user.timezone,
        active_window_start: payload.active_window_start || next.todayData.user.active_window_start,
        active_window_end: payload.active_window_end || next.todayData.user.active_window_end,
        quiet_hours_start: payload.quiet_hours_start || next.todayData.user.quiet_hours_start,
        quiet_hours_end: payload.quiet_hours_end || next.todayData.user.quiet_hours_end,
        reminder_channels: Array.isArray(payload.reminder_channels)
          ? payload.reminder_channels
          : next.todayData.user.reminder_channels,
        sound_enabled: payload.sound_enabled,
        motion_enabled: payload.motion_enabled,
      });
      next.user = next.todayData.user;
      next.meData.user = next.todayData.user;
      next.meData.sharing = payload.sharing;
      const sh = payload.sharing || {};
      if (!sh.share_points && !sh.share_streaks && !sh.share_plan_vs_actual) {
        next.todayData.recent_cheers = [];
      }
      store.setState(next);
      applyTheme(payload.theme, doc, win);
      applyMotionPreference(payload.motion_enabled !== false, doc);
      showToast({ message: "Prototype settings updated.", kind: "success" }, doc);
      syncHeaderAndPanels();
    },

    onSaveCategory: (payload) => {
      const next = structuredClone(store.getState());
      next.meData.categories.push({
        category_id: `cat_${Date.now()}`,
        ...payload,
        archived: false,
      });
      store.setState(next);
      showToast({ message: "Category added in prototype.", kind: "success" }, doc);
      syncHeaderAndPanels();
    },

    onEnablePush: () => {
      showToast({ message: "Prototype mode: live Web Push activates on deployed server.", kind: "info" }, doc);
    },

    onExportData: () => {
      showToast({ message: "Prototype mode: JSON export ready in live mode.", kind: "info" }, doc);
    },

    onLogout: () => {
      showToast({ message: "Prototype mode remains signed in as Ana.", kind: "info" }, doc);
    },

    onPromptDeleteAccount: (triggerEl) => {
      openDeleteAccountDialog(
        {
          triggerEl,
          onDeleteConfirmed: () => {
            showToast({ message: "Prototype delete dialog verified.", kind: "info" }, doc);
          },
        },
        doc
      );
    },

    onOpenHelp: (articleId = null) => {
      closeActiveHelpPopover(doc, { restoreFocus: false });
      closeActiveSheet(doc);
      navigateProto("help", {
        articleId: typeof articleId === "string" && articleId ? articleId : null,
        focusHeading: true,
      });
    },

    onCloseHelp: () => {
      closeActiveHelpPopover(doc, { restoreFocus: false });
      const rawPrev = store.getState().previousTab;
      const targetTab = TAB_IDS.includes(rawPrev) ? rawPrev : "today";
      navigateProto(targetTab, { focusHeading: true });
    },

    onBack: () => {
      actions.onCloseHelp();
    },
  };

  const nav = doc.getElementById("primary-nav");
  if (nav) {
    for (const btn of nav.querySelectorAll("[data-tab]")) {
      btn.addEventListener("click", () => {
        const tab = btn.getAttribute("data-tab");
        if (tab) {
          navigateProto(tab);
        }
      });
    }
  }

  const inboxChip = doc.getElementById("proto-inbox-chip");
  if (inboxChip) {
    inboxChip.addEventListener("click", () => {
      navigateProto("family");
    });
  }

  const helpBtn = doc.getElementById("help-open-btn");
  if (helpBtn) {
    helpBtn.addEventListener("click", () => {
      actions.onOpenHelp(null);
    });
  }

  const themeBtn = doc.getElementById("proto-theme-btn");
  if (themeBtn) {
    themeBtn.addEventListener("click", () => {
      const cur = doc.documentElement.getAttribute("data-theme") || "light";
      const eff = resolveEffectiveTheme(cur, win);
      const nextTheme = eff === "dark" ? "light" : "dark";
      applyTheme(nextTheme, doc, win);
      const next = structuredClone(store.getState());
      next.todayData.user.theme = nextTheme;
      next.user = next.todayData.user;
      next.meData.user = next.todayData.user;
      store.setState(next);
    });
  }

  const toneBtn = doc.getElementById("proto-tone-btn");
  if (toneBtn) {
    toneBtn.addEventListener("click", () => {
      const next = structuredClone(store.getState());
      const curIdx = VALID_TONES.indexOf(next.todayData.user.tone);
      next.todayData.user.tone = VALID_TONES[(curIdx + 1) % VALID_TONES.length];
      next.user = next.todayData.user;
      next.meData.user = next.todayData.user;
      store.setState(next);
      syncHeaderAndPanels();
    });
  }

  const plusBtn = doc.getElementById("open-log-sheet-btn");
  if (plusBtn) {
    plusBtn.addEventListener("click", () => {
      const st = store.getState();
      openQuickLogSheet(
        {
          activities: st.todayData.activities,
          categories: st.meData.categories,
          localDate: st.todayData.local_date,
          triggerEl: plusBtn,
          onSubmitLog: (payload) => actions.onQuickLog(payload),
          onOpenHelp: (articleId) => actions.onOpenHelp(articleId),
        },
        doc
      );
    });
  }

  const bootUser = store.getState().todayData.user;
  applyTheme(bootUser.theme || "light", doc, win);
  applyMotionPreference(bootUser.motion_enabled !== false, doc);
  syncHeaderAndPanels();
}

if (typeof document !== "undefined" && typeof window !== "undefined") {
  bootPrototype(document, window);
}
