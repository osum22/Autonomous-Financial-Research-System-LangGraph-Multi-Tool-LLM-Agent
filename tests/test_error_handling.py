"""
tests/test_error_handling.py

Verification tests for the Autonomous Financial Research System error-handling layer.
Covers:
  1. CircuitBreaker state machine (CLOSED → OPEN → HALF_OPEN transitions)
  2. CircuitBreakerManager.execute() delegation and blocking behaviour
  3. FallbackManager routing for known and unknown tool failures
  4. execute_with_error_handling() end-to-end (retry + fallback)
"""

import time
import pytest
from unittest.mock import patch, MagicMock, call

# ── Imports under test ──────────────────────────────────────────────────────
from agent.circuit_breaker import (
    ToolCircuitBreaker,
    CircuitBreakerManager,
    CircuitBreakerOpenException,
    circuit_breaker_manager,
)
from agent.fallback_chains import FallbackManager
from agent.error_handler import execute_with_error_handling


# ============================================================================
# 1. ToolCircuitBreaker unit tests
# ============================================================================

class TestToolCircuitBreaker:
    """Verify that the per-tool circuit breaker transitions states correctly."""

    def setup_method(self):
        """Create a fresh breaker before every test."""
        self.breaker = ToolCircuitBreaker(failure_threshold=3, recovery_cooldown=30.0)

    # ── Initial state ────────────────────────────────────────────────────────

    def test_initial_state_is_closed(self):
        """A freshly created circuit breaker must start in CLOSED state."""
        assert self.breaker.state == "CLOSED"
        assert self.breaker.failure_count == 0

    def test_check_state_returns_closed_immediately(self):
        """check_state() on a fresh breaker must return CLOSED."""
        assert self.breaker.check_state() == "CLOSED"

    # ── Recording successes ──────────────────────────────────────────────────

    def test_record_success_resets_failure_count(self):
        """After failures, a success must reset the failure counter."""
        self.breaker.record_failure()
        self.breaker.record_failure()
        self.breaker.record_success()
        assert self.breaker.failure_count == 0
        assert self.breaker.state == "CLOSED"

    # ── CLOSED → OPEN transition ──────────────────────────────────────────────

    def test_trip_open_after_threshold_failures(self):
        """Breaker must trip OPEN once failure_threshold is reached."""
        for _ in range(3):
            self.breaker.record_failure()
        assert self.breaker.state == "OPEN"
        assert self.breaker.failure_count == 3

    def test_does_not_trip_before_threshold(self):
        """Breaker must stay CLOSED until exactly threshold failures occur."""
        for _ in range(2):
            self.breaker.record_failure()
        assert self.breaker.state == "CLOSED"

    # ── OPEN → HALF_OPEN transition ───────────────────────────────────────────

    def test_transitions_to_half_open_after_cooldown(self):
        """After cooldown expires, OPEN state must become HALF_OPEN."""
        # Use a very short cooldown so we don't have to wait 30 s
        breaker = ToolCircuitBreaker(failure_threshold=1, recovery_cooldown=0.05)
        breaker.record_failure()           # trips to OPEN
        assert breaker.state == "OPEN"

        time.sleep(0.1)                    # wait past cooldown
        state = breaker.check_state()
        assert state == "HALF_OPEN"

    def test_stays_open_before_cooldown(self):
        """OPEN state must not change before the cooldown period has elapsed."""
        breaker = ToolCircuitBreaker(failure_threshold=1, recovery_cooldown=60.0)
        breaker.record_failure()
        state = breaker.check_state()
        assert state == "OPEN"

    # ── HALF_OPEN recovery ────────────────────────────────────────────────────

    def test_success_in_half_open_closes_breaker(self):
        """A success while HALF_OPEN must close the breaker."""
        breaker = ToolCircuitBreaker(failure_threshold=1, recovery_cooldown=0.05)
        breaker.record_failure()
        time.sleep(0.1)
        breaker.check_state()              # → HALF_OPEN
        breaker.record_success()
        assert breaker.state == "CLOSED"
        assert breaker.failure_count == 0


# ============================================================================
# 2. CircuitBreakerManager unit tests
# ============================================================================

class TestCircuitBreakerManager:
    """Verify that the manager correctly wraps tool calls and manages breakers."""

    def setup_method(self):
        self.manager = CircuitBreakerManager(failure_threshold=3, recovery_cooldown=30.0)

    # ── Happy path ────────────────────────────────────────────────────────────

    def test_execute_returns_result_on_success(self):
        """Manager must pass through the return value from a successful function."""
        def good_func(x, y):
            return x + y

        result = self.manager.execute("test_tool", good_func, 3, 4)
        assert result == 7

    # ── Failure tracking ──────────────────────────────────────────────────────

    def test_execute_records_failures_per_tool(self):
        """Failures must be tracked per-tool, not globally."""
        def bad_func():
            raise ValueError("boom")

        for _ in range(2):
            with pytest.raises(ValueError):
                self.manager.execute("flaky_tool", bad_func)

        breaker = self.manager._get_breaker("flaky_tool")
        assert breaker.failure_count == 2

    def test_execute_raises_open_exception_when_tripped(self):
        """After threshold failures, manager must raise CircuitBreakerOpenException."""
        def bad_func():
            raise RuntimeError("down")

        for _ in range(3):
            with pytest.raises(RuntimeError):
                self.manager.execute("broken_tool", bad_func)

        # Fourth call must be blocked immediately
        with pytest.raises(CircuitBreakerOpenException):
            self.manager.execute("broken_tool", bad_func)

    def test_different_tools_have_independent_breakers(self):
        """Failures in tool A must not affect the breaker for tool B."""
        def bad_func():
            raise RuntimeError("down")

        for _ in range(3):
            with pytest.raises(RuntimeError):
                self.manager.execute("tool_a", bad_func)

        # tool_b should still be CLOSED
        def good_func():
            return "ok"

        result = self.manager.execute("tool_b", good_func)
        assert result == "ok"


# ============================================================================
# 3. FallbackManager routing tests
# ============================================================================

class TestFallbackManager:
    """Verify that FallbackManager routes to correct fallback strategies."""

    def _mock_web_search(self, results=None):
        """Returns a MagicMock that simulates tool_registry.get_tool_func('web_search')."""
        if results is None:
            results = [
                {"title": "Test Article", "url": "https://example.com", "content": "Test content about financials."}
            ]
        return MagicMock(return_value=results)

    # ── sec_filing_search fallback ────────────────────────────────────────────

    @patch("agent.fallback_chains.tool_registry")
    def test_sec_filing_fallback_returns_expected_keys(self, mock_registry):
        """sec_filing_search fallback must return a dict with required keys."""
        mock_web_func = self._mock_web_search()
        mock_registry.get_tool_func.return_value = mock_web_func

        result = FallbackManager.execute_fallback(
            "sec_filing_search",
            "Connection timeout",
            ticker="AAPL",
            filing_type="10-K",
            year=2024
        )

        assert result["fallback_active"] is True
        assert result["ticker"] == "AAPL"
        assert result["filing_type"] == "10-K"
        assert "text_snippet" in result

    # ── financial_data_api fallback ───────────────────────────────────────────

    @patch("agent.fallback_chains.tool_registry")
    def test_financial_data_fallback_returns_expected_keys(self, mock_registry):
        """financial_data_api fallback must return a dict with required keys."""
        mock_web_func = self._mock_web_search()
        mock_registry.get_tool_func.return_value = mock_web_func

        result = FallbackManager.execute_fallback(
            "financial_data_api",
            "Rate limit exceeded",
            ticker="MSFT",
            statement_type="income_statement",
            period="annual"
        )

        assert result["fallback_active"] is True
        assert result["ticker"] == "MSFT"
        assert "data" in result

    # ── news_sentiment fallback ───────────────────────────────────────────────

    @patch("agent.fallback_chains.tool_registry")
    def test_news_sentiment_fallback_returns_neutral_articles(self, mock_registry):
        """news_sentiment fallback must return neutral articles list."""
        mock_web_func = self._mock_web_search()
        mock_registry.get_tool_func.return_value = mock_web_func

        result = FallbackManager.execute_fallback(
            "news_sentiment",
            "API error",
            ticker="GOOGL"
        )

        assert result["fallback_active"] is True
        assert result["overall_sentiment"] == "neutral"
        assert isinstance(result["articles"], list)

    # ── company_profile fallback ──────────────────────────────────────────────

    @patch("agent.fallback_chains.tool_registry")
    def test_company_profile_fallback_returns_description(self, mock_registry):
        """company_profile fallback must return a company description."""
        mock_web_func = self._mock_web_search(
            results=[{"title": "Tesla Inc", "url": "https://example.com", "content": "Tesla is an EV company."}]
        )
        mock_registry.get_tool_func.return_value = mock_web_func

        result = FallbackManager.execute_fallback(
            "company_profile",
            "Not found",
            ticker="TSLA"
        )

        assert result["fallback_active"] is True
        assert "description" in result

    # ── Generic/unknown tool fallback ─────────────────────────────────────────

    @patch("agent.fallback_chains.tool_registry")
    def test_generic_fallback_for_unknown_tool(self, mock_registry):
        """Unknown tools must route to the generic web search fallback."""
        mock_web_func = self._mock_web_search()
        mock_registry.get_tool_func.return_value = mock_web_func

        result = FallbackManager.execute_fallback(
            "some_unknown_tool",
            "error",
            query="What is the DCF of AMZN?"
        )

        assert result["fallback_active"] is True
        assert result["tool_name"] == "some_unknown_tool"


# ============================================================================
# 4. execute_with_error_handling() integration tests
# ============================================================================

class TestExecuteWithErrorHandling:
    """End-to-end tests verifying the full retry + fallback orchestration."""

    # ── Happy path ────────────────────────────────────────────────────────────

    @patch("agent.error_handler.circuit_breaker_manager")
    def test_returns_result_when_tool_succeeds(self, mock_manager):
        """Must return the tool result directly on the first successful call."""
        mock_manager.execute.return_value = {"status": "ok", "data": [1, 2, 3]}

        result = execute_with_error_handling("web_search", query="test query")
        assert result["status"] == "ok"

    # ── Fallback path ─────────────────────────────────────────────────────────

    @patch("agent.error_handler.FallbackManager.execute_fallback")
    @patch("agent.error_handler.circuit_breaker_manager")
    def test_routes_to_fallback_after_circuit_open(self, mock_manager, mock_fallback):
        """When CircuitBreakerOpenException is raised, fallback must be invoked."""
        mock_manager.execute.side_effect = CircuitBreakerOpenException("Circuit is OPEN")
        mock_fallback.return_value = {"fallback_active": True, "data": "fallback_data"}

        result = execute_with_error_handling("sec_filing_search", ticker="AAPL")
        assert result["fallback_active"] is True
        mock_fallback.assert_called_once()

    # ── Double failure path ────────────────────────────────────────────────────

    @patch("agent.error_handler.FallbackManager.execute_fallback")
    @patch("agent.error_handler.circuit_breaker_manager")
    def test_returns_error_dict_when_both_fail(self, mock_manager, mock_fallback):
        """When both primary and fallback fail, must return a structured error dict."""
        mock_manager.execute.side_effect = RuntimeError("Primary tool failed")
        mock_fallback.side_effect = RuntimeError("Fallback tool also failed")

        result = execute_with_error_handling("some_tool", ticker="XYZ")
        assert "error" in result
        assert result["status"] == "failed"
        assert result["fallback_active"] is False
