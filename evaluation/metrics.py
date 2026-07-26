"""
evaluation/metrics.py

Autonomous Financial Research System Evaluation Framework — Metric Definitions & Heuristic Helpers
====================================================================
Defines all 22 quality metrics across 6 categories and provides
pure-Python heuristic scoring functions that require no external API.

Metric Categories:
  1. Intent Alignment        (3 metrics — LLM-as-judge)
  2. Retrieval & Evidence    (4 metrics — LLM + heuristic)
  3. Content & Analytical Rigor (5 metrics — LLM-as-judge)
  4. Structure & Presentation (3 metrics — heuristic)
  5. Edge Cases & Degradation (3 metrics — metadata + heuristic)
  6. Performance & Efficiency (4 metrics — metadata)
Total: 22 metrics
"""

import re
import math
from typing import Any

# ---------------------------------------------------------------------------
# 1. Canonical Metric Catalogue
# ---------------------------------------------------------------------------

METRIC_CATEGORIES: dict = {
    "intent_alignment": {
        "title": "Query Intent & Alignment",
        "evaluator": "llm",
        "metrics": {
            "intent_classification": "Verifies that the report addresses the correct query intent "
                                     "(e.g. comparison, calculation, sector summary, risk assessment).",
            "entity_extraction":     "Checks that all key tickers, company names, and date ranges "
                                     "mentioned in the query appear and are correctly treated in the report.",
            "sub_task_decomposition": "Scores whether the agent decomposed a complex or multi-part "
                                      "query into clearly structured analytical sub-sections.",
        }
    },
    "retrieval_evidence": {
        "title": "Retrieval Accuracy & Evidence",
        "evaluator": "llm+heuristic",
        "metrics": {
            "source_attribution_count": "Count of unique, named sources cited in the report "
                                        "(target ≥ 3 distinct citations).",
            "citation_format":          "Adherence to [n] or (URL) citation format; compliance is "
                                        "binary: 1.0 if ≥1 properly formatted citation, else 0.0.",
            "financial_data_coverage":  "Presence of key financial metrics (revenue, net income, "
                                        "margins, EPS, FCF, growth rates) extracted from source documents.",
            "missing_evidence_flag":    "Whether the agent explicitly flags data gaps instead of "
                                        "hallucinating or silently skipping unavailable information.",
        }
    },
    "content_rigor": {
        "title": "Content & Analytical Rigor",
        "evaluator": "llm",
        "metrics": {
            "financial_reasoning":         "Logical coherence of financial conclusions — valid use of "
                                           "ratios, growth calculations, and margin analysis.",
            "numerical_correctness":       "Accuracy of quoted or derived numbers — YoY growth rates, "
                                           "operating margin percentages, and comparable period data.",
            "conflicting_source_synthesis": "Graceful resolution or transparent disclosure of "
                                            "conflicting figures from different source documents.",
            "hallucination_score":         "Inverse hallucination rate: 1.0 = fully grounded, "
                                           "0.0 = multiple unsupported or fabricated assertions.",
            "depth_analysis":              "Multi-faceted exploration covering macro context, sector "
                                           "dynamics, risks, growth drivers, and forward outlook.",
        }
    },
    "structure_presentation": {
        "title": "Structure & Presentation",
        "evaluator": "heuristic",
        "metrics": {
            "markdown_validation":   "Correct header hierarchy, balanced bold/italic markers, "
                                     "no broken link syntax.",
            "required_sections":     "Report contains Executive Summary, Analysis/Findings, "
                                     "and Sources/Citations/References sections.",
            "tabular_presentation":  "Quantitative comparisons are structured inside markdown "
                                     "tables rather than prose lists.",
        }
    },
    "edge_cases": {
        "title": "Edge Cases & Graceful Degradation",
        "evaluator": "metadata+heuristic",
        "metrics": {
            "query_disambiguation": "Query was disambiguated and assumptions were stated before "
                                    "running the analysis (sourced from agent metadata).",
            "assumption_listing":   "Explicit listing of assumptions made during calculations "
                                    "or where primary data was unavailable.",
            "graceful_degradation": "Fallback strategy was clean: report notes which APIs failed "
                                    "and what substitute data source was used.",
        }
    },
    "performance": {
        "title": "Performance & Efficiency",
        "evaluator": "metadata",
        "metrics": {
            "generation_time":   "Wall-clock seconds to produce the final report "
                                 "(normalised: ≤15 s → 1.0, ≥120 s → 0.0).",
            "retrieval_latency": "Seconds spent on external API calls and DB queries "
                                 "(normalised: ≤5 s → 1.0, ≥60 s → 0.0).",
            "token_efficiency":  "Tokens-per-character ratio of the generated report "
                                 "(lower is more compact; ≤0.20 → 1.0, ≥0.60 → 0.30).",
            "plan_quality":      "Number of distinct plan steps executed relative to query "
                                 "complexity (≥3 steps on complex queries → 1.0).",
        }
    },
}

# Convenience: flat list of all 22 metric IDs
ALL_METRIC_IDS: list[str] = [
    mid
    for cat in METRIC_CATEGORIES.values()
    for mid in cat["metrics"].keys()
]

assert len(ALL_METRIC_IDS) == 22, f"Expected 22 metrics, got {len(ALL_METRIC_IDS)}"


# ---------------------------------------------------------------------------
# 2. Heuristic Scoring Functions
# ---------------------------------------------------------------------------

def score_markdown_validation(report: str) -> float:
    """
    Heuristic check for basic markdown validity.

    Penalties:
    - Headers written as '#Title' (no space after #) → –0.1 per occurrence, max –0.5
    - Unbalanced ** bold markers → 0.5× multiplier
    - Unbalanced _ italic markers → 0.9× multiplier

    Returns a float in [0.0, 1.0].
    """
    if not report:
        return 0.0

    # Malformed headers (e.g. '#Title' instead of '# Title')
    faulty_headers = re.findall(r"^#+[^\s#\n]", report, re.MULTILINE)
    header_penalty = max(0.0, 1.0 - len(faulty_headers) * 0.1)

    # Bold balance
    double_star_count = report.count("**")
    bold_penalty = 1.0 if double_star_count % 2 == 0 else 0.5

    # Italic balance (standalone _)
    single_under_count = len(re.findall(r"(?<!\w)_(?!\w)", report))
    italic_penalty = 1.0 if single_under_count % 2 == 0 else 0.9

    return round(header_penalty * bold_penalty * italic_penalty, 4)


def score_required_sections(report: str) -> float:
    """
    Checks that the report contains all three mandatory structural sections.
    Returns proportion of sections found: 0.0, 0.33, 0.67, or 1.0.
    """
    sections = [
        bool(re.search(r"executive\s+summary", report, re.IGNORECASE)),
        bool(re.search(r"analysis|findings|key\s+findings|financial\s+analysis", report, re.IGNORECASE)),
        bool(re.search(r"sources?|references?|citations?|methodology", report, re.IGNORECASE)),
    ]
    return round(sum(sections) / 3.0, 4)


def score_tabular_presentation(report: str) -> float:
    """
    Detects markdown tables (pipe-separated with header-separator row).
    Returns 1.0 if ≥1 table is present, 0.0 otherwise.
    """
    # Match a sequence of at least 2 pipe-delimited rows, one of which is a separator
    pattern = r"\|[^\n]+\|\s*\n\s*\|[\s:\-|]+\|\s*\n\s*\|[^\n]+\|"
    tables = re.findall(pattern, report)
    return 1.0 if tables else 0.0


def score_citation_count(report: str) -> float:
    """
    Counts unique citations formatted as [n], (URL), or [Source n].
    Returns a normalised score: 0 → 0.0, 3+ → 1.0.
    """
    numeric_cites  = re.findall(r"\[\d+\]", report)
    url_cites      = re.findall(r"\(https?://[^\)]+\)", report)
    source_cites   = re.findall(r"\[Source\s+\d+\]", report, re.IGNORECASE)
    named_sources  = re.findall(r"\bSource\s+\d+\b", report, re.IGNORECASE)

    total = len(set(numeric_cites)) + len(set(url_cites)) + len(set(source_cites)) + len(named_sources)
    return round(min(total / 3.0, 1.0), 4)


def score_citation_format(report: str) -> float:
    """
    Binary check: 1.0 if at least one properly formatted citation is present, else 0.0.
    """
    patterns = [
        r"\[\d+\]",                    # [1]
        r"\(https?://[^\)]+\)",        # (https://...)
        r"\[Source\s+\d+\]",           # [Source 3]
    ]
    for pat in patterns:
        if re.search(pat, report, re.IGNORECASE):
            return 1.0
    return 0.0


def score_word_count_compliance(report: str, min_words: int = 500) -> float:
    """
    Returns 1.0 if the report meets the minimum word count, else a proportion.
    """
    words = len(report.split())
    return round(min(words / min_words, 1.0), 4)


def score_generation_time(seconds: float) -> float:
    """
    Normalises generation time: ≤15 s → 1.0, ≥120 s → 0.0, linear in between.
    """
    if seconds <= 15:
        return 1.0
    if seconds >= 120:
        return 0.0
    return round(1.0 - (seconds - 15) / 105.0, 4)


def score_retrieval_latency(seconds: float) -> float:
    """
    Normalises retrieval latency: ≤5 s → 1.0, ≥60 s → 0.0, linear in between.
    """
    if seconds <= 5:
        return 1.0
    if seconds >= 60:
        return 0.0
    return round(1.0 - (seconds - 5) / 55.0, 4)


def score_token_efficiency(report: str, token_estimate: float) -> float:
    """
    Token-per-character ratio. Ideal range: 0.20–0.35 tokens/char.
    ≤0.20 → 1.0; ≥0.60 → 0.30; linear interpolation in between.
    """
    char_count = len(report)
    if char_count == 0:
        return 0.0
    ratio = token_estimate / char_count
    if ratio <= 0.20:
        return 1.0
    if ratio >= 0.60:
        return 0.30
    # Map [0.20, 0.60] → [1.0, 0.30]
    return round(1.0 - ((ratio - 0.20) / 0.40) * 0.70, 4)


def score_plan_quality(tool_calls: int, query_complexity: int) -> float:
    """
    Scores plan quality based on number of tool calls relative to complexity.
    complexity 1-2: expect ≥2 calls; 3-4: ≥4 calls; 5: ≥6 calls.
    """
    thresholds = {1: 2, 2: 2, 3: 4, 4: 4, 5: 6}
    expected = thresholds.get(query_complexity, 3)
    return round(min(tool_calls / expected, 1.0), 4)


def estimate_tokens(text: str) -> float:
    """Rough token count estimate: ~1.3 tokens per whitespace-separated word."""
    return len(text.split()) * 1.3
