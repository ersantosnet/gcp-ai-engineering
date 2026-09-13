from google.adk.agents import LlmAgent
from google.genai import types

# GenerateContentConfig provides granular control over LLM sampling dynamics,
# deterministic output constraints, token boundaries, and safety guardrails.
generation_config = types.GenerateContentConfig(
    temperature=0.1,        # 0.0 - 0.2: Low randomness, ideal for classification & extraction
    top_p=0.9,              # Nucleus sampling probability cutoff
    max_output_tokens=200,  # Hard ceiling on output tokens to prevent runaway generations
)

root_agent = LlmAgent(
    name="generation_config_agent",
    model="gemini-2.5-flash",
    description="An agent configured with strict generation parameters for deterministic, concise output.",
    instruction="You are a factual summarization agent. Answer user questions concisely in 2 sentences or less.",
    generate_content_config=generation_config,
)
