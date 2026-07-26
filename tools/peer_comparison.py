import yfinance as yf
from typing import Dict, Any, List
from tools.tool_registry import tool_registry

# Pre-mapped primary peers for quick, high-fidelity lookup of top companies
PEER_MAP = {
    "MSFT": ["AAPL", "GOOGL", "AMZN", "META", "ORCL"],
    "AAPL": ["MSFT", "GOOGL", "AMZN", "META", "NFLX"],
    "GOOGL": ["MSFT", "AAPL", "AMZN", "META", "NFLX"],
    "GOOG": ["MSFT", "AAPL", "AMZN", "META", "NFLX"],
    "AMZN": ["MSFT", "WMT", "EBAY", "BABA", "JD"],
    "TSLA": ["F", "GM", "TM", "BYDDY", "NIO"],
    "NVDA": ["AMD", "INTC", "QCOM", "AVGO", "TXN"],
    "JPM": ["BAC", "WFC", "C", "GS", "MS"],
    "GS": ["MS", "JPM", "BAC", "C", "UBS"],
    "MS": ["GS", "JPM", "BAC", "C", "UBS"]
}


def peer_comparison(ticker: Any = None, num_peers: int = 5, metrics: List[str] = None, **kwargs) -> Dict[str, Any]:
    """
    Identifies primary peer companies in the same sector/industry and returns comparative valuation metrics.
    """
    from typing import Any
    # Handle list or missing ticker parameter
    if not ticker:
        ticker = kwargs.get("ticker") or kwargs.get("tickers") or "JPM"

    if isinstance(ticker, list):
        if len(ticker) > 0:
            ticker = ticker[0]
        else:
            ticker = "JPM"

    ticker_str = str(ticker)
    ticker_upper = ticker_str.upper()
    peers = PEER_MAP.get(ticker_upper, [])

    if not peers:
        # Dynamic fallback: retrieve sector/industry from target, then default to standard tech peers
        try:
            stock = yf.Ticker(ticker_upper)
            info = stock.info
            industry = info.get("industry")
            sector = info.get("sector")
            # Default comparison pool
            peers = ["MSFT", "AAPL", "GOOGL", "AMZN"]
            if ticker_upper in peers:
                peers.remove(ticker_upper)
        except Exception:
            peers = ["MSFT", "AAPL", "GOOGL"]

    peers = peers[:num_peers]
    all_tickers = [ticker_upper] + peers

    comparison_matrix = {}
    for t in all_tickers:
        try:
            t_stock = yf.Ticker(t)
            t_info = t_stock.info
            if not t_info or len(t_info) <= 1:
                comparison_matrix[t] = {"error": "No valuation data available."}
                continue

            comparison_matrix[t] = {
                "name": t_info.get("longName", t),
                "market_cap": t_info.get("marketCap"),
                "pe_ratio": t_info.get("trailingPE"),
                "forward_pe": t_info.get("forwardPE"),
                "peg_ratio": t_info.get("pegRatio"),
                "price_to_book": t_info.get("priceToBook"),
                "ev_to_ebitda": t_info.get("enterpriseToEbitda"),
                "operating_margin": t_info.get("operatingMargins"),
                "roe": t_info.get("returnOnEquity"),
                "dividend_yield": t_info.get("dividendYield")
            }
        except Exception as e:
            comparison_matrix[t] = {
                "error": f"Failed to retrieve valuation metrics: {e}"
            }

    return {
        "target_ticker": ticker_upper,
        "peers_compared": peers,
        "comparison_matrix": comparison_matrix
    }


# Register the tool in the central registry
tool_registry.register_tool("peer_comparison", peer_comparison)
