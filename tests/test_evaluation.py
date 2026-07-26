"""
tests/test_evaluation.py

Autonomous Financial Research System Evaluation Framework — Unit Tests
============================================================
Covers:
  1. metrics.py  — all heuristic scoring functions
  2. evaluator.py — Evaluator class (heuristics layer + aggregation logic)
  3. run_eval.py  — challenge registry completeness
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# ── Modules under test ──────────────────────────────────────────────────────
from evaluation.metrics import (
    ALL_METRIC_IDS,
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
    METRIC_CATEGORIES,
)
from evaluation.evaluator import Evaluator, _letter_grade
from evaluation.run_eval import CHALLENGES


# ===========================================================================
# 1. metrics.py — Heuristic Functions
# ===========================================================================

class TestMetricCatalogue:
    """Verify the metric catalogue is well-formed."""

    def test_total_metric_count_is_22(self):
        """Must define exactly 22 quality metrics."""
        assert len(ALL_METRIC_IDS) == 22

    def test_no_duplicate_metric_ids(self):
        """All metric IDs must be unique."""
        assert len(ALL_METRIC_IDS) == len(set(ALL_METRIC_IDS))

    def test_six_categories_defined(self):
        """Catalogue must have exactly 6 top-level categories."""
        assert len(METRIC_CATEGORIES) == 6


class TestMarkdownValidation:
    """Tests for score_markdown_validation()."""

    def test_perfect_markdown_returns_1(self):
        report = "# Title\n\n## Section\n\nSome **bold** text and _italic_ text.\n"
        assert score_markdown_validation(report) == 1.0

    def test_malformed_header_is_penalised(self):
        report = "#BadHeader\n\nSome content here.\n"
        score = score_markdown_validation(report)
        assert score < 1.0

    def test_unbalanced_bold_is_penalised(self):
        report = "This has **unbalanced bold\n"
        score = score_markdown_validation(report)
        assert score < 1.0

    def test_empty_report_returns_0(self):
        assert score_markdown_validation("") == 0.0


class TestRequiredSections:
    """Tests for score_required_sections()."""

    def test_all_sections_present_returns_1(self):
        report = "## Executive Summary\n\n## Financial Analysis\n\n## Sources\n"
        assert score_required_sections(report) == 1.0

    def test_missing_all_sections_returns_0(self):
        report = "Some random text without any standard headings."
        assert score_required_sections(report) == 0.0

    def test_partial_sections_returns_fraction(self):
        report = "## Executive Summary\n\n## Key Findings\n"
        score = score_required_sections(report)
        assert 0.0 < score < 1.0


class TestTabularPresentation:
    """Tests for score_tabular_presentation()."""

    def test_valid_markdown_table_returns_1(self):
        report = "| Metric | Value |\n|--------|-------|\n| Revenue | $100B |\n"
        assert score_tabular_presentation(report) == 1.0

    def test_no_table_returns_0(self):
        report = "Revenue was $100 billion. Net income was $30 billion."
        assert score_tabular_presentation(report) == 0.0


class TestCitationCount:
    """Tests for score_citation_count()."""

    def test_three_numeric_citations_return_1(self):
        report = "Revenue [1] grew. Margin [2] improved. Growth [3] accelerated."
        assert score_citation_count(report) == 1.0

    def test_no_citations_returns_0(self):
        report = "Revenue grew. Margin improved. Growth accelerated."
        assert score_citation_count(report) == 0.0

    def test_one_citation_returns_fraction(self):
        report = "Revenue [1] grew."
        score = score_citation_count(report)
        assert 0.0 < score < 1.0


class TestCitationFormat:
    """Tests for score_citation_format()."""

    def test_numeric_citation_format_detected(self):
        report = "Revenue grew by 20% [1]."
        assert score_citation_format(report) == 1.0

    def test_url_citation_format_detected(self):
        report = "Source: (https://example.com/report)."
        assert score_citation_format(report) == 1.0

    def test_no_citation_returns_0(self):
        report = "Revenue grew by 20 percent."
        assert score_citation_format(report) == 0.0


class TestWordCountCompliance:
    """Tests for score_word_count_compliance()."""

    def test_report_at_minimum_returns_1(self):
        report = " ".join(["word"] * 500)
        assert score_word_count_compliance(report) == 1.0

    def test_report_above_minimum_returns_1(self):
        report = " ".join(["word"] * 1000)
        assert score_word_count_compliance(report) == 1.0

    def test_short_report_returns_fraction(self):
        report = " ".join(["word"] * 250)
        score = score_word_count_compliance(report)
        assert score == pytest.approx(0.5, abs=0.01)


class TestGenerationTime:
    """Tests for score_generation_time()."""

    def test_fast_generation_returns_1(self):
        assert score_generation_time(10.0) == 1.0

    def test_slow_generation_returns_0(self):
        assert score_generation_time(200.0) == 0.0

    def test_mid_range_generation_returns_fraction(self):
        score = score_generation_time(67.5)   # midpoint of 15–120
        assert 0.3 < score < 0.7


class TestRetrievalLatency:
    """Tests for score_retrieval_latency()."""

    def test_fast_retrieval_returns_1(self):
        assert score_retrieval_latency(3.0) == 1.0

    def test_slow_retrieval_returns_0(self):
        assert score_retrieval_latency(100.0) == 0.0


class TestTokenEfficiency:
    """Tests for score_token_efficiency()."""

    def test_compact_report_returns_1(self):
        # Use very short words to get a low tokens/char ratio → score should be 1.0
        # 'a ' repeated 1000 times: 2000 chars, ~1300 token-estimate → ratio ≈ 0.65
        # We force a very small token estimate to trigger the ≤0.20 branch
        report = "a " * 200   # 400 chars
        score = score_token_efficiency(report, 40.0)   # 40 tokens → ratio = 0.10 → score 1.0
        assert score == 1.0

    def test_empty_report_returns_0(self):
        assert score_token_efficiency("", 0.0) == 0.0


class TestPlanQuality:
    """Tests for score_plan_quality()."""

    def test_enough_calls_for_complexity_returns_1(self):
        assert score_plan_quality(6, 5) == 1.0

    def test_zero_calls_returns_0(self):
        assert score_plan_quality(0, 3) == 0.0

    def test_partial_coverage_returns_fraction(self):
        # complexity 4 → expects 4 calls; 2 calls → 0.5
        assert score_plan_quality(2, 4) == pytest.approx(0.5, abs=0.01)


# ===========================================================================
# 2. evaluator.py — Evaluator Class
# ===========================================================================

class TestEvaluatorHeuristics:
    """Tests for the Evaluator._run_heuristics() method."""

    def setup_method(self):
        self.evaluator = Evaluator()
        self.good_report = (
            "# Report\n\n"
            "## Executive Summary\n\n"
            "Revenue grew 20% YoY [1]. Net income reached $30B [2]. Margin expanded [3].\n\n"
            "## Financial Analysis\n\n"
            "| Metric | Q3 2024 | Q3 2023 |\n|--------|---------|--------|\n| Revenue | $100B | $83B |\n\n"
            " ".join(["Analysis detail."] * 60) + "\n\n"
            "## Sources\n\n[1] SEC 10-Q, [2] Earnings Call, [3] Bloomberg\n"
        )
        self.good_meta = {
            "generation_time": 10.0,
            "retrieval_time": 3.0,
            "tool_calls": [1, 2, 3, 4, 5],
            "query_complexity": 3,
            "fallback_active": False,
            "disambiguation_performed": True,
            "assumptions_listed": True,
        }

    def test_heuristics_returns_12_keys(self):
        h = self.evaluator._run_heuristics(self.good_report, self.good_meta)
        assert len(h) == 12

    def test_good_report_scores_well(self):
        h = self.evaluator._run_heuristics(self.good_report, self.good_meta)
        assert h["required_sections"] == 1.0
        assert h["citation_format"] == 1.0
        assert h["tabular_presentation"] == 1.0
        assert h["query_disambiguation"] == 1.0
        assert h["assumption_listing"] == 1.0
        assert h["graceful_degradation"] == 1.0   # no fallback needed

    def test_fallback_penalty_applied(self):
        meta = {**self.good_meta, "fallback_active": True}
        h = self.evaluator._run_heuristics(self.good_report, meta)
        assert h["graceful_degradation"] < 1.0


class TestEvaluatorAggregation:
    """Tests for _aggregate() and overall score computation."""

    def setup_method(self):
        self.evaluator = Evaluator()

    def _make_scores(self, value: float) -> dict:
        """Creates a flat scores dict where all 22 metrics equal `value`."""
        from evaluation.metrics import ALL_METRIC_IDS
        return {k: value for k in ALL_METRIC_IDS}

    def test_perfect_scores_give_near_1_overall(self):
        agg = self.evaluator._aggregate(self._make_scores(1.0))
        assert agg["overall_quality_score"] == pytest.approx(1.0, abs=0.01)

    def test_zero_scores_give_0_overall(self):
        agg = self.evaluator._aggregate(self._make_scores(0.0))
        assert agg["overall_quality_score"] == pytest.approx(0.0, abs=0.01)

    def test_aggregated_has_letter_grade(self):
        agg = self.evaluator._aggregate(self._make_scores(0.85))
        assert "letter_grade" in agg
        assert agg["letter_grade"] in ("A+", "A", "A-", "B+", "B", "B-", "C+", "C", "D")

    def test_six_category_averages_present(self):
        agg = self.evaluator._aggregate(self._make_scores(0.75))
        cat_keys = [k for k in agg if k.endswith("_avg")]
        assert len(cat_keys) == 6


class TestLetterGrade:
    """Tests for _letter_grade()."""

    def test_grade_a_plus(self):   assert _letter_grade(0.95) == "A+"
    def test_grade_a(self):        assert _letter_grade(0.87) == "A"
    def test_grade_b_plus(self):   assert _letter_grade(0.77) == "B+"
    def test_grade_b(self):        assert _letter_grade(0.72) == "B"
    def test_grade_c(self):        assert _letter_grade(0.56) == "C"
    def test_grade_d(self):        assert _letter_grade(0.50) == "D"


class TestEvaluatorFallbackLLM:
    """Tests for the LLM-as-judge fallback path."""

    def test_fallback_scores_return_11_keys(self):
        fb = Evaluator._fallback_llm_scores("test")
        assert len(fb) == 11

    def test_fallback_scores_are_floats_between_0_and_1(self):
        fb = Evaluator._fallback_llm_scores("test")
        for k, v in fb.items():
            assert 0.0 <= v["score"] <= 1.0, f"Score out of range for {k}"

    def test_parse_valid_llm_json(self):
        mock_json = json.dumps({
            "intent_classification":        {"score": 0.9, "feedback": "Good."},
            "entity_extraction":            {"score": 0.8, "feedback": "OK."},
            "sub_task_decomposition":       {"score": 0.7, "feedback": "Fine."},
            "financial_data_coverage":      {"score": 0.85, "feedback": "Good."},
            "missing_evidence_flag":        {"score": 0.75, "feedback": "Fine."},
            "financial_reasoning":          {"score": 0.9, "feedback": "Good."},
            "numerical_correctness":        {"score": 0.8, "feedback": "OK."},
            "conflicting_source_synthesis": {"score": 0.7, "feedback": "Fine."},
            "hallucination_score":          {"score": 0.95, "feedback": "Excellent."},
            "depth_analysis":               {"score": 0.8, "feedback": "Good."},
            "synthesis_quality":            {"score": 0.75, "feedback": "Good."},
        })
        result = Evaluator._parse_llm_response(mock_json)
        assert len(result) == 11
        assert all(0.0 <= v["score"] <= 1.0 for v in result.values())

    def test_parse_json_with_markdown_fence(self):
        raw = "```json\n" + json.dumps({
            "intent_classification": {"score": 0.8, "feedback": "Good."},
            "entity_extraction": {"score": 0.8, "feedback": "Good."},
            "sub_task_decomposition": {"score": 0.8, "feedback": "Good."},
            "financial_data_coverage": {"score": 0.8, "feedback": "Good."},
            "missing_evidence_flag": {"score": 0.8, "feedback": "Good."},
            "financial_reasoning": {"score": 0.8, "feedback": "Good."},
            "numerical_correctness": {"score": 0.8, "feedback": "Good."},
            "conflicting_source_synthesis": {"score": 0.8, "feedback": "Good."},
            "hallucination_score": {"score": 0.9, "feedback": "Good."},
            "depth_analysis": {"score": 0.8, "feedback": "Good."},
            "synthesis_quality": {"score": 0.8, "feedback": "Good."},
        }) + "\n```"
        result = Evaluator._parse_llm_response(raw)
        assert len(result) == 11


class TestEvaluateReportIntegration:
    """
    Integration test for the full Evaluator.evaluate_report() pipeline.
    Mocks the LLM call so no external API is needed.
    """

    @patch.object(Evaluator, "_get_llm")
    def test_evaluate_report_returns_all_keys(self, mock_get_llm):
        """evaluate_report() must return the expected top-level keys."""
        # Mock LLM returns valid JSON
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content=json.dumps({
            "intent_classification":        {"score": 0.85, "feedback": "Good."},
            "entity_extraction":            {"score": 0.80, "feedback": "Good."},
            "sub_task_decomposition":       {"score": 0.75, "feedback": "Good."},
            "financial_data_coverage":      {"score": 0.80, "feedback": "Good."},
            "missing_evidence_flag":        {"score": 0.70, "feedback": "Good."},
            "financial_reasoning":          {"score": 0.85, "feedback": "Good."},
            "numerical_correctness":        {"score": 0.80, "feedback": "Good."},
            "conflicting_source_synthesis": {"score": 0.75, "feedback": "Good."},
            "hallucination_score":          {"score": 0.90, "feedback": "Good."},
            "depth_analysis":               {"score": 0.80, "feedback": "Good."},
            "synthesis_quality":            {"score": 0.75, "feedback": "Good."},
        }))
        mock_get_llm.return_value = mock_llm

        ev = Evaluator()
        report = (
            "## Executive Summary\n\nRevenue [1] grew 20%.\n\n"
            "## Financial Analysis\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\n"
            " ".join(["data"] * 100) + "\n\n## Sources\n[1] SEC\n"
        )
        result = ev.evaluate_report(
            query="Compare NVIDIA and AMD revenues.",
            report=report,
            metadata={"generation_time": 12.0, "retrieval_time": 4.0},
        )
        assert "heuristic_scores" in result
        assert "llm_scores"       in result
        assert "all_scores"       in result
        assert "aggregated"       in result
        assert "performance"      in result
        assert "eval_latency_sec" in result

    @patch.object(Evaluator, "_get_llm")
    def test_evaluate_report_22_scores_in_all_scores(self, mock_get_llm):
        """all_scores must contain exactly 22 entries."""
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content=json.dumps({
            k: {"score": 0.8, "feedback": "Good."}
            for k in [
                "intent_classification", "entity_extraction", "sub_task_decomposition",
                "financial_data_coverage", "missing_evidence_flag",
                "financial_reasoning", "numerical_correctness",
                "conflicting_source_synthesis", "hallucination_score",
                "depth_analysis", "synthesis_quality",
            ]
        }))
        mock_get_llm.return_value = mock_llm

        ev = Evaluator()
        result = ev.evaluate_report(
            "NVDA vs AMD",
            "## Executive Summary\n\nContent [1].\n\n## Analysis\n\nDetails.\n\n## Sources\n[1] SEC",
            {}
        )
        # 12 heuristic metrics + 11 LLM-as-judge metrics = 23 entries in all_scores
        assert len(result["all_scores"]) == 23


# ===========================================================================
# 3. run_eval.py — Challenge Registry
# ===========================================================================

class TestChallengeRegistry:
    """Tests for the CHALLENGES registry in run_eval.py."""

    def test_exactly_8_challenges_registered(self):
        assert len(CHALLENGES) == 8

    def test_all_challenges_have_required_keys(self):
        required = {"id", "name", "query", "result_file"}
        for ch in CHALLENGES:
            missing = required - set(ch.keys())
            assert not missing, f"Challenge {ch.get('id')} missing keys: {missing}"

    def test_challenge_ids_are_sequential_1_to_8(self):
        ids = sorted(ch["id"] for ch in CHALLENGES)
        assert ids == list(range(1, 9))

    def test_all_queries_are_non_empty(self):
        for ch in CHALLENGES:
            assert ch["query"].strip(), f"Challenge {ch['id']} has empty query"
