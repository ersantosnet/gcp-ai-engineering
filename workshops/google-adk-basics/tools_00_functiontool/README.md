# Lesson 5: Native Python Tools 🐍

Welcome back, class! You've learned how to structure data, but now it's time to give your agent the ability to *do* things using standard Python code.

## 🌟 Overview
In `tools_00_functiontool`, we explore the simplest way to add capabilities to your agent: **Function Tools**. You don't always need a complex server; sometimes, a simple Python function is all you need to bridge the gap between AI and the real world.

## 🧠 What You'll Learn
- **Python Functions as Tools**: How to pass a regular Python function directly into the `tools` list of an `LlmAgent`.
- **Docstrings as Instructions**: The importance of writing clear docstrings, as the LLM uses them to understand *when* and *how* to call your function.
- **Dynamic Argument Extraction**: Witnessing how ADK automatically extracts function arguments from the user's prompt.

## 🔗 Connection to the Class
Until now, our agents only processed information. By adding native Python tools, you are giving your agents "hands" to fetch real-time data from APIs (like the weather service used in this example).

## ⏭️ Next Step
If one function is powerful, imagine an entire agent working for you! In the next lesson, we'll learn how to use an agent as a tool for another agent—the beginning of multi-agent systems.
👉 **[Lesson 6: Agents as Tools](../tools_01_agenttool/README.md)**

## 📚 References
- [Google ADK Tooling Guide](https://github.com/google/adk)
- [Python Type Hinting](https://docs.python.org/3/library/typing.html)
- [Gemini API Tool Use](https://ai.google.dev/docs/function_calling)

You're giving your agents real-world power now! Keep it up! 🚀🌟
