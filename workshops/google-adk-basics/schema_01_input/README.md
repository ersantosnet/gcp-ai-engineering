# Lesson 2: Structured Inputs with Pydantic 📋

Welcome back, class! You've learned how to talk to an agent, but how do we ensure the agent receives exactly the data it needs?

## 🌟 Overview
In `schema_01_input`, we introduce **Input Schemas**. By using Pydantic, we can define a strict structure for the data our agent expects. This is crucial when an agent is part of a larger pipeline where data consistency is key.

## 🧠 What You'll Learn
- **Pydantic BaseModel**: How to define a data structure with types.
- **Field Descriptions**: How to use the `description` parameter to tell the LLM exactly what each variable means.
- **input_schema**: How to attach this schema to your `LlmAgent`.

## 🔗 Connection to the Class
Previously, we were sending raw text strings. Now, we are teaching the agent to expect specific objects. 

## ⏭️ Next Step
Inputs are only half the story! Next, we'll learn how to force our agent to respond with a specific data structure, making its answers perfectly parseable by other systems.
👉 **[Lesson 3: Structured Outputs for Deterministic Results](../schema_00_output/README.md)**

## 📚 References
- [Pydantic Documentation](https://docs.pydantic.dev/latest/)
- [Google ADK Schema Guide](https://github.com/google/adk)
- [Gemini Function Calling](https://ai.google.dev/docs/function_calling)

You're becoming a real architect! Keep it up! 🏗️🌟
