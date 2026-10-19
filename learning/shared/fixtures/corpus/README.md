Frozen snapshots of **this repository's own text**, loaded with `learnkit.data.load_repo_corpus(kind)`.

They exist so that notebooks about tokenization, embeddings and RAG can work on realistic, domain-specific text that
learners recognize, while staying **deterministic** (labeled queries and quoted numbers never drift when a workshop
README changes) and **self-contained** (⚡ express notebooks run in a fresh copy of `learning/` with no access to the
rest of the repository — quality gate Q17).

| File | Contents | Used by |
| :--- | :--- | :--- |
| `repo_docs.jsonl` | The top-level `README.md` of the repository, `ai-apps/`, `research/`, `demos/*` and `workshops/*` (21 files, ~200 KB of Markdown) | 07/05 token-aware chunking, 08/04 "search this repo", 08/07 synthetic query–passage pairs, the Folder 08 mini-project, Folder 13 (RAG) |
| `repo_code.jsonl` | Python sources from `demos/` (sorted by path, files ≤ 25 KB, ~160 KB in total) | 07/06 domain tokenizer |
| `repo_docs_queries.jsonl` | Hand-labeled retrieval queries with relevant `path` + heading judgments (owned by Folder 08) | 08/04, 08/07, Folder 13 |
| `MANIFEST.json` | Source commit, per-file byte counts and SHA-256 digests, redaction counts | `shared/tests/test_data.py` |

Each corpus line is `{"path", "title", "kind", "n_bytes", "sha256", "text"}`; records are sorted by `path`.

**Provenance and hygiene.** The generator reads the **committed** `HEAD` revision (`git show HEAD:<path>`), never
uncommitted working-tree edits, and replaces credential-like strings (Google API keys, OAuth tokens, private keys,
service-account e-mails, lab project IDs) with `<redacted:NAME>`; the manifest records how many were replaced. The
sources are this repository's own, already-public files.

**Regenerate** (from the repository root; rebuilds the files byte for byte for a given commit — re-check any labeled
queries and quoted numbers afterwards):

```bash
uv run --project learning --offline python learning/shared/fixtures/corpus/generators/make_repo_corpus.py
```
