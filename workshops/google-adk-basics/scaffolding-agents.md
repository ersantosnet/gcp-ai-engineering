# Demystifying AI Agents: A Beginner's Guide to Scaffolding with Google ADK

An **AI Agent** is a self-contained execution unit designed to act autonomously to achieve a specific goal [668, 675]. Unlike a simple chatbot that only predicts the next word, an agent is an active system composed of:
1. **A Brain (The LLM):** Evaluates input, reasons through problems, and decides what to do [678, 958].
2. **Hands (Tools):** Custom Python functions or services (like Google Search) that let the agent interact with the outside world (e.g., query a database, read files) [678, 1148].
3. **A Memory Pad (Session & State):** Keeps track of conversation history and variables during a chat turn [1328].

This guide walks you through **scaffolding**—which simply means automatically creating the boilerplate project files—to build your very first agent.

---

## Method 1: The Core ADK CLI (Local-First Prototyping)

The **Agent Development Kit (ADK) CLI** is perfect for quick, local experiments on your computer [206].

### 1. Installation & Environment Setup
First, create a clean Python virtual environment and install the ADK framework [1, 1534]:
```bash
# Create the virtual environment
python -m venv .venv

# Activate it (on MacOS/Linux)
source .venv/bin/activate

# On Windows: .venv\Scripts\activate

# Install the ADK library
pip install google-adk
```

### 2. Scaffold a Code-Based Agent
To bootstrap a new Python agent project, run [40, 1533]:
```bash
adk create my_first_agent
```
This launches an interactive CLI wizard that guides you through [690]:
* Selecting your model (e.g., `gemini-2.5-flash`) [40].
* Selecting your model platform (choose **Google AI Studio** for simple API key access or **Vertex AI** for enterprise Google Cloud) [41, 90].
* Inputting your API Key [41].

### 3. Generated Folder Structure
The ADK enforces a strict, modular directory convention so the runtime can discover and load your agent seamlessly [1533, 1535]:
```text
my_first_agent/
├── __init__.py      # Package initializer; tells Python this is a module [1533]
├── agent.py         # The core file where your agent and its tools are declared [1533]
└── .env             # Contains your API keys (e.g., GOOGLE_API_KEY) [1533]
```

---

## Method 2: The Enterprise "Agents CLI" (GCP-First Production)

For teams looking to integrate deep observability (like tracing and logging) or deploy directly to Google Cloud (using Agent Runtime, Cloud Run, or GKE), Google provides the companion **Agents CLI** (`agents-cli`) [551].

### 1. Scaffold a Prototype
If you want to start building manually but keep the path open to cloud deployments, run [1199, 1387]:
```bash
agents-cli create my_caveman_agent --prototype --yes
```
* `--prototype`: Tells the tool to skip setting up heavy cloud infrastructure initially, keeping everything local and fast [1199, 1387].
* `--yes`: Automatically accepts smart defaults (like using an in-memory session service) [1199, 1387].

### 2. Generated Structure with Tests & Evals
This command scaffolds a more production-ready directory layout [1199, 1201]:
```text
my_caveman_agent/
├── app/
│   ├── __init__.py                      # Package initializer [1199]
│   └── agent.py                         # Defines tools and root_agent [1199, 1200]
├── tests/eval/evalsets/
│   └── basic.evalset.json               # Default evaluation test cases [1199, 1201]
├── pyproject.toml                       # Configuration details for uv/poetry and agents-cli [1199, 1200]
└── GEMINI.md                            # Rules and conventions read by AI coding assistants [1199, 1201]
```

### 3. Enhancing for Production Later
If you started with a prototype and are ready to deploy to Google Cloud Run or set up a Terraform-backed CI/CD pipeline, you don't need to rebuild. Simply run [564, 1387]:
```bash
agents-cli scaffold enhance .
```
This adds the necessary Dockerfiles, deployment configurations, and cloud scripts *in-place* without touching your existing Python agent code [417].

---

## Running Your Scaffolded Agent

Regardless of which tool you used to scaffold your files, you can interact with and debug your agent locally [208]:

1. **The Web Playground (Highly Recommended):**
   Navigate to the parent folder of your agent and start the visual dashboard [1209]:
   ```bash
   adk web .
   # Or: agents-cli playground
   ```
   Open your browser to `http://localhost:8000` to chat with your agent, inspect step-by-step model reasoning, verify tool execution, and view latency traces [1209, 1329].

2. **Quick Terminal Test:**
   Submit a single query directly from your command line [415]:
   ```bash
   agents-cli run "What is the time?"
   # Or: adk run my_first_agent
   ```
