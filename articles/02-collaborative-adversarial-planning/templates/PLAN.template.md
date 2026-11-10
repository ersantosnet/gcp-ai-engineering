<!--
  Collaborative Adversarial Planning (CAP), by Eri Santos: PLAN template (the "plan contract")
  Every plan in every CAP round MUST contain all 12 sections, so plans are comparable and scoring is fair.
  Guide: ../README.md#3-the-plan-anatomy-the-plan-contract
-->

# Plan: {{short title}}

> **Plan ID:** {{assigned by the facilitator, e.g. Plan 2 (anonymized)}} · **Round:** <0 | 1 | 2 | …> · **Confidence:** {{low | medium | high}}

## 1. Executive Summary
<3–5 sentences: the problem, the proposed approach, the biggest risk, and the expected outcome. The chair should be able to judge the plan from this section alone.>

## 2. WHY (Purpose + Stakes & End State)
- **Purpose:** {{what we're building/fixing, for whom, so that what outcome}}
- **Stakes & End State:** {{compliance, scale, lifespan, data sensitivity, trade-off priorities, non-goals; each with its *because*}}

## 3. What: Scope & Non-Goals
- **In scope:** <...>
- **Out of scope / non-goals:** <...>, because <...>

## 4. How: Approach & Design Rationale
{{Architecture, data flow, key decisions and why. Diagrams welcome.}}

## 5. Phased Steps (each with its own test plan)
### Phase 1: {{name}}
- Changes: <...>
- **Phase 1 Test Plan:** {{exact commands / assertions that must pass before Phase 2}}
### Phase 2: {{name}}
- Changes: <...>
- **Phase 2 Test Plan:** <...>

## 6. Files Expected to Change (and files that must NOT change)
| File | Action (Create / Modify / Delete) | Why |
| :--- | :--- | :--- |
| {{path}} | {{action}} | {{reason}} |

**Must not change:** {{paths / public interfaces / schemas that are off-limits}}, because <...>

## 7. Regression Risk Analysis
| Changed unit | Callers / dependents (with evidence) | Invariants that must hold | Existing tests guarding it | New tests to add | Risk (L/M/H) |
| :--- | :--- | :--- | :--- | :--- | :---: |
| {{function / module / schema}} | {{e.g. `grep -rn apply_discount` → 3 call sites: a.py:42, b.py:17, c.py:88}} | {{e.g. totals never negative; rounding = banker's}} | {{test names}} | {{contract tests / regression tests}} | {{H}} |

- **Blast radius:** {{which users, services, jobs, or data are affected if this goes wrong}}
- **Rollback plan:** {{exact steps to revert safely; feature flag? migration down-path?}}
- **Detection:** {{how we'd notice a regression: tests, alerts, dashboards}}

## 8. Open Questions
| # | Question | For (human / specific plan) | Blocking? | Default if unanswered |
| :---: | :--- | :--- | :---: | :--- |
| Q1 | <...> | {{human}} | {{yes/no}} | <...> |

## 9. Alternatives Considered
| Alternative | Pros | Cons | Why not chosen |
| :--- | :--- | :--- | :--- |
| <...> | <...> | <...> | <...> |

## 10. Performance, Security & Cost Concerns
{{Complexity, latency, memory, data exposure, secrets, permissions, token/compute cost.}}

## 11. Verification & Done Criteria
- [ ] {{objective, checkable criterion}}
- [ ] All phase test plans pass; the full test suite passes; no files outside §6 changed.

## 12. Confidence & Assumptions
- **Confidence:** {{low | medium | high}}, because <...>
- **Assumptions I'm making (please challenge):** <...>
