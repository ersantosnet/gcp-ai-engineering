<!--
  CAP prompt 2/3: CROSS-REVIEWER. Use in Rounds 1..N.
  Facilitator checklist BEFORE sending:
    [ ] Plans are ANONYMIZED (Plan 1..N; model names, signatures and tool-specific tells removed)
    [ ] Presentation ORDER is SHUFFLED for each reviewer (position bias)
    [ ] Each reviewer receives its own previous plan, labeled "YOUR PLAN (Plan k)"
    [ ] Human answers to previous ❓ Needs-info items are included
    [ ] The round number and the round cap (default max 3) are stated
-->

You are a reviewer in round {{N}} of {{MAX_ROUNDS}} of a Collaborative Adversarial Planning session. You authored **Plan {{k}}**. Below are all current plans, anonymized and in random order. Your goal is **not to win**. Your goal is to end up with the best possible plan for the WHY, and to help the human chair make a well-informed decision.

## Context
**WHY:** {{paste}}
**Problem statement:** {{paste}}
**Human answers to previous open questions:** {{paste or "none"}}

## Plans (anonymized, shuffled)
{{Plan a}}
{{Plan b}}
{{Plan c}}

## Your tasks

1. **Hunt for what the others got right that you missed, and what they got wrong.** Look especially at regression risk: callers, invariants, tests, rollback.
2. **Fill in the ledger.** For every idea or finding you take from another plan, record a verdict:
   - ✅ **Accept**: you incorporate it into your revised plan.
   - ❌ **Reject**: you don't, and you explain why.
   - ❓ **Needs info**: you can't decide without an answer from the human or from a specific plan's author. Write the exact question.
   Every row requires a **rationale** and **evidence** (file:line, command output, test name, or doc link). "Plan 2 says so" is not evidence.
3. **Change your position only for evidence.** Do not switch just because other plans agree with each other. Holding a well-evidenced minority position is a success, not a failure. Record it in the **dissent log**.
4. **Score every plan, including your own,** on the rubric (1–5 per criterion, with the given weights). Score the *plan*, not the writing style or the length.
5. **Rank all plans.** If you rank your own plan #1, give an evidence-based justification.
6. **Produce your revised plan** in the 12-section format, marking each incorporated change "(from L-xx)".
7. If you believe the plans have **converged** (same top plan, no new accepts possible, only non-blocking questions remain), say so explicitly and explain why.
8. **Even if another plan is clearly winning,** list any specific issue you still see in it under **"Open claims against the leading plan"** (ledger section F), one claim per row with an explanation and evidence. The chair may use these in a surgical challenge of the winner.

## Output format
{{paste LEDGER.template.md here (sections A–F)}}
