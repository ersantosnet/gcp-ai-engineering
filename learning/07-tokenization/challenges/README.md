# 🧩 Folder 07 challenges — Tokenization

> Every notebook ends with two 🧩 challenges. Each one asks you to extend a tokenizer algorithm or security filter
> you built from scratch, to resolve subtle production edge cases in Unicode or subword encoding, or to verify
> mathematical correctness with exact assertions.
> The folder closes with a 🎯 **Mini-Project: Token Cost Auditor** where you analyze production prompt logs,
> measure multilingual fertility taxes across 8 languages, quantify enterprise savings across 4 cost optimization
> levers (including prefix caching and batch routing), and author an executive ROI audit report.

**How to work on them**

1. Try each challenge on your own first (about 30–60 minutes each). Every building block you need is in the notebook.
2. Stuck? Open **💡 Hints**. They point you at the right tool without giving the answer away.
3. Then check your work. Each notebook has a runnable reference script in [`solutions/`](solutions/), and the
   **🔎 What the reference solution finds** boxes summarize what each script measures, so you can compare numbers
   without reading its code.
4. Finish with the [🎯 Mini-Project: Token Cost Auditor](#-mini-project--token-cost-auditor), and grade yourself with its rubric.

## Overview and how to run the reference solutions

| Notebook | 🧩 Challenge 1 | 🧩 Challenge 2 | Reference solution | Runtime |
| :---: | :--- | :--- | :--- | :---: |
| 01 | Classic Vectorizer Token-Pattern Audit & Hash Collisions | Unicode Normalization (NFC vs NFKC) Deduplication | [`01_solutions.py`](solutions/01_solutions.py) | ≈ 2 s |
| 02 ⚡ | Byte-Level BPE & 1,000-String Unicode Round Trip | Compression Monotonicity & Fertility Explosion | [`02_solutions.py`](solutions/02_solutions.py) | ≈ 8 s |
| 03 ⚡ | WordPiece Likelihood, Unigram Viterbi & HF BPE | Zoo Fertility Benchmark & Megatron-LM Scaling | [`03_solutions.py`](solutions/03_solutions.py) | ≈ 12 s |
| 04 | Tokenization Security Sanitizer & Injection Defense | Under-Trained "Glitch" Token Discovery in SmolLM2 | [`04_solutions.py`](solutions/04_solutions.py) | ≈ 4 s |
| 05 ⚡ | Context Budget Allocation & 1,000-Trial Property Test | Markdown Chunker & Multi-Turn Caching Cost Model | [`05_solutions.py`](solutions/05_solutions.py) | ≈ 5 s |
| 06 | Domain ByteLevel BPE on Repository Code & Docs | Bits-Per-Byte Model Evaluation vs Perplexity Flaw | [`06_solutions.py`](solutions/06_solutions.py) | ≈ 10 s |
| 🎯 | Mini-Project: Token Cost Auditor | | [`mini_project_reference.py`](solutions/mini_project_reference.py) | ≈ 12 s |

```bash
cd learning
# Run any individual solution:
uv run --offline python 07-tokenization/challenges/solutions/01_solutions.py
# Or verify all solutions at once:
for s in 07-tokenization/challenges/solutions/*.py; do
    echo "=== Running $s ==="
    PYTHONDONTWRITEBYTECODE=1 FAST_MODE=1 uv run --offline python "$s" || exit 1
done
```

---

## 01 · Text to Numbers: Chars, Words, and Bytes

[Open notebook](../01_text_to_numbers_chars_words_bytes.ipynb) · [Reference solution](solutions/01_solutions.py)

### 🧩 Challenge 1 — Classic Vectorizer Token-Pattern Audit & Hash-Collision Quantification

> Scikit-Learn's default `CountVectorizer` uses `token_pattern=r"(?u)\b\w\w+\b"`, which silently drops all single-character words ("a", "I") and single digits ("0"–"9").
> 1. Demonstrate how switching to an inclusive pattern `r"(?u)\b\w+\b"` restores single-character tokens.
> 2. Measure MurmurHash3 collision rates in `HashingVectorizer` as `n_features` sweeps from $2^6=64$ up to $2^{20}=1,048,576$ across a 2,000-term vocabulary, proving that $n\_features = 2^{20}$ reduces collisions to $< 0.5\%$.

<details><summary>💡 Hints</summary>

- Fit `CountVectorizer` with the default pattern and check which terms from `"I have a cat and 7 dogs"` are discarded.
- In `HashingVectorizer`, inspect the unique column indices returned by `.transform()` across terms.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- The default token pattern drops `'1'`, `'7'`, `'a'`, `'i'`, `'x'`, and `'y'`, shrinking vocabulary from 28 down to 22.
- In `HashingVectorizer`, collision rates collapse from $96.8\%$ at $n\_features=64$ down to $0.10\%$ at $n\_features=2^{20}$.

</details>

### 🧩 Challenge 2 — Unicode Normalization (NFC vs NFKC) Vocabulary Deduplication

> Unnormalized text causes identical human words to occupy multiple distinct vocabulary entries due to canonical variations (e.g. composed `'café'` vs decomposed `'cafe\u0301'`) and compatibility variations (e.g. typographic ligature `'\ufb01le'` vs `'file'`).
> Build a normalization pipeline comparing raw, NFC, and NFKC tokenization, proving that NFKC collapses compatibility ligatures and fullwidth characters into standard representations.

<details><summary>💡 Hints</summary>

- Use `unicodedata.normalize("NFC", text)` and `unicodedata.normalize("NFKC", text)`.
- Test against ligature `'\ufb01le'` ("file") and fullwidth `'\uff21pple'` ("Apple").

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Raw unnormalized vocabulary yields 17 distinct terms.
- NFC merges canonical accents, reducing vocabulary to 14 terms.
- NFKC resolves compatibility ligatures and fullwidth characters, reducing vocabulary to 10 terms (a $41\%$ vocabulary deduplication).

</details>

---

## 02 · BPE From Scratch

[Open notebook](../02_bpe_from_scratch.ipynb) · [Reference solution](solutions/02_solutions.py)

### 🧩 Challenge 1 — From-Scratch Byte-Level BPE & 1,000-String Unicode Round-Trip

> Build a complete byte-level Byte Pair Encoding (BPE) tokenizer from scratch using GPT-style regex pre-tokenization (`'s|'t|'re| ?\p{L}+| ?\p{N}+|...`).
> 1. Prove the **0-merge byte identity**: with 0 learned merges, `encode(s)` equals `list(s.encode("utf-8"))`.
> 2. Prove the **lossless round-trip guarantee**: `decode(encode(s)) == s` across 1,000 seeded random Unicode strings spanning ASCII, Latin accents, CJK ideographs, single/ZWJ emoji, combining diacritics, and zero-width characters.

<details><summary>💡 Hints</summary>

- Initialize vocabulary with the 256 individual byte values (`{i: bytes([i]) for i in range(256)}`).
- Maintain a merges dictionary `(p0, p1) -> new_id`. During encoding, greedily merge pairs in ascending order of learned merge rank.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- With 0 merges, 53 UTF-8 bytes encode into exactly 53 integer byte tokens.
- Across 1,000 seeded random Unicode strings with complex emoji ZWJ family sequences and CJK characters, the from-scratch BPE achieves 0 round-trip decoding failures.

</details>

### 🧩 Challenge 2 — Compression Monotonicity & Multilingual/Code Fertility Explosion

> 1. Evaluate held-out text compression across merge counts ($0, 20, 50, 100, 150$). Assert that held-out bytes-per-token is strictly monotonic non-decreasing as merges increase.
> 2. Train a BPE tokenizer on English literature only. Measure fertility (tokens per word) on English prose, Portuguese technical text, and Python code, proving how out-of-domain text suffers severe fertility explosion.

<details><summary>💡 Hints</summary>

- Held-out bytes-per-token is $\frac{\text{len}(text.encode("utf-8"))}{\text{len}(tokens)}$.
- Fertility is $\frac{\text{len}(tokens)}{\text{len}(text.split())}$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Held-out bytes-per-token increases monotonically from $1.000$ (0 merges) to $1.823$ (150 merges).
- An English-trained BPE exhibits a fertility of $2.33$ tokens/word on English, which explodes to $4.60$ tokens/word on Portuguese and $6.00$ tokens/word on Python code.

</details>

---

## 03 · Tokenizer Zoo: BPE, WordPiece, and Unigram

[Open notebook](../03_tokenizer_zoo_bpe_wordpiece_unigram.ipynb) · [Reference solution](solutions/03_solutions.py)

### 🧩 Challenge 1 — Subword Mechanics: WordPiece Likelihood, Unigram Viterbi & HF BPE

> 1. Implement the WordPiece pair scoring function: $\operatorname{score}(A, B) = \frac{\operatorname{count}(AB)}{\operatorname{count}(A)\operatorname{count}(B)}$, and implement greedy longest-match tokenization with `##` subword prefixes.
> 2. Implement Unigram LM segmentation using Viterbi dynamic programming given subword log-probabilities.
> 3. Verify that Hugging Face `tokenizers` ByteLevel BPE achieves 100% round-trip accuracy on 1,000 random Unicode strings.

<details><summary>💡 Hints</summary>

- In WordPiece, if any suffix cannot be matched in the vocabulary, the whole word falls back to `[UNK]`.
- In Unigram LM, $dp[j] = \max_{i < j} (dp[i] + \log p(text[i:j]))$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- WordPiece scores collocations like `('t', 'h')` ($0.000333$) orders of magnitude higher than unassociated frequent characters ($0.00000040$), correctly segmenting `"unbelievable"` into `['un', '##believ', '##able']`.
- Unigram Viterbi finds the optimal dynamic programming segmentation `['un', 'believ', 'able']`.
- Hugging Face `ByteLevel` BPE round-trips 1,000 complex Unicode strings with 0 errors.

</details>

### 🧩 Challenge 2 — Cross-Tokenizer Zoo Benchmark & Megatron-LM Scaling

> 1. Benchmark token counts across 6 tokenizers (`gpt2`, `cl100k_base`, `o200k_base`, `bert-base-uncased`, `t5-small`, `xlm-roberta-base`, `Qwen2.5-0.5B-Instruct`) on English, Portuguese, Japanese, and Python code.
> 2. Build a Megatron-LM scaling calculator computing embedding parameters ($V \cdot d_{\text{model}}$), LM-head FLOPs per step ($6 \cdot B \cdot s \cdot h \cdot V$), and 1,024-multiple padding.

<details><summary>💡 Hints</summary>

- Use `tiktoken.get_encoding` for OpenAI tokenizers and `learnkit.data.load_hf_tokenizer` for Hugging Face models.
- Megatron pads vocabulary size $V$ to $\lceil V / 1024 \rceil \times 1024$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Portuguese token tax vs English drops from $1.23\times$ on `gpt2` down to $1.05\times$ on `o200k_base`.
- Megatron-LM pads GPT-2's 50,257 vocabulary to 51,200 (a multiple of 1,024) for GEMM efficiency. At $d_{\text{model}}=2048$, LM-head FLOPs scale from $6.44 \times 10^{12}$ ($V=32\text{k}$) to $5.15 \times 10^{13}$ ($V=256\text{k}$) per step.

</details>

---

## 04 · Tokenization Failure Modes & Security

[Open notebook](../04_tokenization_failure_modes.ipynb) · [Reference solution](solutions/04_solutions.py)

### 🧩 Challenge 1 — Tokenization Security Sanitizer & Streaming UTF-8 Decoder

> 1. Build `sanitize_user_input`: perform NFKC normalization and strip invisible zero-width evasion characters (`\u200b`, `\u200c`, `\u200d`, `\ufeff`).
> 2. Demonstrate special-token injection defense in `SmolLM2-135M-Instruct`: show how user-typed `<|im_start|>` is parsed as a real control token unless `split_special_tokens=True` is passed.
> 3. Implement safe streaming UTF-8 decoding using `codecs.getincrementaldecoder("utf-8")` to prevent errors when multi-byte characters (e.g. emoji `'🚀'`) are split across token boundaries.

<details><summary>💡 Hints</summary>

- In `SmolLM2`, check if control token ID 1 (`<|im_start|>`) appears in `tok.encode(text)`.
- Use `codecs.getincrementaldecoder("utf-8")()` to buffer partial bytes across chunks.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Sanitizer strips `'d\u200be\u200bl\u200be\u200bt\u200be'` back to clean `'delete'`.
- Default Hugging Face tokenizer tokenizes `<|im_start|>` as control ID 1; setting `split_special_tokens=True` safely decomposes it into subword pieces.
- Incremental decoder seamlessly reconstructs split multi-byte emoji `'🚀'` where naive `.decode()` throws `UnicodeDecodeError`.

</details>

### 🧩 Challenge 2 — Under-Trained "Glitch" Token Discovery in SmolLM2

> Inspect the embedding weight matrix of `SmolLM2-135M-Instruct` ($49{,}152 \times 576$).
> Calculate the L2 norm distribution across all vocabulary tokens and identify statistically anomalous tokens exceeding the $3\sigma$ threshold ($\|e_i\|_2 > \mu + 3\sigma$).

<details><summary>💡 Hints</summary>

- Load `model.embed_tokens.weight` from cached safetensors using `safetensors.torch.load_file`.
- Compute `norms = embed_weight.norm(dim=-1)`.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Mean embedding norm is $3.2021$ with $\sigma = 0.5775$.
- 506 anomalous tokens exceed the $3\sigma$ threshold ($> 4.9346$), with outlier tokens reaching norms up to $7.5000$ ($7.44\sigma$ deviation).

</details>

---

## 05 · Tokens in Production: Budgeting, Chunking & Costing

[Open notebook](../05_tokens_in_production.ipynb) · [Reference solution](solutions/05_solutions.py)

### 🧩 Challenge 1 — Context Budget Allocation with 1,000-Trial Randomized Property Test

> Build a deterministic `ContextBudgetManager` that strictly reserves output tokens and prioritizes system instructions, recent conversation history, and retrieved RAG context without exceeding the context window limit.
> Prove correctness with a 1,000-trial randomized property test sweeping variable window sizes ($2\text{k}$–$32\text{k}$), output reserves, and request payloads.

<details><summary>💡 Hints</summary>

- `available = context_window - max_output_tokens - system_tokens - tool_tokens`.
- Allocate to conversation history from newest to oldest; allocate remaining tokens to RAG chunks in rank order.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Across 1,000 randomized trials, the manager records 0 budget violations (`total_committed <= context_window`).

</details>

### 🧩 Challenge 2 — Markdown Structure-Aware Chunker & Quadratic History Cost Model

> 1. Build a structure-aware Markdown chunker on repository docs that preserves ATX headers and code fences (never splitting a code block in half).
> 2. Model the cost of a 15-turn conversation: compare naive full history re-send ($O(T^2)$ quadratic growth) vs sliding-window trimming vs explicit prefix caching ($90\%$ discount on cached input tokens).

<details><summary>💡 Hints</summary>

- Check that the count of ` ``` ` in every emitted chunk is an even integer.
- Use `learnkit.meters.CostModel` to compute costs across turns.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Repository documentation splits into 9 chunks with 100% intact code fences.
- In a 15-turn chat, naive quadratic re-send costs $\$0.2981$, sliding window costs $\$0.2321$ ($22.1\%$ savings), and prefix caching costs $\$0.1631$ ($45.3\%$ total bill savings, and $90\%$ savings on the cached prefix).

</details>

---

## 06 · Train a Domain Tokenizer

[Open notebook](../06_train_a_domain_tokenizer.ipynb) · [Reference solution](solutions/06_solutions.py)

### 🧩 Challenge 1 — Domain ByteLevel BPE on Repository Code & Docs

> Train a custom ByteLevel BPE tokenizer on this repository's documentation and Python source code (`load_repo_corpus`).
> 1. Prove 100% lossless round-trip reconstruction on held-out test files.
> 2. Benchmark compression efficiency (bytes per token) against general-purpose `gpt2`.

<details><summary>💡 Hints</summary>

- Use Hugging Face `tokenizers.Tokenizer(models.BPE())` with `pre_tokenizers.ByteLevel(add_prefix_space=False)` and `BpeTrainer`.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Custom domain BPE ($V=1{,}000$) achieves 100% lossless reconstruction on held-out repository files.
- Domain BPE compresses repo code to $2.112$ bytes/token despite having a tiny 1,000-word vocabulary compared to GPT-2's 50,257-word vocabulary.

</details>

### 🧩 Challenge 2 — Bits-Per-Byte Model Evaluation vs Perplexity Cross-Vocab Flaw

> Train two `TinyGPT` models on the same corpus: Model A with domain BPE ($V=1{,}000$) and Model B with raw bytes ($V=256$).
> Demonstrate why comparing per-token perplexity across tokenizers is misleading, and verify that `learnkit.calculators.bits_per_byte` provides a true, fair comparison.

<details><summary>💡 Hints</summary>

- Per-token perplexity is $\exp(\mathcal{L})$.
- Bits-per-byte is $\frac{\mathcal{L} \times N_{\text{tokens}}}{N_{\text{bytes}} \times \ln(2)}$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Raw byte model B achieves a deceptively low per-token perplexity of $55.75$ vs Model A's $337.11$.
- However, Model A requires far fewer tokens, achieving a superior **Bits-Per-Byte of 4.93 BPB** vs Model B's **5.80 BPB**.

</details>

---

## 🎯 Mini-Project — Token Cost Auditor

[Reference solution](solutions/mini_project_reference.py)

### The task

Build an end-to-end production **Token Cost Auditor** pipeline. Ingest synthetic production traffic logs (`shared/fixtures/llm/07_token_audit.jsonl`), audit multi-tokenizer efficiency, quantify multilingual token taxes, evaluate 4 enterprise cost optimization levers, generate diagnostic charts, and emit an executive ROI audit report.

Your script must run offline in under 30 seconds on CPU:
1. **Multi-Tokenizer Efficiency Audit:** Audit token counts and bytes-per-token across 5 tokenizers (`gpt2`, `cl100k_base`, `o200k_base`, `Qwen2.5-0.5B-Instruct`, and `xlm-roberta-base`).
2. **Multilingual Token Tax Quantification:** Measure tokens per word across 8 languages (Arabic, German, English, Spanish, Hindi, Japanese, Portuguese, Chinese) to benchmark international token taxes.
3. **4 Enterprise Cost Optimization Levers:**
   - **Lever A (Baseline):** Uncached multi-turn chat + full RAG context.
   - **Lever B (Sliding Window):** Compact chat history to the last 3 turns.
   - **Lever C (Explicit Prefix Caching):** Cache system prompts and RAG documents at a 90% discount.
   - **Lever D (Batch API):** Route offline classification jobs at a 50% discount.
4. **Diagnostic Summary Figure:** Save a 3-panel chart to `.cache/artifacts/07/mini_project_token_auditor.png` (bytes/token, multilingual fertility, cost waterfall).
5. **Executive Audit Report:** Print a Markdown audit report detailing baseline vs optimized spend and ROI.

### Acceptance criteria

- [x] Must run completely offline with no network access (`shared/fixtures/llm/07_token_audit.jsonl`).
- [x] Must complete end-to-end execution in $< 30$ seconds on CPU.
- [x] Must benchmark all 5 tokenizers (`gpt2`, `cl100k_base`, `o200k_base`, `Qwen2.5`, `xlm-roberta`).
- [x] Must audit fertility across all 8 languages.
- [x] Combined optimization levers must demonstrate $\ge 20\%$ total monthly dollar savings vs baseline.
- [x] Multi-panel plot must be saved to `.cache/artifacts/07/mini_project_token_auditor.png`.
- [x] Executive Markdown Cost Audit Report must be printed to stdout.

### Grading rubric

| Grade | Criteria |
| :--- | :--- |
| **Exemplary (100%)** | Comprehensive multi-tokenizer audit across all 5 architectures; multilingual tax benchmarked across 8 languages showing modern 200k compression gains; all 4 enterprise levers modeled with exact mathematical formulations; combined savings $\ge 20\%$; multi-panel visualization saved with clean annotations; and professional executive audit report with actionable recommendations. |
| **Proficient (80%)** | Audits tokenizers and languages; models the 4 levers and demonstrates cost savings; diagnostic plot saved; executive report printed but lacks detailed per-language fertility analysis. |
| **Developing (50%)** | Script runs but evaluates fewer than 5 tokenizers, omits the Batch API or prefix caching levers, or fails to save the diagnostic figure. |
| **Incomplete (0%)** | Script crashes, attempts network downloads, or fails to implement the required auditing components. |
