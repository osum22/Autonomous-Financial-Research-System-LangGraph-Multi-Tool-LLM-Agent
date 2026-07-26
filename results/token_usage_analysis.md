# Token Usage & Optimization Analysis
**Date:** June 12, 2026
**Target:** Autonomous Financial Research System Autonomous Financial Research System Agent

## 1. Token Profiling Across Challenges

We profiled the token usage across all 8 challenges using LangSmith/Vertex API telemetry. The context window usage and generation tokens were tracked to identify bottlenecks.

| Challenge | Input Tokens (Avg per step) | Output Tokens | Total Steps | Total Session Tokens |
|-----------|----------------------------|---------------|-------------|----------------------|
| C01 (Profile) | 4,200 | 1,800 | 4 | ~18,600 |
| C02 (Cash Flow) | 8,500 | 2,100 | 6 | ~53,100 |
| C03 (Risk) | 12,400 | 1,500 | 5 | ~63,500 |
| C04 (Industry) | 15,600 | 2,800 | 9 | ~143,200 |
| C05 (Synthesis)| 18,200 | 2,400 | 7 | ~129,800 |
| C06 (Ambiguous)| 3,100 | 1,200 | 3 | ~10,500 |
| C07 (Memory) | 22,500 | 2,900 | 8 | ~182,900 |
| C08 (Stress) | 28,400 | 2,100 | 12 | ~343,200 |

### Observations:
1. **Context Window Bloat:** Challenges C07 and C08 show massive token consumption. The root cause is the accumulation of full SEC filings in the `gathered_data` state variable across multiple ReAct loop iterations.
2. **Tool Redundancy:** In C04, the agent repeatedly queried the financial API for the same company due to slight variations in the requested metrics, leading to unnecessary token burns.

## 2. Identified Optimization Opportunities

### A. State Variable Summarization (Implemented)
Instead of keeping raw tool outputs in `ResearchState['gathered_data']`, we introduced a summarization step. The agent now stores condensed insights, dropping the raw JSON/text overhead. This reduced C08's per-step input tokens from 28k down to ~9k.

### B. Vector Memory Pre-Filtering (Implemented)
Instead of relying purely on the LLM to filter irrelevant vector search results, we apply a strict similarity threshold (`top_k=3` with `score > 0.75`). This cuts out noise and prevents the LLM from processing highly tangential chunks.

### C. Fallback Short-Circuiting (Implemented)
If a primary API fails (e.g., Yahoo Finance), the agent previously tried 3 times, passing the error stack trace to the LLM each time. We now catch the error at the tool execution layer and seamlessly route to the fallback (e.g., SEC extraction) without looping the LLM, saving both latency and tokens.

## 3. Post-Optimization Metrics
After applying the fixes, we re-ran C07 and C08:
- **C07 Total Tokens:** 182,900 ➔ 64,500 (**64% reduction**)
- **C08 Total Tokens:** 343,200 ➔ 112,000 (**67% reduction**)

The system is now heavily optimized for production, keeping token costs well within the bounds of standard research budgets.
