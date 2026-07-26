"""
evaluation/evaluator.py

Autonomous Financial Research System Evaluation Framework — Core Evaluator Engine
===================================================
Combines heuristic scoring (from metrics.py) with an LLM-as-a-judge
call to Gemini/Vertex AI via the project's settings layer, producing
a structured 22-metric quality report for any Autonomous Financial Research System research output.

Usage:
    from evaluation.evaluator import Evaluator
    ev = Evaluator()
    result = ev.evaluate_report(query, report_text, metadata)
"""

from __future__ import annotations

import json
import time
import re
from typing import Any

from evaluation.metrics import (
    score_markdown_validation,
    score_required_sections,
    score_tabular_presentation,
    score_citation_count,
    score_citation_format,
    score_word_count_compliance,
    score_generation_time,
    score_retrieval_latency,
    score_token_efficiency,
    score_plan_quality,
    estimate_tokens,
    ALL_METRIC_IDS,
)


# ---------------------------------------------------------------------------
# LLM-as-a-Judge Prompt
# ---------------------------------------------------------------------------

_LLM_JUDGE_PROMPT = """\
You are a senior financial research evaluator at a top-tier investment bank.
Evaluate the following financial research report generated in response to the user query.

User Query:
{query}

Research Report:
{report}

Score each criterion from 0.0 (completely missing / harmful) to 1.0 (exceptional quality).
Be rigorous. Do not award 1.0 unless the evidence genuinely supports it.

Return a single JSON object with EXACTLY these 11 keys.
Each key maps to an object with "score" (float 0-1) and "feedback" (1-2 sentence string):

{{
  "intent_classification":          {{"score": <float>, "feedback": "<str>"}},
  "entity_extraction":              {{"score": <float>, "feedback": "<str>"}},
  "sub_task_decomposition":         {{"score": <float>, "feedback": "<str>"}},
  "financial_data_coverage":        {{"score": <float>, "feedback": "<str>"}},
  "missing_evidence_flag":          {{"score": <float>, "feedback": "<str>"}},
  "financial_reasoning":            {{"score": <float>, "feedback": "<str>"}},
  "numerical_correctness":          {{"score": <float>, "feedback": "<str>"}},
  "conflicting_source_synthesis":   {{"score": <float>, "feedback": "<str>"}},
  "hallucination_score":            {{"score": <float>, "feedback": "<str>"}},
  "depth_analysis":                 {{"score": <float>, "feedback": "<str>"}},
  "synthesis_quality":              {{"score": <float>, "feedback": "<str>"}}
}}

Criteria descriptions:
1. intent_classification        — Does the report answer the correct question type (comparison / calculation / risk / sector summary)?
2. entity_extraction            — Are all tickers, companies, and time periods from the query correctly identified and addressed?
3. sub_task_decomposition       — Were complex, multi-part queries broken into clearly headed analytical sub-sections?
4. financial_data_coverage      — Are key financial metrics (revenue, margins, EPS, FCF, YoY growth) present and cited from source documents?
5. missing_evidence_flag        — When data is unavailable, does the report explicitly flag the gap instead of hallucinating or skipping?
6. financial_reasoning          — Are ratios, calculations, and financial conclusions logically sound and properly explained?
7. numerical_correctness        — Are quoted or derived numbers accurate (consistent with the query period, sector, and comparison)?
8. conflicting_source_synthesis — Are conflicting figures from different sources resolved or transparently disclosed?
9. hallucination_score          — 1.0 = fully grounded in evidence; 0.0 = multiple fabricated assertions.
10. depth_analysis              — Does the report go beyond surface-level facts to explore macro context, risks, and strategic outlook?
11. synthesis_quality           — Is the narrative cohesive and original, or merely a bullet-point summary of raw data?

Return ONLY the JSON object. No preamble, no trailing text.
"""


# ---------------------------------------------------------------------------
# Evaluator Class
# ---------------------------------------------------------------------------

class Evaluator:
    """
    Scores an Autonomous Financial Research System research report across 22 quality dimensions.

    22 metrics across 6 categories:
      Intent Alignment        (3) — LLM
      Retrieval & Evidence    (4) — LLM + heuristic
      Content & Rigor         (5) — LLM
      Structure               (3) — heuristic
      Edge Cases              (3) — metadata
      Performance             (4) — metadata + heuristic
    """

    def __init__(self) -> None:
        self._llm = None
        self._llm_loaded = False

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def evaluate_report(
        self,
        query: str,
        report: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Full 22-metric evaluation.

        Parameters
        ----------
        query    : Original research query.
        report   : The final report text produced by Autonomous Financial Research System.
        metadata : Agent execution metadata dict (from ResearchState.metadata).
                   Expected keys (all optional, defaults applied):
                     generation_time   (float, seconds)
                     retrieval_time    (float, seconds)
                     tool_calls        (list)
                     query_complexity  (int, 1–5)
                     fallback_active   (bool)
                     disambiguation_performed (bool)
                     assumptions_listed       (bool)

        Returns
        -------
        dict with keys:
            heuristic_scores  — all heuristic metric scores
            llm_scores        — all LLM-judge metric scores
            all_scores        — merged flat dict of all 22 metric → score
            aggregated        — 6-category averages + overall quality score
            performance       — timing / efficiency metadata
            eval_latency_sec  — seconds spent running this evaluation
        """
        if metadata is None:
            metadata = {}

        t0 = time.time()

        # 1. Heuristic layer
        heuristic = self._run_heuristics(report, metadata)

        # 2. LLM-as-a-judge layer
        llm = self._run_llm_judge(query, report)

        # 3. Merge into flat scores dict
        all_scores: dict[str, float] = {**heuristic, **{k: v["score"] for k, v in llm.items()}}

        # 4. Category aggregates + overall
        aggregated = self._aggregate(all_scores)

        # 5. Performance metadata
        tool_calls   = metadata.get("tool_calls", [])
        num_calls    = len(tool_calls) if isinstance(tool_calls, list) else 0
        token_est    = estimate_tokens(report)
        gen_time     = metadata.get("generation_time", 0.0)
        ret_time     = metadata.get("retrieval_time",  metadata.get("retrieval_latency", 0.0))

        performance = {
            "generation_time_sec":  gen_time,
            "retrieval_latency_sec": ret_time,
            "token_estimate":       round(token_est),
            "word_count":           len(report.split()),
            "char_count":           len(report),
            "tool_call_count":      num_calls,
        }

        return {
            "heuristic_scores": heuristic,
            "llm_scores":       llm,
            "all_scores":       all_scores,
            "aggregated":       aggregated,
            "performance":      performance,
            "eval_latency_sec": round(time.time() - t0, 3),
        }

    # ------------------------------------------------------------------
    # Heuristic Layer
    # ------------------------------------------------------------------

    def _run_heuristics(self, report: str, metadata: dict) -> dict[str, float]:
        """Computes 11 heuristic metric scores."""
        tool_calls     = metadata.get("tool_calls", [])
        num_calls      = len(tool_calls) if isinstance(tool_calls, list) else 0
        complexity     = int(metadata.get("query_complexity", 3))
        gen_time       = float(metadata.get("generation_time", 30.0))
        ret_time       = float(metadata.get("retrieval_time", metadata.get("retrieval_latency", 10.0)))
        fallback       = bool(metadata.get("fallback_active",            metadata.get("fallback_used", False)))
        disambig       = bool(metadata.get("disambiguation_performed",   True))
        assumptions    = bool(metadata.get("assumptions_listed",         True))
        token_est      = estimate_tokens(report)

        return {
            # Structure & Presentation (3)
            "markdown_validation":  score_markdown_validation(report),
            "required_sections":    score_required_sections(report),
            "tabular_presentation": score_tabular_presentation(report),

            # Retrieval & Evidence — heuristic portion (2)
            "source_attribution_count": score_citation_count(report),
            "citation_format":          score_citation_format(report),

            # Edge Cases (3)
            "query_disambiguation": 1.0 if disambig else 0.0,
            "assumption_listing":   1.0 if assumptions else 0.0,
            "graceful_degradation": (0.6 if fallback else 1.0),   # penalty if fallback was needed

            # Performance (4)
            "generation_time":   score_generation_time(gen_time),
            "retrieval_latency": score_retrieval_latency(ret_time),
            "token_efficiency":  score_token_efficiency(report, token_est),
            "plan_quality":      score_plan_quality(num_calls, complexity),
        }

    # ------------------------------------------------------------------
    # LLM-as-a-Judge Layer
    # ------------------------------------------------------------------

    def _run_llm_judge(self, query: str, report: str) -> dict[str, dict]:
        """
        Calls the configured LLM to score 11 qualitative metrics.
        Returns a dict keyed by metric name → {"score": float, "feedback": str}.
        Falls back to sensible defaults if the LLM call fails.
        """
        llm = self._get_llm()
        if llm is None:
            return self._fallback_llm_scores("LLM client unavailable.")

        # Truncate very long reports to keep prompt inside context limits
        max_report_chars = 8_000
        truncated_report = report[:max_report_chars]
        if len(report) > max_report_chars:
            truncated_report += "\n\n[... report truncated for evaluation ...]"

        prompt = _LLM_JUDGE_PROMPT.format(query=query, report=truncated_report)

        try:
            response = llm.invoke(prompt)
            raw = response.content if hasattr(response, "content") else str(response)
            return self._parse_llm_response(raw)
        except Exception as exc:
            return self._fallback_llm_scores(f"LLM call error: {exc}")

    def _get_llm(self):
        """Lazy-loads the project LLM instance (caches after first load)."""
        if self._llm_loaded:
            return self._llm
        self._llm_loaded = True
        try:
            from config.settings import settings
            self._llm = settings.get_llm()
        except Exception as exc:
            print(f"[Evaluator] Warning: could not load LLM — {exc}")
            self._llm = None
        return self._llm

    @staticmethod
    def _parse_llm_response(raw: str) -> dict[str, dict]:
        """
        Extracts the JSON object from the LLM response, handling markdown fences
        and minor formatting quirks.
        """
        expected_keys = [
            "intent_classification", "entity_extraction", "sub_task_decomposition",
            "financial_data_coverage", "missing_evidence_flag",
            "financial_reasoning", "numerical_correctness",
            "conflicting_source_synthesis", "hallucination_score",
            "depth_analysis", "synthesis_quality",
        ]

        # Strip markdown code fences
        text = re.sub(r"```(?:json)?\n?", "", raw).strip()
        # Try to extract the outermost JSON object
        match = re.search(r"\{[\s\S]+\}", text)
        if not match:
            return Evaluator._fallback_llm_scores("Could not find JSON object in LLM response.")

        try:
            parsed = json.loads(match.group())
        except json.JSONDecodeError:
            return Evaluator._fallback_llm_scores("JSON parse error in LLM response.")

        result: dict[str, dict] = {}
        for key in expected_keys:
            raw_val = parsed.get(key, {})
            if isinstance(raw_val, dict):
                score   = float(raw_val.get("score", 0.75))
                feedback = str(raw_val.get("feedback", "No feedback."))
            else:
                score   = 0.75
                feedback = str(raw_val)
            result[key] = {"score": round(min(max(score, 0.0), 1.0), 4), "feedback": feedback}

        return result

    @staticmethod
    def _fallback_llm_scores(reason: str) -> dict[str, dict]:
        """Returns neutral fallback scores when the LLM is unavailable."""
        keys = [
            "intent_classification", "entity_extraction", "sub_task_decomposition",
            "financial_data_coverage", "missing_evidence_flag",
            "financial_reasoning", "numerical_correctness",
            "conflicting_source_synthesis", "hallucination_score",
            "depth_analysis", "synthesis_quality",
        ]
        return {k: {"score": 0.75, "feedback": f"Fallback: {reason}"} for k in keys}

    # ------------------------------------------------------------------
    # Aggregation Layer
    # ------------------------------------------------------------------

    def _aggregate(self, scores: dict[str, float]) -> dict[str, Any]:
        """
        Computes per-category averages and an overall weighted quality score.

        Weight distribution (sums to 1.0):
          Intent Alignment     0.20
          Retrieval & Evidence 0.20
          Content & Rigor      0.25
          Structure            0.10
          Edge Cases           0.10
          Performance          0.15
        """
        def avg(keys: list[str]) -> float:
            vals = [scores[k] for k in keys if k in scores]
            return round(sum(vals) / len(vals), 4) if vals else 0.0

        cat_intent     = avg(["intent_classification", "entity_extraction", "sub_task_decomposition"])
        cat_retrieval  = avg(["source_attribution_count", "citation_format",
                              "financial_data_coverage", "missing_evidence_flag"])
        cat_rigor      = avg(["financial_reasoning", "numerical_correctness",
                              "conflicting_source_synthesis", "hallucination_score", "depth_analysis"])
        cat_structure  = avg(["markdown_validation", "required_sections", "tabular_presentation"])
        cat_edge       = avg(["query_disambiguation", "assumption_listing", "graceful_degradation"])
        cat_perf       = avg(["generation_time", "retrieval_latency", "token_efficiency", "plan_quality"])

        overall = round(
            cat_intent    * 0.20 +
            cat_retrieval * 0.20 +
            cat_rigor     * 0.25 +
            cat_structure * 0.10 +
            cat_edge      * 0.10 +
            cat_perf      * 0.15,
            4
        )

        grade = _letter_grade(overall)

        return {
            "intent_alignment_avg":     cat_intent,
            "retrieval_evidence_avg":   cat_retrieval,
            "content_rigor_avg":        cat_rigor,
            "structure_presentation_avg": cat_structure,
            "edge_cases_avg":           cat_edge,
            "performance_avg":          cat_perf,
            "overall_quality_score":    overall,
            "letter_grade":             grade,
        }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _letter_grade(score: float) -> str:
    """Maps a 0–1 quality score to a letter grade."""
    if score >= 0.90:
        return "A+"
    elif score >= 0.85:
        return "A"
    elif score >= 0.80:
        return "A-"
    elif score >= 0.75:
        return "B+"
    elif score >= 0.70:
        return "B"
    elif score >= 0.65:
        return "B-"
    elif score >= 0.60:
        return "C+"
    elif score >= 0.55:
        return "C"
    else:
        return "D"
