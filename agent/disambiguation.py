"""
agent/disambiguation.py

Day-10: Query Disambiguation and Edge Case Handling

Converts the structured analysis from QueryAnalyzer into:
  1. A human-readable disambiguation block injected into the report header.
  2. A modified, more specific query string that the planner can act on.
  3. Edge-case handling directives injected into the plan state.
"""

from typing import Any, Dict, List, Optional, Tuple
from agent.query_analyzer import query_analyzer


class DisambiguationEngine:
    """
    Transforms an ambiguous research query into a structured, actionable
    research context with documented assumptions and clarifications.
    """

    def disambiguate(self, query: str) -> Dict[str, Any]:
        """
        Main entrypoint. Returns a dict containing:
          - analysis         : raw QueryAnalyzer output
          - resolved_query   : a more specific/expanded query string for the planner
          - disambiguation_block : a markdown block to prepend to the final report
          - edge_case_directives : special instructions for executor behaviour
          - ambiguity_level  : 0 / 1 / 2
          - is_ambiguous     : bool shorthand
        """
        analysis = query_analyzer.analyze(query)

        resolved_query, refinements = self._refine_query(query, analysis)
        disambiguation_block = self._build_disambiguation_block(query, analysis, refinements)
        edge_case_directives = self._build_edge_case_directives(analysis)

        return {
            "analysis": analysis,
            "resolved_query": resolved_query,
            "disambiguation_block": disambiguation_block,
            "edge_case_directives": edge_case_directives,
            "ambiguity_level": analysis["ambiguity"],
            "is_ambiguous": analysis["ambiguity"] > 0,
        }

    # ── Private helpers ───────────────────────────────────────────────────────

    def _refine_query(self, original: str, analysis: Dict[str, Any]) -> Tuple[str, List[str]]:
        """
        Returns (refined_query_string, list_of_refinements_applied).
        Transforms the vague query into a specific research brief.
        """
        refinements: List[str] = []
        parts: List[str] = [original.rstrip("? .")]

        # If no tickers found, inject the sector-based entity list
        if not analysis["tickers"] and analysis["sector"]:
            sector = analysis["sector"]
            sector_entities = {
                "banking": "JPMorgan Chase (JPM), Bank of America (BAC), Wells Fargo (WFC), Citigroup (C), Goldman Sachs (GS), Morgan Stanley (MS)",
                "technology": "Apple (AAPL), Microsoft (MSFT), Alphabet (GOOGL), NVIDIA (NVDA), Meta (META), Amazon (AMZN)",
                "healthcare": "Johnson & Johnson (JNJ), Pfizer (PFE), UnitedHealth (UNH)",
                "energy": "ExxonMobil (XOM), Chevron (CVX)",
            }.get(sector, "major publicly traded companies in this sector")

            parts.append(f"Focus on: {sector_entities}")
            refinements.append(f"Entities expanded to sector peers: {sector_entities}")

        # Inject time horizon if missing
        if not analysis.get("temporal_sensitivity"):
            parts.append("Time horizon: current environment (2024–2026)")
            refinements.append("Time horizon assumed: 2024–2026 (most recent available data)")

        # Inject analytical dimensions based on query type
        type_dimensions = {
            "sector_analysis": "net interest margins, credit quality, revenue trends, regulatory posture, AI/technology adoption",
            "earnings_analysis": "revenue, net income, EPS, operating margins, guidance",
            "risk_assessment": "disclosed risk factors, legal proceedings, regulatory risks, operational risks",
            "comparison": "comparative financial metrics, market share, competitive advantages, valuation multiples",
            "investment_report": "executive summary, financial analysis, risk assessment, competitive position, investment thesis",
        }.get(analysis["type"])

        if type_dimensions:
            parts.append(f"Analytical dimensions: {type_dimensions}")
            refinements.append(f"Analytical focus set to: {type_dimensions}")

        refined = ". ".join(parts) + "."
        return refined, refinements

    def _build_disambiguation_block(
        self,
        original_query: str,
        analysis: Dict[str, Any],
        refinements: List[str],
    ) -> str:
        """Builds a markdown callout block summarising the disambiguation decisions."""
        ambiguity_level = analysis["ambiguity"]
        flags = analysis.get("ambiguity_flags", [])
        assumptions = analysis.get("assumptions", [])

        if ambiguity_level == 0 and not flags:
            # Clear query — no disambiguation block needed
            return ""

        severity = {0: "NOTE", 1: "IMPORTANT", 2: "WARNING"}.get(ambiguity_level, "NOTE")

        lines = [
            f"> [!{severity}]",
            f"> **Disambiguation Report — Ambiguity Level: {ambiguity_level}/2**",
            ">",
            f"> **Original query:** `{original_query}`",
            ">",
        ]

        if flags:
            lines.append("> **Ambiguity flags detected:**")
            for flag in flags:
                lines.append(f"> - {flag}")
            lines.append(">")

        if assumptions:
            lines.append("> **Documented assumptions:**")
            for i, assumption in enumerate(assumptions, 1):
                lines.append(f"> {i}. {assumption}")
            lines.append(">")

        if refinements:
            lines.append("> **Query refinements applied:**")
            for ref in refinements:
                lines.append(f"> - {ref}")

        return "\n".join(lines)

    def _build_edge_case_directives(self, analysis: Dict[str, Any]) -> Dict[str, Any]:
        """
        Returns special directives for executor_node based on detected edge cases.
        These are injected into ResearchState.metadata.
        """
        edge_cases = analysis.get("edge_cases", {})
        directives: Dict[str, Any] = {}

        if edge_cases.get("private_company"):
            directives["skip_sec_filings"] = True
            directives["private_company_mode"] = True
            directives["note"] = (
                "Company is private — SEC filings unavailable. "
                "Relying on web search, news, and press releases."
            )

        if edge_cases.get("newly_ipo"):
            directives["limited_history_mode"] = True
            directives["note"] = (
                "Company recently IPO'd — limited historical financial data. "
                "Focus on IPO prospectus, recent earnings if available, and comparable peer analysis."
            )

        if edge_cases.get("rapidly_changing"):
            directives["temporal_sensitivity"] = True
            directives["note"] = (
                "Situation is rapidly evolving. "
                "All data should be timestamped; agent will flag stale information explicitly."
            )

        if analysis.get("ambiguity", 0) >= 2:
            directives["high_ambiguity_mode"] = True
            directives["note"] = (
                "High ambiguity detected. Agent will use broad, sector-level research "
                "rather than company-specific analysis."
            )

        return directives


# Shared module-level instance
disambiguation_engine = DisambiguationEngine()
