<!--
  Collaborative Adversarial Planning (CAP), by Eri Santos: cross-review LEDGER, RUBRIC & RANKING template
  One ledger per reviewer per round. Plans are referred to ONLY by anonymized IDs (Plan 1..N).
  Guide: ../README.md#6-collaborative-adversarial-planning-the-protocol
-->

# Cross-Review Ledger: Reviewer {{anonymized ID}} · Round {{N}}

## A. Ledger: what I learned from the other plans

Every row needs a verdict, a rationale, and **evidence** (file:line, command output, test name, doc link).
Change your position **only** when a peer provides evidence or reasoning you can't refute. Agreement alone is not a reason.

| ID | Source plan | Idea / finding | Verdict | Rationale | Evidence | Question for (human / Plan N) |
| :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| L-01 | Plan {{n}} | <...> | ✅ Accept | <...> | <...> | — |
| L-02 | Plan {{n}} | <...> | ❌ Reject | <...> | <...> | — |
| L-03 | Plan {{n}} | <...> | ❓ Needs info | <...> | <...> | **Human:** <...> |

## B. Rubric scores (1–5), applied to every plan, including my own

Weights come from the WHY (adjust per project; the weights must sum to 100%).

| Criterion | Weight | Plan 1 | Plan 2 | Plan 3 |
| :--- | :---: | :---: | :---: | :---: |
| WHY alignment | 15% | | | |
| Correctness | 20% | | | |
| **Regression safety** (callers, invariants, tests, rollback) | 20% | | | |
| Completeness of the 12-section anatomy | 10% | | | |
| Testability (per-phase test plans) | 10% | | | |
| Simplicity / scope discipline | 10% | | | |
| Cost / effort | 10% | | | |
| Reversibility | 5% | | | |
| **Weighted total** | 100% | | | |

## C. Ranking

| Rank | Plan | One-line justification |
| :---: | :--- | :--- |
| 1 | Plan {{n}} | <...> |
| 2 | Plan {{n}} | <...> |
| 3 | Plan {{n}} | <...> |

**Self-vote disclosure:** if I ranked my own plan #1, here is the evidence-based justification: <...>

## D. Dissent log (positions I still hold against the majority)

| Topic | My position | Majority position | Evidence | What would change my mind |
| :--- | :--- | :--- | :--- | :--- |
| <...> | <...> | <...> | <...> | <...> |

## E. My revised plan
{{Attach the full revised plan using PLAN.template.md, with every ✅ Accept from section A incorporated and each change marked "(from L-xx)".}}

## F. Open claims against the leading plan

If another plan is leading (or likely to win), record any specific issue you still see in it, even if the plan is otherwise excellent. The chair may forward these, verbatim, to that plan's author in a **surgical challenge** (see `prompts/04-surgical-challenge.md`). Be concrete: one claim per row, each with an explanation and evidence.

| Target plan | Claim | Explanation (why it matters, what breaks) | Evidence (file:line, docs, test, measurement) | Severity (L/M/H) |
| :--- | :--- | :--- | :--- | :---: |
| Plan {{n}} | <...> | <...> | <...> | <...> |
