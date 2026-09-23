---
marp: true
theme: default
paginate: true
---

# Deck 01: Foundations, Feature Store, Vector Search 1.0 vs 2.0 & Distributed Training

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

---

## Why "More Than One Way To Do It" Matters in MLOps

- **Feature Serving:** `FeatureOnlineStore` (Optimized `<2ms` vs. Bigtable `~6ms`) vs. In-Container `CPR`
- **Vector Search:** `Agent Retrieval (Vector Search 2.0)` vs. `Vector Search 1.0 (ScaNN)` vs. `RagManagedDb`
- **Training Compute:** Serverless `CustomJob` vs. `RayCluster` vs. Warm `PersistentResource`
- **Model Serving:** Dedicated `Endpoint` vs. `ScaleToZeroSpec` vs. `DeploymentResourcePool` Co-Hosting
