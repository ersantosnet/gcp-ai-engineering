# 07 · Tokenization

> **Core question:** *How does text (and images, audio and video) become the integer sequences a model actually sees — and what breaks because of it?*

**Status:** ✅ Complete — 7 notebooks (three ⚡ express, one ☁️) · last verified 2026-10-19 · [roadmap §5](../roadmap.md#folder-07-tokenization)

> [!WARNING]
> **NotebookLM Grounding Unavailable (partial):** new NotebookLM queries could not be run while this folder
> was built (the NotebookLM CLI could not authenticate). Tier 1 facts below come from answers fetched during
> planning; everything else falls back to Tier 2 (official documentation and papers, linked inline) and
> Tier 3 (pre-training memory, checked by executable assertions in the notebooks). Run `notebooklm login`
> to restore Tier 1 grounding.

## The idea in 60 seconds

Language models do not read characters, words, or sentences. They operate strictly on sequences of discrete integer token IDs.

How text turns into integers determines almost everything about model behavior, cost, and latency:
1. **Characters vs Words vs Subwords:** Character vocabularies are tiny (≈ 256 bytes) but make sequences 4× longer, driving quadratic attention costs through the roof. Word vocabularies explode to millions of words, creating giant embedding matrices that still choke on typos and new words (Out-Of-Vocabulary, OOV).
2. **Byte-Level Subwords (BPE & Unigram):** Modern LLMs (GPT, Llama, Gemma, Qwen) start with the 256 UTF-8 bytes and iteratively merge frequent pairs into subwords. This guarantees that **any string in any human language or binary encoding can be represented without ever hitting an [UNK] token**.
3. **The Token Tax:** English text compresses into roughly 4 characters per token. Non-Latin scripts (Hindi, Japanese, Arabic, Cyrillic) and languages with rich morphology (Portuguese, Turkish) often require 2–4× more tokens to convey the exact same meaning, inflating cost and latency.
4. **Tokenization Failure Modes:** Many famous LLM quirks are not reasoning flaws — they are tokenization artifacts. Models struggle to count letters in "strawberry" because "straw" and "berry" are atomic single tokens; arithmetic fails when multi-digit numbers are chunked arbitrarily; and unescaped prompt strings enable special-token injection attacks.
5. **Production Token Economics:** Tokens govern billing, context windows, and latency. Managing context budgets, using chat templates properly, trimming conversational history, and applying explicit prefix caching (saving up to 90% on cached input tokens) are foundational AI engineering disciplines.

## Concept map

```mermaid
flowchart LR
    A["01 Text to Numbers<br/>(Unicode, UTF-8, CountVectorizer, HashingTrick)"] --> B["02 ⚡ BPE From Scratch<br/>(Regex pre-split, pair merges, 1000-sample round trip)"]
    B --> C["03 ⚡ Tokenizer Zoo<br/>(BPE vs WordPiece vs Unigram, multilingual token tax)"]
    C --> D["04 Failure Modes & Security<br/>(Letter counting, injection defense, glitch tokens)"]
    D --> E["05 ⚡ Production Engineering<br/>(Chat templates, chunking, budgeting, caching math)"]
    E --> F["06 Domain Tokenizers<br/>(Train BPE on code/docs, bits-per-byte evaluation)"]
    F --> G["07 ☁️ Scale on GCP Gemini<br/>(count_tokens, CachedContent, Batch API, Spark ML)"]
    E --> H["🎯 Mini-Project: Token Cost Auditor<br/>(Traffic audit, multilingual tax, 4-lever cost savings)"]
    G --> H
```

## Why an AI engineer cares

1. **Tokens dictate API bills, TTFT, and context limits.**
   - Pricing across frontier APIs is metered per million tokens. The initial prompt ingestion phase (prefill) is compute-bound, while token generation (decode) is memory-bandwidth bound.
   - Re-sending full conversational histories causes cumulative input tokens to grow quadratically ($O(T^2)$). Applying **explicit prefix caching** slashes cached input token costs by up to **90%** (Tier 1).
2. **Vocabulary size is a direct architectural and FLOP trade-off.**
   - Embedding and LM-head parameters scale linearly as $h \cdot V$. The final classification layer logits cost approximately $6 \cdot B \cdot s \cdot h \cdot V$ FLOPs per training step (Tier 1, Megatron-LM).
   - Megatron-LM pads vocabularies to multiples of 1,024 (e.g. padding GPT-2's 50,257 to 51,200) for maximum GEMM tensor-core efficiency (Tier 1).
3. **The multilingual token tax causes unfair global economics.**
   - English-centric tokenizers split non-Latin scripts into fragmented byte sequences, imposing a 2–4× cost and latency penalty on international users. Modern large-vocabulary tokenizers (o200k, Gemma 262k, XLM-R 250k) dramatically compress this tax.
4. **Tokenization security is the first line of defense.**
   - Attackers inject raw control strings like `<|im_start|>` or `<|endoftext|>` into user prompts. Failing to pass `split_special_tokens=True` in Hugging Face or unhandled special tokens in `tiktoken` allows prompt boundary hijacking.
   - Zero-width spaces (`\u200b`) and homoglyphs evade regex firewalls and content moderators unless stripped via strict NFKC normalization.
5. **Cross-tokenizer model comparisons require Bits-Per-Byte.**
   - Cross-entropy loss in nats per token and raw perplexity ($\text{PPL} = \exp(\mathcal{L})$) are **mathematically non-comparable** across models with different tokenizers. A model with a tiny 256-byte vocabulary achieves an artificially low perplexity while requiring 3× more tokens. Evaluating **bits-per-byte** (`learnkit.calculators.bits_per_byte`) provides the only rigorous, tokenizer-independent metric.

## Express Track vs Full Track

- **⚡ Express Track (Notebooks 02 → 03 → 05, ~2.5 hours):** Implements byte-level BPE from scratch with 1,000-sample lossless round-trip assertions, benchmarks fertility across the Tokenizer Zoo (`gpt2`, `bert`, `t5`, `xlm-roberta`, `Qwen2.5`, `o200k`), and masters production context budgeting, chat templates, chunking, and prefix caching economics.
- **Full Track (Notebooks 01–07 + Mini-Project, ~6 hours):** Comprehensive journey from classical vectorizers, hash collisions, and Unicode normalization (NFC/NFKC) to adversarial token injection defense, under-trained glitch token discovery in `SmolLM2-135M`, domain BPE training on repository source code, bits-per-byte validation on `TinyGPT`, and enterprise scaling with Gemini `CachedContent` and PySpark 4.2 feature pipelines.

## Notebooks

| # | Notebook | What you build | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 | [`01_text_to_numbers_chars_words_bytes.ipynb`](01_text_to_numbers_chars_words_bytes.ipynb) | Character, word, and byte vocabularies; Unicode code points vs UTF-8 bytes; NFC vs NFKC normalization; silent token dropping in Scikit-Learn `CountVectorizer` (`(?u)\b\w\w+\b`); MurmurHash3 collision rates in `HashingVectorizer` across $2^6$ to $2^{20}$ | 45 min | ≈ 20 s | Python fundamentals |
| 2 ⚡ | [`02_bpe_from_scratch.ipynb`](02_bpe_from_scratch.ipynb) | Byte-level BPE trainer, encoder, and decoder with GPT-style regex pre-tokenization; 0-merge UTF-8 byte identity; 1,000-sample randomized Unicode round-trip property test; monotonic compression curve; Portuguese & code fertility explosion break-it | 55 min | ≈ 25 s | Notebook 01, basic regex |
| 3 ⚡ | [`03_tokenizer_zoo_bpe_wordpiece_unigram.ipynb`](03_tokenizer_zoo_bpe_wordpiece_unigram.ipynb) | WordPiece likelihood scorer & greedy tokenizer; Unigram LM Viterbi segmenter; Hugging Face `ByteLevel` BPE 1,000-sample round trip; 6-tokenizer zoo benchmark (`gpt2`, `bert`, `t5`, `xlm-roberta`, `Qwen2.5`, `o200k`); Megatron $6 \cdot B \cdot s \cdot h \cdot V$ FLOPs and 1024-padding | 60 min | ≈ 30 s | Notebook 02, subword algorithms |
| 4 | [`04_tokenization_failure_modes.ipynb`](04_tokenization_failure_modes.ipynb) | Letter-counting ("strawberry") and number chunking diagnostics; special-token injection defense (`split_special_tokens=True`); NFKC zero-width stripping sanitizer; streaming multi-byte UTF-8 decoding with `codecs`; 3-sigma glitch token discovery in `SmolLM2-135M` | 50 min | ≈ 25 s | Notebooks 02 & 03 |
| 5 ⚡ | [`05_tokens_in_production.ipynb`](05_tokens_in_production.ipynb) | Chat templates (`apply_chat_template`), BOS/EOS, padding side & attention masks; structure-aware Markdown chunking on repository docs; randomized 1,000-trial `ContextBudgetManager` property test; $O(T^2)$ quadratic history vs sliding window & explicit prefix caching (90% discount) | 60 min | ≈ 30 s | Notebook 03, production APIs |
| 6 | [`06_train_a_domain_tokenizer.ipynb`](06_train_a_domain_tokenizer.ipynb) | Train domain ByteLevel BPE tokenizer with Hugging Face `tokenizers` on repo docs and code; lossless round-trip validation; compression gains vs `gpt2`; train `TinyGPT` with both tokenizers and prove why per-token perplexity fails while bits-per-byte succeeds | 60 min | ≈ 2 min | Notebooks 02, 03, Folder 06 TinyGPT |
| 7 ☁️ | [`07_scale_on_gcp_gemini_tokens.ipynb`](07_scale_on_gcp_gemini_tokens.ipynb) | Gemini `count_tokens` & `usage_metadata`; multimodal token rules (384 px image = 258 tok, video 263 tok/s, audio 32 tok/s, PDF 258/page); implicit caching vs explicit `CachedContent` with TTL; Batch API (50% discount); PySpark 4.2 text pipeline (`RegexTokenizer` -> `NGram` -> `HashingTF`) | 45 min | not run in CI (cloud) | GCP billing-enabled project |

**🎯 Mini-project — "Token cost auditor":** Ingest synthetic production traffic logs, audit token counts and bytes-per-token across 5 tokenizers, measure multilingual fertility taxes across 8 languages, quantify enterprise cost savings across sliding-window trimming, explicit prefix caching (90% discount), and Batch API routing (50% discount), save multi-panel diagnostic figures, and emit an executive ROI audit report. Full brief and rubric in [`challenges/README.md`](challenges/README.md).

## How to run

```bash
cd learning
uv sync --group tokenization
uv run --group dev jupyter lab --ip 127.0.0.1 --port 8888 --no-browser
```

To run all challenge solutions and verify parity:

```bash
for s in 07-tokenization/challenges/solutions/*.py; do
    echo "=== Running $s ==="
    PYTHONDONTWRITEBYTECODE=1 FAST_MODE=1 uv run --offline python "$s" || exit 1
done
```

`FAST_MODE=1` (default) keeps every notebook and solution script under 30 seconds on CPU; `FAST_MODE=0` runs full corpus sweeps.

## Glossary

| Term | Meaning |
| :--- | :--- |
| **Token** | The atomic discrete unit of text processed by a language model, represented as a non-negative integer ID. |
| **Byte Pair Encoding (BPE)** | A bottom-up subword algorithm starting from base bytes (256) that iteratively merges the most frequent adjacent pair into a new token. |
| **WordPiece** | A subword algorithm that merges pairs maximizing the likelihood ratio $\frac{\operatorname{count}(AB)}{\operatorname{count}(A)\operatorname{count}(B)}$, using greedy longest-match segmentation with `##` subword prefixes. |
| **Unigram LM** | A top-down subword algorithm that starts with a large seed vocabulary and iteratively prunes subwords that least decrease training corpus likelihood, segmenting via Viterbi dynamic programming. |
| **Fertility** | The ratio of tokens generated per source word ($\text{tokens} / \text{words}$). Lower fertility indicates higher compression efficiency. |
| **Bytes-Per-Token (BPT)** | Total UTF-8 bytes divided by total tokens ($\text{bytes} / \text{tokens}$). A higher value denotes greater text compression. |
| **Bits-Per-Byte (BPB)** | Tokenizer-independent cross-entropy: $\frac{\mathcal{L}_{\text{nats/tok}} \cdot N_{\text{tokens}}}{N_{\text{bytes}} \cdot \ln(2)}$. The gold standard for comparing models across different tokenizers. |
| **Prefix Caching** | Caching the Key-Value (KV) activations of static prompt prefixes (system prompts, few-shot examples, RAG documents) to eliminate prefill latency and capture up to a 90% input token discount. |
| **Special-Token Injection** | An attack where an adversarial user enters special control strings (e.g. `<\|im_start\|>`) to hijack prompt structure, mitigated by setting `split_special_tokens=True`. |
| **Glitch / Under-Trained Token** | Tokens present in a model's vocabulary that appeared zero or very few times in the pretraining corpus, leaving their embedding vectors with anomalous L2 norms that trigger unpredictable generation loops. |

## Common misconceptions

- ❌ *Misconception:* "A word is always one token."
  - ✅ **Reality:** Modern subword tokenizers split words into smaller pieces based on frequency. Common words like "the" are single tokens, but rare words, compound words, technical identifiers (`calculate_loss`), and inflected words are split into multiple subwords (Notebooks 01, 02).
- ❌ *Misconception:* "A model with lower per-token perplexity is automatically better than another model."
  - ✅ **Reality:** Per-token perplexity depends directly on vocabulary size. A raw byte tokenizer ($V=256$) achieves artificially low perplexity while requiring 3× more tokens per sentence. You must evaluate **bits-per-byte** (`learnkit.calculators.bits_per_byte`) to compare models fairly (Notebook 06).
- ❌ *Misconception:* "Subword tokenizers can produce out-of-vocabulary [UNK] tokens on strange characters."
  - ✅ **Reality:** Modern **byte-level** tokenizers initialize their vocabulary with all 256 individual UTF-8 byte values ($0..255$). Any arbitrary byte sequence, emoji, or non-Latin glyph decomposes into valid byte tokens, guaranteeing 100% vocabulary coverage without `[UNK]` tokens (Notebooks 02, 03).
- ❌ *Misconception:* "Chat history can be appended indefinitely because models have long context windows."
  - ✅ **Reality:** Appending uncompressed conversation history causes cumulative input tokens to grow quadratically ($O(T^2)$), driving serving costs and latency up rapidly. AI engineers mitigate this using sliding-window compaction and explicit prefix caching (Notebook 05).

## Data and model licenses

| Asset | Source / Model ID | License | Usage in this folder |
| :--- | :--- | :--- | :--- |
| **Repository Snapshot** | `learnkit.data.load_repo_corpus("docs")` / `("code")` | Apache-2.0 | Domain tokenizer training (07/06), structure-aware chunking (07/05) |
| **Tiny Shakespeare** | `learnkit.data.load_tiny_shakespeare()` | Public Domain | BPE from-scratch training (07/02), Bits-per-byte TinyGPT training (07/06) |
| **Synthetic Token Audit Log** | `shared/fixtures/llm/07_token_audit.jsonl` | Apache-2.0 | Token Cost Auditor mini-project reference pipeline |
| **tiktoken** | `gpt2`, `cl100k_base`, `o200k_base` | MIT | BPE pre-tokenization, tokenizer zoo benchmarks, token budgeting |
| **SmolLM2-135M-Instruct** | `HuggingFaceTB/SmolLM2-135M-Instruct` | Apache-2.0 | Chat template validation (07/05), under-trained glitch token analysis (07/04) |
| **Qwen2.5-0.5B-Instruct** | `Qwen/Qwen2.5-0.5B-Instruct` | Apache-2.0 | Multilingual token zoo benchmarking (07/03), mini-project audit |
| **XLM-RoBERTa** | `FacebookAI/xlm-roberta-base` | MIT | 250k multilingual SentencePiece zoo benchmark (07/03) |
| **BERT / T5** | `bert-base-uncased`, `t5-small` | Apache-2.0 | WordPiece and Unigram LM zoo comparison (07/03) |

## Official Documentation Links

| Topic | Official Documentation | Key Concepts & APIs Covered |
| :--- | :--- | :--- |
| **OpenAI tiktoken** | [tiktoken GitHub](https://github.com/openai/tiktoken) | `tiktoken.get_encoding`, `o200k_base`, `cl100k_base`, regex pre-split pattern, `disallowed_special` |
| **Hugging Face Tokenizers** | [Hugging Face Tokenizers Documentation](https://huggingface.co/docs/tokenizers) | `pre_tokenizers.ByteLevel`, `decoders.ByteLevel`, `trainers.BpeTrainer`, pipeline architecture |
| **Google SentencePiece** | [Google SentencePiece GitHub](https://github.com/google/sentencepiece) | Kudo & Richardson (2018), Unigram language model tokenization, language-independent subwords |
| **Unicode Consortium** | [Unicode Standard Annex #15 (TR15)](https://unicode.org/reports/tr15/) | NFC canonical composition, NFKC compatibility composition, zero-width characters, homoglyphs |
| **Subword NMT (BPE)** | [Sennrich et al. (2016) Paper](https://arxiv.org/abs/1508.07909) | Neural Machine Translation subword units, iterative pair frequency counting |
| **Google WordPiece** | [Wu et al. (2016) GNMT Paper](https://arxiv.org/abs/1609.08144) | Likelihood-ratio pair scoring, greedy longest-match tokenization with `##` prefix |
| **Tokenizer Unfairness** | [Petrov et al. (2023) Paper](https://arxiv.org/abs/2305.15425) | Multilingual token tax, fertility disparity across non-Latin writing systems |
| **Under-Trained Glitch Tokens** | [Land & Bartolo (2024) Paper](https://arxiv.org/abs/2405.05417) | Embedding norm anomalies, vocabulary artifacts, anomalous LLM completions |
| **Google Gemini Tokens** | [Gemini API Token Documentation](https://ai.google.dev/gemini-api/docs/tokens) | `count_tokens`, `usage_metadata`, multimodal token counting rules, `LocalTokenizer` |
| **Google Gemini Caching** | [Gemini Context Caching Guide](https://ai.google.dev/gemini-api/docs/caching) | `CachedContent`, TTL lifecycle, implicit vs explicit caching, 90% input discount |
| **Google Gemini Batch API** | [Gemini Batch API Documentation](https://ai.google.dev/gemini-api/docs/batch-mode) | Asynchronous inference endpoints, 50% discount on input and output tokens |
| **Apache Spark ML Feature** | [Spark ML Feature Extraction Guide](https://spark.apache.org/docs/latest/ml-features.html) | `RegexTokenizer`, `StopWordsRemover`, `NGram`, `HashingTF`, `CountVectorizer`, `IDF` |

## Grounding

| Tier | Source | What it grounds |
| :--- | :--- | :--- |
| **Tier 1** | *Building LLMs* (`ac67d8d6-58c1-4a3c-b4f9-44d2281de43c`) | FineWeb token counts with the GPT-2 tokenizer (≈ 36T raw filtered to 15T tokens); vocabulary parameter formula $h \cdot V$ and Megatron LM-head FLOPs $6 \cdot B \cdot s \cdot h \cdot V$; Megatron padding to multiples of 1,024 (50,257 → 51,200) for GEMM efficiency; tokens-per-character filtering for extreme-tokenized documents |
| **Tier 1** | *Google ADK + AI Engineering* (`d62a5c59-f34a-41f2-b678-0a98c6c50a5f`) | Gemini token counting heuristics (≈ 4 chars/token, 100 tokens ≈ 60–80 words; images ≤ 384 px = 258 tokens, larger tiled into 768×768 tiles × 258; video 263 tok/s; audio 32 tok/s; PDF 258 tok/page); `count_tokens` & `usage_metadata`; context caching thresholds and 90% discount; Batch API 50% discount |
| **Tier 1** | *Scikit-Learn: Preprocessing, Pipelines & Metrics* (`cfcd4add-daa0-4799-a6bb-4d71b6f521bc`) | `CountVectorizer`, `TfidfVectorizer`, `HashingVectorizer`; default token pattern `(?u)\b\w\w+\b` silently dropping single characters; MurmurHash3 collision properties with `n_features` $= 2^{20}$ |
| **Tier 1** | *Apache Spark ML & PySpark ML* (`5d109c20-3294-4e42-9e5d-4b566ef57f6f`) | Distributed text processing pipelines: `RegexTokenizer` (`pattern="\\s+"`, `gaps=True`), `StopWordsRemover`, `NGram`, `HashingTF` (`numFeatures=262144`), `IDF` |
| **Tier 2** | Official Docs & Papers (linked above) | tiktoken (OpenAI), Hugging Face `tokenizers`, SentencePiece, Unicode TR15, Sennrich et al. (2016), Wu et al. (2016), Kudo (2018), Petrov et al. (2023), Land & Bartolo (2024), Gemma 3 Technical Report (arXiv:2503.19786) |
| **Tier 3** | Pre-training memory | Pedagogical progression, synthetic prompt logs, test fixtures, and mathematical assertions |

## Go deeper in this repository

- [`demos/adk-context-caching/`](../../demos/adk-context-caching/) — Production implementation of implicit vs explicit context caching in Google ADK with Gemini `CachedContent` and 90% token discounts.
- [`demos/adk-model-routing/`](../../demos/adk-model-routing/) — Semantic and rule-based model routing saving up to 94% on token expenditures.
- [`workshops/apache-spark-ml/`](../../workshops/apache-spark-ml/) — End-to-end PySpark 4.2 feature extraction and distributed ML pipelines on Google Cloud Dataproc.
