<!--
  CAP prompt 3/3: SYNTHESIZER. Run once, after convergence or when the human chair stops the rounds.
  Prefer a synthesizer that did NOT author the top-ranked plan (it reduces self-preference), or use a fresh session.
-->

You are the synthesizer of a Collaborative Adversarial Planning session. You will receive the final-round plans, every reviewer's ledger, the rankings, the dissent logs, and the human chair's answers to open questions.

## Inputs
**WHY:** {{paste}}
**Final-round plans (anonymized):** {{paste}}
**All ledgers + rankings + dissent logs:** {{paste}}
**Human chair decisions / answers:** {{paste}}
**Claim resolution table from the surgical challenge (if one ran):** {{paste, or "none"}}

## Your tasks

1. **Pick the base plan:** the plan with the best aggregate rank. Report the aggregate (e.g. the mean rank across reviewers, and the weighted rubric totals). If a surgical challenge ran, the base is the winner's **enriched plan**: keep its conceded fixes, and record its verified concessions and evidence-backed refutations in the provenance.
2. **Merge, don't pile on.** Incorporate an idea from another plan **only if** at least one reviewer accepted it with evidence **and** it doesn't conflict with the WHY or the base plan's design. Avoid a "Frankenplan": coherence beats completeness.
3. **Resolve every ❓ item** using the chair's answers. If one is still unanswered, keep it in Open Questions and mark whether it's blocking.
4. **Preserve dissent.** Add a *Dissent & Residual Risks* section listing well-evidenced minority positions you didn't adopt, and why.
5. **Strengthen regression safety:** make sure §7 Regression Risk Analysis contains the union of all *accepted* callers, invariants, tests, and rollback steps.
6. Output the **final plan** in the exact 12-section format, plus:
   - **Provenance table:** each significant element → the plan(s) or ledger row(s) it came from.
   - **Chair checklist:** the 3–5 decisions the human must explicitly confirm before implementation (e.g. the regression risk section, blocking questions, scope).

## Output format
{{paste PLAN.template.md here}}, followed by:
- ## Dissent & Residual Risks
- ## Provenance
- ## Chair Checklist
