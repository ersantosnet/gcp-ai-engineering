"""Realistic seed data for StrideAI (`data/seed_data.py`).

Populates:
- 3 Demo Personas (`user_alex` [Owner], `user_sam` [Partner], `user_jordan` [Friend])
- 4 Long-Term Personal Goals (Fitness, Healthy Eating, Calm Clean Home, Preventative Maintenance)
- 5 Daily/Weekly Habits with 'Never Miss Twice' streaks and 2-Minute MVE downshifts
- 5 Recurring Home, Vehicle, and Health Maintenance Trackers (including due-soon & overdue items)
- 7 Actionable Tasks & Errands (including a procrastinated task with `snooze_count=3`)
- 3 Pending Collaborative Task Proposals from Sam & Jordan awaiting Alex's acceptance
- 1 Active SHA-256 Capability Invite Link (`DEMO_RAW_INVITE_TOKEN = "stride-family-invite-2026"`)
"""

from __future__ import annotations

import hashlib

from models.schemas import (
    CoachMemoryFact,
    CollaborativeRequest,
    GoalItem,
    HabitItem,
    InviteLinkRecord,
    MaintenanceTracker,
    TaskItem,
    UserProfile,
)
from storage.repository import StrideRepository

DEMO_OWNER_UID = "user_alex"
DEMO_PARTNER_UID = "user_sam"
DEMO_FRIEND_UID = "user_jordan"
DEMO_RAW_INVITE_TOKEN = "stride-family-invite-2026"
DEMO_INVITE_TOKEN_HASH = hashlib.sha256(
    DEMO_RAW_INVITE_TOKEN.encode("utf-8")
).hexdigest()
REFERENCE_TODAY = "2026-10-17"


def seed_demo_repository(repo: StrideRepository) -> dict[str, int]:
  """Seeds the repository with realistic life goals, habits, maintenance items, tasks, and inbox proposals."""
  users = [
      UserProfile(
          user_id=DEMO_OWNER_UID,
          email_masked="alex.rivera@example.com",
          display_name="Alex Rivera",
          timezone="America/Los_Angeles",
          coach_persona="supportive_strategist",
          daily_focus_capacity=3,
          quiet_hours_start="22:00",
          quiet_hours_end="07:00",
          notification_channels=["web_push", "email", "telegram"],
      ),
      UserProfile(
          user_id=DEMO_PARTNER_UID,
          email_masked="sam.rivera@example.com",
          display_name="Sam Rivera (Partner)",
          timezone="America/Los_Angeles",
          coach_persona="balanced_coach",
          daily_focus_capacity=3,
      ),
      UserProfile(
          user_id=DEMO_FRIEND_UID,
          email_masked="jordan.lee@example.com",
          display_name="Jordan Lee (Gym Buddy)",
          timezone="America/Los_Angeles",
          coach_persona="high_accountability",
          daily_focus_capacity=3,
      ),
  ]
  for u in users:
    repo.upsert_user(u)

  goals = [
      GoalItem(
          goal_id="goal_fitness_10k",
          user_id=DEMO_OWNER_UID,
          title="Build Unbreakable Gym & Cardio Consistency (Sub-50m 10K)",
          category="health",
          why_it_matters="Have high daily energy, strong posture, and stress resilience for the next decade.",
          target_date="2026-12-31",
          progress_pct=68,
      ),
      GoalItem(
          goal_id="goal_clean_nutrition",
          user_id=DEMO_OWNER_UID,
          title="Whole-Food High-Protein Nutrition & Hydration",
          category="health",
          why_it_matters="Eliminate afternoon energy crashes and support strength recovery.",
          target_date="2026-12-31",
          progress_pct=74,
      ),
      GoalItem(
          goal_id="goal_calm_home",
          user_id=DEMO_OWNER_UID,
          title="Zero-Clutter Sanctuary Home & Proactive Maintenance",
          category="home",
          why_it_matters="A clean, well-maintained house keeps mornings peaceful and prevents costly emergency repairs.",
          target_date="2026-12-31",
          progress_pct=82,
      ),
      GoalItem(
          goal_id="goal_financial_admin",
          user_id=DEMO_OWNER_UID,
          title="Automated Life Admin & Zero Missed Bills/Errands",
          category="finance",
          why_it_matters="Never pay late fees or scramble at the last minute for errands.",
          target_date="2026-12-31",
          progress_pct=90,
      ),
  ]
  for g in goals:
    repo.upsert_goal(DEMO_OWNER_UID, g)

  habits = [
      HabitItem(
          habit_id="hab_gym_strength",
          user_id=DEMO_OWNER_UID,
          goal_id="goal_fitness_10k",
          title="Strength & Zone-2 Gym Session (45 mins)",
          category="gym_fitness",
          frequency_type="times_per_week",
          target_per_week=4,
          anchor_habit="Right after lacing up shoes at 7:00 AM",
          minimum_viable_effort="12-minute brisk walk + 15 air squats (keep the identity alive)",
          current_streak=11,
          best_streak=19,
          completions_this_week=3,
          consistency_30d_pct=88,
          last_completed_date="2026-10-16",
          streak_freezes_remaining=2,
      ),
      HabitItem(
          habit_id="hab_protein_breakfast",
          user_id=DEMO_OWNER_UID,
          goal_id="goal_clean_nutrition",
          title="30g Protein Whole-Food Breakfast + 16oz Water",
          category="healthy_eating",
          frequency_type="daily",
          target_per_week=7,
          anchor_habit="While brewing morning espresso",
          minimum_viable_effort="Drink 16oz water + Greek yogurt or protein shake (2 mins)",
          current_streak=14,
          best_streak=21,
          completions_this_week=6,
          consistency_30d_pct=93,
          last_completed_date="2026-10-16",
          streak_freezes_remaining=2,
      ),
      HabitItem(
          habit_id="hab_evening_kitchen_reset",
          user_id=DEMO_OWNER_UID,
          goal_id="goal_calm_home",
          title="15-Minute Evening Kitchen & Living Room Reset",
          category="clean_house",
          frequency_type="daily",
          target_per_week=7,
          anchor_habit="Immediately after finishing dinner dishes",
          minimum_viable_effort="Clear kitchen sink & wipe counter for 2 minutes",
          current_streak=6,
          best_streak=15,
          completions_this_week=5,
          consistency_30d_pct=83,
          last_completed_date="2026-10-15",  # Missed yesterday -> triggers Never Miss Twice!
          streak_freezes_remaining=1,
      ),
      HabitItem(
          habit_id="hab_mobility_stretch",
          user_id=DEMO_OWNER_UID,
          goal_id="goal_fitness_10k",
          title="10-Minute Thoracic & Hip Mobility Decompression",
          category="mindfulness",
          frequency_type="weekdays",
          target_per_week=5,
          anchor_habit="After closing laptop at 5:30 PM",
          minimum_viable_effort="2 minutes of deep box breathing + doorway chest stretch",
          current_streak=8,
          best_streak=12,
          completions_this_week=4,
          consistency_30d_pct=85,
          last_completed_date="2026-10-16",
          streak_freezes_remaining=2,
      ),
      HabitItem(
          habit_id="hab_sunday_meal_prep",
          user_id=DEMO_OWNER_UID,
          goal_id="goal_clean_nutrition",
          title="Weekly Grocery & Healthy Meal Prep Batch",
          category="healthy_eating",
          frequency_type="times_per_week",
          target_per_week=1,
          anchor_habit="Sunday morning after farmers market",
          minimum_viable_effort="Order pre-chopped vegetables + lean protein online (5 mins)",
          current_streak=4,
          best_streak=8,
          completions_this_week=0,
          consistency_30d_pct=90,
          last_completed_date="2026-10-11",
          streak_freezes_remaining=2,
      ),
  ]
  for h in habits:
    repo.upsert_habit(DEMO_OWNER_UID, h)

  maintenance_items = [
      MaintenanceTracker(
          tracker_id="mnt_hvac_filter",
          user_id=DEMO_OWNER_UID,
          title="Replace HVAC MERV-13 Air Filter (16x25x1)",
          area="home_appliance",
          interval_days=90,
          lead_time_days=7,
          last_completed_date="2026-07-20",
          next_due_date="2026-10-18",  # Due tomorrow (within 7-day lead window)
          estimated_cost_usd=24.0,
          instructions_checklist=[
              "Turn off thermostat fan switch",
              "Slide out old 16x25x1 filter from hallway return vent",
              "Insert new MERV-13 filter with airflow arrow pointing toward blower",
          ],
      ),
      MaintenanceTracker(
          tracker_id="mnt_car_oil_tires",
          user_id=DEMO_OWNER_UID,
          title="Vehicle Synthetic Oil Change & Tire Rotation",
          area="vehicle",
          interval_days=180,
          lead_time_days=14,
          last_completed_date="2026-04-22",
          next_due_date="2026-10-19",  # Within 14-day lead window
          estimated_cost_usd=95.0,
          instructions_checklist=[
              "Book 8:00 AM service slot at neighborhood garage",
              "Request 0W-20 full synthetic + 4-tire rotation & brake check",
              "Reset dashboard maintenance reminder light",
          ],
      ),
      MaintenanceTracker(
          tracker_id="mnt_dishwasher_filter",
          user_id=DEMO_OWNER_UID,
          title="Deep Clean Dishwasher Filter & Spray Arms",
          area="home_appliance",
          interval_days=30,
          lead_time_days=5,
          last_completed_date="2026-09-14",
          next_due_date="2026-10-14",  # Overdue by 3 days!
          estimated_cost_usd=0.0,
          instructions_checklist=[
              "Twist and remove bottom cylindrical mesh filter",
              "Rinse under warm soapy water with soft brush",
              "Run short hot cycle with 1 cup white vinegar",
          ],
      ),
      MaintenanceTracker(
          tracker_id="mnt_dental_cleaning",
          user_id=DEMO_OWNER_UID,
          title="6-Month Dental Hygiene & Checkup",
          area="health_medical",
          interval_days=180,
          lead_time_days=21,
          last_completed_date="2026-05-15",
          next_due_date="2026-11-11",
          estimated_cost_usd=0.0,
          instructions_checklist=[
              "Confirm morning appointment with Dr. Chen",
              "Verify dental insurance card in wallet",
          ],
      ),
      MaintenanceTracker(
          tracker_id="mnt_washer_gasket",
          user_id=DEMO_OWNER_UID,
          title="Sanitize Washing Machine Drum & Rubber Gasket",
          area="home_appliance",
          interval_days=60,
          lead_time_days=7,
          last_completed_date="2026-09-15",
          next_due_date="2026-11-14",
          estimated_cost_usd=4.0,
          instructions_checklist=[
              "Wipe front-load rubber gasket folds",
              "Run tub-clean cycle with washing machine tablet",
          ],
      ),
  ]
  for m in maintenance_items:
    repo.upsert_maintenance(DEMO_OWNER_UID, m)

  tasks = [
      TaskItem(
          task_id="task_top1_gym_upper",
          user_id=DEMO_OWNER_UID,
          goal_id="goal_fitness_10k",
          title="Complete 45-min Upper Body Strength + 2km Tempo Run",
          notes="Focus on progressive overload on overhead press.",
          category="gym",
          priority="p1_must_do",
          due_date=REFERENCE_TODAY,
          due_time="07:30",
          estimated_minutes=45,
          energy_level="high",
          status="todo",
      ),
      TaskItem(
          task_id="task_top2_errand_post_office",
          user_id=DEMO_OWNER_UID,
          goal_id="goal_financial_admin",
          title="Drop off return package at UPS & pick up dry cleaning",
          notes="Both errands are on Elm Street—batch on the way back from gym.",
          category="errands",
          priority="p1_must_do",
          due_date=REFERENCE_TODAY,
          due_time="12:30",
          estimated_minutes=25,
          energy_level="low",
          status="todo",
      ),
      TaskItem(
          task_id="task_top3_garage_declutter",
          user_id=DEMO_OWNER_UID,
          goal_id="goal_calm_home",
          title="Organize garage tool shelves and donate unused camping gear",
          notes="Kept pushing this off because the whole garage feels overwhelming.",
          category="home_cleaning",
          priority="p1_must_do",
          due_date=REFERENCE_TODAY,
          due_time="16:00",
          estimated_minutes=60,
          energy_level="medium",
          snooze_count=3,  # Triggers Anti-Slippage AI Coach micro-step decomposition!
          status="todo",
      ),
      TaskItem(
          task_id="task_errand_farmers_market",
          user_id=DEMO_OWNER_UID,
          goal_id="goal_clean_nutrition",
          title="Pick up wild salmon, spinach, berries, and Greek yogurt",
          notes="Stock up for high-protein breakfasts and Sunday meal prep.",
          category="nutrition",
          priority="p2_important",
          due_date=REFERENCE_TODAY,
          due_time="17:30",
          estimated_minutes=30,
          energy_level="low",
          status="todo",
      ),
      TaskItem(
          task_id="task_overdue_water_plants",
          user_id=DEMO_OWNER_UID,
          goal_id="goal_calm_home",
          title="Water indoor monstera & fiddle-leaf fig plants",
          notes="Check top 2 inches of soil first.",
          category="home_cleaning",
          priority="p2_important",
          due_date="2026-10-16",  # 1 day overdue
          estimated_minutes=10,
          energy_level="low",
          snooze_count=1,
          status="todo",
      ),
  ]
  for t in tasks:
    repo.upsert_task(DEMO_OWNER_UID, t)

  inbox_requests = [
      CollaborativeRequest(
          request_id="req_sam_pharmacy",
          recipient_user_id=DEMO_OWNER_UID,
          sender_name="Sam Rivera (Partner)",
          sender_identity_masked="s***@example.com",
          title="Pick up prescription and electrolyte packets at Walgreens",
          description="Could you grab this while you're out running errands on Elm Street today?",
          ai_suggested_category="errands",
          workload_conflict_summary="Low friction (+10 mins): Can be batched with your 12:30 PM UPS & dry cleaning errand on Elm St.",
          suggested_due_date=REFERENCE_TODAY,
          urgency="high",
          status="pending",
      ),
      CollaborativeRequest(
          request_id="req_sam_patio_lights",
          recipient_user_id=DEMO_OWNER_UID,
          sender_name="Sam Rivera (Partner)",
          sender_identity_masked="s***@example.com",
          title="Replace burnt-out string light bulbs on back patio before Sunday dinner",
          description="The spare LED bulbs are in the utility closet.",
          ai_suggested_category="maintenance",
          workload_conflict_summary="Moderate load on Today (3 Must-Dos already scheduled). Recommended: Accept & schedule for tomorrow (2026-10-18).",
          suggested_due_date="2026-10-18",
          urgency="normal",
          status="pending",
      ),
      CollaborativeRequest(
          request_id="req_jordan_track_workout",
          recipient_user_id=DEMO_OWNER_UID,
          sender_name="Jordan Lee (Gym Buddy)",
          sender_identity_masked="j***@example.com",
          title="Saturday 8:00 AM 5K Track Intervals at High School Stadium",
          description="Let's hit 5x1000m repeats together to stay on pace for your sub-50m 10K goal!",
          ai_suggested_category="gym",
          workload_conflict_summary="Aligns directly with Goal 'Build Unbreakable Gym & Cardio Consistency'. Zero calendar conflicts at 08:00.",
          suggested_due_date="2026-10-18",
          urgency="normal",
          status="pending",
      ),
  ]
  for req in inbox_requests:
    repo.upsert_collaborative_request(DEMO_OWNER_UID, req)

  invite_link = InviteLinkRecord(
      link_id="lnk_family_partner",
      owner_user_id=DEMO_OWNER_UID,
      token_hash=DEMO_INVITE_TOKEN_HASH,
      label="Partner & Family Task Proposal Link",
      expires_at="2027-12-31T23:59:59Z",
      max_uses_per_day=10,
      use_count=2,
      active=True,
  )
  repo.upsert_invite_link(DEMO_OWNER_UID, invite_link)

  memories = [
      CoachMemoryFact(
          memory_id="mem_morning_chronotype",
          user_id=DEMO_OWNER_UID,
          topic="chronotype_and_energy",
          fact="Alex has peak willpower between 7:00 AM and 11:00 AM; prefers workouts in the morning and batching errands around lunchtime.",
      ),
      CoachMemoryFact(
          memory_id="mem_procrastination_trigger",
          user_id=DEMO_OWNER_UID,
          topic="procrastination_pattern",
          fact="When a home cleaning or organization task exceeds 45 minutes (like the garage), Alex tends to snooze it unless broken into a 10-minute starter step.",
      ),
      CoachMemoryFact(
          memory_id="mem_nutrition_preference",
          user_id=DEMO_OWNER_UID,
          topic="nutrition",
          fact="Alex targets 30g protein at breakfast and avoids heavy late-night meals to protect sleep quality.",
      ),
  ]
  for mem in memories:
    repo.add_coach_memory(DEMO_OWNER_UID, mem)

  return {
      "users": len(users),
      "goals": len(goals),
      "habits": len(habits),
      "maintenance_trackers": len(maintenance_items),
      "tasks": len(tasks),
      "pending_inbox_requests": len(inbox_requests),
      "invite_links": 1,
      "coach_memories": len(memories),
  }
