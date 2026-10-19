# Folder 16 Challenges: Agents and Tool Use

This directory contains practical coding challenges extending the core agent architectures and safety patterns implemented in Folder 16. Reference implementations for all challenges are located in [`solutions/`](solutions/).

---

## Notebook 01: The Agent Loop from Scratch

- 🧩 **Challenge 1 (Resilient Tool Registry with Internal Retries):**
  Implement an internal exponential backoff retry mechanism inside `ToolRegistry.execute()` that catches transient network exceptions (`TransientToolError`) without advancing the primary agent step budget.
  *Solution:* [`solutions/01_solutions.py`](solutions/01_solutions.py)

- 🧩 **Challenge 2 (Dynamic Tool-Pruning Token Budget Middleware):**
  Build a dynamic tool-pruning middleware (`DynamicToolPruner`) that masks high-cost tools when remaining token budget drops below 20%, reserving quota for final answer synthesis.
  *Solution:* [`solutions/01_solutions.py`](solutions/01_solutions.py)

---

## Notebook 02: Production Tool Execution

- 🧩 **Challenge 1 (Per-Tool Execution Timeout Wrapper):**
  Extend tool execution with a strict wall-clock timeout wrapper using `concurrent.futures.ThreadPoolExecutor` that returns structured `ToolTimeoutError` feedback when a tool hangs.
  *Solution:* [`solutions/02_solutions.py`](solutions/02_solutions.py)

- 🧩 **Challenge 2 (TTL-Based Idempotency Eviction):**
  Build an idempotency store with an active Time-To-Live (TTL) expiration and eviction policy so state-mutation deduplication keys expire safely after a configurable duration.
  *Solution:* [`solutions/02_solutions.py`](solutions/02_solutions.py)

---

## Notebook 03: Memory and State

- 🧩 **Challenge 1 (LRU Session Cache for ScopedStateManager):**
  Implement an LRU cache eviction policy for `ScopedStateManager` to limit active in-memory dialogue sessions to a bounded threshold (e.g. 100 sessions), evicting least-recently-accessed sessions.
  *Solution:* [`solutions/03_solutions.py`](solutions/03_solutions.py)

- 🧩 **Challenge 2 (Automatic Memory Importance Estimator):**
  Build an automatic importance heuristic engine that scores memory importance ($1.0$ to $5.0$) using domain severity rules (e.g. outages, data loss, security breaches $\rightarrow 5.0$).
  *Solution:* [`solutions/03_solutions.py`](solutions/03_solutions.py)

---

## Notebook 04: Multi-Agent Orchestration Patterns

- 🧩 **Challenge 1 (Straggler-Tolerant Parallel Fan-Out):**
  Implement a straggler-timeout mechanism in `run_parallel_fanout` that drops any auditor taking longer than the allotted deadline and produces a valid partial consensus verdict.
  *Solution:* [`solutions/04_solutions.py`](solutions/04_solutions.py)

- 🧩 **Challenge 2 (Dynamic Router Confidence Gate):**
  Build a dynamic router confidence gate that evaluates classification margin and escalates ambiguous queries ($P_{\text{top}} < 0.60$) to human triage.
  *Solution:* [`solutions/04_solutions.py`](solutions/04_solutions.py)

---

## Notebook 05: Model Context Protocol (MCP) and Agent2Agent (A2A)

- 🧩 **Challenge 1 (A2A Task Cancellation & Session Rehydration):**
  Implement A2A `tasks/cancel` lifecycle handling with deterministic resource lock release and JSON checkpoint rehydration across restarts.
  *Solution:* [`solutions/05_solutions.py`](solutions/05_solutions.py)

- 🧩 **Challenge 2 (MCP Resource Streaming & Change Notifications):**
  Extend the MCP server and client with `resources/subscribe` and `notifications/resources/updated` push events accompanied by SHA-256 content integrity verification.
  *Solution:* [`solutions/05_solutions.py`](solutions/05_solutions.py)

---

## Notebook 06: Human-in-the-Loop and Least-Privilege Permissions

- 🧩 **Challenge 1 (Multi-Party M-of-N Quorum Approval Gate):**
  Build a cryptographic $M$-of-$N$ quorum confirmation gate requiring 2 distinct human approvers (e.g., Finance + Security) for refunds or transfers exceeding $\$1,000.00$.
  *Solution:* [`solutions/06_solutions.py`](solutions/06_solutions.py)

- 🧩 **Challenge 2 (TTL Checkpoint Expiration & Revocation):**
  Add strict Time-To-Live (TTL) expiration and explicit administrative revocation to `PendingConfirmation` checkpoints so stale approval tokens cannot be replayed.
  *Solution:* [`solutions/06_solutions.py`](solutions/06_solutions.py)

---

## 🎯 Mini-Project: Enterprise Multi-Agent Safety & Interoperability Gateway

Build an end-to-end **Multi-Agent Gateway** integrating MCP tool servers with SHA-256 manifest pinning, A2A remote specialist delegation, Tiered Least-Privilege IAM (Tiers 0, 1, 2), and cryptographic human-in-the-loop confirmation gates across a 20-step incident resolution trajectory.

- **Reference Solution:** [`solutions/mini_project_reference.py`](solutions/mini_project_reference.py)
