"""
agent/query_analyzer.py

Day-10: Query Disambiguation and Edge Case Handling

Implements structured query analysis to classify:
  - Query type (company_profile, earnings, risk, sector, comparison, etc.)
  - Ambiguity level (0 = clear, 1 = moderate, 2 = high)
  - Entity completeness (tickers/companies identified vs. missing)
  - Complexity score (1–5, as defined by the spec)
  - Detected edge cases (private company, newly IPO'd, rapidly changing)
  - Temporal sensitivity flags
"""

import re
from typing import Any, Dict, List, Optional


# ── Taxonomy maps ─────────────────────────────────────────────────────────────

QUERY_TYPE_PATTERNS: Dict[str, List[str]] = {
    "company_profile": [
        r"profile", r"overview", r"about", r"who is", r"what is", r"background",
        r"company description", r"tell me about"
    ],
    "earnings_analysis": [
        r"earnings", r"revenue", r"profit", r"eps", r"quarterly", r"annual results",
        r"income statement", r"q[1-4]\s*20\d{2}", r"fiscal year"
    ],
    "risk_assessment": [
        r"risk", r"danger", r"threat", r"vulnerability", r"exposure", r"downside",
        r"bearish", r"crisis", r"lawsuit", r"regulatory"
    ],
    "sector_analysis": [
        r"sector", r"industry", r"theme", r"trend", r"macro", r"banks?",
        r"tech(nology)?", r"financials?", r"healthcare", r"energy", r"consumer"
    ],
    "comparison": [
        r"compar", r"vs\.?", r"versus", r"against", r"benchmark", r"peer",
        r"better than", r"worse than", r"relative to", r"competitive position"
    ],
    "investment_report": [
        r"invest", r"buy", r"sell", r"hold", r"valuation", r"dcf", r"price target",
        r"full report", r"recommendation", r"rating"
    ],
    "memory_retrieval": [
        r"you.{0,10}already researched", r"previously", r"based on",
        r"from (your |the )?memory", r"recall", r"past research"
    ],
}

SECTOR_KEYWORDS: Dict[str, List[str]] = {
    "banking": [
        "bank", "banks", "jpmorgan", "jpm", "bank of america", "bac",
        "wells fargo", "wfc", "citigroup", "c", "goldman", "gs", "morgan stanley", "ms"
    ],
    "technology": [
        "tech", "software", "ai", "cloud", "semiconductor", "nvda", "nvidia",
        "apple", "aapl", "microsoft", "msft", "google", "googl", "meta", "amazon", "amzn"
    ],
    "healthcare": [
        "pharma", "biotech", "drug", "fda", "pfizer", "pfe", "johnson", "jnj",
        "unitedhealth", "unh", "healthcare"
    ],
    "energy": [
        "oil", "gas", "energy", "exxon", "xom", "chevron", "cvx", "renewable",
        "solar", "wind"
    ],
}

# Known ticker patterns (uppercase 1-5 letter tokens)
TICKER_PATTERN = re.compile(r'\b([A-Z]{1,5})\b')

# Known common tickers to validate extracted ones against (not exhaustive but avoids common words)
KNOWN_TICKERS = {
    "AAPL", "MSFT", "GOOGL", "GOOG", "AMZN", "TSLA", "NVDA", "META", "JPM",
    "BAC", "WFC", "GS", "MS", "C", "USB", "PFE", "JNJ", "UNH", "XOM", "CVX",
    "PLTR", "NFLX", "AMD", "INTC", "UBER", "LYFT", "ABNB", "SNAP", "PYPL",
    "V", "MA", "BRK", "SPY", "QQQ", "SPXL", "VTI", "BND", "GLD", "SLV",
}

# Edge case detection keywords
EDGE_CASE_PATTERNS: Dict[str, List[str]] = {
    "private_company": [r"private", r"unlisted", r"not publicly traded", r"pre-ipo"],
    "newly_ipo": [r"ipo", r"recently listed", r"just went public", r"new listing"],
    "rapidly_changing": [
        r"acquisition", r"merger", r"takeover", r"restructuring", r"bankrupt",
        r"crisis", r"breaking", r"emerging", r"just announced"
    ],
    "ambiguous_entity": [r"\bbanks?\b(?! of)", r"\btech\b", r"\bfirm\b", r"\bcompany\b(?!\s+\w+)"],
}


# ─────────────────────────────────────────────────────────────────────────────

class QueryAnalyzer:
    """
    Classifies a raw research query into structured metadata needed for
    plan generation and disambiguation.
    """

    def analyze(self, query: str) -> Dict[str, Any]:
        """
        Returns a structured dict with:
          - type         : detected query category
          - complexity   : 1-5 integer
          - ambiguity    : 0 (clear) / 1 (moderate) / 2 (high)
          - tickers      : list of ticker symbols found
          - sector       : detected sector (or None)
          - ambiguity_flags : list of human-readable ambiguity descriptions
          - edge_cases   : dict of detected edge-case flags (bool)
          - assumptions  : list of auto-generated assumptions for disambiguation
          - temporal_sensitivity : bool — True if query references rapidly changing events
        """
        q_lower = query.lower()

        # 1. Detect query type
        query_type = self._detect_type(q_lower)

        # 2. Extract tickers
        tickers = self._extract_tickers(query)

        # 3. Detect sector
        sector = self._detect_sector(q_lower)

        # 4. Detect edge cases
        edge_cases = self._detect_edge_cases(q_lower)

        # 5. Compute ambiguity level
        ambiguity, ambiguity_flags = self._compute_ambiguity(
            q_lower, query_type, tickers, sector, edge_cases
        )

        # 6. Compute complexity
        complexity = self._compute_complexity(query_type, ambiguity, tickers, edge_cases)

        # 7. Build auto-assumptions for disambiguation
        assumptions = self._build_assumptions(q_lower, query_type, tickers, sector, edge_cases)

        # 8. Temporal sensitivity
        temporal_sensitive = edge_cases.get("rapidly_changing", False)

        return {
            "type": query_type,
            "complexity": complexity,
            "ambiguity": ambiguity,
            "tickers": tickers,
            "sector": sector,
            "ambiguity_flags": ambiguity_flags,
            "edge_cases": edge_cases,
            "assumptions": assumptions,
            "temporal_sensitivity": temporal_sensitive,
        }

    # ── Private helpers ───────────────────────────────────────────────────────

    def _detect_type(self, q_lower: str) -> str:
        """Matches the query against known type patterns, returns best match."""
        scores: Dict[str, int] = {}
        for qtype, patterns in QUERY_TYPE_PATTERNS.items():
            score = sum(1 for p in patterns if re.search(p, q_lower))
            if score > 0:
                scores[qtype] = score
        if not scores:
            return "general_research"
        return max(scores, key=scores.get)

    def _extract_tickers(self, query: str) -> List[str]:
        """Extracts uppercase token sequences that match known tickers."""
        candidates = TICKER_PATTERN.findall(query)
        return [c for c in candidates if c in KNOWN_TICKERS]

    def _detect_sector(self, q_lower: str) -> Optional[str]:
        """Returns the first matching sector, or None."""
        for sector, keywords in SECTOR_KEYWORDS.items():
            if any(kw in q_lower for kw in keywords):
                return sector
        return None

    def _detect_edge_cases(self, q_lower: str) -> Dict[str, bool]:
        """Returns a dict of edge-case flags."""
        result: Dict[str, bool] = {}
        for case, patterns in EDGE_CASE_PATTERNS.items():
            result[case] = any(re.search(p, q_lower) for p in patterns)
        return result

    def _compute_ambiguity(
        self,
        q_lower: str,
        query_type: str,
        tickers: List[str],
        sector: Optional[str],
        edge_cases: Dict[str, bool],
    ):
        """Returns (ambiguity_level: int, flags: list[str])."""
        flags: List[str] = []
        score = 0

        if not tickers and query_type not in ("sector_analysis", "memory_retrieval"):
            score += 1
            flags.append("No specific company or ticker identified in query.")

        if query_type == "sector_analysis" and not sector:
            score += 1
            flags.append("Sector query detected but no specific sector keyword found.")

        if edge_cases.get("ambiguous_entity"):
            score += 1
            flags.append("Query contains a generic entity reference (e.g. 'the banks', 'tech').")

        if len(q_lower.split()) < 6:
            score += 1
            flags.append("Query is very short — intent may be ambiguous.")

        if not any(re.search(p, q_lower) for p in [r"20\d{2}", r"q[1-4]", r"this year", r"current", r"latest"]):
            flags.append("No explicit time period detected — defaulting to current / most recent data.")

        ambiguity_level = min(2, score)
        return ambiguity_level, flags

    def _compute_complexity(
        self,
        query_type: str,
        ambiguity: int,
        tickers: List[str],
        edge_cases: Dict[str, bool],
    ) -> int:
        """Returns a 1-5 complexity score matching the spec's challenge difficulty ladder."""
        base = {
            "company_profile": 1,
            "earnings_analysis": 2,
            "risk_assessment": 3,
            "comparison": 4,
            "sector_analysis": 4,
            "investment_report": 5,
            "memory_retrieval": 4,
            "general_research": 3,
        }.get(query_type, 3)

        modifier = 0
        modifier += ambiguity                          # 0-2 extra for ambiguity
        modifier += 1 if len(tickers) > 3 else 0      # multi-ticker is harder
        modifier += 1 if edge_cases.get("rapidly_changing") else 0

        return min(5, base + modifier)

    def _build_assumptions(
        self,
        q_lower: str,
        query_type: str,
        tickers: List[str],
        sector: Optional[str],
        edge_cases: Dict[str, bool],
    ) -> List[str]:
        """Generates a list of documented assumptions the agent will make."""
        assumptions: List[str] = []

        if not tickers:
            if sector == "banking":
                assumptions.append(
                    "Scope: Covering major US money-centre banks (JPM, BAC, WFC, C, GS, MS) "
                    "and systemically important regional banks."
                )
            elif sector == "technology":
                assumptions.append(
                    "Scope: Covering large-cap US technology companies (AAPL, MSFT, GOOGL, NVDA, META, AMZN)."
                )
            else:
                assumptions.append(
                    "Scope: No specific company identified; defaulting to broad sector or market analysis."
                )

        if not re.search(r"20\d{2}|q[1-4]|this year|current", q_lower):
            assumptions.append("Time horizon: Current to most recent publicly available data (2024–2026).")

        if edge_cases.get("rapidly_changing"):
            assumptions.append(
                "Temporal sensitivity: Situation is rapidly evolving. "
                "Agent will flag information currency in the report."
            )

        if edge_cases.get("private_company"):
            assumptions.append(
                "Edge case: Private company — SEC filings unavailable. "
                "Research will rely on web search, press releases, and news sources."
            )

        if query_type == "memory_retrieval":
            assumptions.append(
                "Memory-driven query: Primary data will be retrieved from vector long-term memory "
                "before any new web or API calls are made."
            )

        return assumptions


# Shared module-level instance
query_analyzer = QueryAnalyzer()
