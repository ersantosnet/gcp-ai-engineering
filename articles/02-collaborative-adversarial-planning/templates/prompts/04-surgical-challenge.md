<!--
  CAP prompt 4/4: SURGICAL CHALLENGE (enrich the winner).
  Use when a clear winner has emerged, but other agents still raise specific claims against it.
  Facilitator (human chair) checklist BEFORE sending:
    [ ] A clear leader exists (top-ranked by most reviewers; stable across rounds)
    [ ] Open claims were collected from rejected/unaddressed ledger rows, dissent logs, and
        each ledger's section F ("Open claims against the leading plan")
    [ ] TRIAGE done: forward evidence-backed, in-scope claims (default: anything touching section 7,
        Regression Risk Analysis); drop noise and out-of-WHY items
    [ ] Each claim is copied VERBATIM with its explanation and evidence
    [ ] Claim sources are ANONYMIZED ("another reviewer claims...")
    [ ] Claim IDs assigned (S-1, S-2, ...)
-->

You authored the plan that the review panel ranked **first**. Congratulations: it's the leading plan. Before it's finalized, other reviewers have raised the specific claims below. **You are being challenged only on these items.** Everything else in your plan has been accepted and must not change.

## Context
**WHY:** {{paste}}
**Your current plan (the leading plan):** {{paste}}

## Claim packet
| Claim ID | Claim (verbatim) | Explanation (verbatim) | Evidence offered |
| :---: | :--- | :--- | :--- |
| S-1 | <...> | <...> | <...> |
| S-2 | <...> | <...> | <...> |

## Rules

1. **Verify first.** For every claim, check it yourself before responding: read the relevant source code, library source or docs, configuration, or tests, reproduce the behavior, or sketch a failing test. Run only read-only, side-effect-free commands.
2. **Respond to every claim with exactly one verdict:**
   - ✅ **Concede and fix**: the claim is correct. State **how you verified it** and the **exact plan delta** that fixes it.
   - ❌ **Refute with evidence**: the claim doesn't apply. Give concrete evidence (file:line, docs, measurements, tests). "I disagree" is not evidence.
   - ❓ **Needs info**: you can't decide without the human. Ask one precise question.
3. **Do not concede without verification.** Agreeing just because a peer said so is not allowed; an unverified concession is invalid. Equally, do not defend your plan just because it's yours.
4. **Scope lock.** Change **only** what your conceded claims require. Every change must be listed in the plan delta with the claim ID it addresses. Do not "improve" anything else.
5. Keep the 12-section plan structure. Update §7 Regression Risk Analysis with any new invariants, tests, or rollback steps your fixes introduce.

## Output format

### A. Claim resolution table
| Claim ID | Verdict | How I verified / my evidence | Plan delta (or "none") |
| :---: | :---: | :--- | :--- |
| S-1 | | | |
| S-2 | | | |

### B. Plan delta
- (S-x) {{section}} : {{exact change}}

### C. Questions for the human chair (if any)
- (S-x) {{question}}

### D. Enriched plan
{{the full plan in the 12-section format, with only the scope-locked changes applied, each marked "(from S-x)"}}
