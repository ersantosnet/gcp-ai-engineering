# Folder 15 — Fine-Tuning and Post-Training: Challenges

This directory contains standalone challenge exercises and verified solution scripts covering the core mechanics of post-training and parameter-efficient adaptation.

## Challenges Overview

### 01: Prompting vs. RAG vs. Fine-Tuning
- **Challenge 1:** TCO Break-Even Sensitivity Analysis under frontier API token price reductions (evaluates volume shifts when API input token prices drop by 50%).
- **Challenge 2:** Dynamic Architecture Router: classifies incoming workloads based on fact volatility and knowledge cutoffs to route between Few-Shot Prompting, RAG, and Fine-Tuning.
- **Solution:** [`solutions/01_solutions.py`](solutions/01_solutions.py)

### 02: Supervised Fine-Tuning (SFT) From Scratch
- **Challenge 1:** First-Fit Decreasing (FFD) Sequence Packing algorithm minimizing padding token waste while maintaining block-diagonal attention mask boundaries.
- **Challenge 2:** Specialized Keyword Loss Evaluator: computes cross-entropy metrics strictly on assistant-generated keywords.
- **Solution:** [`solutions/02_solutions.py`](solutions/02_solutions.py)

### 03: LoRA and QLoRA From Scratch
- **Challenge 1:** Principal Singular values and Singular vectors Adaptation (PiSSA): initializes LoRA adapters directly from the top-$r$ singular vectors of base weights and stores the residual matrix.
- **Challenge 2:** Multi-Tenant Dynamic LoRA Router: computes tenant-specific adapter forwarding at inference time without replicating base model weights.
- **Solution:** [`solutions/03_solutions.py`](solutions/03_solutions.py)

### 04: Distillation and Model Merging
- **Challenge 1:** Dynamic Temperature Annealing in Knowledge Distillation ($T: 5.0 \to 1.0$) with $T^2$ gradient scaling.
- **Challenge 2:** DARE (Drop And REscale) + TIES Model Merging across conflicting task deltas.
- **Solution:** [`solutions/04_solutions.py`](solutions/04_solutions.py)

### 05: Evaluating Fine-Tunes
- **Challenge 1:** McNemar's Discordance Chi-Square Test for paired model comparison on binary pass/fail flips.
- **Challenge 2:** Length-Conditioned Expected Calibration Error (ECE) & Catastrophic Forgetting Gate.
- **Solution:** [`solutions/05_solutions.py`](solutions/05_solutions.py)

### 🎯 Mini-Project: End-to-End Post-Training & Adapter Merging Studio
- **Goal:** Combine prompt-masked SFT, LoRA adaptation, TIES adapter merging, and 4-dimensional readiness gating (domain uplift, forgetting tax, safety refusal alignment, ECE calibration).
- **Reference Solution:** [`solutions/mini_project_reference.py`](solutions/mini_project_reference.py)

## Running Solutions

All solutions are standalone executable scripts that run headlessly:

```bash
uv run python challenges/solutions/01_solutions.py
uv run python challenges/solutions/02_solutions.py
uv run python challenges/solutions/03_solutions.py
uv run python challenges/solutions/04_solutions.py
uv run python challenges/solutions/05_solutions.py
uv run python challenges/solutions/mini_project_reference.py
```
