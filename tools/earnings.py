import requests
from typing import Dict, Any
from config.settings import settings
from tools.tool_registry import tool_registry
from tools.web_search import web_search


def earnings_transcript(ticker: str, quarter: str, year: int, **kwargs) -> Dict[str, Any]:
    """
    Retrieves the full earnings call transcript for a given company, quarter, and year.
    Integrates FMP API and falls back to Tavily search if the key is missing or restricted.
    """
    ticker_upper = ticker.upper()
    # Ensure quarter format like Q1, Q2
    quarter_upper = quarter.upper()
    if quarter_upper not in ("Q1", "Q2", "Q3", "Q4"):
        # Graceful correction if passed as number or word
        if "1" in quarter_upper or "FIRST" in quarter_upper:
            quarter_upper = "Q1"
        elif "2" in quarter_upper or "SECOND" in quarter_upper:
            quarter_upper = "Q2"
        elif "3" in quarter_upper or "THIRD" in quarter_upper:
            quarter_upper = "Q3"
        elif "4" in quarter_upper or "FOURTH" in quarter_upper:
            quarter_upper = "Q4"
        else:
            quarter_upper = "Q1"

    # 1. Attempt FMP API
    if settings.FMP_API_KEY and "your_" not in settings.FMP_API_KEY:
        url = f"https://financialmodelingprep.com/api/v3/earning_call_transcript/{ticker_upper}?quarter={quarter_upper}&year={year}&apikey={settings.FMP_API_KEY}"
        try:
            res = requests.get(url, timeout=10)
            res.raise_for_status()
            data = res.json()
            if data and isinstance(data, list) and len(data) > 0:
                transcript_text = data[0].get("content", "")
                if transcript_text:
                    return {
                        "ticker": ticker_upper,
                        "quarter": quarter_upper,
                        "year": year,
                        "transcript": transcript_text,
                        "source": "Financial Modeling Prep API"
                    }
        except Exception as e:
            print(f"[Earnings Transcript Warning] FMP API lookup failed: {e}")

    # 2. Attempt Tavily Search Fallback
    search_query = f"Apple {ticker_upper} {quarter_upper} {year} earnings call transcript text content"
    try:
        results = web_search(query=search_query, num_results=2)
        if results:
            merged_content = "\n\n".join([r.get("content", "") for r in results if r.get("content")])
            if merged_content and len(merged_content.strip()) > 100:
                return {
                    "ticker": ticker_upper,
                    "quarter": quarter_upper,
                    "year": year,
                    "transcript": merged_content[:15000],  # Bound length for context window efficiency
                    "source": "Web Search (Tavily Fallback)"
                }
    except Exception as e:
        print(f"[Earnings Transcript Warning] Search fallback failed: {e}")

    # 3. Final grace output
    return {
        "ticker": ticker_upper,
        "quarter": quarter_upper,
        "year": year,
        "transcript": f"[Audio stream or full transcript for {ticker_upper} {quarter_upper} {year} earnings call is not publicly available via automated download. Please refer to investor relations website.]",
        "source": "Graceful Fallback System"
    }


# Register the tool in the central registry
tool_registry.register_tool("earnings_transcript", earnings_transcript)
