"""
News API Data Provider

Provides news articles and sentiment analysis for stocks.
Requires NEWS_API_KEY environment variable.

Consolidated from services/news_sentiment_service.py
"""

from typing import Dict, Any, List
import os
import requests
from datetime import datetime, timedelta

from .base_provider import BaseDataProvider
import logging

logger = logging.getLogger(__name__)


# Try to import TextBlob for sentiment analysis
try:
    from textblob import TextBlob
    TEXTBLOB_AVAILABLE = True
except ImportError:
    TEXTBLOB_AVAILABLE = False
    logger.warning("TextBlob not available - sentiment analysis disabled. Install with: pip install textblob")

class NewsAPIProvider(BaseDataProvider):
    """News API provider for stock-related news"""

    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self.api_key = os.getenv('NEWS_API_KEY')
        self.base_url = "https://newsapi.org/v2/everything"
        self.max_articles = self.config.get('max_articles', 10)
        self.language = self.config.get('language', 'en')
        self.sort_by = self.config.get('sort_by', 'relevancy')

    def fetch_data(self, symbol: str, **kwargs) -> Dict[str, Any]:
        """
        Fetch news articles for a stock

        Args:
            symbol: Stock symbol
            **kwargs: Additional parameters
                - from_date: Start date for news (YYYY-MM-DD)
                - to_date: End date for news (YYYY-MM-DD)
                - search_query: Custom search query

        Returns:
            Dictionary with news articles
        """
        if not self.api_key:
            logger.warning("NewsAPI: API key not found in environment")
            return {"articles": [], "status": "no_api_key"}

        try:
            # Build search query - use company name if available
            company_name = kwargs.get('company_name')

            if company_name:
                # Search with specific queries about company performance and developments
                search_query = kwargs.get('search_query',
                    f'("{company_name}" OR "{symbol}") AND '
                    f'(latest OR developments OR performance OR earnings OR forecast OR outlook OR stock OR shares)')
            else:
                # Fallback: search for Taiwan stock market or semiconductor companies
                # Common Taiwan stocks: TSMC, Hon Hai, MediaTek, etc.
                if symbol.isdigit() and len(symbol) == 4:
                    # Taiwan stock - search for market developments and performance
                    search_query = kwargs.get('search_query',
                        f'(Taiwan stock {symbol} OR Taiwan semiconductor OR TAIEX) AND '
                        f'(latest OR performance OR developments OR forecast OR earnings OR outlook)')
                else:
                    # US/other stocks
                    search_query = kwargs.get('search_query',
                        f'"{symbol}" AND (stock OR performance OR earnings OR developments OR forecast)')


            # Date range (default: last 30 days for better results)
            to_date = kwargs.get('to_date', datetime.now().strftime('%Y-%m-%d'))
            from_date = kwargs.get('from_date',
                                   (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d'))

            # Build API request
            # Note: Use only 'en' for language as NewsAPI has limited support for 'zh'
            language = 'en' if 'zh' in self.language else self.language

            params = {
                'q': search_query,
                'from': from_date,
                'to': to_date,
                'language': language,
                'sortBy': self.sort_by,
                'pageSize': self.max_articles,
                'apiKey': self.api_key
            }

            logger.info(f"NewsAPI: Fetching articles for {symbol}")
            response = requests.get(
                self.base_url,
                params=params,
                timeout=self.config.get('timeout', 20)
            )

            response.raise_for_status()
            data = response.json()

            if data.get('status') != 'ok':
                logger.error(f"NewsAPI: API returned error: {data.get('message')}")
                return {"articles": [], "status": "error", "error": data.get('message')}

            articles = data.get('articles', [])
            logger.info(f"NewsAPI: Fetched {len(articles)} articles for {symbol}")

            # Add sentiment analysis to articles if TextBlob is available
            if TEXTBLOB_AVAILABLE:
                articles = self._add_sentiment_analysis(articles)

            return {
                "articles": articles,
                "total_results": data.get('totalResults', 0),
                "status": "ok",
                "query": search_query,
                "date_range": {"from": from_date, "to": to_date}
            }

        except requests.exceptions.RequestException as e:
            logger.error(f"NewsAPI: Request failed for {symbol}: {e}")
            raise
        except Exception as e:
            logger.error(f"NewsAPI: Error fetching news for {symbol}: {e}")
            raise

    def _add_sentiment_analysis(self, articles: List[Dict]) -> List[Dict]:
        """
        Add sentiment analysis to articles using TextBlob

        Consolidated from services/news_sentiment_service.py
        """
        for article in articles:
            try:
                # Combine title and description for sentiment analysis
                text = f"{article.get('title', '')} {article.get('description', '')}"

                if not text.strip():
                    article['sentiment'] = {'polarity': 0.0, 'subjectivity': 0.0, 'label': 'neutral'}
                    continue

                # Analyze sentiment with TextBlob
                blob = TextBlob(text)
                polarity = blob.sentiment.polarity  # -1 (negative) to +1 (positive)
                subjectivity = blob.sentiment.subjectivity  # 0 (objective) to 1 (subjective)

                # Classify sentiment
                if polarity > 0.1:
                    label = 'positive'
                elif polarity < -0.1:
                    label = 'negative'
                else:
                    label = 'neutral'

                article['sentiment'] = {
                    'polarity': polarity,
                    'subjectivity': subjectivity,
                    'label': label
                }

            except Exception as e:
                logger.debug(f"Sentiment analysis failed for article: {e}")
                article['sentiment'] = {'polarity': 0.0, 'subjectivity': 0.0, 'label': 'neutral'}

        return articles

    def format_for_rag(self, data: Dict[str, Any], symbol: str) -> List[Dict[str, Any]]:
        """
        Format news articles for RAG

        Args:
            data: Raw news data
            symbol: Stock symbol

        Returns:
            List of formatted documents
        """
        documents = []

        if data.get('status') != 'ok':
            return documents

        articles = data.get('articles', [])

        for article in articles:
            title = article.get('title', '')
            description = article.get('description', '')
            content = article.get('content', '')
            url = article.get('url', '')
            published_at = article.get('publishedAt', '')
            source = article.get('source', {}).get('name', 'Unknown')

            if not title:
                continue

            # Build article text
            text_parts = [
                f"News Article: {title}",
                f"Source: {source}",
                f"Published: {published_at}",
                ""
            ]

            if description:
                text_parts.append(f"Summary: {description}")

            if content:
                text_parts.append(f"\nContent: {content}")

            # Add sentiment analysis if available
            sentiment = article.get('sentiment', {})
            if sentiment:
                polarity = sentiment.get('polarity', 0)
                label = sentiment.get('label', 'neutral')
                text_parts.append(f"\nSentiment: {label.capitalize()} (polarity: {polarity:+.2f})")

            if url:
                text_parts.append(f"\nURL: {url}")

            documents.append({
                "text": "\n".join(text_parts),
                "metadata": {
                    "symbol": symbol,
                    "type": "news_article",
                    "source": "news_api",
                    "data_provider": "news_api",
                    "title": title,
                    "publisher": source,
                    "published_date": published_at,
                    "url": url,
                    "sentiment_polarity": sentiment.get('polarity', 0.0),
                    "sentiment_label": sentiment.get('label', 'neutral')
                }
            })

        return documents

    def get_metadata(self) -> Dict[str, Any]:
        """Get provider metadata"""
        return {
            "name": "NewsAPIProvider",
            "version": "2.0.0",  # Updated with sentiment analysis
            "data_source": "NewsAPI.org",
            "capabilities": [
                "news_articles",
                "sentiment_analysis",  # NEW!
                "relevancy_sorting",
                "date_filtering",
                "multi_language_support"
            ],
            "sentiment_engine": "TextBlob" if TEXTBLOB_AVAILABLE else "None",
            "requires_api_key": True,
            "rate_limit": "1000 requests/day (free tier)",
            "update_frequency": "Real-time",
            "cache_duration": "30 minutes"
        }
