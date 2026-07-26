import pytest
import tools
from tools.tool_registry import tool_registry


def test_registry_schemas_loaded():
    """Verify that all 12 schemas are successfully loaded from tools/schemas/."""
    schemas = tool_registry.list_tools()
    assert len(schemas) == 12
    assert "sec_filing_search" in schemas
    assert "web_search" in schemas
    assert "earnings_transcript" in schemas
    assert "financial_data_api" in schemas


def test_web_search_live():
    """Verify that the live Tavily search API returns results successfully."""
    # Retrieve the registered function
    web_search_func = tool_registry.get_tool_func("web_search")
    assert web_search_func is not None

    # Run query
    results = web_search_func(query="Apple Inc. CEO 2026", num_results=2)
    assert isinstance(results, list)
    assert len(results) > 0
    assert "url" in results[0]
    assert "content" in results[0]
    print(f"\nTavily web search success! Sample title: {results[0].get('title')}")


def test_financial_data_api_live():
    """Verify that the live yfinance financial statement API returns statements."""
    financial_func = tool_registry.get_tool_func("financial_data_api")
    assert financial_func is not None

    # Fetch income statement for Microsoft
    result = financial_func(ticker="MSFT", statement_type="income", period="annual", years=2)
    assert result["ticker"] == "MSFT"
    assert result["statement_type"] == "income"
    assert "data" in result
    assert len(result["data"]) > 0
    # Check that we got a dictionary back with date keys
    first_date = list(result["data"].keys())[0]
    assert "Total Revenue" in result["data"][first_date] or "TotalRevenue" in result["data"][first_date]
    print(f"\nyfinance financials success! Extracted dates: {list(result['data'].keys())}")


def test_news_sentiment_live():
    """Verify that the live NewsAPI sentiment analysis returns processed sentiment scores."""
    sentiment_func = tool_registry.get_tool_func("news_sentiment")
    assert sentiment_func is not None

    # Analyze news for Tesla
    result = sentiment_func(query="Tesla", num_articles=2)
    assert "overall_sentiment" in result
    assert "average_sentiment_score" in result
    assert "articles" in result
    assert len(result["articles"]) > 0
    assert "sentiment_score" in result["articles"][0]
    print(f"\nNews sentiment success! Average polarity: {result['average_sentiment_score']}")


def test_sec_filing_search_live():
    """Verify that the live SEC EDGAR search retrieves company filings and snippets."""
    sec_func = tool_registry.get_tool_func("sec_filing_search")
    assert sec_func is not None

    # Fetch Microsoft's recent 10-K
    result = sec_func(ticker="MSFT", filing_type="10-K")
    assert "ticker" in result
    assert result["ticker"] == "MSFT"
    assert result["filing_type"] == "10-K"
    assert "url" in result
    assert "text_snippet" in result
    assert len(result["text_snippet"]) > 0
    print(f"\nSEC EDGAR search success! Filing Date: {result.get('filing_date')} | URL: {result.get('url')}")


def test_company_profile_live():
    """Verify that the company_profile tool retrieves Microsoft profile."""
    profile_func = tool_registry.get_tool_func("company_profile")
    assert profile_func is not None
    res = profile_func(ticker="MSFT")
    assert "ticker" in res
    assert res["ticker"] == "MSFT"
    assert "company_name" in res
    assert "sector" in res


def test_earnings_transcript_live():
    """Verify that earnings_transcript retrieves or falls back gracefully."""
    transcript_func = tool_registry.get_tool_func("earnings_transcript")
    assert transcript_func is not None
    res = transcript_func(ticker="AAPL", quarter="Q2", year=2026)
    assert "ticker" in res
    assert "transcript" in res
    assert len(res["transcript"]) > 0


def test_peer_comparison_live():
    """Verify that peer_comparison returns peer matrix."""
    peer_func = tool_registry.get_tool_func("peer_comparison")
    assert peer_func is not None
    res = peer_func(ticker="MSFT", num_peers=2)
    assert "target_ticker" in res
    assert res["target_ticker"] == "MSFT"
    assert "peers_compared" in res
    assert len(res["peers_compared"]) > 0


def test_calculation_engine():
    """Verify calculation_engine performs DCF, ratios, and growth calculations."""
    calc_func = tool_registry.get_tool_func("calculation_engine")
    assert calc_func is not None

    # Test DCF
    dcf_res = calc_func(calculation_type="dcf", inputs={
        "free_cash_flow": 1000.0,
        "discount_rate": 0.08,
        "growth_rate": 0.05,
        "terminal_growth_rate": 0.02,
        "shares_outstanding": 500.0,
        "net_debt": 100.0
    })
    assert dcf_res["calculation_type"] == "dcf"
    assert dcf_res["estimated_per_share_value"] > 0

    # Test ratios
    ratio_res = calc_func(calculation_type="ratios", inputs={
        "revenue": 10000.0,
        "net_income": 2000.0,
        "operating_income": 3000.0,
        "total_assets": 50000.0,
        "total_liabilities": 20000.0,
        "current_assets": 5000.0,
        "current_liabilities": 2500.0
    })
    assert ratio_res["calculation_type"] == "ratios"
    assert ratio_res["ratios"]["operating_margin"] == 0.3
    assert ratio_res["ratios"]["net_margin"] == 0.2

    # Test growth rate
    growth_res = calc_func(calculation_type="growth_rate", inputs={
        "historical_values": [100, 110, 121]
    })
    assert growth_res["calculation_type"] == "growth_rate"
    assert abs(growth_res["cagr"] - 0.10) < 0.01


def test_fact_checker():
    """Verify that fact_checker audits factual claims."""
    checker_func = tool_registry.get_tool_func("fact_checker")
    assert checker_func is not None
    res = checker_func(claim="Microsoft reported revenue of 500 billion", sources=["Microsoft reported revenue of 245 billion last year"])
    assert "status" in res
    assert res["status"] in ("confirmed", "contradicted", "unverified", "error")


def test_report_generator():
    """Verify report_generator compiles formatted markdown reports."""
    report_func = tool_registry.get_tool_func("report_generator")
    assert report_func is not None
    res = report_func(
        template="investment_report",
        sections={"Executive Summary": "Summary content...", "Financial Analysis": "Financial content..."},
        sources=["Source A", "Source B"]
    )
    assert "# FINANCIAL RESEARCH" in res
    assert "## Executive Summary" in res
    assert "[1] Source A" in res
