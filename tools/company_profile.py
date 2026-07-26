import yfinance as yf
from typing import Dict, Any
from tools.tool_registry import tool_registry


def company_profile(ticker: str, **kwargs) -> Dict[str, Any]:
    """
    Retrieves basic company information, profile details, sector, industry, and description.
    """
    ticker_upper = ticker.upper()
    try:
        stock = yf.Ticker(ticker_upper)
        info = stock.info
        if not info or len(info) <= 1:
            return {
                "ticker": ticker_upper,
                "error": "No company profile information returned from provider."
            }

        # Extract executives safely
        executives = []
        for officer in info.get("companyOfficers", [])[:5]:
            executives.append({
                "name": officer.get("name"),
                "title": officer.get("title")
            })

        return {
            "ticker": ticker_upper,
            "company_name": info.get("longName"),
            "sector": info.get("sector"),
            "industry": info.get("industry"),
            "market_cap": info.get("marketCap"),
            "description": info.get("longBusinessSummary"),
            "executives": executives,
            "website": info.get("website")
        }
    except Exception as e:
        return {
            "ticker": ticker_upper,
            "error": f"Failed to retrieve company profile: {e}"
        }


# Register the tool in the central registry
tool_registry.register_tool("company_profile", company_profile)
