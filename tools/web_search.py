from typing import List, Dict, Any
from tavily import TavilyClient
from config.settings import settings
from tools.tool_registry import tool_registry


def web_search(query: str, num_results: int = 10, **kwargs) -> List[Dict[str, Any]]:
    """
    Performs an AI-optimized web search to retrieve current news or details.
    """
    if not settings.TAVILY_API_KEY or "your_" in settings.TAVILY_API_KEY:
        raise ValueError("Tavily API Key is not configured or is placeholder.")

    client = TavilyClient(api_key=settings.TAVILY_API_KEY)
    response = client.search(query=query, max_results=num_results)

    results = []
    for r in response.get("results", []):
        results.append({
            "title": r.get("title"),
            "url": r.get("url"),
            "content": r.get("content")
        })
    return results


# Register the tool in the central registry
tool_registry.register_tool("web_search", web_search)
