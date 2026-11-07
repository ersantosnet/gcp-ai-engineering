# Collaborative Adversarial Planning for AI, by Eri Santos

### Make your AI agents compete on the plan, collaborate on the fix, and stop breaking one thing while fixing another

![Collaborative Adversarial Planning (CAP): independent plans, anonymized cross-review with an accept / reject / needs-info ledger, scoring and ranking, iteration to convergence, synthesis, and a human chair gate](assets/cap-protocol.png)

> **TL;DR.** AI coding agents are fast, but speed in the wrong direction is expensive. In large, complex codebases they often fix one thing while quietly breaking another. The cheapest place to catch that is **the plan, before any code exists**. But a plan only creates value if someone actually challenges it. A human who rubber-stamps whatever the agent proposes adds nothing. **Collaborative Adversarial Planning (CAP)** gets several AI agents (different models, different reasoning effort) to plan the same work **independently**. Then each agent critiques the others' **anonymized** plans: it classifies everything it learns as ✅ accept, ❌ reject, or ❓ needs info (each with a rationale and evidence), and it scores and ranks every plan. This repeats until they converge or the human calls it. And when one plan clearly wins but its peers are still flagging specific issues, the chair runs a **surgical challenge**: only those claims go back to the winner, turning *the best plan of N* into an **enriched best plan**. The human's role moves from *approver* to **chair of the review board**. The result: outcomes that are **faster** (fewer wrong turns), **cheaper** (fewer fix-and-retry tokens), and **safer** (regressions caught on paper).

**Reading time:** ~30 minutes.
**Companion materials:** [30-minute talk outline](talk-outline.md) · [Exercises](exercises.md) · [Plan template](templates/PLAN.template.md) · [Ledger + rubric template](templates/LEDGER.template.md) · [Prompts](templates/prompts/) · [DIY orchestrator](scripts/cap_orchestrator.py)
**Prequel:** [The Golden Circle for AI](../01-golden-circle-for-ai/README.md). The plan's WHY is what CAP scores against.

---

## Table of Contents

0. [Learning Objectives](#0-learning-objectives)
1. [The Fix That Broke Checkout](#1-the-fix-that-broke-checkout)
2. [Why the Review Is the Product](#2-why-the-review-is-the-product)
3. [The Plan Anatomy: the "Plan Contract"](#3-the-plan-anatomy-the-plan-contract)
4. [The Rubber-Stamp Problem](#4-the-rubber-stamp-problem)
5. [Why One Agent Is Not Enough](#5-why-one-agent-is-not-enough)
6. [Collaborative Adversarial Planning: The Protocol](#6-collaborative-adversarial-planning-the-protocol)
7. [Variations](#7-variations)
8. [Guardrails Against Known Multi-Agent Failure Modes](#8-guardrails-against-known-multi-agent-failure-modes)
9. [Economics: When CAP Pays Off](#9-economics-when-cap-pays-off)
10. [Tooling: Harness Features vs. DIY](#10-tooling-harness-features-vs-diy)
11. [Worked Examples](#11-worked-examples)
12. [Anti-Patterns](#12-anti-patterns)
13. [The CAP Checklist](#13-the-cap-checklist)
14. [References](#14-references)

---

## 0. Learning Objectives

By the end of this article you will be able to:

1. **Explain** why plan review, rather than code review alone, is the highest-leverage control point when working with AI coding agents.
2. **Write and demand** a complete 12-section plan, including a real **regression risk analysis**.
3. **Explain** why a rubber-stamping human adds no value, and what the human's job should be instead.
4. **Run** a Collaborative Adversarial Planning session: independent plans, an anonymized cross-review ledger, rubric scoring, ranking, convergence, and synthesis.
5. **Run a surgical challenge**: when a clear winner emerges, challenge it only on the outstanding claims from the other agents, to get an enriched best plan.
6. **Apply guardrails** against known multi-agent failure modes: self-preference, position bias, sycophancy and conformity, and endless rounds.
7. **Choose** between harness features (best-of-N, plan modes, parallel subagents) and a DIY setup.

---

## 1. The Fix That Broke Checkout

> [!NOTE]
> **Illustrative scenario.** It's a composite of a very common pattern, not a specific incident.

A bug report comes in: *"Customers in Brazil see a 1-cent rounding error on discounted orders."* You hand it to a coding agent. Ten minutes later it's done: it changed `round_currency()` in `pricing/utils.py` to round half-up instead of half-even, added a unit test for the Brazil case, and every test passes. You skim the diff, it looks clean, and you merge.

Three days later:
- The **invoicing service** (another team's code, which also imports `round_currency()`) starts producing totals that don't match the payment processor's settlement files. Finance's reconciliation job fails.
- A **tax report** that relied on half-even rounding for regulatory consistency now drifts by a few cents per thousand orders.

The agent's fix was **locally correct and systemically wrong**. No test covered the other callers, because the tests lived in the other team's repo. Nobody asked the one question that would have caught it: *"Who else calls this function, and what do they assume?"*

This isn't a story about a bad model. It's the default failure mode of any fast contributor, human or AI, who optimizes for the ticket in front of them in a codebase too large to hold in their head. And there's evidence that it's widespread: METR found that **roughly half** of test-passing SWE-bench Verified PRs written by agents from mid-2024 to mid/late-2025 **would not be merged by the repository maintainers** [[8]](#ref8). Passing the tests is not the same as being correct for the system.

The question this article answers: **how do we catch that before the code exists, and make the human's review actually count?**

---

## 2. Why the Review Is the Product

A plan is the **cheapest artifact to change**. Editing a paragraph costs seconds and a few hundred tokens. Unwinding a merged regression costs incident time, rollbacks, re-implementation, re-review, and the trust of whoever got paged.

Modern harnesses already push in this direction:

- **Google Antigravity's `/plan`** documentation puts it bluntly: *"Writing code before clarifying edge cases may lead to wasted effort, unnecessary diffs, or regressions."* Its planning flow explores *"without side effects"*, asks targeted questions when requirements are underspecified, and produces a reviewable **Implementation Plan** artifact you can comment on before clicking **Proceed** [[12]](#ref12) [[13]](#ref13).
- **Claude Code's plan mode**: *"Claude reads files and proposes a plan but makes no edits until you approve."* [[19]](#ref19)

But a planning *mode* is only half the answer. **The value isn't in having a plan; it's in having a plan that was seriously challenged.** That raises two questions: what must a plan contain to be reviewable ([Section 3](#3-the-plan-anatomy-the-plan-contract)), and who does the challenging ([Sections 4–6](#4-the-rubber-stamp-problem))?

> **Make it a habit: no non-trivial change gets implemented without a reviewed plan.** "Non-trivial" means it touches shared code, crosses a module boundary, changes data or schemas, or would take more than a few minutes to undo.

---

## 3. The Plan Anatomy: the "Plan Contract"

A one-paragraph plan can't be reviewed; there's nothing to push against. Every plan should follow the same **12-section contract** (full template: [`templates/PLAN.template.md`](templates/PLAN.template.md)). A fixed structure also makes plans **comparable**, which CAP depends on.

| # | Section | What it forces | The failure it prevents |
| :---: | :--- | :--- | :--- |
| 1 | **Executive summary** | The chair can judge it in 60 seconds | Reviewing a wall of text, or not reviewing at all |
| 2 | **WHY** (Purpose + Stakes & End State) | Alignment with the real goal ([Article #1](../01-golden-circle-for-ai/README.md)) | A correct plan for the wrong goal |
| 3 | **What: scope & non-goals** | Explicit boundaries | Scope creep, surprise "improvements" |
| 4 | **How: approach & rationale** | Visible design trade-offs | Clever-but-fragile designs nobody questioned |
| 5 | **Phased steps, each with a test plan** | Verify before moving on | Big-bang changes that fail opaquely |
| 6 | **Files expected to change** (and files that must *not*) | A bounded blast radius | Silent edits to unrelated files |
| 7 | **Regression risk analysis** | Callers, invariants, guarding tests, new tests, rollback | **"Fixed one thing, broke another"** |
| 8 | **Open questions** | Assumptions surfaced, not acted on | Confident wrong guesses |
| 9 | **Alternatives considered** | Evidence of search, not tunnel vision | Local optima |
| 10 | **Performance, security & cost** | Non-functional risks on the table | Latency, leaks, and bills discovered in production |
| 11 | **Verification & done criteria** | An objective "done" | "Looks good to me" |
| 12 | **Confidence & assumptions** | How hard reviewers should push | False certainty |

### 3.1 The section that matters most: regression risk analysis

Section 7 is the direct countermeasure to the checkout story. A real regression risk analysis answers, **with evidence**:

| Changed unit | Callers / dependents (evidence) | Invariants that must hold | Existing tests guarding it | New tests | Risk |
| :--- | :--- | :--- | :--- | :--- | :---: |
| `pricing.utils.round_currency()` | `grep -rn "round_currency("` → `checkout/totals.py:88`, `invoicing/build.py:142`, `reports/tax.py:57` | Invoicing totals must match processor settlement (half-even); tax report uses half-even by regulation | `test_totals_brl` only. **Invoicing and tax have no coverage** | Contract test per caller; property test: totals unchanged for non-BRL currencies | **High** |

Plus three short statements:
- **Blast radius:** who and what is affected if this goes wrong.
- **Rollback plan:** exactly how to undo it (a revert, a feature flag, a migration down-path).
- **Detection:** how we'd notice a regression (tests, alerts, reconciliation jobs).

With that table in the plan, the right fix becomes obvious: add a **currency-specific rounding strategy** for BRL at the checkout boundary, and don't change the shared helper. The regression never happens.

> **Rule of thumb:** if a plan's regression section has no file paths, no caller list, and no test names, it isn't a regression analysis. It's a hope.

---

## 4. The Rubber-Stamp Problem

Here's the uncomfortable truth: **if the human approves whatever the agent proposes, the human adds no value.** The agent could have approved its own plan. All we've added is latency.

### 4.1 This is a known human-factors failure, not a personal one

- **Automation bias and complacency.** Parasuraman and Manzey's review of decades of research found that automation bias produces both **omission errors** (missing what the system didn't flag) and **commission errors** (following a flawed recommendation). Crucially, it *"occurs in both naive and expert participants, cannot be prevented by training or instructions, and can affect decision making in individuals as well as in teams."* [[9]](#ref9)
- **Ironies of Automation.** Bainbridge observed in 1983 that automating most of the work creates *"new, severe problems"* because the human is left with exactly the tasks that can't be automated, while getting less practice at them [[10]](#ref10). With AI agents, the human's leftover task is **judgment**, and judgment atrophies when all we do is click "approve".

Notice what the research says: **instructions and training alone don't fix automation bias.** "Please review carefully" doesn't work. What works is changing the *structure* of the review so that disagreement, evidence, and open questions are pushed in front of the human by design.

### 4.2 Where human value actually lives (at least for now)

We add value when we make the AI reach the goal **faster** (fewer wrong turns), **cheaper** (fewer tokens burned on fix-break-fix loops), and **safer** (fewer regressions and incidents). Concretely, the human's job is to:

| Instead of… | The human chair… |
| :--- | :--- |
| Reading the plan and clicking *approve* | **Decides what matters**: owns the WHY, the rubric weights, and the trade-offs |
| Trusting the plan's confidence | **Answers the ❓ needs-info questions** that only a human can answer (policy, priorities, business context) |
| Accepting the consensus | **Reads the dissent log**: the minority positions the agents didn't adopt |
| Skimming the diff later | **Explicitly signs off on the regression risk section** before implementation |
| Running more rounds forever | **Calls convergence**, deciding when the plan is solid enough to build |

CAP is designed to give the human exactly these decision points, and to make rubber-stamping visibly harder.

---

## 5. Why One Agent Is Not Enough

"Just ask the agent to review its own plan" is the obvious shortcut. The research says it's weak:

- **Self-reflection gets stuck.** Liang et al. identified **Degeneration-of-Thought**: *"once the LLM has established confidence in its solutions, it is unable to generate novel thoughts later through reflection even if its initial stance is incorrect."* [[2]](#ref2)
- **Intrinsic self-correction is unreliable.** Huang et al. found that LLMs *"struggle to self-correct their responses without external feedback, and at times, their performance even degrades after self-correction."* [[3]](#ref3)
- **Exchanging reasoning beats picking.** In Du et al.'s multi-agent debate experiments (3 agents, 2 rounds), arithmetic accuracy went from **67.0%** (single agent) and **72.1%** (single agent with reflection) to **69.0%** for *majority voting* and **81.8%** for *debate* [[1]](#ref1). Note the gap between **voting** (picking among independent answers) and **debate** (agents reading and responding to each other's reasoning). That gap is the whole argument for CAP over plain best-of-N.
- **Synthesis beats selection.** Mixture-of-Agents layers multiple models so that *"each agent takes all the outputs from agents in the previous layer as auxiliary information"*. An open-source-only MoA scored **65.1%** on AlpacaEval 2.0, versus **57.5%** for GPT-4 Omni [[4]](#ref4).

> [!IMPORTANT]
> **Honest caveat:** these results come from reasoning, factuality, and chat benchmarks, not from software plans. Carrying them over to coding plans is an argument by analogy, supported by field experience. It isn't a measured result. The mechanisms (independent perspectives, external critique, synthesis) carry over well. The exact numbers do not.

---

## 6. Collaborative Adversarial Planning: The Protocol

**Adversarial** because each agent actively hunts for flaws in the others' plans. **Collaborative** because the goal isn't to win; it's to end up with the best plan, and agents openly adopt each other's good ideas.

```mermaid
flowchart TD
    W["Shared brief: WHY + problem + 12-section plan template"] --> R0
    subgraph R0["Round 0: independent planning (no peeking)"]
        A["Planner A: model X, low effort"]
        B["Planner B: model X, high effort"]
        C["Planner C: model Y, high effort"]
    end
    R0 --> ANON["Anonymize as Plan 1..N and shuffle the order per reviewer"]
    ANON --> R1["Cross-review round: ledger (accept / reject / needs-info + rationale + evidence), rubric scores, ranking, revised plan, dissent log"]
    R1 --> CHK{"Converged? Same top plan, no new accepts, no blocking questions. Or the chair says stop, or the round cap is hit"}
    CHK -- "Needs-info items" --> H["Human chair answers"] --> R1
    CHK -- "Not yet" --> R1
    CHK -- "Yes" --> L{"Clear winner, but open claims against it?"}
    L -- "Yes" --> SC["Surgical challenge: forward only those claims; the winner must concede and fix, refute with evidence, or ask"]
    L -- "No" --> S["Synthesis: best-ranked plan + accepted deltas + preserved dissent"]
    SC --> S
    S --> G["Chair gate: sign off on the regression risk section, then implement"]
```

### Step 0: Write the shared brief
Every planner gets the **same** inputs: the WHY, the problem statement (symptoms and reproduction steps for a regression; requirements for a feature), and the 12-section plan template. Use the [round 0 planner prompt](templates/prompts/01-round0-planner.md).

### Step 1 (Round 0): Independent planning
Run **N planners (3–5 is the sweet spot)** in parallel, each **without seeing the others**. Diversify them:
- **Reasoning effort**: low / medium / high / max (e.g. Gemini's `thinking_level` [[20]](#ref20), or the Low/Medium/High thinking selector in Antigravity [[15]](#ref15)).
- **Model families**: different vendors or architectures have different blind spots.
- **Optional personas**: a "minimal-change" planner vs. a "root-cause" planner.

Planners are **read-only** in this phase: they explore, search, and read tests, but change nothing.

### Step 2: Anonymize and shuffle
Relabel the plans **Plan 1..N**. Strip model names, signatures, and obvious tool-specific tells. **Shuffle the presentation order separately for each reviewer.** (Why this matters: [Section 8](#8-guardrails-against-known-multi-agent-failure-modes).)

### Step 3 (Rounds 1..N): Cross-review
Each agent receives all current plans (with its own labeled "YOUR PLAN") and the [cross-reviewer prompt](templates/prompts/02-cross-reviewer.md). It produces, using the [ledger template](templates/LEDGER.template.md):

1. **A ledger:** every idea taken from a peer, classified as:

   | Verdict | Meaning | Must include |
   | :---: | :--- | :--- |
   | ✅ **Accept** | Incorporated into my revised plan | Rationale + evidence |
   | ❌ **Reject** | Not adopted | Rationale + evidence |
   | ❓ **Needs info** | Can't decide yet | The exact question, addressed to **the human** or to **a specific plan's author** |

2. **Rubric scores (1–5)** for *every* plan, including its own, on weighted criteria: WHY alignment, correctness, **regression safety**, completeness of the anatomy, testability, simplicity, cost, and reversibility.
3. **A full ranking**, with an evidence-based justification if it ranks itself first.
4. **A dissent log**: positions it still holds against the majority, and what evidence would change its mind.
5. **A revised plan**, with each adopted change marked "(from L-xx)".
6. **Open claims against the leading plan**: specific issues it still sees in whichever plan is winning, each with an explanation and evidence. These feed the [surgical challenge](#step-6-the-surgical-challenge-enrich-the-winner).

### Step 4: The human answers the ❓ items
The ❓ column is a built-in, prioritized list of **exactly the questions only the human can answer**. Answer them and feed the answers into the next round. This is the chair's most valuable contribution.

### Step 5: Iterate until convergence, or until the chair calls it
Stop when **any** of these holds:
- **Convergence:** the same top-ranked plan in two consecutive rounds, **and** no new ✅ accepts, **and** no blocking ❓ items.
- **Chair decision:** the human judges that everything valuable has been extracted.
- **Round cap:** 3 rounds by default. More rounds can still help, but each one costs tokens, and debate can also *degrade* answers over time ([Section 8](#8-guardrails-against-known-multi-agent-failure-modes)).

This mirrors the decades-old **Delphi method**: anonymous experts answering in rounds, revising in light of a facilitator's summary, and stopping on a *"predefined stopping criterion (e.g., number of rounds, achievement of consensus, stability of results)"*. Modern practice values *"identifying valid minority views rather than forcing an artificial consensus."* [[11]](#ref11)

### Step 6: The surgical challenge (enrich the winner)

Often one plan **clearly emerges as the winner**. It's ranked first by most reviewers, sometimes by all of them, and the rankings are stable. But the other agents are **still raising specific issues with it**: a rejected ledger row that came with real evidence, an item in someone's dissent log, a concern nobody resolved. You have three bad options and one good one:

| Option | What happens to the open claims | Cost | Risk |
| :--- | :--- | :--- | :--- |
| Crown the winner as-is | **Lost**, or buried in a dissent log nobody acts on | Lowest | Ships known issues |
| Run another full round | Mixed back into a full re-review by every agent | High (N agents × full plans) | Re-opens settled decisions; conformity drift |
| Let the synthesizer merge them | Maybe merged, but never verified by the winner's author | Medium | Frankenplan; unverified changes |
| **Surgical challenge** | **Each claim resolved explicitly by the author of the winning design** | **Low (K claims, one agent)** | Low, with the rules below |

> **Consensus on the winner is not consensus on every detail of the winner.**

The surgical challenge takes only the outstanding claims against the winner and puts the winner on the spot for exactly those items, using the [surgical challenge prompt](templates/prompts/04-surgical-challenge.md):

```mermaid
flowchart TD
    L{"Clear leader? Top-ranked by most reviewers, stable"} -- "Yes" --> O{"Open claims against the leader? Rejected or unaddressed rows, dissent-log items, new findings"}
    O -- "None" --> S["Synthesis"]
    O -- "Yes" --> C["Chair triage: keep evidence-backed, in-scope claims; drop noise"]
    C --> P["Claim packet: each claim verbatim + explanation + evidence (source anonymized)"]
    P --> W["Winner responds per claim: concede and fix / refute with evidence / needs info. Scope lock: no other changes"]
    W --> X{"Any refutations?"}
    X -- "Yes: claimant gets one counter-reply, then the chair decides" --> E["Enriched best plan + claim resolution table"]
    X -- "No" --> E
    E --> S
```

**The rules:**

1. **Trigger:** a clear leader **and** open claims against it. Claims come from rejected or unaddressed ledger rows, dissent logs, and the *"Open claims against the leading plan"* section of each reviewer's [ledger](templates/LEDGER.template.md).
2. **Chair triage:** the human chooses which claims are worth forwarding. By default, forward any claim that has evidence and touches §7 (regression risk). Drop noise and anything outside the WHY. This is a small but high-value chair decision.
3. **Claim packet:** forward each claim **verbatim, with its explanation and evidence**, anonymized as *"another reviewer claims…"*, so the winner engages with the substance, not the source.
4. **Per-claim response contract:**
   - ✅ **Concede and fix**: state the exact plan delta **and how you verified the claim** (read the library source or docs, reproduced the behavior, wrote a failing test sketch).
   - ❌ **Refute with evidence**: explain why the claim doesn't apply, with file:line, docs, measurements, or tests.
   - ❓ **Needs info**: ask the human a precise question.
5. **Verify before conceding:** a concession without verification is as invalid as a refutation without evidence. This guards against the winner simply caving to peer pressure, a documented debate failure mode [[7]](#ref7).
6. **Scope lock:** the winner may change **only** what the conceded claims require, and must list every change as a delta tied to a claim ID. Everything else in the winning plan stays as it is.
7. **Bounded exchange:** if the winner refutes a claim, the claimant may get **one** counter-reply. Then the chair decides. No open-ended debate.
8. **Output:** the **enriched best plan** plus a **claim resolution table** (claim → response → evidence → plan delta), which flows into the synthesis provenance.

Why this works so well in practice: the winner keeps its **coherent design**, so there's no Frankenplan, while absorbing the **sharpest catches from the rest of the panel**. Each catch is checked by the agent that knows the winning design best. It's like an author responding point-by-point to a reviewer's comments: precise, bounded, and on the record. It's also cheap. A focused packet of a few claims costs far less than another full round, and it doesn't re-open decisions the panel already settled. [Section 11.3](#113-from-best-of-n-to-enriched-best-the-surgical-challenge) walks through a real-world-style example.

### Step 7: Synthesize
One agent (ideally not the author of the top plan, or a fresh session) runs the [synthesizer prompt](templates/prompts/03-synthesizer.md): it takes the **best-ranked plan as the base**, merges only **evidence-backed accepted** ideas that don't conflict with it, resolves the ❓ items using the chair's answers, incorporates the **claim resolution table** from the surgical challenge (if one ran), keeps the **Dissent & Residual Risks**, and produces a **provenance table** plus a short **chair checklist**.

### Step 8: The chair gate
The human reviews the final plan, focusing on the chair checklist, the dissent log, and **§7 Regression Risk Analysis**, then approves implementation.

---

## 7. Variations

| Variation | Shape | Best for |
| :--- | :--- | :--- |
| **A. Plan tournament** (the default) | N independent planners → cross-review → iterate → synthesize | New features, ambiguous problems, architecture decisions |
| **B. Author + red team** | 1 author plan → N adversarial reviewers → author revises → repeat | Regression fixes, an existing plan, time-boxed work |
| **C. Hybrid** | A tournament for round 0, then the winner's author is red-teamed | Large, risky, or cross-team changes |
| **D. Effort ladder** | Same model at low / medium / high / max effort | Cheap diversity; learning when extra reasoning actually pays off |
| **E. Cross-family panel** | Different model families as planners and reviewers | Reducing shared blind spots and self-preference |
| **F. Winner + surgical challenge** | Any variation until a clear leader emerges → forward only the open claims against it → the winner resolves them | When one plan leads early but peers still flag specific issues; the cheapest way to enrich the best plan |

Variations A and B share the same core: **adversarial critique in service of a collaborative outcome.** B is cheaper (one plan to write), and A explores more of the solution space. F isn't really a separate shape: it's a finishing move you can add to any of them.

---

## 8. Guardrails Against Known Multi-Agent Failure Modes

Multi-agent debate isn't magic. Done naively, it fails in predictable ways. A 2025 study found that *"debate can lead to a decrease in accuracy over time - even in settings where stronger (i.e., more capable) models outnumber their weaker counterparts"*, and that *"models frequently shift from correct to incorrect answers in response to peer reasoning, favoring agreement over challenging flawed reasoning."* [[7]](#ref7) CAP builds in a guardrail for each known failure mode:

| Failure mode | Evidence | CAP guardrail |
| :--- | :--- | :--- |
| **Anchoring / groupthink** | Agents converge on whatever they saw first | **Round 0 is strictly independent** |
| **Self-preference bias** | LLM judges score their own outputs higher even when humans rate them equal, and they can recognize their own text [[5]](#ref5) | **Anonymize plans**; score *plans*, not models; **justify any self-vote**; use a non-author synthesizer |
| **Position bias** | LLM judges are influenced by presentation order [[6]](#ref6) | **Shuffle the order per reviewer** (some harness best-of-N primitives shuffle candidates before judging "to avoid position bias") |
| **Verbosity bias** | Judges favor longer answers [[6]](#ref6) | **Rubric scoring** and a fixed 12-section format, so length doesn't buy points |
| **Sycophancy / conformity** | Correct agents flip to the majority's wrong answer [[7]](#ref7) | **"Change only for evidence"**; every verdict needs evidence; minority positions are preserved in a **dissent log** |
| **Unfair cross-model judging** | *"LLMs might not be a fair judge if different LLMs are used for agents"* [[2]](#ref2) | Aggregate rankings across **multiple** reviewers; the human chair has the final word |
| **Endless debate / degradation** | Accuracy can decrease over rounds [[7]](#ref7); MAD works best with an *"adaptive break"* [[2]](#ref2) | **Convergence rule + round cap (3)**; the chair can stop early |
| **Hallucinated codebase facts** | Plausible but wrong claims about the code | **Evidence column**: file:line, command output, or test names, or the claim doesn't count |
| **Frankenplan** | Merging every idea produces an incoherent plan | The synthesizer merges only accepted, evidence-backed, **non-conflicting** ideas into one base plan |
| **Crowning a winner with open claims** | A consensus winner still has evidence-backed issues raised by peers | **Surgical challenge**: forward only those claims to the winner |
| **Winner capitulation** | Agents flip to agree under peer pressure [[7]](#ref7) | In the surgical challenge, **verify before conceding**; an unverified concession is invalid |
| **Defensive winner** | Authors favor their own output [[5]](#ref5) | Refutations need evidence; the claimant gets one counter-reply; **the chair decides** |
| **Scope creep during the challenge** | The winner "improves" unrelated parts | **Scope lock**: every change must map to a conceded claim ID |
| **The rubber-stamp chair** | Automation bias isn't fixed by instructions [[9]](#ref9) | **Structural** checkpoints: the chair must answer ❓ items, read the dissent log, and sign off on §7 |

> [!TIP]
> **Planning agents must be read-only.** Planners and reviewers should explore without side effects: no edits, no migrations, no destructive commands. Only the approved plan gets implemented.

---

## 9. Economics: When CAP Pays Off

CAP isn't free. Planning tokens scale roughly with **N planners × rounds**. A 3-planner, 2-round session costs about 3 plans + 6 reviews + 1 synthesis, perhaps 10× the tokens of a single plan. Compare that with what it prevents:

| Cost of a missed regression | Typical magnitude |
| :--- | :--- |
| Fix-break-fix agent loops | Many implementation runs, each larger than a plan |
| Human debugging and re-review | Hours |
| Incident, rollback, and the trust of whoever got paged | Days, and reputation |

**Use CAP when:** the change touches shared code or public interfaces; crosses module or team boundaries; changes data, schemas, or money paths; is ambiguous enough that reasonable engineers would disagree; or is expensive or slow to undo.

**Skip CAP when:** it's a typo, a rename inside one file, a dependency bump with good test coverage, or a throwaway prototype. A single planning-mode plan with a quick human read is enough.

**Cheaper CAP:** use Variation B (one author + 2 reviewers), an effort ladder on a single model, or cap at 1 round. And when a clear leader emerges early, **stop the full rounds and run a surgical challenge instead**: K claims to one agent instead of N agents re-reviewing everything. **The goal is not more agents; it's fewer wrong turns.**

---

## 10. Tooling: Harness Features vs. DIY

### 10.1 Best-of-N picks; CAP merges; the surgical challenge enriches

Many harnesses ship a **best-of-N** feature. For example, Cursor's `/best-of-n` *"runs the same task across multiple models at once. Each run gets its own worktree"* [[18]](#ref18). That's an excellent **round 0**. But best-of-N on its own is *majority voting*: it **selects** one candidate. CAP adds the parts that made debate beat voting in Du et al. (81.8% vs. 69.0%) [[1]](#ref1): **reading each other's reasoning, adopting good ideas, and iterating.**

| Capability | Best-of-N | CAP |
| :--- | :---: | :---: |
| Independent candidates | ✅ | ✅ |
| Judge picks a winner | ✅ | ✅ (aggregate ranking) |
| Candidates learn from each other | ❌ | ✅ |
| Accept / reject / needs-info ledger with evidence | ❌ | ✅ |
| Human-targeted open questions | ❌ | ✅ |
| Iteration to convergence | ❌ | ✅ |
| Synthesis + preserved dissent | ❌ | ✅ |
| Winner challenged on the remaining claims (surgical challenge) | ❌ | ✅ |

### 10.2 CAP in Google Antigravity

Antigravity's planning features map naturally onto CAP:

| CAP step | Antigravity feature |
| :--- | :--- |
| Round 0: independent plans | Start several conversations (or ask the agent to spawn **parallel subagents**, each in an isolated **Git worktree**, `branch`) [[16]](#ref16), each in **Planning mode** or via **`/plan`** [[12]](#ref12) [[14]](#ref14) |
| Diversity | Pick a **different model** per conversation (Antigravity's selector includes models from several families) and a **thinking level** (Low / Medium / High) [[15]](#ref15) |
| Plan anatomy | Put the 12-section [`PLAN.template.md`](templates/PLAN.template.md) in the brief or a workspace rule, so every **Implementation Plan** artifact follows it [[13]](#ref13) |
| Cross-review | Paste the anonymized, shuffled plans into each conversation with the [cross-reviewer prompt](templates/prompts/02-cross-reviewer.md) |
| Human chair | Answer ❓ items with **inline comments** on the Implementation Plan artifact; the comments attach to your next message [[13]](#ref13) |
| Surgical challenge | In the **winner's** conversation, paste only the triaged claim packet with the [surgical challenge prompt](templates/prompts/04-surgical-challenge.md); review its scope-locked delta on the revised Implementation Plan before clicking **Proceed** |
| Gate | Keep the **artifact review policy** at *Request review*, so nothing executes until you click **Proceed** [[14]](#ref14) |

For very large efforts, Antigravity's **`/teamwork`** runs a multi-agent team that includes *"running independent verification checks at every milestone"* [[17]](#ref17). That's the same adversarial-verification principle, applied to execution.

### 10.3 Other harnesses
- **Claude Code:** `claude --permission-mode plan` gives you read-only planners; run several sessions with different models or effort settings as round 0 [[19]](#ref19).
- **Cursor:** `/best-of-n` for round 0 across models, in isolated worktrees [[18]](#ref18).
- **Any chat UI:** the three prompts in [`templates/prompts/`](templates/prompts/) work anywhere you can paste text.

### 10.4 DIY: the CAP orchestrator

[`scripts/cap_orchestrator.py`](scripts/cap_orchestrator.py) is a small, single-file, model-agnostic orchestrator:

```bash
# No API key needed: runs the full protocol on canned fixtures
uv run articles/02-collaborative-adversarial-planning/scripts/cap_orchestrator.py --dry-run

# Same, plus the surgical challenge of the winner (claim triage, verified concessions, scope lock)
uv run articles/02-collaborative-adversarial-planning/scripts/cap_orchestrator.py --dry-run --surgical

# Self-test: anonymization, per-reviewer shuffling, convergence, and the surgical-challenge contract
uv run articles/02-collaborative-adversarial-planning/scripts/cap_orchestrator.py --self-test

# Live (Gemini): three planners on an effort ladder, max 3 rounds; google-genai is pulled in on demand
export GEMINI_API_KEY=...   # or GOOGLE_GENAI_USE_VERTEXAI=true with Application Default Credentials (see scripts/.env.example)
uv run --with google-genai articles/02-collaborative-adversarial-planning/scripts/cap_orchestrator.py \
  --backend gemini --brief brief.md \
  --planner gemini-3.8-flash:low --planner gemini-3.8-flash:high --planner gemini-3.1-pro-preview:high \
  --max-rounds 3 --interactive --surgical --out ./cap-run
```

It implements independent round 0, anonymization, per-reviewer shuffling, JSON ledgers with verdicts, rationale, and evidence, rubric scoring, aggregate ranking, the convergence rule, a dissent log, `questions_for_human.md` (answered live with `--interactive`), an optional **surgical challenge** of the winner (`--surgical`: chair triage, per-claim concede/refute/needs-info, verification and scope-lock checks, `claim_resolution.md`), and a final synthesis. Gemini's `thinking_level` is used as the effort dial (`max` maps to `high`) [[20]](#ref20). The dry run needs no dependencies, no key, and no network. The script is read-only: it never edits your repository and writes only to `--out`.

A dry run of the [Sections 11.2–11.3](#112-new-feature-with-variation-a-tournament-effort-ladder-plus-cross-family) scenario with `--surgical` looks like this (abridged):

```text
Round 0: independent planning (no peeking)
  Plan 2 [low effort] sections missing: none
Round 1: cross-review (anonymized, shuffled per reviewer)
  Plan 1 saw order ['Plan 1', 'Plan 3', 'Plan 2'] → ledger {'accept': 2, 'needs_info': 1, 'reject': 1} → ranking ['Plan 1', 'Plan 3', 'Plan 2']
  Aggregate (mean rank ↓, mean score ↑): Plan 1=1.00/4.40, Plan 3=2.00/4.00, Plan 2=3.00/2.20
  ❓ 1 question(s) for the human chair → questions_for_human.md
Round 2: cross-review ...
  Convergence check: stable top plan (Plan 1), 0 new accepts, 0 open questions
✔ Converged after round 2.

Surgical challenge: leader = Plan 1; open claims against it: 3
  Chair triage S-1 (evidence): forward - retrykit's default policy retries every exception, ...
  Chair triage S-2 (no evidence): forward - The outbox table will become a write hotspot at peak.
  Chair triage S-3 (no evidence): drop - Rewrite the publisher in a faster language.
  S-1: CONCEDE
  S-2: REFUTE | counter: Accepts the numbers; requests an alert on outbox lag. | chair: Refutation upheld; ...
  ✔ Enriched best plan adopted for Plan 1 (scope-locked deltas only).
Synthesis → final_plan.md (sections missing: none), dissent_log.md
```

---

## 11. Worked Examples

> [!NOTE]
> **Illustrative examples.** The plans, ledgers, and scores below show typical behavior. They are not captured transcripts, and real runs vary by model and harness.

### 11.1 Regression fix with Variation B (author + red team)

**Problem:** the BRL rounding bug from [Section 1](#1-the-fix-that-broke-checkout).
**Author plan (round 0):** change `round_currency()` to half-up; add a BRL unit test.
**Red-team ledgers (round 1), consolidated:**

| ID | From | Finding | Author's verdict | Evidence |
| :--- | :--- | :--- | :---: | :--- |
| L-01 | Reviewer 1 | `round_currency()` has 3 callers; invoicing and tax rely on half-even | ✅ Accept | `grep -rn "round_currency("` → 3 hits |
| L-02 | Reviewer 2 | Fix at the checkout boundary with a per-currency strategy instead | ✅ Accept | Keeps the shared helper unchanged |
| L-03 | Reviewer 2 | Add property test: totals unchanged for all non-BRL currencies | ✅ Accept | — |
| L-04 | Reviewer 1 | Migrate all services to a new money library | ❌ Reject | Out of scope for a P2 bug (WHY: minimal change) |
| L-05 | Reviewer 1 | Does Brazil's regulation require half-up specifically for consumer receipts? | ❓ Needs info | **Human/Finance** |

**Chair action:** confirms (L-05) that half-up is required only on the consumer-facing total.
**Final plan:** a BRL-specific rounding strategy at the checkout boundary; the shared helper is untouched; contract tests are added for the invoicing and tax callers; a property test protects the other currencies. **The regression from Section 1 is caught on paper.**

### 11.2 New feature with Variation A (tournament), effort ladder plus cross-family

**Problem:** *"Add idempotent retries to the order-events publisher."*
**Planners:** P-A = model X at **low** effort, P-B = model X at **high** effort, P-C = model Y at **high** effort.

**Round 0 (summarized):**

| Plan (anonymized) | Approach | Notable strength | Notable gap |
| :--- | :--- | :--- | :--- |
| Plan 1 (P-B) | Idempotency key + outbox table + exponential backoff | Strong §7: found 2 consumers that de-dupe by `event_id` | Didn't consider poison messages |
| Plan 2 (P-A) | Wrap `publish()` in a retry decorator | Simple and fast | **No idempotency**: retries would duplicate events; §7 nearly empty |
| Plan 3 (P-C) | Idempotency key + retry + **dead-letter queue** | Poison-message handling, alerting | Proposed changing the event schema (a breaking change) |

**Round 1 (excerpt of Plan 1's author's ledger):**

| ID | From | Idea | Verdict | Rationale |
| :--- | :--- | :--- | :---: | :--- |
| L-01 | Plan 3 | Dead-letter queue for poison messages | ✅ Accept | Retries without a DLQ can block the partition |
| L-02 | Plan 3 | Add `retry_count` to the event schema | ❌ Reject | Breaking change for 2 consumers (evidence: their schema validators); use a header instead |
| L-03 | Plan 2 | Decorator-based retry wrapper | ✅ Accept (partially) | Cleaner call sites, but only *with* the idempotency key |
| L-04 | Plan 3 | Max retry duration? | ❓ Needs info | **Human:** what's the acceptable end-to-end delay before an event goes to the DLQ? |

**Round 1 aggregate ranking** (lower is better): Plan 1 = 1.3 · Plan 3 = 1.7 · Plan 2 = 3.0.
**Round 2:** the chair answered L-04 (5 minutes). Plans 1 and 3 converge (outbox + idempotency key + DLQ + header-based retry metadata). The rankings are stable and there are no new accepts, so the session **converges after round 2**.
**What the effort ladder taught us:** the low-effort plan was fast and cheap but missed idempotency entirely, which would have caused **duplicate events** in production. The high-effort, cross-family plans caught it, and also each other's gaps (poison messages, the breaking schema change).

### 11.3 From best of N to enriched best: the surgical challenge

> [!NOTE]
> **Based on the author's experience; details fictionalized.** The library name (`retrykit`) and the code are invented. The pattern (one agent catching a library-induced bug in the winning plan) is real.

**Situation:** continuing [Section 11.2](#112-new-feature-with-variation-a-tournament-effort-ladder-plus-cross-family). After round 2, **Plan 1 is the clear winner**: ranked first by every reviewer in both rounds. Its relay uses a (fictional) retry library, `retrykit`, for the exponential backoff. But the other reviewers' notes still contain open claims against Plan 1:

| Claim | Raised by | Claim + explanation | Evidence offered | Chair triage |
| :---: | :--- | :--- | :--- | :---: |
| S-1 | Plan 3's reviewer | *"`retrykit`'s default policy retries **every** exception, including non-retryable ones like `SchemaValidationError` and auth failures. A single malformed event will be retried for the full 5-minute window, stalling the partition behind it, and every bad deploy will flood the DLQ late instead of failing fast."* | `retrykit` docs: default `retry_on=(Exception,)` | **Forward** |
| S-2 | Plan 2's reviewer | *"The outbox table will become a write hotspot at peak."* | None, only intuition | **Forward** (touches §7, so the winner should answer it) |
| S-3 | Plan 2's reviewer | *"Rewrite the publisher in a faster language."* | None | **Drop** (out of the WHY's scope) |

**The claim packet** (S-1 and S-2, verbatim with explanations, sources anonymized) goes to Plan 1's author with the [surgical challenge prompt](templates/prompts/04-surgical-challenge.md). Nothing else is reopened.

**The winner's responses:**

| Claim | Response | Verification / evidence | Plan delta (scope-locked) |
| :---: | :---: | :--- | :--- |
| S-1 | ✅ **Concede and fix** | Read `retrykit/policy.py`: `DEFAULT_RETRY_ON = (Exception,)` confirmed; sketched a failing test where a `SchemaValidationError` event is retried for 5 minutes | Configure `retry_on=(TimeoutError, ConnectionError, TransientBrokerError)`; non-retryable errors go **straight to the DLQ**; add `test_non_retryable_goes_to_dlq_immediately`; §7 gains invariant *"non-retryable errors never block the partition"* |
| S-2 | ❌ **Refute with evidence** | Peak is ~120 events/s (last 90 days of metrics); the same database sustains ~900 writes/s on the orders table today; the outbox insert happens in the same transaction, indexed on `(status, created_at)` | None |

**The bounded exchange:** S-2's claimant got one counter-reply. It accepted the numbers but asked for an alert on outbox lag. The chair agreed and added it as a one-line monitoring item.

**The result:** the winner's design is unchanged where it was already right. One real bug, which would have stalled production partitions on the first malformed event, was fixed before any code existed. One unfounded concern was put to rest with numbers instead of being silently ignored or blindly merged. The panel's work produced not just **the best plan of three** but an **enriched best plan**.

> **The lesson:** when a winner emerges, don't stop listening to the losers. Their best objections are the cheapest bug reports you'll ever get.

### 11.4 What the human chair actually did

Across these examples, the human never wrote a plan. They:
1. Wrote the WHY and set the rubric weights.
2. Answered **two ❓ questions** that no agent could answer (a regulatory rounding rule; an acceptable delay).
3. Read the dissent log (the rejected schema change) and agreed with the rejection.
4. **Triaged the open claims against the winner**: forwarded two, dropped one, and adjudicated the one refutation.
5. Signed off on §7 Regression Risk Analysis.

That's **judgment, not approval**, and it's where the human's value lives.

---

## 12. Anti-Patterns

| Anti-pattern | What it looks like | Fix |
| :--- | :--- | :--- |
| **The rubber-stamp chair** | Approving the converged plan without reading the ❓ items or the dissent log | Structural sign-offs: answer ❓ items, read the dissent log, approve §7 explicitly |
| **Clone panels** | N copies of the same model at the same settings | Vary effort and model families; optionally vary personas |
| **Peeking in round 0** | Planners see each other's drafts before committing to their own | Strict independence in round 0 |
| **Named plans** | "Gemini's plan" vs. "Claude's plan" | Anonymize; shuffle per reviewer |
| **Scoring models instead of plans** | "Model X is better, pick it" | Rubric scores on plan content only |
| **Evidence-free ledgers** | "Plan 2 is better" with no file paths or tests | Evidence column required, or the row doesn't count |
| **Infinite rounds** | Debating until the budget runs out | Convergence rule + round cap + the chair's stop |
| **Frankenplan** | Merging every accepted idea into an incoherent plan | One base plan; merge only non-conflicting, evidence-backed ideas |
| **CAP for everything** | Running five agents on a typo | Use the "when to use" criteria in [Section 9](#9-economics-when-cap-pays-off) |
| **Plans without §7** | No callers, no invariants, no tests, no rollback | Reject the plan, and require the 12-section contract |
| **Crowning the winner with open claims** | "Everyone agrees Plan 1 is best, ship it", while a peer's evidence-backed bug report sits unanswered | Run a **surgical challenge** on the open claims before synthesis |
| **Re-running everything for one issue** | A full N-agent round to resolve a single claim | Forward just that claim to the winner; scope-lock the response |

---

## 13. The CAP Checklist

**Before planning**
- [ ] The WHY (Purpose + Stakes & End State) is written down
- [ ] The change qualifies for CAP (shared code, boundaries, data or money paths, ambiguity, hard to undo)
- [ ] Planners are diverse (effort and/or model families) and **read-only**

**Each round**
- [ ] Round 0 was strictly independent
- [ ] Plans are anonymized and shuffled per reviewer
- [ ] Every ledger row has a verdict, a rationale, and evidence
- [ ] Every plan (including the reviewer's own) is scored and ranked
- [ ] Dissent is logged; ❓ items are routed to the human or a specific plan

**Stopping & synthesis**
- [ ] Convergence (stable top plan, no new accepts, no blocking ❓), a chair stop, or the round cap
- [ ] **Surgical challenge** run if the winner still has open claims: chair triage → claim packet → concede (verified) / refute (with evidence) / needs info → scope-locked delta → resolution table
- [ ] Synthesized from the best-ranked base plan + accepted, non-conflicting ideas
- [ ] Provenance table + Dissent & Residual Risks + chair checklist included

**Chair gate**
- [ ] All blocking ❓ items answered
- [ ] Dissent log read
- [ ] **§7 Regression Risk Analysis explicitly approved**
- [ ] Only then: implement

### Closing

AI agents have made *writing* code cheap. They haven't made *being wrong* cheap. The cheapest place to be wrong is a plan, and the most effective way to find out you're wrong is to have someone who thinks differently try to prove it. **Collaborative Adversarial Planning** gives you several of those someones, makes them work in the open, and hands you, the human, the decisions that actually matter. And when a winner emerges, the **surgical challenge** makes sure you ship not just the best plan of N, but the enriched best plan.

**Don't be the rubber stamp. Be the chair.**

— *Eri Santos*

---

## 14. References

<a id="ref1"></a>1. Y. Du, S. Li, A. Torralba, J. B. Tenenbaum, I. Mordatch, *Improving Factuality and Reasoning in Language Models through Multiagent Debate*, arXiv:2305.14325 (ICML 2024). https://arxiv.org/abs/2305.14325 · Project: https://composable-models.github.io/llm_debate/
<a id="ref2"></a>2. T. Liang et al., *Encouraging Divergent Thinking in Large Language Models through Multi-Agent Debate*, arXiv:2305.19118. https://arxiv.org/abs/2305.19118
<a id="ref3"></a>3. J. Huang et al., *Large Language Models Cannot Self-Correct Reasoning Yet*, arXiv:2310.01798 (ICLR 2024). https://arxiv.org/abs/2310.01798
<a id="ref4"></a>4. J. Wang et al., *Mixture-of-Agents Enhances Large Language Model Capabilities*, arXiv:2406.04692. https://arxiv.org/abs/2406.04692
<a id="ref5"></a>5. A. Panickssery, S. R. Bowman, S. Feng, *LLM Evaluators Recognize and Favor Their Own Generations*, arXiv:2404.13076 (NeurIPS 2024). https://arxiv.org/abs/2404.13076
<a id="ref6"></a>6. L. Zheng et al., *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena*, arXiv:2306.05685. https://arxiv.org/abs/2306.05685
<a id="ref7"></a>7. A. Wynn, H. Satija, G. Hadfield, *Talk Isn't Always Cheap: Understanding Failure Modes in Multi-Agent Debate*, arXiv:2509.05396 (2025). https://arxiv.org/abs/2509.05396
<a id="ref8"></a>8. P. Whitfill, C. Wu, J. Becker, N. Rush, *Many SWE-bench-Passing PRs Would Not Be Merged into Main*, METR research note (Mar 2026). https://metr.org/notes/2026-03-10-many-swe-bench-passing-prs-would-not-be-merged-into-main/
<a id="ref9"></a>9. R. Parasuraman, D. H. Manzey, *Complacency and Bias in Human Use of Automation: An Attentional Integration*, Human Factors 52(3):381–410 (2010). https://doi.org/10.1177/0018720810376055
<a id="ref10"></a>10. L. Bainbridge, *Ironies of Automation*, Automatica 19(6) (1983). https://doi.org/10.1016/0005-1098(83)90046-8 · Overview: https://en.wikipedia.org/wiki/Ironies_of_Automation
<a id="ref11"></a>11. *Delphi method* (originally developed at RAND). https://en.wikipedia.org/wiki/Delphi_method · RAND: https://www.rand.org/pubs/tools/TLA3082-1.html
<a id="ref12"></a>12. Google Antigravity, *Plan (/plan)*. https://antigravity.google/docs/plan
<a id="ref13"></a>13. Google Antigravity, *Implementation plan*. https://antigravity.google/docs/implementation-plan
<a id="ref14"></a>14. Google Antigravity, *Artifact review* (Planning vs. Fast mode; review policy). https://antigravity.google/docs/artifact-review
<a id="ref15"></a>15. Google Antigravity, *Choose a model* (thinking levels). https://antigravity.google/docs/models
<a id="ref16"></a>16. Google Antigravity, *Custom subagents* (parallel subagents; worktree isolation). https://antigravity.google/docs/subagents
<a id="ref17"></a>17. Google Antigravity, *Teamwork agent teams (/teamwork)*. https://antigravity.google/docs/teamwork
<a id="ref18"></a>18. Cursor, *Worktrees* (`/best-of-n`). https://cursor.com/docs/configuration/worktrees
<a id="ref19"></a>19. Anthropic, *Claude Code: Common workflows* (plan mode). https://code.claude.com/docs/en/common-workflows
<a id="ref20"></a>20. Google, *Gemini API: Thinking* (`thinking_level`). https://ai.google.dev/gemini-api/docs/thinking

---

*"Collaborative Adversarial Planning (CAP)" is Eri Santos's framework for AI-assisted engineering. All examples are illustrative and use fictional systems.*
