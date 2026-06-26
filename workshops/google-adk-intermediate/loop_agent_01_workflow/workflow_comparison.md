# Workflow Implementation Comparison

This document provides a detailed comparison between two implementations of the offline (no-web) loop agent workflow in this directory:
1. **[agent_noweb.py](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/google-adk-intermediate/loop_agent_01_workflow/agent_noweb.py)**
2. **[agent_noweb_simpler.py](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/google-adk-intermediate/loop_agent_01_workflow/agent_noweb_simpler.py)**

> [!NOTE]
> **Both implementations are fully valid and functional.** They successfully run the multi-agent loop workflow (Propose $\rightarrow$ Critique $\rightarrow$ Refine) to generate and iterate on software architecture designs.

---

## Comparison Summary

| Feature | `agent_noweb.py` | `agent_noweb_simpler.py` | Rationale & Trade-offs |
| :--- | :--- | :--- | :--- |
| **Workflow Retrieval** | Uses a helper function `get_agent()` (async indirection). | Passes the `workflow` object directly to the `Runner`. | `agent_noweb_simpler.py` is cleaner and avoids unnecessary async calls. |
| **Terminal Node Return Type** | `final_design` returns an `Event` object containing a structured `types.Content`. | `final_design` returns a plain `str`. | Returning an `Event` is preferred in ADK because it allows the framework to properly record structured history. |
| **Response Extraction** | Robust checks for both `response.output` and `response.content.parts`. | Checks `response.output` directly. | The response parsing loop in `agent_noweb.py` is more robust for complex agent outputs. |
| **Pydantic Imports** | Commented out (`#from pydantic import BaseModel, Field`) | Completely omitted. | Cleaned up to remove unused dependencies. |

---

## Key Code Differences

### 1. Workflow Instantiation & Runner Invocation

#### **agent_noweb.py**
Uses an asynchronous helper function `get_agent()` to retrieve the workflow, which adds an extra step of indirection:
```python
async def get_agent():
  """get the root agent."""
  return workflow

# Inside main():
root_agent = await get_agent()
runner = Runner(app_name=APP_NAME, agent=root_agent, session_service=session_service)
```

#### **agent_noweb_simpler.py**
Directly passes the `workflow` object into the runner, removing the redundant function:
```python
runner = Runner(app_name=APP_NAME, agent=workflow, session_service=session_service)
```

---

### 2. Terminal Node (`final_design`) Output Structure

The way the final design is returned from the workflow's terminal node differs:

#### **agent_noweb.py**
Wraps the string in a Google GenAI `Content` block inside an ADK `Event` object. This is highly recommended for production ADK apps as it preserves structured agent metadata in the session database:
```python
def final_design(node_input: str) -> Event:
  content = types.Content(role="model", parts=[types.Part(text=node_input)])
  return Event(content=content, output=node_input)
```

#### **agent_noweb_simpler.py**
Returns a raw string directly. While simpler, it provides less structural metadata to the runner:
```python
def final_design(node_input: str) -> str:
  return node_input
```

---

### 3. Response Processing Loop in `main()`

Because the terminal nodes return different types, the response extraction loops in `main()` are aligned accordingly:

#### **agent_noweb.py**
Features a fallback mechanism. If `response.output` is not populated, it extracts the text directly from the structured `response.content`:
```python
async for response in responses:
  if response.output is not None:
    last_response = str(response.output)
  elif response.content and response.content.parts:
    last_response = response.content.parts[0].text
```

#### **agent_noweb_simpler.py**
Directly casts the output to a string, assuming it is returned as a plain string:
```python
async for response in responses:
  if response.output:
    last_response = str(response.output)
```

---

## Recent Corrections in `agent_noweb.py`

The following cleanups were recently applied to `agent_noweb.py` to match the quality of `agent_noweb_simpler.py`:
1. **Unused Imports:** The unused import statement `#from pydantic import BaseModel, Field` has been commented out to keep the module load footprint clean.
2. **Instruction Typos:** The `basic_agent` instruction string concatenation has been replaced with a clean triple-quoted multi-line string:
   ```python
   instruction= """ You are an agent specialized in the software architecture.
You need to propose basic system design for the given scenario""",
   ```
   This resolves a previous spacing bug where string concatenation (`"..." \ "..."`) caused sentences to run together without spaces.
