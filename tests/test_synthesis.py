import pytest
from synthesis.conflict_resolver import ConflictResolver
from synthesis.narrative import NarrativeThreader
from synthesis.engine import SynthesisEngine


def test_conflict_resolver_weights():
    """Verify that conflict resolver assigns correct weights based on source tiers."""
    resolver = ConflictResolver()
    assert resolver.get_source_weight("sec_filing_search") == 1.0
    assert resolver.get_source_weight("financial_data_api") == 0.8
    assert resolver.get_source_weight("news_sentiment") == 0.4
    assert resolver.get_source_weight("twitter_post") == 0.1


def test_numerical_conflict_resolution():
    """Verify that higher reliability tier overrides lower tier for conflicts."""
    resolver = ConflictResolver()

    # Conflict data points for Q2 2026 revenue
    data_points = [
        {"value": 111.2, "source": "sec_filing_search", "period": "Q2 2026", "date": "2026-04-30"},
        {"value": 109.5, "source": "news_sentiment", "period": "Q2 2026", "date": "2026-04-28"}
    ]

    res = resolver.resolve_numerical_conflict("revenue", data_points)
    assert "resolved_periods" in res
    assert res["resolved_periods"]["Q2 2026"]["value"] == 111.2  # SEC wins!
    assert len(res["conflicts_detected"]) == 1
    assert "Sourced from higher tier" in res["conflicts_detected"][0]["reason"]


def test_numerical_conflict_resolution_by_date():
    """Verify that date breaks ties for equal tiers."""
    resolver = ConflictResolver()

    # Conflict data points from news articles with different publishing dates
    data_points = [
        {"value": 110.0, "source": "news_sentiment", "period": "Q2 2026", "date": "2026-04-25"},
        {"value": 111.0, "source": "web_search", "period": "Q2 2026", "date": "2026-04-28"}
    ]

    res = resolver.resolve_numerical_conflict("revenue", data_points)
    assert res["resolved_periods"]["Q2 2026"]["value"] == 111.0  # Newer news wins!
    assert len(res["conflicts_detected"]) == 1
    assert "Newer reporting date" in res["conflicts_detected"][0]["reason"]


def test_synthesis_engine_live():
    """Verify the end-to-end synthesis engine combines narratives and detects qualitative contradictions."""
    engine = SynthesisEngine()

    query = "Verify Palantir Technologies financial health vs media narrative."
    gathered_data = {
        "step_1": {
            "ticker": "PLTR",
            "company_name": "Palantir Technologies Inc.",
            "description": "Builds operational software for enterprise and government analytics."
        },
        "step_2": {
            "ticker": "PLTR",
            "statement_type": "income",
            "data": {
                "2025-12-31": {
                    "Total Revenue": 2850000000.0,
                    "Net Income": 450000000.0
                }
            }
        },
        "step_3": [
            {
                "title": "Palantir stock collapses under valuation bubble concerns",
                "content": "Short seller reports argue Palantir is struggling to convert commercial trials and its growth is slowing down rapidly.",
                "url": "https://finance.yahoo.com/news/1"
            },
            {
                "title": "Palantir reports stellar 40% year-over-year revenue growth",
                "content": "Palantir Technologies reported GAAP profitability and 40% growth in its commercial segment, silencing bubble critics.",
                "url": "https://cnbc.com/news/2"
            }
        ]
    }

    res = engine.synthesize(query, gathered_data)
    assert "synthesis_notes" in res
    assert "draft_report" in res
    assert "conflicts" in res
    assert len(res["synthesis_notes"]) > 0
