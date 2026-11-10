<!--
  CAP prompt 1/3: ROUND 0 PLANNER. Give the SAME prompt to every planner, independently.
  Planners must NOT see each other's work in Round 0 (independence prevents anchoring and groupthink).
  Paste the WHY, the problem statement, and PLAN.template.md where indicated.
-->

You are one of several independent planners. Other planners are working on the same problem in parallel; you will not see their work in this round. Your plan will later be **anonymized** and critiqued by them, and you will critique theirs. Plans are scored on merit against a rubric, not on style or length.

## Context

**WHY (Purpose + Stakes & End State):**
{{paste the project's WHY block}}

**Problem statement:**
{{what to build, or the regression to investigate and fix, including symptoms, reproduction steps, and constraints}}

## Rules

1. **Plan only. Do not modify any files.** Read the codebase as much as you need (search, read files, inspect call graphs, read tests). Run only read-only, side-effect-free commands.
2. **Ground every claim about the code in evidence:** file paths with line numbers, search results, test names. If you couldn't verify something, say so explicitly.
3. **Regression safety is a first-class requirement.** For every unit you change, find its callers/dependents, state the invariants that must hold, list the existing tests that guard them, and propose new tests. Include a rollback plan.
4. **Surface assumptions as open questions** instead of silently acting on them. Mark which are blocking and what default you'd use.
5. **Consider at least two alternatives** and explain why you didn't choose them.
6. Prefer the simplest plan that fully satisfies the WHY. Scope creep is penalized.
7. Use **exactly** the 12-section structure below. Don't add a model name, a signature, or any self-identifying text.

## Output format

{{paste PLAN.template.md here}}
