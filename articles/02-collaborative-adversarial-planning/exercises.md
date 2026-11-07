# Collaborative Adversarial Planning for AI, by Eri Santos: Exercises

> Companion exercises for the [article](README.md) and [talk](talk-outline.md). Exercises 1–2 cover the core skills (plan anatomy, ledger), 3–4 cover judgment (scoring, the human chair), 5–6 cover running CAP (guardrails, stopping and variations), and 7 covers the surgical challenge (enriching the winner).
> **Suggested use:** Exercise 2 works as the live in-talk activity (about 8 min). The rest are take-home or workshop material.
> All scenarios are fictional. Reference answers are at the end of each exercise. Try first, then compare.

---

## Exercise 1: Find what the plan is missing

An agent submitted this plan for *"Speed up the product search endpoint (p95 is 1.8 s)."*

```markdown
## Executive Summary
Add a Redis cache in front of search_products() with a 10-minute TTL.
## How
Decorate search_products() with @cache(ttl=600).
## Files Expected to Change
search/service.py
## Verification
p95 under 300 ms in staging.
```

**a)** List at least **six** of the 12 required sections that are missing.
**b)** Write the **Regression Risk Analysis** table this plan *should* have had. Assume `search_products()` is also called by the admin inventory screen and by a nightly export job.
**c)** Name one regression that the cache could cause, which the plan as written would never catch.

<details>
<summary><strong>Reference answer</strong></summary>

**a)** Missing: WHY (Purpose + Stakes), scope & non-goals, phased steps with per-phase test plans, files that must *not* change, **regression risk analysis**, open questions, alternatives considered, performance/security/cost, confidence & assumptions. (Verification exists but has no done criteria beyond latency.)

**b)**

| Changed unit | Callers / dependents (evidence) | Invariants | Existing tests | New tests | Risk |
| :--- | :--- | :--- | :--- | :--- | :---: |
| `search.service.search_products()` | `grep -rn "search_products("` → `api/search.py:31` (storefront), `admin/inventory.py:77` (admin), `jobs/nightly_export.py:19` (export) | Admin and export must see **real-time stock and prices**; the storefront may tolerate brief staleness | `test_search_basic` only | Cache-bypass tests for admin and export; a staleness test (price change visible within the agreed window); a cache-key test covering locale, currency, and filters | **High** |

Blast radius: admins making stock decisions on stale data; the export shipping stale prices to partners. Rollback: a feature flag on the cache decorator. Detection: compare export totals to the DB, and alert on cache hit ratio anomalies.

**c)** Stale data for the admin screen and the nightly export (10-minute-old stock and prices). Or a cache key that omits locale or currency, so EUR shoppers see USD results.
</details>

---

## Exercise 2: Fill in the cross-review ledger

You authored **Plan 1** for *"Add rate limiting to the public API."* Two peer plans (anonymized) contain these ideas:

| # | Source | Idea |
| :---: | :--- | :--- |
| 1 | Plan 2 | Use a token bucket per API key, stored in Redis |
| 2 | Plan 2 | Rate-limit the internal health-check endpoint too |
| 3 | Plan 3 | Return `429` with a `Retry-After` header |
| 4 | Plan 3 | Exempt the three largest enterprise customers by hard-coding their keys |
| 5 | Plan 3 | What limits should free vs. paid tiers have? |
| 6 | Plan 2 | Rewrite the API gateway in a different language for performance |

Your plan used a fixed-window counter in process memory (the API runs on 6 replicas). The WHY says: *"Protect the API from abuse without hurting paying customers. Ship within one sprint."*

For each idea, give a **verdict** (✅ / ❌ / ❓), a **rationale**, and the **evidence** you'd cite or look for. Then **rank** Plans 1–3.

<details>
<summary><strong>Reference answer</strong></summary>

| # | Verdict | Rationale | Evidence |
| :---: | :---: | :--- | :--- |
| 1 | ✅ Accept | An in-process counter on 6 replicas allows 6× the limit; a shared store fixes it | Deployment config shows `replicas: 6`; the counter lives in `ratelimit/memory.py` |
| 2 | ❌ Reject | Health checks come from the load balancer; limiting them risks false outages | LB config: health probe every 5 s from internal IPs |
| 3 | ✅ Accept | Standard, client-friendly behavior; helps SDKs back off | RFC 6585 (`429`) and RFC 9110 (`Retry-After`) |
| 4 | ❌ Reject (but extract the need) | Hard-coding keys is brittle and unauditable; the real need is per-tier limits | The WHY says "without hurting paying customers", so a tier-based config is the better fix |
| 5 | ❓ Needs info → **human** | Business decision, not a technical one | — |
| 6 | ❌ Reject | Out of scope for a one-sprint WHY; huge regression surface | WHY: "Ship within one sprint" |

**A reasonable ranking:** Plan 3 > Plan 2 > Plan 1. Plan 1 (yours) has a correctness bug across replicas, so ranking it last is honest. Plan 3 wins on client behavior and on surfacing the tier question, despite its hard-coding idea. Plan 2's shared store is essential, but the gateway rewrite and health-check limiting hurt it.
**Self-vote check:** you did *not* rank your own plan first. If you had, you'd need evidence, and here there isn't any.
</details>

---

## Exercise 3: Score with the rubric, and spot the bias

Three reviewers scored two plans (weighted totals, 1–5):

| Reviewer | Score for Plan A | Score for Plan B | Reviewer authored |
| :--- | :---: | :---: | :---: |
| R1 | **4.8** | 3.1 | Plan A |
| R2 | 3.6 | **4.2** | Plan B |
| R3 | 3.4 | 4.1 | neither |

**a)** Compute each plan's mean score with and without self-scores.
**b)** Which bias might be at play, and what does the research say?
**c)** Which CAP guardrails reduce it?

<details>
<summary><strong>Reference answer</strong></summary>

**a)** With self-scores: A = (4.8 + 3.6 + 3.4) / 3 = **3.93**; B = (3.1 + 4.2 + 4.1) / 3 = **3.80**, so A "wins". Without self-scores: A = (3.6 + 3.4) / 2 = **3.50**; B = (3.1 + 4.1) / 2 = **3.60**, so **B wins**.

**b)** **Self-preference bias**: LLM judges score their own outputs higher even when humans rate them equal, and they can recognize their own text (Panickssery et al., 2024). R1's 4.8 for its own plan is the outlier.

**c)** Anonymize plans and strip stylistic tells; require an evidence-based justification for self-votes; aggregate across **multiple** reviewers (and report with and without self-scores); use a synthesizer that didn't author the top plan; the human chair reviews outliers.
</details>

---

## Exercise 4: Rubber stamp or chair?

For each behavior, label it **R** (rubber stamp) or **C** (chair), and say why.

1. Reads the executive summary and clicks *Proceed* because "all three agents agreed".
2. Answers the two ❓ questions about the refund policy before the next round.
3. Notices the dissent log says one agent still believes the migration isn't reversible, and asks for a rollback test.
4. Approves a plan whose regression section says "Low risk" with no callers listed.
5. Raises the weight of "regression safety" in the rubric because the change touches billing.
6. Stops after round 2 because the rankings are stable and the remaining questions aren't blocking.
7. Lets the agents run a 6th round "just to be safe".

<details>
<summary><strong>Reference answer</strong></summary>

| # | Label | Why |
| :---: | :---: | :--- |
| 1 | **R** | Consensus isn't correctness; agents can converge on a shared blind spot |
| 2 | **C** | Answering ❓ items is the chair's most valuable contribution |
| 3 | **C** | Reading the dissent log and acting on minority risk |
| 4 | **R** | A §7 with no evidence is a hope, not an analysis; the plan should be rejected |
| 5 | **C** | The chair owns the WHY and the rubric weights |
| 6 | **C** | Calling convergence using the stopping rule |
| 7 | **R** | Extra rounds cost tokens and can degrade answers; it's a way of avoiding the decision |
</details>

---

## Exercise 5: Diagnose the failing CAP session

A team ran CAP and got a bad plan. Their transcript summary:

- All three planners were the **same model at the same settings**.
- Round 0 plans were shared **as they were being written**.
- Plans were labeled "Gemini's plan", "Claude's plan", and so on.
- Plans were always presented in the **same order**.
- In round 2, Reviewer 3 abandoned a correct concern ("this breaks the CSV export") because "the other two plans don't mention it".
- They ran **7 rounds**.

Identify each failure mode and the guardrail that would have prevented it.

<details>
<summary><strong>Reference answer</strong></summary>

| Observation | Failure mode | Guardrail |
| :--- | :--- | :--- |
| Same model, same settings | Clone panel / shared blind spots | Vary effort and model families (effort ladder, cross-family panel) |
| Plans shared while being written | Anchoring / groupthink | Strict round 0 independence |
| Named plans | Self-preference bias | Anonymize as Plan 1..N; strip tells |
| Same order every time | Position bias | Shuffle the order per reviewer |
| Reviewer 3 dropped a correct concern | Sycophancy / conformity (correct → incorrect flips) | "Change only for evidence"; keep the concern in the **dissent log**; the chair reads it |
| 7 rounds | Endless debate, cost, possible degradation | Convergence rule + a round cap (3) + the chair's stop |
</details>

---

## Exercise 6: Choose the variation and the stopping rule

For each situation, choose a **variation** (A tournament, B author + red team, C hybrid, D effort ladder, E cross-family panel, or *skip CAP*) and a **stopping rule**.

1. A production regression: the nightly ETL job double-counts refunds since yesterday's deploy.
2. Designing the data model for a new multi-tenant feature.
3. Renaming a local variable in one function.
4. Migrating authentication from session cookies to OAuth across 4 services.
5. You have a small budget and want to know whether "high effort" is worth it on your codebase.

<details>
<summary><strong>Reference answer</strong></summary>

| # | Variation | Stopping rule | Why |
| :---: | :--- | :--- | :--- |
| 1 | **B** (author + 2 red-teamers) | 1–2 rounds; stop when the regression analysis covers every refund code path and the rollback is tested | Time-boxed and focused; red-teamers hunt for other callers and data invariants |
| 2 | **A** (tournament) + **E** | Up to 3 rounds; stable #1 + no new accepts + tenancy questions answered | Ambiguous, high-impact design; diversity matters |
| 3 | **Skip CAP** | — | Trivial, local, easily reversible |
| 4 | **C** (hybrid) | A tournament for round 0, then red-team the winner for 2 rounds; the chair signs off on per-service rollback | Large, cross-service, risky; needs exploration *and* scrutiny |
| 5 | **D** (effort ladder) | 1 round; compare what the low-effort plan missed | Cheap way to learn where extra reasoning pays off |
</details>

---

## Exercise 7: Run a surgical challenge

After two rounds of a session on *"Migrate user avatars from local disk to object storage"*, **Plan 2 is the clear winner** (ranked first by all four reviewers). Its approach: a background job copies files to object storage using the (fictional) `fastsync` library, then flips a feature flag to serve from storage. The other reviewers still list these open claims against Plan 2:

| ID | Claim (with explanation) | Evidence offered |
| :---: | :--- | :--- |
| C1 | "`fastsync` skips files whose names contain non-ASCII characters (it logs a warning and continues), so users with names like `José` will silently lose their avatar after the flag flips." | `fastsync` changelog v3.2: "non-ASCII keys are skipped" |
| C2 | "The copy job should run in a different programming language for speed." | None |
| C3 | "The plan has no rollback if the storage bucket's permissions are wrong at flip time." | Plan 2 §7 lists no rollback step for the flag flip |
| C4 | "Object storage will be slower than local disk for avatars." | None. The plan already puts a CDN in front of storage (§4) |

**a)** **Triage:** which claims do you forward to the winner, and which do you drop? Why?
**b)** Write the **claim packet** entry for C1 exactly as you'd send it.
**c)** The winner returns three responses. Mark each one **valid** or **invalid** under the response contract, and explain why:
   1. C1: *"Concede. Verified: reproduced with a file named `josé.png`; `fastsync` skipped it with a warning. Delta: (C1) pre-normalize keys to URL-encoded UTF-8 and add a post-copy count check (source count == destination count) that blocks the flag flip."*
   2. C3: *"Concede. You're right, rollback matters. Delta: (C3) add a rollback plan, and also switch the copy job to a queue-based architecture and rename the flag."*
   3. C4: *"Refute: the CDN in §4 serves avatars from the edge; measured p95 for the existing CDN-backed images is 38 ms, versus 55 ms from local disk today."*
**d)** What is the outcome called, and why is it better than simply crowning Plan 2?

<details>
<summary><strong>Reference answer</strong></summary>

**a)** **Forward C1** (evidence-backed, touches §7 with silent data loss) and **C3** (evidence-backed: a missing rollback is a §7 gap). **C4**: forward it optionally, because it touches performance; even though it looks weak, a quick evidence-based refutation settles it on the record. **Drop C2** (no evidence, out of scope for the WHY).

**b)** *"S-1: Another reviewer claims: '`fastsync` skips files whose names contain non-ASCII characters (it logs a warning and continues), so users with names like `José` will silently lose their avatar after the flag flips.' Evidence offered: `fastsync` changelog v3.2, 'non-ASCII keys are skipped'. Respond with: concede and fix (with verification and an exact delta), refute with evidence, or needs info. Change nothing else."*

**c)**
1. **Valid.** It was verified (reproduced), the delta is tied to C1, and it adds a guard (the count check blocks the flip).
2. **Invalid: it breaks the scope lock.** Adding a rollback plan is right, but switching to a queue-based architecture and renaming the flag aren't required by C3. Ask for a scope-locked delta.
3. **Valid.** A refutation with concrete evidence (the CDN in §4, measured p95 numbers). The claimant may get one counter-reply, then the chair decides.

**d)** The **enriched best plan**. It keeps the winner's coherent design while fixing a silent data-loss bug (C1) and a missing rollback (C3), each checked by the agent that knows the design best, and it settles a concern (C4) with evidence. Crowning Plan 2 as-is would have shipped both defects. A full extra round would have cost N agents' worth of tokens and re-opened settled decisions.
</details>

---

## Stretch Challenge (optional): Run CAP for real

1. Run the dry run: `uv run articles/02-collaborative-adversarial-planning/scripts/cap_orchestrator.py --dry-run --surgical`, and inspect `round_1_ledgers.json`, `claim_resolution.md`, and `final_plan.md`.
2. Pick a real, non-trivial change in a sandbox repo. Run three planners (different models or effort levels), either in your harness (e.g. Antigravity Planning mode in parallel conversations) or with `--backend gemini --interactive`.
3. Compare the final synthesized plan with the best round 0 plan. What did cross-review add? What did the low-effort planner miss? Which ❓ questions could only you answer?
