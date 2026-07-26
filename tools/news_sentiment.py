from typing import Dict, Any, List
import requests
from textblob import TextBlob
from config.settings import settings
from tools.tool_registry import tool_registry


def news_sentiment(query: str, num_articles: int = 10, lookback_days: int = 30, **kwargs) -> Dict[str, Any]:
    """
    Retrieves and analyzes the sentiment of recent news articles matching a query.
    """
    if not settings.NEWS_API_KEY or "your_" in settings.NEWS_API_KEY:
        raise ValueError("NewsAPI.org Key is not configured or is placeholder.")

    # Fetch news matching the query via the everything endpoint
    url = f"https://newsapi.org/v2/everything?q={query}&sortBy=relevance&pageSize={num_articles}&apiKey={settings.NEWS_API_KEY}"
    response = requests.get(url)
    response.raise_for_status()
    data = response.json()

    articles = data.get("articles", [])
    sentiment_scores = []
    analyzed_articles = []

    for art in articles:
        text = f"{art.get('title', '')} {art.get('description', '')}"
        blob = TextBlob(text)
        polarity = blob.sentiment.polarity
        sentiment_scores.append(polarity)

        analyzed_articles.append({
            "title": art.get("title"),
            "url": art.get("url"),
            "source": art.get("source", {}).get("name"),
            "published_at": art.get("publishedAt"),
            "sentiment_score": polarity
        })

    avg_score = sum(sentiment_scores) / len(sentiment_scores) if sentiment_scores else 0.0

    # Classify overall sentiment based on polarity
    if avg_score > 0.05:
        overall = "positive"
    elif avg_score < -0.05:
        overall = "negative"
    else:
        overall = "neutral"

    return {
        "overall_sentiment": overall,
        "average_sentiment_score": avg_score,
        "articles": analyzed_articles
    }


# Register the tool in the central registry
tool_registry.register_tool("news_sentiment", news_sentiment)
