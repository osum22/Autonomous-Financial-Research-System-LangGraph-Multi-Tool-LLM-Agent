from typing import Dict, Any, List
from tools.tool_registry import tool_registry


class FallbackManager:
    """
    Manages fallback execution chains to recover when primary tools fail.
    Implements graceful degradation by translating tool parameters into search fallbacks.
    """

    @staticmethod
    def execute_fallback(tool_name: str, error_msg: str, **kwargs) -> Any:
        """
        Routes the tool invocation to a fallback strategy based on the failing tool name.
        """
        print(f"[Fallback Manager] Primary tool '{tool_name}' failed with error: {error_msg}. Routing to fallback.")

        ticker = kwargs.get("ticker", "target company")
        
        if tool_name == "sec_filing_search":
            # Fall back to Tavily web search for the filing
            filing_type = kwargs.get("filing_type", "10-K")
            year = kwargs.get("year", "")
            search_query = f"{ticker} SEC filing {filing_type} {year} official report"
            
            web_search_func = tool_registry.get_tool_func("web_search")
            search_res = web_search_func(query=search_query, num_results=3)
            return {
                "ticker": ticker,
                "filing_type": filing_type,
                "fallback_active": True,
                "url": search_res[0].get("url") if search_res else "N/A",
                "text_snippet": f"[SEC Filing Search Fallback] Filings API failed. Retrieved search results:\n" + 
                                "\n".join([f"- {r.get('title')}: {r.get('content')[:500]}" for r in search_res])
            }

        elif tool_name == "financial_data_api":
            # Fall back to web search for financial metrics
            statement_type = kwargs.get("statement_type", "income statement")
            period = kwargs.get("period", "annual")
            search_query = f"{ticker} {statement_type} financial metrics {period} revenue net income balance sheet"
            
            web_search_func = tool_registry.get_tool_func("web_search")
            search_res = web_search_func(query=search_query, num_results=3)
            
            # Format as mock dataset matching tool structure
            data_dict = {}
            for i, r in enumerate(search_res):
                data_dict[f"source_{i+1}"] = {
                    "title": r.get("title"),
                    "url": r.get("url"),
                    "snippet": r.get("content")
                }
                
            return {
                "ticker": ticker,
                "statement_type": statement_type,
                "period": period,
                "fallback_active": True,
                "data": data_dict,
                "message": "[Financial Data Fallback] Retreived financial metrics from web search data."
            }

        elif tool_name == "news_sentiment":
            # Fall back to Tavily search for news without TextBlob sentiment
            query = kwargs.get("query", ticker)
            web_search_func = tool_registry.get_tool_func("web_search")
            search_res = web_search_func(query=query, num_results=3)
            
            articles = []
            for r in search_res:
                articles.append({
                    "title": r.get("title"),
                    "url": r.get("url"),
                    "sentiment_score": 0.0  # neutral default
                })
            return {
                "overall_sentiment": "neutral",
                "average_sentiment_score": 0.0,
                "fallback_active": True,
                "articles": articles
            }

        elif tool_name == "company_profile":
            # Fall back to web search for profile
            search_query = f"{ticker} company overview profile sector industry executives website"
            web_search_func = tool_registry.get_tool_func("web_search")
            search_res = web_search_func(query=search_query, num_results=2)
            
            summary = "\n".join([r.get("content", "") for r in search_res])
            return {
                "ticker": ticker,
                "fallback_active": True,
                "company_name": ticker,
                "sector": "Information Technology (Estimated)",
                "description": summary[:2000] if summary else "No summary retrieved.",
                "executives": []
            }

        elif tool_name == "earnings_transcript":
            # Fall back to basic transcript text search
            quarter = kwargs.get("quarter", "Q2")
            year = kwargs.get("year", 2026)
            search_query = f"{ticker} {quarter} {year} earnings call transcript transcript notes"
            
            web_search_func = tool_registry.get_tool_func("web_search")
            search_res = web_search_func(query=search_query, num_results=2)
            
            summary = "\n\n".join([r.get("content", "") for r in search_res])
            return {
                "ticker": ticker,
                "quarter": quarter,
                "year": year,
                "fallback_active": True,
                "transcript": summary[:5000] if summary else "[Transcript search returned empty]"
            }

        else:
            # General fallback: execute web search using query or name
            query = kwargs.get("query", kwargs.get("claim", ticker))
            web_search_func = tool_registry.get_tool_func("web_search")
            return {
                "tool_name": tool_name,
                "fallback_active": True,
                "results": web_search_func(query=query, num_results=3)
            }
