# NN · Folder Title

> **Core question:** *the question this folder answers.*

**Status:** ✅ Complete — N notebooks (three ⚡ express, one ☁️) · last verified YYYY-MM-DD · [roadmap §5](../roadmap.md#5-core-folders-01-to-09)

## The idea in 60 seconds

A plain-English explanation for someone who has never seen the topic — no notation.

## Concept map

```mermaid
flowchart LR
    A["01 First idea"] --> B["02 Second idea"]
    B --> C["03 Applied"]
```

## Why an AI engineer cares

1. Concrete production scenario one.
2. Concrete production scenario two.
3. Concrete production scenario three.

## Notebooks

| # | Notebook | What you build | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 ⚡ | [`01_name.ipynb`](01_name.ipynb) | … | 60 min | 2 min | — |

⚡ = express path (three notebooks that tell the folder's story in ≈ 40% of the time — each runs standalone). ☁️ = optional Google Cloud notebook (needs a billing-enabled sandbox project).

**🎯 Mini-project:** see [`challenges/README.md`](challenges/README.md).

## How to run

```bash
cd learning
uv sync --group <group>        # or: uv sync --all-groups
uv run --group dev jupyter lab --ip 127.0.0.1 --port 8888 --no-browser   # open http://localhost:8888
```

`FAST_MODE=1` (default) keeps every notebook under 10 minutes on a CPU; `FAST_MODE=0` runs the full experiments.

## Glossary

| Term | Meaning |
| :--- | :--- |
| … | … |

## Common misconceptions

- ❌ Misconception → ✅ what is actually true (and which notebook shows it).

## Data and model licenses

| Asset | Source | License |
| :--- | :--- | :--- |
| … | … | … |

## Official Documentation Links

| Topic | Official documentation |
| :--- | :--- |
| … | [link](https://example.com) |

## Grounding

| Tier | Source | What it grounds |
| :--- | :--- | :--- |
| Tier 1 | NotebookLM `…` (`id`) | … |
| Tier 2 | Official docs … | … |
| Tier 3 | Pre-training memory | Pedagogy and glue code |

## Go deeper in this repository

- [`workshops/…`](../../workshops/) — optional.
