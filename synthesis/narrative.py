from typing import Dict, Any
from config.settings import settings


class NarrativeThreader:
    """
    Connects financial data, SEC filings, and recent news feeds into a coherent
    analytical narrative, highlighting strategic links and logical dependencies.
    """

    def generate_narratives(self, query: str, gathered_data: Dict[str, Any]) -> str:
        """
        Invokes Vertex AI to correlate multiple raw data sources (Tiers 1 to 5)
        into narrative threads.
        """
        llm = settings.get_llm()

        prompt = f"""You are a senior investment strategist and quantitative researcher.
Review the following gathered financial and market data, and weave it into a cohesive narrative that threads different aspects of the business together.

User Research Goal: "{query}"

Raw Gathered Data:
{gathered_data}

Your task:
1. Identify and explain the connections between quantitative financial results (Tiers 1-2: SEC filings/APIs) and qualitative market events (Tiers 3-5: transcripts/news/social media).
2. Group your analysis into distinct, logical narrative threads (e.g. "Thread 1: Financial Growth vs. Media Narrative", "Thread 2: Product Expansion and Infrastructure Risks").
3. Ensure every thread cites its supporting tool steps (e.g., `step_2`, `step_5`) to maintain full validation traceability.
4. Maintain a highly professional, objective investment banking tone. Do not generalize or speculate beyond the provided sources.

Output your narratives in structured Markdown:"""

        try:
            response = llm.invoke(prompt)
            return response.content
        except Exception as e:
            return f"Failed to generate narrative threads due to model execution error: {e}"
