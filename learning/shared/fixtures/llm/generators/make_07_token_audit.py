"""Generate the synthetic production prompt log fixture for Folder 07 Mini-Project.

Output: ``learning/shared/fixtures/llm/07_token_audit.jsonl`` — realistic traffic records
spanning multi-turn chat, RAG queries, multilingual prompts, agent tool executions,
and offline batch jobs for the "Token Cost Auditor" mini-project.

Every record is a **seeded simulation** of production LLM traffic; each record includes
detailed breakdown metadata (system prompt, retrieved RAG context, conversation history,
and user query) to allow auditing token distribution, measuring the multilingual token tax,
and quantifying savings across caching, window trimming, and batch API discounts.

Run from ``learning/``::

    uv run --offline python shared/fixtures/llm/generators/make_07_token_audit.py
"""

import learnkit  # noqa: F401, I001 (deliberately first: points caches at learning/.cache)

import json
from pathlib import Path

import numpy as np

from learnkit.llm import fixture_key
from learnkit.meters import approx_tokens

HERE = Path(__file__).resolve().parent  # learning/shared/fixtures/llm/generators
LEARNING = HERE.parents[3]
OUT = LEARNING / "shared" / "fixtures" / "llm" / "07_token_audit.jsonl"

SEED = 42
NOTE = "synthetic: production prompt traffic log for Token Cost Auditor"

# System prompts for different workload categories
SYSTEM_PROMPTS = {
    "coding_assistant": (
        "You are an expert Google Cloud AI and Python software engineering assistant. "
        "Provide concise, production-ready code with complete type annotations, docstrings, "
        "and error handling. Adhere strictly to PEP 8 and modern Python 3.12+ idioms."
    ),
    "rag_qa": (
        "You are a factual documentation assistant. Answer the user question strictly "
        "using only the provided reference documents. If the reference documents do not "
        "contain sufficient evidence to answer, state clearly that the answer cannot be determined. "
        "Do not hallucinate or extrapolate outside the provided context."
    ),
    "multilingual_translator": (
        "You are a professional enterprise multilingual localization specialist. "
        "Translate user queries accurately into natural enterprise phrasing while preserving "
        "technical nomenclature, product brands, and formatting."
    ),
    "agent_executor": (
        "You are an autonomous orchestrator operating within Google Cloud. You have access to "
        "the following tool definitions:\n"
        '{"tools": [{"name": "bigquery_query", "description": "Execute GoogleSQL query in BigQuery", '
        '"parameters": {"sql": "string"}}, '
        '{"name": "storage_list_buckets", "description": "List Cloud Storage buckets in project", '
        '"parameters": {"project_id": "string"}}, '
        '{"name": "vertex_predict", "description": "Send inference request to Vertex AI Endpoint", '
        '"parameters": {"endpoint_id": "string", "instances": "array"}}]}\n'
        "Select the appropriate tool, formulate the arguments as strict JSON, and await tool output."
    ),
    "batch_classifier": (
        "You are a high-throughput text classification service. Classify the incoming text into "
        "one of the following categories: [BILLING, TECHNICAL_ISSUE, SECURITY_ALERT, FEATURE_REQUEST, "
        "ACCOUNT_ACCESS]. Return valid JSON only with keys 'label' and 'confidence'."
    ),
}

# Real-world multilingual prompt templates for multilingual token tax analysis
MULTILINGUAL_SAMPLES = [
    ("en", "How do I configure explicit context caching in Google ADK for long system instructions?"),
    ("pt", "Como configuro o cache explícito de contexto no Google ADK para instruções de sistema longas?"),
    ("es", "¿Cómo configuro la caché de contexto explícita en Google ADK para instrucciones de sistema largas?"),
    ("de", "Wie konfiguriere ich explizites Kontext-Caching im Google ADK für lange Systemanweisungen?"),
    ("zh", "如何在 Google ADK 中为长系统指令配置显式上下文缓存？"),
    ("hi", "लंबी सिस्टम निर्देशों के लिए Google ADK में स्पष्ट संदर्भ कैशिंग कैसे कॉन्फ़िगर करें?"),
    ("ja", "長いシステム指示に対してGoogle ADKで明示的なコンテキストキャッシングを設定するにはどうすればよいですか？"),
    ("ar", "كيف أقوم بتكوين التخزين المؤقت الصريح للسياق في Google ADK لتعليمات النظام الطويلة؟"),
    ("en", "Explain the difference between byte-level BPE, WordPiece, and SentencePiece Unigram tokenization."),
    ("pt", "Explique a diferença entre a tokenização byte-level BPE, WordPiece e SentencePiece Unigram."),
    ("es", "Explique la diferencia entre la tokenización byte-level BPE, WordPiece y SentencePiece Unigram."),
    ("de", "Erklären Sie den Unterschied zwischen Byte-Level BPE, WordPiece und SentencePiece Unigram-Tokenisierung."),
    ("zh", "请解释字节级BPE、WordPiece与SentencePiece Unigram分词之间的区别。"),
    ("hi", "बाइट-स्तरीय BPE, WordPiece और SentencePiece Unigram टोकनाइज़ेशन के बीच अंतर स्पष्ट करें।"),
    ("ja", "バイトレベルBPE、WordPiece、SentencePiece Unigramトークン化の違いを説明してください。"),
    ("ar", "اشرح الفرق بين ترميز BPE على مستوى البايت وWordPiece وSentencePiece Unigram."),
]

RAG_PASSAGES = [
    (
        "Context Caching in Gemini 2.5:\n"
        "Context caching reduces costs and latency when reusing the same content across multiple API calls. "
        "Gemini supports implicit caching for prompts exceeding model-specific token thresholds, "
        "and explicit caching using CachedContent resources with an explicit Time-To-Live (TTL). "
        "Cached input tokens receive up to a 90% discount compared to uncached input tokens."
    ),
    (
        "Tokenization Mechanics in Modern LLMs:\n"
        "Modern LLMs use subword tokenization based on byte-level Byte Pair Encoding (BPE) or Unigram LM. "
        "Because tokenizers operate on UTF-8 bytes, non-ASCII scripts requiring multiple bytes per character "
        "often yield significantly higher fertility rates (tokens per word), creating a multilingual token tax."
    ),
    (
        "Batch API Operations:\n"
        "The Vertex AI and Gemini Batch API provides an asynchronous processing endpoint for non-interactive "
        "workloads. Requests submitted through the Batch API run at a 50% discount on both input and output tokens "
        "with a completion service-level target of 24 hours."
    ),
    (
        "Megatron-LM Parameter and FLOP Scaling:\n"
        "Transformer parameters scale with vocabulary size V as h * V for the token embedding and LM head. "
        "Logits calculation FLOPs scale as 6 * B * s * h * V per training step. "
        "Megatron-LM pads vocabularies to multiples of 1024 for maximum GEMM tensor core efficiency."
    ),
]


def generate_records() -> list[dict]:
    rng = np.random.default_rng(SEED)
    records: list[dict] = []
    req_counter = 0

    # 1. Multi-turn Chat Conversations (50 sessions, each 2 to 5 turns => ~120 records)
    for sess_idx in range(1, 41):
        session_id = f"sess_{sess_idx:03d}"
        system_text = SYSTEM_PROMPTS["coding_assistant"]
        history_turns: list[tuple[str, str]] = []
        n_turns = rng.integers(2, 6)

        turn_queries = [
            "How do I initialize an ADK LlmAgent with structured JSON schema output?",
            "Can you show how to attach a custom stateful ToolContext tool to it?",
            "How do we handle tool errors gracefully without crashing the conversation loop?",
            "What is the recommended pattern for testing this agent with synthetic fixtures offline?",
            "Can you write a pytest test case verifying the mock tool response?",
        ]

        for turn in range(n_turns):
            req_counter += 1
            query = turn_queries[turn % len(turn_queries)]
            # History is serialized previous turns
            history_str = ""
            if history_turns:
                history_blocks = []
                for prev_u, prev_a in history_turns:
                    history_blocks.append(f"User: {prev_u}\nAssistant: {prev_a}")
                history_str = "\n\n".join(history_blocks)

            prompt_parts = []
            if history_str:
                prompt_parts.append(f"Conversation History:\n{history_str}")
            prompt_parts.append(f"User: {query}")
            full_prompt = "\n\n".join(prompt_parts)

            response_text = (
                f"Understood. For turn {turn + 1}, here is the recommended implementation:\n"
                f"Use `google.adk.agents.LlmAgent` with `output_schema` and implement safe error boundaries. "
                f"This guarantees robust session handling and deterministic schema conformance."
            )

            # Record turn
            in_tok = approx_tokens(system_text) + approx_tokens(full_prompt)
            out_tok = approx_tokens(response_text)
            records.append({
                "key": fixture_key(full_prompt, system_text),
                "request_id": f"req_{req_counter:04d}",
                "session_id": session_id,
                "turn_index": turn + 1,
                "category": "multi_turn_chat",
                "workload_type": "online",
                "language": "en",
                "system": system_text,
                "rag_context": "",
                "history": history_str,
                "user_query": query,
                "prompt": full_prompt,
                "response": response_text,
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "latency_s": round(float(rng.uniform(0.35, 1.45)), 3),
                "model": "synthetic",
                "note": NOTE,
            })

            history_turns.append((query, response_text))

    # 2. RAG Queries (50 records)
    for rag_idx in range(50):
        req_counter += 1
        system_text = SYSTEM_PROMPTS["rag_qa"]
        passage = RAG_PASSAGES[rag_idx % len(RAG_PASSAGES)]
        query = f"Based on the documentation, what are the primary architectural rules for workload #{rag_idx + 1}?"
        full_prompt = f"Reference Documents:\n{passage}\n\nQuestion: {query}"
        response_text = (
            f"Based strictly on the provided documentation: Workload #{rag_idx + 1} must follow "
            f"the documented caching thresholds, subword byte representation rules, and 50% Batch API discounts."
        )
        in_tok = approx_tokens(system_text) + approx_tokens(full_prompt)
        out_tok = approx_tokens(response_text)
        records.append({
            "key": fixture_key(full_prompt, system_text),
            "request_id": f"req_{req_counter:04d}",
            "session_id": f"rag_{rag_idx + 1:03d}",
            "turn_index": 1,
            "category": "rag_query",
            "workload_type": "online",
            "language": "en",
            "system": system_text,
            "rag_context": passage,
            "history": "",
            "user_query": query,
            "prompt": full_prompt,
            "response": response_text,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "latency_s": round(float(rng.uniform(0.5, 1.8)), 3),
            "model": "synthetic",
            "note": NOTE,
        })

    # 3. Multilingual Queries (32 records across 8 languages)
    for lang, prompt_text in MULTILINGUAL_SAMPLES * 2:
        req_counter += 1
        system_text = SYSTEM_PROMPTS["multilingual_translator"]
        full_prompt = f"User Query [{lang}]: {prompt_text}"
        response_text = f"Localized Technical Analysis ({lang}): Confirmed valid enterprise query regarding token optimization."
        in_tok = approx_tokens(system_text) + approx_tokens(full_prompt)
        out_tok = approx_tokens(response_text)
        records.append({
            "key": fixture_key(full_prompt, system_text),
            "request_id": f"req_{req_counter:04d}",
            "session_id": f"ml_{req_counter:03d}",
            "turn_index": 1,
            "category": "multilingual",
            "workload_type": "online",
            "language": lang,
            "system": system_text,
            "rag_context": "",
            "history": "",
            "user_query": prompt_text,
            "prompt": full_prompt,
            "response": response_text,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "latency_s": round(float(rng.uniform(0.4, 1.2)), 3),
            "model": "synthetic",
            "note": NOTE,
        })

    # 4. Agent Tool Orchestration Calls (30 records)
    for agent_idx in range(30):
        req_counter += 1
        system_text = SYSTEM_PROMPTS["agent_executor"]
        user_goal = f"Execute scheduled data health check on BigQuery dataset 'analytics_prod_{agent_idx + 1}'."
        full_prompt = f"User Request: {user_goal}"
        ds_name = f"analytics_prod_{agent_idx + 1}"
        query_sql = f"SELECT COUNT(*) FROM `project.{ds_name}.__TABLES__`"  # noqa: S608
        response_text = json.dumps({"tool_call": "bigquery_query", "parameters": {"sql": query_sql}})
        in_tok = approx_tokens(system_text) + approx_tokens(full_prompt)
        out_tok = approx_tokens(response_text)
        records.append({
            "key": fixture_key(full_prompt, system_text),
            "request_id": f"req_{req_counter:04d}",
            "session_id": f"agent_{agent_idx + 1:03d}",
            "turn_index": 1,
            "category": "agent_call",
            "workload_type": "online",
            "language": "en",
            "system": system_text,
            "rag_context": "",
            "history": "",
            "user_query": user_goal,
            "prompt": full_prompt,
            "response": response_text,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "latency_s": round(float(rng.uniform(0.6, 2.1)), 3),
            "model": "synthetic",
            "note": NOTE,
        })

    # 5. Offline Batch Processing Jobs (40 records)
    for batch_idx in range(40):
        req_counter += 1
        system_text = SYSTEM_PROMPTS["batch_classifier"]
        ticket_body = (
            f"Customer ticket #{1000 + batch_idx}: Our automated pipeline failed with error code 503 "
            f"during nightly sync. Please check database permissions on Cloud SQL instance #{batch_idx}."
        )
        full_prompt = f"Input Ticket:\n{ticket_body}"
        response_text = '{"label": "TECHNICAL_ISSUE", "confidence": 0.985}'
        in_tok = approx_tokens(system_text) + approx_tokens(full_prompt)
        out_tok = approx_tokens(response_text)
        records.append({
            "key": fixture_key(full_prompt, system_text),
            "request_id": f"req_{req_counter:04d}",
            "session_id": f"batch_{batch_idx + 1:03d}",
            "turn_index": 1,
            "category": "batch_job",
            "workload_type": "offline_batch",
            "language": "en",
            "system": system_text,
            "rag_context": "",
            "history": "",
            "user_query": ticket_body,
            "prompt": full_prompt,
            "response": response_text,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "latency_s": round(float(rng.uniform(1.2, 3.5)), 3),
            "model": "synthetic",
            "note": NOTE,
        })

    return records


def main() -> None:
    records = generate_records()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"Generated {len(records)} records in {OUT}")


if __name__ == "__main__":
    main()
