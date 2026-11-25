# Instructor Slide Decks (`google-adk-intermediate`)

Three Marp-compatible Markdown slide decks covering all seven modules of **Google ADK Intermediate** (Stage 2 of the **TheLook analyst** curriculum on `google-adk==2.15.0`). Each deck provides 12 structured slides aligned with the 2-day standard schedule (`11–13 hours`) and 1-day express schedule (`7.5–8.0 hours`).

- **Workshop home:** [`../README.md`](../README.md)
- **Instructor guide:** [`../INSTRUCTOR_GUIDE.md`](../INSTRUCTOR_GUIDE.md)
- **Companion hubs:** [`lectures/`](../lectures/README.md) | [`architectures/`](../architectures/README.md) | [`cheatsheets/`](../cheatsheets/README.md) | [`references/`](../references/README.md)

## Slide Deck Index

| # | Marp Deck File | Modules Covered | Suggested Delivery Time | Companion Hubs |
| :-: | :--- | :--- | :---: | :--- |
| **01** | [`01_workflow_graphs_dynamic_and_resilient_execution_deck.md`](./01_workflow_graphs_dynamic_and_resilient_execution_deck.md) | M01–M02 (`l01_1`–`l02_4`) | `3.5–4.0 hours` (Day 1 AM) | [Lectures 01–02](../lectures/README.md), [Cheatsheets 01–02](../cheatsheets/README.md) |
| **02** | [`02_delegation_callbacks_dlp_and_knowledge_catalog_deck.md`](./02_delegation_callbacks_dlp_and_knowledge_catalog_deck.md) | M03–M04 (`l03_1`–`l04_5`) | `4.0–4.5 hours` (Day 1 PM / Day 2 AM) | [Lectures 03–04](../lectures/README.md), [Cheatsheets 03 & 05](../cheatsheets/README.md) |
| **03** | [`03_hitl_async_events_capstone_and_legacy_migration_deck.md`](./03_hitl_async_events_capstone_and_legacy_migration_deck.md) | M05–M06 + `m90_` (`l05_1`–`l06_1`, `l90_1`–`l90_3`) | `3.5–4.5 hours` (Day 2 PM) | [Lectures 05–06](../lectures/README.md), [Cheatsheets 04 & 06](../cheatsheets/README.md) |

## Exporting Slides to HTML or PDF with Marp CLI

Render any deck locally to standalone HTML or PDF using `@marp-team/marp-cli` (output files belong in `/tmp` or a git-ignored export folder so binary exports are not committed):

```bash
# Render Deck 01 to standalone HTML
npx @marp-team/marp-cli@latest workshops/google-adk-intermediate/slides/01_workflow_graphs_dynamic_and_resilient_execution_deck.md -o /tmp/adk_inter_deck01.html

# Render all three decks to PDF for offline distribution
npx @marp-team/marp-cli@latest workshops/google-adk-intermediate/slides/01_workflow_graphs_dynamic_and_resilient_execution_deck.md --pdf -o /tmp/adk_inter_deck01.pdf
npx @marp-team/marp-cli@latest workshops/google-adk-intermediate/slides/02_delegation_callbacks_dlp_and_knowledge_catalog_deck.md --pdf -o /tmp/adk_inter_deck02.pdf
npx @marp-team/marp-cli@latest workshops/google-adk-intermediate/slides/03_hitl_async_events_capstone_and_legacy_migration_deck.md --pdf -o /tmp/adk_inter_deck03.pdf
```

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
