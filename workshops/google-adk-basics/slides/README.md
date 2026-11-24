# Marp Presentation Slide Decks — Google ADK Basics

> [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lectures](../lectures/README.md) | [Architectures](../architectures/README.md) | [Cheatsheets](../cheatsheets/README.md) | [References](../references/README.md)

These three [Marp](https://marp.app/) Markdown presentation decks accompany live instructor delivery of **Google ADK Basics** (`google-adk 2.15.0`, Vertex AI default, **TheLook analyst** Stage 1). Each deck contains 12 concise, projection-ready slides aligned with the 1-Day Express and 2-Day Standard pacing schedules in [`INSTRUCTOR_GUIDE.md`](../INSTRUCTOR_GUIDE.md).

## Complete Slide Deck Catalog

| # | Deck File | Modules Covered | Slides | Target Duration | Companion Schedule Block |
| :-: | :--- | :---: | :---: | :---: | :--- |
| **01** | [`01_foundations_and_structured_contracts_deck.md`](./01_foundations_and_structured_contracts_deck.md) | `m00_setup`, `m01`, `m02` | 12 | 45–60 min | Day 1 Morning (`D1-1` to `D1-3`) |
| **02** | [`02_tools_state_sessions_and_artifacts_deck.md`](./02_tools_state_sessions_and_artifacts_deck.md) | `m03`, `m04` | 12 | 50–65 min | Day 1 Afternoon (`D1-4`) + Day 2 Morning (`D2-1`) |
| **03** | [`03_mcp_config_testing_and_first_deploy_deck.md`](./03_mcp_config_testing_and_first_deploy_deck.md) | `m05`, `m06` (Stage 1 Capstone) | 12 | 50–65 min | Day 2 Midday to Wrap (`D2-2` to `D2-4`) |

## Rendering Slides to PDF or HTML (Marp CLI)

Preview any deck live inside VS Code with the **Marp for VS Code** extension, or export static handouts using `@marp-team/marp-cli`:

```bash
# Export HTML presentations
npx @marp-team/marp-cli@latest workshops/google-adk-basics/slides/01_foundations_and_structured_contracts_deck.md --html -o /tmp/adk_basics_deck01.html
npx @marp-team/marp-cli@latest workshops/google-adk-basics/slides/02_tools_state_sessions_and_artifacts_deck.md --html -o /tmp/adk_basics_deck02.html
npx @marp-team/marp-cli@latest workshops/google-adk-basics/slides/03_mcp_config_testing_and_first_deploy_deck.md --html -o /tmp/adk_basics_deck03.html

# Export PDF handouts
npx @marp-team/marp-cli@latest workshops/google-adk-basics/slides/01_foundations_and_structured_contracts_deck.md --pdf -o /tmp/adk_basics_deck01.pdf
npx @marp-team/marp-cli@latest workshops/google-adk-basics/slides/02_tools_state_sessions_and_artifacts_deck.md --pdf -o /tmp/adk_basics_deck02.pdf
npx @marp-team/marp-cli@latest workshops/google-adk-basics/slides/03_mcp_config_testing_and_first_deploy_deck.md --pdf -o /tmp/adk_basics_deck03.pdf
```

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
