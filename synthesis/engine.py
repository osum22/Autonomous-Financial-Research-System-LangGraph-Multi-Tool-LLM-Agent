from typing import Dict, Any, List
from config.settings import settings
from synthesis.conflict_resolver import ConflictResolver
from synthesis.narrative import NarrativeThreader
import json


class SynthesisEngine:
    """
    Main orchestration engine that ingests multi-source raw outputs,
    applies the source reliability hierarchy, resolves factual contradictions,
    and structures narrative analytical threads into a unified draft report.
    """
    def __init__(self):
        self.resolver = ConflictResolver()
        self.threader = NarrativeThreader()

    def synthesize(self, query: str, gathered_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Runs the synthesis cycle:
          1. Detects and resolves metric/numerical conflicts.
          2. Connects quantitative and qualitative elements via narrative threading.
          3. Triangulates and refines findings using Vertex AI.
        """
        # 1. Programmatic conflict detection and resolution
        detected_conflicts = []
        
        # Look for common metrics in yfinance and web results (e.g., revenue, net income)
        # We can extract them if the tool results exist
        # We will also let the LLM do comprehensive qualitative conflict auditing
        
        # 2. Generate narrative analytical threads
        narrative_notes = self.threader.generate_narratives(query, gathered_data)

        # 3. LLM-based Holistic Triangulation and Conflict Resolution
        llm = settings.get_llm()
        
        prompt = f"""You are a master quantitative financial researcher.
Review the following research query, gathered source materials, and initial narrative notes.
Your objective is to:
1. Conduct a rigorous audit of contradictory information across all sources.
2. Resolve any disputes using the reliability hierarchy:
   - Tier 1: SEC Filings (Precedence: 1.0)
   - Tier 2: Financial APIs (Precedence: 0.8)
   - Tier 3: Earnings Transcripts (Precedence: 0.6)
   - Tier 4: Major News (Precedence: 0.4)
   - Tier 5: Social Media / Forums (Precedence: 0.1)
   (Note: Audited SEC filings or financial databases always outweigh qualitative news reports or sentiment).
3. Generate a list of all conflicts found, noting what the conflict was, what source supported each side, how it was resolved, and the reasoning.
4. Output your analysis in JSON format matching this schema:
{{
  "resolved_narrative": "Detailed draft report reflecting resolved contradictions and narrative threads",
  "detected_conflicts": [
     {{
       "fact_or_metric": "Name of the metric or claim",
       "conflict": "Discrepancy description (e.g., news claims struggling, filings show revenue grew 30%)",
       "resolution": "How it was resolved (e.g., filings accepted, news marked as market speculation)",
       "confidence": 0.0 - 1.0
     }}
  ]
}}

Query: {query}
Initial Narratives:
{narrative_notes}
Raw Gathered Data:
{json.dumps(gathered_data, indent=2, default=str)}

Output JSON:"""

        try:
            response = llm.invoke(prompt)
            from agent.parser import parse_json_markdown
            parsed = parse_json_markdown(response.content)
            
            if parsed:
                draft_report = parsed.get("resolved_narrative", narrative_notes)
                conflicts = parsed.get("detected_conflicts", [])
            else:
                draft_report = response.content
                conflicts = []
        except Exception as e:
            print(f"[Synthesis Engine Error] LLM triangulation failed: {e}")
            draft_report = narrative_notes
            conflicts = []

        return {
            "synthesis_notes": draft_report,
            "draft_report": draft_report,
            "conflicts": conflicts
        }
