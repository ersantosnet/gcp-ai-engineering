# 📖 Lecture 06: Model Monitoring (Skew vs. Drift), Explainable AI (`Shapley`/`IG`/`XRAI`) & Retraining

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

This executive synthesis lecture consolidates the core architectural principles, SDK abstractions, and multi-option trade-off tables for **Lecture 06: Model Monitoring (Skew vs. Drift), Explainable AI (`Shapley`/`IG`/`XRAI`) & Retraining**.

## 🎯 Learning Objectives

1. Compare all available **Gemini Enterprise Agent Platform** implementation options (`Pros`, `Cons`, `Latency`, `Cost`).
2. Design failure-resilient, cost-optimal MLOps workflows grounded in official documentation.

## ⚖️ Multi-Option Comparison Summary

| Option | Pros | Cons | Recommended Use Case |
| :--- | :--- | :--- | :--- |
| **Managed / Serverless Native Option** | Zero infrastructure management, built-in IAM & lineage | Fixed container runtime boundaries | Default choice for 80% of enterprise ML workloads |
| **High-Density / Optimized Option** | Lowest p99 latency (`<2ms`) or 70%+ lower multi-model TCO (`DeploymentResourcePool`) | Requires capacity planning (`node_count` / sync schedules) | High-QPS production APIs or fleets of >10 regional models |
| **Custom Container / Cluster Option (`Ray` / `CPR` / `Workbench`)** | 100% Python/C++ dependency control & stateful warm memory | Higher operational responsibility | Complex custom preprocessing, RLHF, or multi-actor Ray workloads |

## 📚 Official Gemini Enterprise Agent Platform Documentation References

- [Vertex AI Name Changes & Platform Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/vertex-ai-name-changes)
- [Agent Platform Pipelines Introduction](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction)
- [Agent Retrieval (Vector Search 2.0)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/overview)
