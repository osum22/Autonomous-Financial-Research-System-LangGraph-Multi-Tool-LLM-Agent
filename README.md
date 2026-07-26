# Autonomous Financial Research System – LangGraph & Multi-Tool LLM Agent

The Autonomous Financial Research System is a production-grade, Plan-and-Execute financial research agent built on **LangGraph**. It automatically ingests research queries, plans research steps, retrieves and analyzes data from multiple regulatory and public sources, resolves conflicting facts, verifies numerical claims, and compiles a comprehensive investment report.

---

## 🚀 Key Features

* **LangGraph Cognitive Cycle:** 8 distinct nodes managing query analysis, vector memory, dynamic plan-and-execute loop with re-planning, multi-source synthesis, and fact verification.
* **Hybrid LLM Compliance:** Utilizes `langchain_google_vertexai` and `langchain_google_genai` dynamically routed via `.env` settings to either **Google Vertex AI** (for production GCP usage) or **Google AI Studio / Gemini API** (for local development).
* **3-Layer Memory System:**
  * *Short-Term:* LangGraph `ResearchState` session management.
  * *Long-Term:* Local **ChromaDB** vector storage caching past research chunks.
  * *Episodic:* Strategy journal tracking successful tool paths and error patterns.
* **12-Tool Registry:** Direct integrations for SEC EDGAR, yfinance, Tavily, NewsAPI, and custom local math engines, all backed by automatic fallback chains.
* **Evaluation Framework:** Fully integrated 22-metric dual-layer scoring engine (Heuristics + LLM-as-a-judge) generating premium HTML dashboards.

---

## 🛠️ Installation & Environment Setup

### 1. Prerequisites
* **Python:** Version 3.9 to 3.13 (Python 3.13.5 recommended and verified).
* **PowerShell PATH Environment Fix:**
  If you encounter `Cannot find drive. A drive with the name 'Microsoft.PowerShell.Core\FileSystem' does not exist` when executing external programs in PowerShell, run the following to clean double quotes from your PATH variable:
  ```powershell
  $env:PATH = $env:PATH.Replace('"', '')
  ```

### 2. Setup Virtual Environment
Run the following commands in the project root:
```powershell
# Create the virtual environment
python -m venv .venv

# Install dependencies
.venv\Scripts\pip.exe install -r requirements.txt
```

### 3. Local Development Linkage
To link the package for local imports:
```powershell
.venv\Scripts\pip.exe install -e .
```

---

## ⚙️ Configuration (`.env`)

Copy the template environment file:
```powershell
cp .env.example .env
```

Open `.env` and configure the settings:
1. Set `LLM_PROVIDER` to `vertex` for production (uses `GCP_PROJECT_ID` and `GCP_LOCATION`) or `gemini` for development (uses `GEMINI_API_KEY`).
2. Set `EMBEDDING_PROVIDER` to `vertex`, `google`, or `local`.
3. Set API keys for search and data tools (`TAVILY_API_KEY`, `ALPHA_VANTAGE_API_KEY`, etc.) as needed.

---

## 📊 Running the Agent & Evaluation

### Running Challenges
You can run any of the 8 predefined challenge scripts located in the `scratch/` directory:
```powershell
# Run the Microsoft Company Profile challenge
.venv\Scripts\python.exe scratch/run_challenge_1.py

# Run the Ambiguous Query Handling challenge
.venv\Scripts\python.exe scratch/run_challenge_6.py
```
Outputs are automatically saved to the `results/` directory as markdown files.

### Running the Evaluation Framework
The Autonomous Financial Research System includes a comprehensive evaluation suite that scores the generated reports across 22 metrics (structure, intent, reasoning, hallucination, etc.).

```powershell
# Score a specific challenge output
.venv\Scripts\python.exe -m evaluation.run_eval --challenge 1

# Score all available challenge outputs and generate the dashboard
.venv\Scripts\python.exe -m evaluation.run_eval --all --dashboard
```

### Viewing the Dashboard
You can manually launch the interactive premium HTML dashboard at any time based on the latest scores:
```powershell
.venv\Scripts\python.exe -m evaluation.dashboard
```
This will generate `evaluation/results/dashboard.html` and open it in your default web browser.

---

## 🧠 Model Context Protocol (MCP) & Token-Efficient Context Strategy

To minimize token usage and context window saturation during both development and runtime execution, this system adopts the following token-efficient guidelines:

1. **Built-in IDE MCP Tools:**
   We rely on the Antigravity IDE's native MCP integration (e.g. `view_file`, `grep_search`, `replace_file_content`). These tools fetch precise line ranges rather than entire files, minimizing LLM token usage and keeping context windows clear.
2. **Context Window Caching via Memory:**
   Before making external LLM or Web Search calls, the agent queries the local ChromaDB vector store. If a matching query has been performed recently, the cached context is injected, reducing external API latency, token consumption, and cost.
3. **Plan-and-Execute Loop Constraints:**
   Rather than passing the entire execution transcript to the planner at each step, the `ResearchState` encapsulates tool outputs in a structured `gathered_data` dictionary. A hard safety limit of 20 total tool calls is enforced to prevent runaway agent loops.
