# Cheatsheet 01 — `LlmAgent`, `App`, and `GenerateContentConfig`

> [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Lecture 01](../lectures/01_agent_foundations_on_vertex_ai.md) | [Architecture 01](../architectures/01_agent_foundations_and_event_loop_topology.md)

Quick-reference API card for defining clean, warning-free ADK `2.15.0` agents on Vertex AI (`m01_agent_foundations` and `m02_structured_contracts`).

## 1. `LlmAgent` Core Parameters (`google.adk.agents.LlmAgent`)

| Parameter | Type / Accepted Values | Default | Production Rule & Gotchas |
| :--- | :--- | :--- | :--- |
| `name` | `str` (valid Python identifier) | Required | Must match `[A-Za-z_][A-Za-z0-9_]*`; `"user"` is reserved and rejected by ADK validation. |
| `model` | `str` or `BaseLlm` | Inherited / unset | Default to `"gemini-3.8-flash"` on Vertex AI; override via `patch_agent_models()` only in `--offline` tests. |
| `description` | `str` | `""` | Concise capability summary; critical when the agent is exposed via `AgentTool` or delegation. |
| `instruction` | `str` or `InstructionProvider` | `""` | Supports `{key}` (strict) and `{key?}` (optional) state templating, or a callable `(ReadonlyContext) -> str`. |
| `global_instruction` | `str` or `InstructionProvider` | `""` | Root-agent instruction prepended across sub-agents; prefer `GlobalInstructionPlugin` at `App` scope in larger apps. |
| `static_instruction` | `ContentUnion` or `None` | `None` | Unchanging system prefix eligible for Vertex AI context caching (covered in Advanced `l03_1`). |
| `tools` | `list[ToolUnion]` | `[]` | Accepts plain Python functions, `FunctionTool`, `BaseToolset` (`BigQueryToolset`, `McpToolset`), `AgentTool`, or built-ins. |
| `generate_content_config` | `types.GenerateContentConfig` | `None` | Controls `temperature`, `top_p`, `max_output_tokens`, `safety_settings`, `thinking_config`, and `labels`. |
| `input_schema` | `type[BaseModel]` or `None` | `None` | Validated pre-LLM on root agents by `BaseNode._validate_input_data()` (raises `ValidationError` on invalid input). |
| `output_schema` | `type[BaseModel]` or `None` | `None` | Enforces structured JSON output; **CAN** combine with `tools` in ADK `2.x` via injected `set_model_response` tool. |
| `output_key` | `str` or `None` | `None` | Automatically stores the final agent text or validated JSON dictionary in `session.state[output_key]`. |
| `mode` | `'chat'`, `'task'`, `'single_turn'` | `'chat'` | Controls delegation and turn-completion semantics (NOT Pydantic schema strictness). |
| `include_contents` | `'default'` or `'none'` | `'default'` | Set `'none'` for stateless specialist tools that should not inherit prior chat history. |
| `code_executor` | `BaseCodeExecutor` or `None` | `None` | Use `BuiltInCodeExecutor()` in Basics (`l03_5`); never use deprecated `VertexAiCodeExecutor`. |
| `sub_agents` | `list[BaseAgent]` | `[]` | Registers child agents for `transfer_to_agent` routing (covered in Intermediate `m03`). |
| `disallow_transfer_to_parent` | `bool` | `False` | Prevents a specialist sub-agent from transferring control back to its parent unexpectedly. |
| `disallow_transfer_to_peers` | `bool` | `False` | Prevents lateral transfers among sibling specialists when strict hub-and-spoke routing is desired. |
| `retry_config` | `RetryConfig` or `None` | `None` | Configures backoff retries for transient model or tool errors. |
| `timeout` | `float` or `None` | `None` | Per-node execution timeout in seconds. |

## 2. `App` Container Parameters (`google.adk.apps.App`)

Attach all plugins to `App(plugins=[...])` rather than passing deprecated `plugins=` to `Runner(...)`.

| Parameter | Type | Purpose in ADK `2.15.0` |
| :--- | :--- | :--- |
| `name` | `str` | Logical application namespace used for sessions, artifacts, and `app:` state keys. |
| `root_agent` | `BaseAgent` | Entrypoint `LlmAgent` or workflow executed for every user invocation. |
| `plugins` | `list[BasePlugin]` | Cross-cutting plugins (`SaveFilesAsArtifactsPlugin`, `BigQueryAgentAnalyticsPlugin`, etc.). |
| `context_cache_config` | `ContextCacheConfig` or `None` | Enables Vertex AI explicit prompt context caching (Advanced `l03_1`). |
| `events_compaction_config` | `EventsCompactionConfig` or `None` | Summarizes old turns to bound prompt growth in long-running sessions. |
| `resumability_config` | `ResumabilityConfig` or `None` | Enables durable pause-and-resume across restarts (Intermediate `l02_3` & Advanced `l01_2`). |

## 3. `GenerateContentConfig` and `ThinkingConfig` (`google.genai.types`)

| Field | Recommended Workshop Value | Behavior & Trade-Off |
| :--- | :--- | :--- |
| `temperature` | `0.0`–`0.2` (analytics) / `0.7` (prose) | Lower values improve SQL and JSON determinism across repeated TheLook KPI runs. |
| `top_p` | `0.95` (default) | Nucleus sampling threshold; leave default unless fine-tuning diversity. |
| `top_k` | Unset (model default) | Restricts candidate token pool; rarely needed when `temperature <= 0.2`. |
| `max_output_tokens` | `512`–`2048` | Caps worst-case output token spend and prevents runaway verbose answers. |
| `stop_sequences` | `[]` or custom sentinel | Halts generation immediately when a specific delimiter string appears. |
| `seed` | `42` (optional) | Improves best-effort repeatability for identical prompts and configs. |
| `safety_settings` | `list[types.SafetySetting]` | Explicit category thresholds (`HARM_BLOCK_THRESHOLD`) layered beneath Model Armor. |
| `thinking_config` | `types.ThinkingConfig(include_thoughts=False, thinking_budget=512)` | Controls reasoning effort (`thinking_budget` or `thinking_level`) and whether thought summaries appear in events. |
| `labels` | `{"workshop": "google-adk", "lesson": "l01_3"}` | Attaches FinOps billing labels to Vertex AI calls (lowercase letters, digits, hyphens, underscores only). |

## 4. Active GA Gemini Models and Pricing (`adk_lab/pricing.json`, Retrieved `2026-11-24`)

| Model ID | Standard Input / 1M | Standard Output / 1M | Cached Discount | Recommended Role in Basics |
| :--- | :---: | :---: | :---: | :--- |
| `gemini-3.5-flash-lite` | \$0.25 | \$1.50 | `90%` (`0.9`) | Fast low-cost triage, classification, and simple formatting turns. |
| `gemini-3.8-flash` | \$0.75 | \$3.75 | `90%` (`0.9`) | **Workshop default:** best balance of SQL tool calling, schema fidelity, and cost. |
| `gemini-4-argon` | \$4.00 | \$20.00 | `90%` (`0.9`) | Complex multi-step synthesis when Flash accuracy is insufficient (`14.4x` Lite cost). |
| `gemini-3.8-live` | \$0.75 (text) / \$3.00 (audio) | \$3.75 (text) / \$12.00 (audio) | `90%` (`0.9`) | Bidirectional native audio streaming (covered in Advanced `l06_1`). |
| `gemini-embedding-2` | \$0.15 | \$0.00 | `0%` | Multimodal GA embeddings for vector search (covered in Advanced `l04_5`). |

Use `GOOGLE_CLOUD_LOCATION=global` for Gemini 3.x/4 and `gemini-embedding-2` Vertex AI inference (including Flex PayGo in Advanced `l03_5`), and `GOOGLE_CLOUD_REGION=us-central1` for regional resources (Firestore, Cloud Run, Artifact Registry, Agent Runtime).

## 5. Warning-Free Dual Enterprise Environment and Minimal `agent.py`

Set both enterprise routing variables in `.env` so `google-genai 2.34+` and `google-adk 2.15.0` emit zero deprecation warnings, and disable message content capture in OpenTelemetry spans by default:

```dotenv
GOOGLE_GENAI_USE_ENTERPRISE=TRUE
GOOGLE_GENAI_USE_VERTEXAI=TRUE
GOOGLE_CLOUD_PROJECT=my-project-id
GOOGLE_CLOUD_LOCATION=global
GOOGLE_CLOUD_REGION=us-central1
GEMINI_MODEL=gemini-3.8-flash
ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false
```

Clean, declarative `agent.py` pattern (`<= 60` logical lines, zero `try`/`except`, zero offline branches):

```python
import os
from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.genai import types

root_agent = LlmAgent(
    name="thelook_analyst",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Answers concise analytical questions about TheLook e-commerce KPIs.",
    instruction=(
        "You are a disciplined retail analytics assistant for TheLook. "
        "Cite exact numbers and keep summaries under five bullet points."
    ),
    generate_content_config=types.GenerateContentConfig(
        temperature=0.2,
        max_output_tokens=1024,
        thinking_config=types.ThinkingConfig(include_thoughts=False, thinking_budget=256),
        labels={"workshop": "google-adk", "lesson": "l01_3"},
    ),
)

app = App(name="thelook_analyst_app", root_agent=root_agent, plugins=[])
```

## 6. `LlmAgent.mode` and Schema Contract Quick Reference (`m02`)

| Setting | Accepted Values | Exact ADK `2.15.0` Behavior |
| :--- | :--- | :--- |
| `mode="chat"` *(default)* | Conversational multi-turn | Yields control back to the user after producing a final answer or completing tool calls. |
| `mode="task"` | Delegated specialist task | Exposes `finish_task` for delegated sub-agents that must return a bounded completion result (Intermediate `l03_2`). |
| `mode="single_turn"` | Single-response node | Executes one bounded agent turn and returns without conversational follow-up loops. |
| `input_schema=MyInput` | Pydantic `BaseModel` subclass | Validated by `BaseNode._validate_input_data()` before Gemini is called; invalid plain text raises `ValidationError` (`0` tokens billed). |
| `output_schema=MyOutput` | Pydantic `BaseModel` subclass | Forces typed JSON response; when `tools` are also present, ADK injects `set_model_response` automatically. |
| `output_key="kpi_row"` | State key string | Stores the final response or parsed `output_schema` dictionary into `session.state["kpi_row"]`. |

## 7. High-Frequency Configuration Traps and Instant Fixes

| Symptom | Root Cause | Fast Fix |
| :--- | :--- | :--- |
| `ValueError: Invalid agent name` | Hyphenated or digit-leading `name` (e.g., `01-agent`). | Rename to a valid Python identifier (`thelook_analyst`). |
| `DeprecationWarning: GOOGLE_GENAI_USE_VERTEXAI` | Missing companion `GOOGLE_GENAI_USE_ENTERPRISE=TRUE`. | Export both `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`. |
| `DeprecationWarning: plugins on Runner` | Passing `Runner(plugins=[...])`. | Wrap agent in `App(name=..., root_agent=..., plugins=[...])` and pass `Runner(app=app)`. |
| Model hits `MAX_TOKENS` mid-JSON | `max_output_tokens` too tight for `output_schema` + thinking tokens. | Increase `max_output_tokens` (`>= 1024`) or cap `thinking_budget` (`256`–`512`). |
| Labels rejected by Vertex AI API | Uppercase letters or spaces in `GenerateContentConfig(labels=...)`. | Restrict label keys and values to lowercase letters, digits, hyphens, and underscores. |

## Official References

- [ADK LlmAgent Guide](https://adk.dev/agents/llm-agents/)
- [ADK App Container and Plugins Guide](https://adk.dev/apps/)
- [ADK Google Gemini Model Configuration](https://adk.dev/agents/models/google-gemini/)
- [Gemini 3.8 Flash Model Card](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-8-flash)
- [Gemini 3.5 Flash-Lite Model Card](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-5-flash-lite)
- [ADK Get Started on Google Cloud](https://adk.dev/get-started/google-cloud/)
