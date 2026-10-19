# Folder 17 Challenges: Inference Optimization and Serving

This directory contains practical coding challenges extending the high-throughput inference architectures, memory models, serving engines, and economic optimization systems implemented in Folder 17. Reference implementations are located in [`solutions/`](solutions/).

---

## Notebook 01: Latency Anatomy and the Roofline Model

- 🧩 **Challenge 1 (Grouped-Query Attention Arithmetic Intensity):**
  Compute the exact memory traffic and arithmetic intensity of Grouped-Query Attention (GQA) with $H_q=32$ and $H_{kv}=8$ during autoregressive decoding compared to standard Multi-Head Attention (MHA).
  *Solution:* [`solutions/01_solutions.py`](solutions/01_solutions.py)
- 🧩 **Challenge 2 (Adaptive SLO Prefill Scheduler):**
  Write an adaptive prefill scheduler that monitors running Time-Per-Output-Token (TPOT) and dynamically queues or throttles incoming prefill bursts when TPOT exceeds 30 ms.
  *Solution:* [`solutions/01_solutions.py`](solutions/01_solutions.py)

---

## Notebook 02: Quantization from Scratch (INT8, INT4, FP8)

- 🧩 **Challenge 1 (Asymmetric UINT4 Quantization with Zero-Points):**
  Implement asymmetric UINT4 quantization with per-group zero-point parameters and benchmark reconstruction error and memory savings against symmetric INT4.
  *Solution:* [`solutions/02_solutions.py`](solutions/02_solutions.py)
- 🧩 **Challenge 2 (Automated KL-Divergence Calibration Loop):**
  Implement an automated calibration loop that determines optimal per-layer activation clipping thresholds $\alpha$ using KL-divergence minimization across calibration datasets.
  *Solution:* [`solutions/02_solutions.py`](solutions/02_solutions.py)

---

## Notebook 03: Continuous Batching and KV Cache Management

- 🧩 **Challenge 1 (Virtual Memory Copy-on-Write Block Sharing):**
  Extend `PagedAttentionTable` with Copy-on-Write (CoW) block sharing semantics, allowing parallel sample decodes (e.g. `n=4` completions) to share prefix physical blocks until token divergence occurs.
  *Solution:* [`solutions/03_solutions.py`](solutions/03_solutions.py)
- 🧩 **Challenge 2 (Chunked Prefill Interleaved Scheduler):**
  Implement Sarathi-style chunked prefill scheduling that caps prefill chunk sizes to $C = 256$ tokens and interleaves ongoing decode iterations to guarantee bounded inter-token latency.
  *Solution:* [`solutions/03_solutions.py`](solutions/03_solutions.py)

---

## Notebook 04: Speculative Decoding from Scratch

- 🧩 **Challenge 1 (Speculative Tree-Attention Mask Generation):**
  Implement Medusa/SpecInfer-style speculative tree attention mask generation for a binary candidate tree of depth 3 (7 candidate tokens) verified in a single forward pass.
  *Solution:* [`solutions/04_solutions.py`](solutions/04_solutions.py)
- 🧩 **Challenge 2 (Dynamic Adaptive Speculation Controller):**
  Build an adaptive controller that adjusts speculative lookahead $\gamma \in [1, 6]$ based on trailing acceptance rates to maximize effective generation speedups.
  *Solution:* [`solutions/04_solutions.py`](solutions/04_solutions.py)

---

## Notebook 05: Modern Serving Engines and Request Serving

- 🧩 **Challenge 1 (Dynamic Priority Queueing with SLA-Tier Admission Control):**
  Implement a priority-aware request queue (`PriorityQueue`) where Enterprise tier requests preempt Free tier requests, ensuring strict latency SLAs under traffic surges.
  *Solution:* [`solutions/05_solutions.py`](solutions/05_solutions.py)
- 🧩 **Challenge 2 (Prefix-Aware KV Cache Routing):**
  Build a prefix-aware load balancing router that simulates Radix Tree routing across multiple backend worker replicas to maximize cache hit rates.
  *Solution:* [`solutions/05_solutions.py`](solutions/05_solutions.py)

---

## Notebook 06: Serving Economics & Fleet Capacity Simulator

- 🧩 **Challenge 1 (Dynamic Provisioned Throughput & Burst Spillover Optimizer):**
  Implement an optimization engine that sizes baseline GSU commitments and dynamically routes overflow bursts to PayGo to minimize monthly spend.
  *Solution:* [`solutions/06_solutions.py`](solutions/06_solutions.py)
- 🧩 **Challenge 2 (Context Caching Economics & Eviction Simulator):**
  Simulate token cost savings across 1-hour and 24-hour TTL context caching with varying prompt reuse frequencies.
  *Solution:* [`solutions/06_solutions.py`](solutions/06_solutions.py)

---

## Mini-Project: End-to-End Hybrid Serving Engine & Adaptive Router

- 🏆 **Architecture & Capabilities:**
  Build a complete, production-grade hybrid serving layer combining:
  1. A local continuous micro-batching engine bound to `127.0.0.1` simulating self-hosted GPU/TPU execution.
  2. Real-time telemetry monitoring tracking active batch size, queue backlog, and estimated TTFT.
  3. An intelligent economics router that serves baseline traffic locally ($0 marginal token cost), spills overflow bursts to Gemini Enterprise PayGo API when queue wait exceeds SLA thresholds, and offloads bulk asynchronous tasks to the Gemini Batch Prediction API (50% discount).
  4. End-to-end load test verifying zero SLA breaches and significant cost reductions compared to pure on-demand cloud hosting.
  *Reference Implementation:* [`solutions/mini_project_reference.py`](solutions/mini_project_reference.py)
