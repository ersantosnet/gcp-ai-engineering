# Collaborative Adversarial Planning for AI, by Eri Santos: Talk Outline (30 min)

> **Run of show:** 25 min content + 5 min Q&A (17 slides). Optional +15 min extension at the end.
> **Companion article:** [README.md](README.md) · **Exercises:** [exercises.md](exercises.md)
>
> **Format convention (Google Slides-ready):** slides are separated by `---`. Each slide has a `#` title (slide title), at most 4 bullets (slide body), a `Visual:` line (what to place on the slide), and a `> **Speaker notes:**` block (paste into the speaker notes).

| # | Segment | Min | Slides | Article § |
| :---: | :--- | :---: | :---: | :---: |
| 1 | Hook: the fix that broke checkout | 3 | 1–2 | 1 |
| 2 | Why the review is the product + the plan anatomy | 4 | 3–4 | 2–3 |
| 3 | The rubber-stamp problem: the human as chair | 3 | 5–6 | 4 |
| 4 | Why one agent isn't enough | 2 | 7 | 5 |
| 5 | The CAP protocol: rounds, ledger, rubric, convergence, surgical challenge | 7 | 8–11 | 6–7 |
| 6 | Guardrails + economics | 2 | 12–13 | 8–9 |
| 7 | Tooling: best-of-N vs. CAP, CAP in Antigravity, DIY | 2 | 14 | 10 |
| 8 | Worked example + call to action | 2 | 15–16 | 11–13 |
| 9 | Q&A | 5 | 17 | — |
| | **Total** | **30** | **17** | |

---

# Collaborative Adversarial Planning for AI

- Compete on the plan. Collaborate on the fix.
- Eri Santos

Visual: assets/cap-protocol.png (title slide)

> **Speaker notes:** (0:00–0:30) "Raise your hand if an AI agent has ever fixed one thing for you and quietly broken another." Pause. "Today: why that happens, why reviewing harder doesn't fix it, and a technique that does."

---

# The fix that broke checkout

- Agent fixes a BRL rounding bug: all tests pass, clean diff, merged
- Invoicing and the tax report also called the same helper
- Locally correct, systemically wrong
- METR: ~half of test-passing agent PRs wouldn't be merged by maintainers

Visual: Timeline: bug report → agent fix → merge → reconciliation failure (3 days later)

> **Speaker notes:** (0:30–3:00) Tell the story from article §1 (illustrative composite). Emphasize that nobody asked "who else calls this function?". Cite METR: roughly half of test-passing SWE-bench Verified PRs from mid-2024 to late-2025 agents would not be merged by maintainers. "Passing tests isn't the same as being correct for the system." Transition: "The cheapest place to catch this is before the code exists."

---

# Why the review is the product

- A plan is the cheapest artifact to change
- Antigravity `/plan`: skipping it "may lead to … regressions"
- Plan modes exist: Antigravity Planning mode, Claude Code plan mode
- The value isn't having a plan; it's having a **challenged** plan

Visual: Cost curve: edit a plan (seconds) vs. unwind a merged regression (days)

> **Speaker notes:** (3:00–4:30) Quote Antigravity's /plan doc: "Writing code before clarifying edge cases may lead to wasted effort, unnecessary diffs, or regressions." Make the habit explicit: no non-trivial change without a reviewed plan, where non-trivial means shared code, boundaries, data, or hard to undo.

---

# The plan contract: 12 sections

- Exec summary · WHY · scope · how · phased steps with tests
- Files to change (and **not** change) · **regression risk analysis**
- Open questions · alternatives · perf/security/cost · done criteria · confidence
- No caller list + no test names = not a regression analysis

Visual: The §7 regression table for `round_currency()` (3 callers, invariants, missing tests)

> **Speaker notes:** (4:30–7:00) Don't read all 12; point at §7. Show how the table (callers via grep, invariants, guarding tests, new tests, rollback) makes the right fix obvious: a BRL strategy at the checkout boundary, with the shared helper untouched. "If the regression section has no file paths, it's a hope, not an analysis."

---

# The rubber-stamp problem

- If the human approves whatever the agent says, the human adds nothing
- Automation bias: omission and commission errors, experts included
- Parasuraman & Manzey: it "cannot be prevented by training or instructions"
- Fix the **structure** of the review, not the reviewer's willpower

Visual: Quote card: Parasuraman & Manzey (2010)

> **Speaker notes:** (7:00–8:30) This isn't a moral failing; it's human factors. Bainbridge's Ironies of Automation: we're left with the hardest tasks and less practice at them. With AI, our leftover task is judgment. "Please review carefully" doesn't work, according to the research. So we change the structure.

---

# Be the chair, not the rubber stamp

- Own the WHY and the rubric weights
- Answer the questions only a human can answer
- Read the dissent log
- Explicitly sign off on the regression risk section

Visual: Two-column table: "Instead of…" vs. "The human chair…" (article §4.2)

> **Speaker notes:** (8:30–10:00) Our value, for now: making the AI reach the goal faster (fewer wrong turns), cheaper (fewer fix-break-fix tokens), and safer (fewer regressions). CAP is built to put exactly these decisions in front of the human.

---

# Why one agent isn't enough

- Self-reflection gets stuck: Degeneration-of-Thought
- No intrinsic self-correction without external feedback
- Du et al.: voting 69.0% vs. **debate 81.8%** (arithmetic)
- Exchanging reasoning beats picking

Visual: Bar chart: single 67.0 / reflection 72.1 / majority vote 69.0 / debate 81.8

> **Speaker notes:** (10:00–12:00) Key point: majority voting (picking among independent answers) barely beat a single agent. Debate (reading and responding to each other's reasoning) jumped. That's the difference between best-of-N and CAP. Caveat: these are reasoning benchmarks, not software plans; the mechanism transfers, the numbers don't.

---

# CAP: the protocol

- Round 0: N planners, **independent**, diverse models and effort
- Anonymize (Plan 1..N) and **shuffle per reviewer**
- Cross-review: ledger, scores, ranking, revised plan, dissent
- Iterate → converge or the chair stops → synthesize → chair gate

Visual: assets/cap-protocol.png

> **Speaker notes:** (12:00–14:00) Walk the diagram left to right. Adversarial = hunt for flaws in others' plans. Collaborative = the goal is the best plan, so adopt good ideas openly. Planners are read-only. Effort ladder: low/medium/high/max, e.g. Gemini thinking levels or Antigravity's thinking selector.

---

# The ledger: accept · reject · needs info

- ✅ Accept: incorporate (with rationale + evidence)
- ❌ Reject: explain why (with evidence)
- ❓ Needs info: an exact question for **the human** or a **specific plan**
- Score and rank every plan, including your own; justify self-votes

Visual: Ledger excerpt from article §11.2 (DLQ accepted, schema change rejected, max-delay question)

> **Speaker notes:** (14:00–16:00) The ❓ column is gold: a prioritized list of exactly the questions only the human can answer. Evidence means file:line, command output, or test names; "Plan 2 says so" is not evidence. Rubric: WHY alignment, correctness, regression safety (heaviest), completeness, testability, simplicity, cost, reversibility.

---

# When to stop, and variations

- Stop: same #1 twice + no new accepts + no blocking ❓, or the chair says stop, or the cap (3)
- Delphi method: rounds, anonymity, stop on stability; keep minority views
- Variations: tournament · author + red team · hybrid · effort ladder · cross-family
- Same core: adversarial critique, collaborative outcome

Visual: Variations table (article §7)

> **Speaker notes:** (16:00–17:00) The Delphi method has done this with human experts since the RAND days: anonymous rounds, facilitator feedback, stop on consensus or stability, and value valid minority views. Variation B (author + red team) is the cheap default for regression fixes; A (tournament) for features and architecture.

---

# Clear winner? Challenge it surgically

- Consensus on the winner ≠ consensus on every detail of the winner
- Forward **only** the open claims against it (verbatim + explanation + evidence)
- Winner: concede and fix (verified) · refute with evidence · ask; scope lock
- Best plan of N → **enriched best plan**

Visual: The surgical-challenge flow (article §6, Step 6) + claim resolution table from §11.3

> **Speaker notes:** (17:00–19:00) Tell the real story (anonymized): one plan was clearly winning, but another agent said a library in it would introduce a bug, and explained why. Instead of crowning the winner or running another full round, I sent only that claim and its explanation to the winner. It verified the claim, conceded, and changed approach. In the article's example, `retrykit`'s default retries every exception, which would stall partitions on the first malformed event. Rules: the chair triages, the winner must verify before conceding, refutations need evidence, the claimant gets one counter-reply, and the scope lock means nothing else changes. "When a winner emerges, don't stop listening to the losers; their best objections are the cheapest bug reports you'll ever get."

---

# Guardrails: debate can go wrong

- Agents flip from correct to wrong to agree with peers
- Judges favor their own text and the first option shown
- Fixes: independence, anonymize, shuffle, rubric, evidence-only changes
- Dissent log + round cap + human chair

Visual: Guardrail table (failure mode → evidence → guardrail), article §8

> **Speaker notes:** (19:00–20:00) Be candid: a 2025 study found debate can decrease accuracy over time as models favor agreement over challenging flawed reasoning. Self-preference (Panickssery) and position bias (Zheng/MT-Bench) are real. Every guardrail maps to one of these. Planners are read-only.

---

# Economics: when CAP pays off

- Costs about N × rounds planning tokens (~10× a single plan)
- Prevents fix-break-fix loops, debugging hours, incidents
- Use for shared code, boundaries, data or money paths, ambiguity, hard-to-undo changes
- Skip for typos, local renames, throwaway prototypes

Visual: Two-column "use CAP / skip CAP" table

> **Speaker notes:** (20:00–21:00) Cheaper CAP: when a leader emerges early, stop the full rounds and run a surgical challenge instead (K claims to one agent). author + 2 reviewers, an effort ladder on one model, or 1 round. "The goal is not more agents; it's fewer wrong turns."

---

# Tooling: best-of-N picks, CAP merges

- Best-of-N (e.g. Cursor `/best-of-n`) = a great round 0
- Antigravity: `/plan` or Planning mode, model + thinking level, parallel subagents in worktrees
- Comment on the Implementation Plan; review policy = Request review → **Proceed**
- DIY: three prompts + `cap_orchestrator.py` (dry-run needs no key)

Visual: "CAP in Antigravity" mapping table (article §10.2) + terminal screenshot of the dry run

> **Speaker notes:** (21:00–23:00) The table: candidates learn from each other, ledger, human questions, iteration, synthesis. Best-of-N has none of these. Antigravity recipe: N planning conversations with different models and thinking levels; paste anonymized plans with the cross-reviewer prompt; answer ❓ with inline comments; keep Request review so nothing runs before Proceed. /teamwork applies the same independent-verification idea to execution.

---

# Worked example: idempotent retries

- Low-effort plan: retry decorator, no idempotency → duplicate events
- High-effort plans: outbox + idempotency key; DLQ; caught a breaking schema change
- One ❓: "max delay before DLQ?" → chair: 5 minutes
- Converged in round 2; a surgical challenge then fixed a library bug in the winner

Visual: Round 0 table + round 1 ledger + aggregate ranking (article §11.2)

> **Speaker notes:** (23:00–24:00) Illustrative. The human wrote zero plans. What the effort ladder taught us: the cheap plan would have shipped duplicate billing events. The chair's contribution: the WHY, two answers, reading the dissent, signing off on §7. Judgment, not approval.

---

# Your call to action

- Make it a habit: no non-trivial change without a reviewed 12-section plan
- Next risky change: run 3 planners + 1 cross-review round
- Demand evidence; answer the ❓; read the dissent; approve §7
- **Don't be the rubber stamp. Be the chair.**

Visual: The CAP checklist (article §13) + links to templates and prompts

> **Speaker notes:** (24:00–25:00) Close: "AI agents made writing code cheap. They didn't make being wrong cheap. The cheapest place to be wrong is a plan, and the best way to find out is to have someone who thinks differently try to prove it. CAP gives you several of those someones, and hands you the decisions that matter."

---

# Q&A

- Templates: `articles/02-collaborative-adversarial-planning/templates/`
- Orchestrator: `scripts/cap_orchestrator.py --dry-run`

Visual: assets/cap-protocol.png + repo link / QR code

> **Speaker notes:** (25:00–30:00) Likely questions:
> - *"Isn't this just expensive best-of-N?"* No: best-of-N selects; CAP has agents read each other's reasoning, adopt ideas, and iterate. Du et al.: voting 69.0% vs. debate 81.8%.
> - *"Won't the agents just agree with each other?"* They can (that's documented), hence independence, anonymization, evidence-only changes, the dissent log, and the round cap.
> - *"How many agents and rounds?"* 3–5 planners, 1–3 rounds; stop on stability.
> - *"Does convergence mean it's right?"* No. Agents can share a blind spot, which is why the chair reads the dissent and approves §7.
> - *"What if one plan clearly wins but others still object?"* Run a surgical challenge: forward only those claims to the winner, and require verified concessions or evidence-backed refutations.

---

## Optional +15 min extension

| Min | Activity | Source |
| :---: | :--- | :--- |
| 8 | **Live exercise:** fill in a ledger for two short plans (accept / reject / needs info + evidence), then score and rank them | [exercises.md, Exercise 2](exercises.md#exercise-2-fill-in-the-cross-review-ledger) |
| 5 | **Live demo:** `uv run scripts/cap_orchestrator.py --dry-run`, then walk through `round_1_ledgers.json` and `final_plan.md` | Article §10.4 |
| 2 | Wrap-up | — |
