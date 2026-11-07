# Articles — Applied AI Engineering Essays & Talks

Long-form essays, frameworks, and lecture companions on **Applied AI Engineering**, written to be read like an article *and* delivered like a talk.

Where [`learning/`](../learning/README.md) teaches one concept at a time through notebooks and [`workshops/`](../workshops/README.md) teaches through hands-on curricula, `articles/` captures the **mental models** behind how we build with AI: the *why* behind the *how*.

> Authored by **[Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14)**.

---

## Article Index

| # | Title | Topics | Companion Materials |
| :---: | :--- | :--- | :--- |
| 01 | [**The Golden Circle for AI, by Eri Santos**](01-golden-circle-for-ai/README.md) | `#context-engineering` `#harness-engineering` `#agents-md` `#coding-agents` `#spec-driven-development` `#google-adk` | [Talk outline (30 min)](01-golden-circle-for-ai/talk-outline.md) · [Exercises](01-golden-circle-for-ai/exercises.md) · [`AGENTS.md` WHY template](01-golden-circle-for-ai/templates/AGENTS.why-template.md) · [Full `WHY.md` template](01-golden-circle-for-ai/templates/WHY.template.md) |
| 02 | [**Collaborative Adversarial Planning for AI, by Eri Santos**](02-collaborative-adversarial-planning/README.md) | `#plan-review` `#multi-agent-debate` `#best-of-n` `#surgical-challenge` `#regression-prevention` `#human-in-the-loop` `#antigravity` | [Talk outline (30 min)](02-collaborative-adversarial-planning/talk-outline.md) · [Exercises](02-collaborative-adversarial-planning/exercises.md) · [Plan template](02-collaborative-adversarial-planning/templates/PLAN.template.md) · [Ledger template](02-collaborative-adversarial-planning/templates/LEDGER.template.md) · [Prompts](02-collaborative-adversarial-planning/templates/prompts/) · [DIY orchestrator](02-collaborative-adversarial-planning/scripts/cap_orchestrator.py) |

---

## Folder Conventions

Each article lives in its own numbered folder (`NN-short-slug/`):

```text
articles/
└── NN-short-slug/
    ├── README.md          # The article (publishable as-is to LinkedIn / Medium)
    ├── talk-outline.md    # Slide-per-section talk outline with speaker notes (Google Slides-ready)
    ├── exercises.md       # Hands-on exercises with reference answers
    ├── templates/         # Copy-paste artifacts introduced by the article
    └── assets/            # Diagrams and illustrations (SVG source + PNG export)
```

**Talk outline convention.** Slides are separated by `---`. Each slide has a `#` title, at most 4 bullets, a `Visual:` line, and a `> **Speaker notes:**` block, so it maps 1:1 to Google Slides (title, body, notes).

---

## License

Content in this folder is covered by the repository [LICENSE](../LICENSE). Simon Sinek's *Golden Circle* and *Start With Why* are his work and are referenced with attribution. *The Golden Circle for AI* is Eri Santos's adaptation of that framework to AI engineering.
