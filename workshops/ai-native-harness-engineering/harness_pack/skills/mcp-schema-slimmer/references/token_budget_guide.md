# MCP Tool Schema Token Budget Guide

1. **Eager vs. Lazy Threshold:** Keep eager MCP tools `<= 8` per workspace (`< 2,000` total schema tokens). Route all larger catalogs (`10–100` servers) through lazy `call_mcp_tool` discovery (`~640` startup index tokens).
2. **Schema Flattening:** Avoid deeply nested `$defs` and verbose prose inside every property `description`; keep each tool schema `< 220` tokens.
3. **Deterministically Sorted `tools/list`:** Always sort tool names lexicographically so the static prompt prefix hashes identically across turns.
