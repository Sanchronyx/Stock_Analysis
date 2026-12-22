"""
Enhanced Semantic Kernel Plugins with Complete Data Access
==========================================================

This plugin provides comprehensive access to ALL data sources that RAG-only mode uses:
- Real-time prices (TWSE MIS)
- Historical prices (FinMind)
- Technical indicators (FinMind - all indicators)
- Institutional flows (TWSE + FinMind)
- Fundamental data (Yahoo Finance + FinMind)
- ML predictions (Yu Cheng)
- News and sentiment (News API)
- Market context (indices, breadth, margin/short)
- Revenue trends (FinMind)

NO character limits - agent gets full data like RAG-only mode.
"""

import logging
import json
from typing import Optional, Dict, Any, List

try:
    from semantic_kernel.functions import kernel_function
    SEMANTIC_KERNEL_AVAILABLE = True
except ImportError:
    SEMANTIC_KERNEL_AVAILABLE = False
    # Mock decorator for when SK is not available
    def kernel_function(**kwargs):
        def decorator(func):
            return func
        return decorator

logger = logging.getLogger(__name__)


class EnhancedStockDataPlugin:
    """
    Comprehensive stock data plugin with full access to all provider data.

    Matches RAG-only mode capability - agent gets ALL available data.
    """

    def __init__(self, modular_rag_service):
        """
        Initialize enhanced stock data plugin.

        Args:
            modular_rag_service: ModularRAGService for data retrieval
        """
        self.rag_service = modular_rag_service
        self._session_cache = {}

    def _get_all_sources_by_type(self, sources: List[Dict], type_keywords: List[str]) -> str:
        """
        Extract all sources matching type keywords - NO LIMITS.

        Args:
            sources: List of source documents
            type_keywords: Keywords to match in type field

        Returns:
            Combined text from all matching sources
        """
        matching_data = []
        for source in sources:
            metadata = source.get("metadata", {})
            source_type = metadata.get("type", "").lower()

            if any(keyword in source_type for keyword in type_keywords):
                matching_data.append(source.get("text", ""))

        return "\n\n".join(matching_data) if matching_data else ""

    @kernel_function(
        name="get_complete_stock_data",
        description="Get ALL available data for a Taiwan stock in one comprehensive call. This includes: real-time prices, historical prices, technical indicators, fundamentals, institutional flows, ML predictions, news, market context, and revenue trends. Use this when you need comprehensive analysis or aren't sure what specific data you need."
    )
    def get_complete_stock_data(
        self,
        stock_symbol: str,
        session: Optional[Any] = None
    ) -> str:
        """
        Get complete stock data - matches RAG-only mode's comprehensive retrieval.

        Args:
            stock_symbol: Stock symbol (e.g., "2330")
            session: Optional DataProviderSession for caching

        Returns:
            JSON string with ALL available stock data
        """
        try:
            logger.info(f"[TOOL] get_complete_stock_data({stock_symbol}) - Retrieving ALL data sources")

            if not self.rag_service:
                return json.dumps({"error": "RAG service not available", "tool": "get_complete_stock_data"})

            # Index stock with session support
            logger.info(f"[COMPLETE_DATA] About to index stock {stock_symbol}")
            indexing_result = self.rag_service.index_stock(stock_symbol, session=session)
            logger.info(f"[COMPLETE_DATA] Indexing result: {indexing_result}")

            if indexing_result.get("status") != "success":
                logger.error(f"[COMPLETE_DATA] Indexing failed for {stock_symbol}: {indexing_result}")
                return json.dumps({
                    "error": "Failed to index stock",
                    "details": indexing_result.get("message", "Unknown error")
                })

            # Query for ALL data
            response = self.rag_service.query(
                query=f"Provide complete analysis data for stock {stock_symbol} including price, technicals, fundamentals, institutional flows, ML predictions, and news.",
                stock_symbol=stock_symbol,
                analysis_type="general",
                session=session
            )

            logger.info(f"Query response for {stock_symbol}: sources={len(response.get('sources', []))} items")

            if not response.get("sources"):
                logger.warning(f"No sources returned for stock {stock_symbol} - response keys: {list(response.keys())}")
                return json.dumps({
                    "error": "No data found for stock",
                    "stock_symbol": stock_symbol,
                    "tool": "get_complete_stock_data",
                    "debug_info": f"Response had keys: {list(response.keys())}"
                })

            # Organize all sources by category
            all_sources = response["sources"]

            # CRITICAL: Extract real-time price first (highest priority)
            realtime_price_text = ""
            other_sources = []

            for source in all_sources:
                metadata = source.get("metadata", {})
                source_type = metadata.get("type", "unknown")
                provider = metadata.get("provider", "unknown")
                text = source.get("text", "")

                # Identify real-time price data (highest priority)
                if source_type == "realtime_price" or "REAL-TIME PRICE DATA" in text:
                    realtime_price_text = text
                else:
                    other_sources.append(source)

            result = {
                "success": True,
                "stock_symbol": stock_symbol,
                "total_sources": len(all_sources),
                "data": {}
            }

            # **PRIORITY 1: Real-time price ALWAYS FIRST**
            if realtime_price_text:
                result["data"]["AAA_REALTIME_PRICE_TWSE"] = [{
                    "provider": "TWSE",
                    "type": "realtime_price_AUTHORITATIVE",
                    "content": realtime_price_text,
                    "priority": "HIGHEST - USE THIS PRICE FOR CURRENT_PRICE FIELD"
                }]

            # Extract data by category - ALL other sources, NO limits
            for source in other_sources:
                metadata = source.get("metadata", {})
                source_type = metadata.get("type", "unknown")
                provider = metadata.get("provider", "unknown")
                text = source.get("text", "")

                # Categorize by type
                category_key = f"{provider}_{source_type}"

                if category_key not in result["data"]:
                    result["data"][category_key] = []

                result["data"][category_key].append({
                    "provider": provider,
                    "type": source_type,
                    "content": text  # Full content, no truncation
                })

            result["tool"] = "get_complete_stock_data"
            result["note"] = "Complete dataset - real-time price listed FIRST as AAA_REALTIME_PRICE_TWSE (authoritative), followed by all other data types"

            return json.dumps(result, ensure_ascii=False, indent=2)

        except Exception as e:
            logger.error(f"Error in get_complete_stock_data: {e}", exc_info=True)
            return json.dumps({
                "error": str(e),
                "stock_symbol": stock_symbol,
                "tool": "get_complete_stock_data"
            })

    @kernel_function(
        name="get_price_data",
        description="Get current and historical price data for a Taiwan stock. Includes real-time TWSE MIS price (5-second updates) and FinMind historical closing prices with volume and price trends."
    )
    def get_price_data(
        self,
        stock_symbol: str,
        session: Optional[Any] = None
    ) -> str:
        """
        Get comprehensive price data (real-time + historical).

        Args:
            stock_symbol: Stock symbol (e.g., "2330")
            session: Optional DataProviderSession for caching

        Returns:
            JSON string with complete price data
        """
        try:
            logger.info(f"[TOOL] get_price_data({stock_symbol})")

            if not self.rag_service:
                return json.dumps({"error": "RAG service not available"})

            # Index stock
            indexing_result = self.rag_service.index_stock(stock_symbol, session=session)
            if indexing_result.get("status") != "success":
                return json.dumps({"error": "Failed to index stock"})

            # Query for price data
            response = self.rag_service.query(
                query=f"What is the current price and recent price history for stock {stock_symbol}?",
                stock_symbol=stock_symbol,
                analysis_type="general",
                session=session
            )

            if not response.get("sources"):
                return json.dumps({"error": "No price data found"})

            # Get all price-related sources - PRIORITIZE REAL-TIME FIRST
            realtime_price = None
            historical_prices = []

            for source in response["sources"]:
                metadata = source.get("metadata", {})
                source_type = metadata.get("type", "").lower()
                text = source.get("text", "")

                # Identify real-time price (highest priority)
                if source_type == "realtime_price" or "REAL-TIME PRICE DATA" in text:
                    realtime_price = text
                elif "price" in source_type or "historical" in source_type:
                    historical_prices.append(text)

            # Build price data with real-time FIRST
            price_data = []
            if realtime_price:
                price_data.append("=" * 80)
                price_data.append("AUTHORITATIVE CURRENT PRICE (USE THIS FOR current_price FIELD):")
                price_data.append("=" * 80)
                price_data.append(realtime_price)
                price_data.append("\n" + "=" * 80)
                price_data.append("HISTORICAL PRICE DATA (for reference only):")
                price_data.append("=" * 80)

            price_data.extend(historical_prices)

            # Fallback: return all sources if no matches
            if not price_data:
                price_data = [s.get("text", "") for s in response["sources"]]

            return json.dumps({
                "success": True,
                "stock_symbol": stock_symbol,
                "data": "\n\n".join(price_data),
                "tool": "get_price_data",
                "note": "Real-time TWSE price is listed FIRST as the authoritative current price"
            }, ensure_ascii=False)

        except Exception as e:
            logger.error(f"Error in get_price_data: {e}", exc_info=True)
            return json.dumps({"error": str(e)})

    @kernel_function(
        name="get_technical_analysis",
        description="Get complete technical analysis for a Taiwan stock. Includes ALL technical indicators: RSI, MACD, Moving Averages (5/10/20/50-day), Bollinger Bands, KD, Volume indicators (OBV, ADL, MFI, CMF), trend signals, and momentum analysis. NO data limits."
    )
    def get_technical_analysis(
        self,
        stock_symbol: str,
        session: Optional[Any] = None
    ) -> str:
        """
        Get ALL technical indicators and analysis.

        Args:
            stock_symbol: Stock symbol (e.g., "2330")
            session: Optional DataProviderSession for caching

        Returns:
            JSON string with complete technical analysis
        """
        try:
            logger.info(f"[TOOL] get_technical_analysis({stock_symbol})")

            if not self.rag_service:
                return json.dumps({"error": "RAG service not available"})

            # Index stock first
            indexing_result = self.rag_service.index_stock(stock_symbol, session=session)
            logger.info(f"[TECHNICAL] Indexing result for {stock_symbol}: {indexing_result.get('status')} - {indexing_result.get('message', '')}")
            if indexing_result.get("status") != "success":
                logger.error(f"Failed to index {stock_symbol}: {indexing_result}")
                return json.dumps({"error": "Failed to index stock", "details": str(indexing_result)})

            response = self.rag_service.query(
                query=f"What are ALL the technical indicators and analysis for stock {stock_symbol}?",
                stock_symbol=stock_symbol,
                analysis_type="technical",
                session=session
            )

            logger.info(f"Technical analysis query for {stock_symbol}: sources={len(response.get('sources', []))} items")

            if not response.get("sources"):
                logger.warning(f"No technical sources for {stock_symbol}")
                return json.dumps({"error": "No technical data found"})

            # Get all technical indicator sources
            technical_data = []
            for source in response["sources"]:
                metadata = source.get("metadata", {})
                source_type = metadata.get("type", "").lower()

                if "technical" in source_type or "indicator" in source_type:
                    technical_data.append(source.get("text", ""))

            # Fallback: return all sources
            if not technical_data:
                technical_data = [s.get("text", "") for s in response["sources"]]

            return json.dumps({
                "success": True,
                "stock_symbol": stock_symbol,
                "data": "\n\n".join(technical_data),
                "tool": "get_technical_analysis"
            }, ensure_ascii=False)

        except Exception as e:
            logger.error(f"Error in get_technical_analysis: {e}", exc_info=True)
            return json.dumps({"error": str(e)})

    @kernel_function(
        name="get_fundamental_analysis",
        description="Get complete fundamental analysis for a Taiwan stock. Includes financial ratios (P/E, P/B, ROE, debt-to-equity), financial statements (balance sheet, income statement), revenue trends, profit margins, growth rates, and valuation metrics. NO data limits."
    )
    def get_fundamental_analysis(
        self,
        stock_symbol: str,
        session: Optional[Any] = None
    ) -> str:
        """
        Get ALL fundamental data and financial metrics.

        Args:
            stock_symbol: Stock symbol (e.g., "2330")
            session: Optional DataProviderSession for caching

        Returns:
            JSON string with complete fundamental analysis
        """
        try:
            logger.info(f"[TOOL] get_fundamental_analysis({stock_symbol})")

            if not self.rag_service:
                return json.dumps({"error": "RAG service not available"})

            # Index stock first
            indexing_result = self.rag_service.index_stock(stock_symbol, session=session)
            if indexing_result.get("status") != "success":
                return json.dumps({"error": "Failed to index stock"})

            response = self.rag_service.query(
                query=f"What are ALL the fundamental metrics, financial statements, and revenue data for stock {stock_symbol}?",
                stock_symbol=stock_symbol,
                analysis_type="fundamental",
                session=session
            )

            if not response.get("sources"):
                return json.dumps({"error": "No fundamental data found"})

            # Get all fundamental sources
            fundamental_data = []
            for source in response["sources"]:
                metadata = source.get("metadata", {})
                source_type = metadata.get("type", "").lower()

                if any(kw in source_type for kw in ["ratio", "financial", "fundamental", "valuation", "revenue"]):
                    fundamental_data.append(source.get("text", ""))

            # Fallback: return all sources
            if not fundamental_data:
                fundamental_data = [s.get("text", "") for s in response["sources"]]

            return json.dumps({
                "success": True,
                "stock_symbol": stock_symbol,
                "data": "\n\n".join(fundamental_data),
                "tool": "get_fundamental_analysis"
            }, ensure_ascii=False)

        except Exception as e:
            logger.error(f"Error in get_fundamental_analysis: {e}", exc_info=True)
            return json.dumps({"error": str(e)})

    @kernel_function(
        name="get_institutional_trading",
        description="Get complete institutional investor trading data for a Taiwan stock. Includes Foreign Investors, Investment Trusts, and Dealers net buying/selling positions, trends, and smart money flow analysis. Shows who is accumulating or distributing shares."
    )
    def get_institutional_trading(
        self,
        stock_symbol: str,
        session: Optional[Any] = None
    ) -> str:
        """
        Get ALL institutional trading data.

        Args:
            stock_symbol: Stock symbol (e.g., "2330")
            session: Optional DataProviderSession for caching

        Returns:
            JSON string with institutional trading data
        """
        try:
            logger.info(f"[TOOL] get_institutional_trading({stock_symbol})")

            if not self.rag_service:
                return json.dumps({"error": "RAG service not available"})

            # Index stock first
            indexing_result = self.rag_service.index_stock(stock_symbol, session=session)
            if indexing_result.get("status") != "success":
                return json.dumps({"error": "Failed to index stock"})

            response = self.rag_service.query(
                query=f"What is ALL the institutional investor trading activity for stock {stock_symbol}?",
                stock_symbol=stock_symbol,
                analysis_type="general",
                session=session
            )

            if not response.get("sources"):
                return json.dumps({"error": "No institutional data found"})

            # Get ALL institutional-related sources
            institutional_data = []
            for source in response["sources"]:
                metadata = source.get("metadata", {})
                source_type = metadata.get("type", "").lower()
                provider = metadata.get("provider", "").lower()

                # Match institutional trading data
                if "institutional" in source_type or "institutional" in provider:
                    institutional_data.append(source.get("text", ""))

            # If no matches, return all sources (might be labeled differently)
            if not institutional_data:
                institutional_data = [s.get("text", "") for s in response["sources"]]

            return json.dumps({
                "success": True,
                "stock_symbol": stock_symbol,
                "data": "\n\n".join(institutional_data),
                "tool": "get_institutional_trading"
            }, ensure_ascii=False)

        except Exception as e:
            logger.error(f"Error in get_institutional_trading: {e}", exc_info=True)
            return json.dumps({"error": str(e)})

    @kernel_function(
        name="get_ml_predictions",
        description="Get machine learning model predictions and signals for a Taiwan stock from Yu Cheng provider. Includes ML ensemble predictions, model weights, historical signals, and AI-generated buy/sell/hold recommendations based on multiple ML models."
    )
    def get_ml_predictions(
        self,
        stock_symbol: str,
        session: Optional[Any] = None
    ) -> str:
        """
        Get ML predictions from Yu Cheng provider.

        Args:
            stock_symbol: Stock symbol (e.g., "2330")
            session: Optional DataProviderSession for caching

        Returns:
            JSON string with ML predictions
        """
        try:
            logger.info(f"[TOOL] get_ml_predictions({stock_symbol})")

            if not self.rag_service:
                return json.dumps({"error": "RAG service not available"})

            # Index stock first
            indexing_result = self.rag_service.index_stock(stock_symbol, session=session)
            if indexing_result.get("status") != "success":
                return json.dumps({"error": "Failed to index stock"})

            response = self.rag_service.query(
                query=f"What are the machine learning predictions and signals for stock {stock_symbol}?",
                stock_symbol=stock_symbol,
                analysis_type="general",
                session=session
            )

            if not response.get("sources"):
                return json.dumps({
                    "success": True,
                    "stock_symbol": stock_symbol,
                    "data": "",
                    "note": "No ML prediction data found - Yu Cheng provider may not have data for this stock"
                })

            # Get all ML prediction sources
            ml_data = []
            for source in response["sources"]:
                metadata = source.get("metadata", {})
                source_type = metadata.get("type", "").lower()
                provider = metadata.get("provider", "").lower()

                if "ml" in source_type or "prediction" in source_type or "yu" in provider:
                    ml_data.append(source.get("text", ""))

            if not ml_data:
                return json.dumps({
                    "success": True,
                    "stock_symbol": stock_symbol,
                    "data": "",
                    "note": "No ML prediction data available - Yu Cheng provider may not have data for this stock"
                })

            return json.dumps({
                "success": True,
                "stock_symbol": stock_symbol,
                "data": "\n\n".join(ml_data),
                "tool": "get_ml_predictions"
            }, ensure_ascii=False)

        except Exception as e:
            logger.error(f"Error in get_ml_predictions: {e}", exc_info=True)
            return json.dumps({"error": str(e)})

    @kernel_function(
        name="get_news_and_sentiment",
        description="Get news articles and sentiment analysis for a Taiwan stock. Includes recent news, market sentiment indicators, and sentiment composite scores. Helps understand market perception and news-driven price movements."
    )
    def get_news_and_sentiment(
        self,
        stock_symbol: str,
        session: Optional[Any] = None
    ) -> str:
        """
        Get news articles and sentiment data.

        Args:
            stock_symbol: Stock symbol (e.g., "2330")
            session: Optional DataProviderSession for caching

        Returns:
            JSON string with news and sentiment
        """
        try:
            logger.info(f"[TOOL] get_news_and_sentiment({stock_symbol})")

            if not self.rag_service:
                return json.dumps({"error": "RAG service not available"})

            # Index stock first
            indexing_result = self.rag_service.index_stock(stock_symbol, session=session)
            if indexing_result.get("status") != "success":
                return json.dumps({"error": "Failed to index stock"})

            response = self.rag_service.query(
                query=f"What is the latest news and sentiment analysis for stock {stock_symbol}?",
                stock_symbol=stock_symbol,
                analysis_type="general",
                session=session
            )

            if not response.get("sources"):
                return json.dumps({
                    "success": True,
                    "stock_symbol": stock_symbol,
                    "data": "",
                    "note": "No news/sentiment data found"
                })

            # Get all news and sentiment sources
            news_data = []
            for source in response["sources"]:
                metadata = source.get("metadata", {})
                source_type = metadata.get("type", "").lower()

                if "news" in source_type or "sentiment" in source_type:
                    news_data.append(source.get("text", ""))

            if not news_data:
                return json.dumps({
                    "success": True,
                    "stock_symbol": stock_symbol,
                    "data": "",
                    "note": "No recent news articles found for this stock"
                })

            return json.dumps({
                "success": True,
                "stock_symbol": stock_symbol,
                "data": "\n\n".join(news_data),
                "tool": "get_news_and_sentiment"
            }, ensure_ascii=False)

        except Exception as e:
            logger.error(f"Error in get_news_and_sentiment: {e}", exc_info=True)
            return json.dumps({"error": str(e)})

    @kernel_function(
        name="get_market_context",
        description="Get broader market context for Taiwan stocks. Includes TAIEX index performance, sector indices, market breadth (advancing/declining stocks), margin trading data, short interest, and overall market sentiment. Use this to understand if the stock is moving with or against the market."
    )
    def get_market_context(
        self,
        stock_symbol: str,
        session: Optional[Any] = None
    ) -> str:
        """
        Get market-wide context data (indices, breadth, margin/short).

        Args:
            stock_symbol: Stock symbol (e.g., "2330")
            session: Optional DataProviderSession for caching

        Returns:
            JSON string with market context
        """
        try:
            logger.info(f"[TOOL] get_market_context({stock_symbol})")

            if not self.rag_service:
                return json.dumps({"error": "RAG service not available"})

            # Index stock first
            indexing_result = self.rag_service.index_stock(stock_symbol, session=session)
            if indexing_result.get("status") != "success":
                return json.dumps({"error": "Failed to index stock"})

            response = self.rag_service.query(
                query=f"What is the overall market context including indices, breadth, and margin/short data for stock {stock_symbol}?",
                stock_symbol=stock_symbol,
                analysis_type="general",
                session=session
            )

            if not response.get("sources"):
                return json.dumps({
                    "success": True,
                    "stock_symbol": stock_symbol,
                    "data": "",
                    "note": "No market context data found"
                })

            # Get all market context sources
            market_data = []
            for source in response["sources"]:
                metadata = source.get("metadata", {})
                source_type = metadata.get("type", "").lower()

                if any(kw in source_type for kw in ["market", "index", "breadth", "ms", "ind", "margin", "short"]):
                    market_data.append(source.get("text", ""))

            # Fallback: return all sources
            if not market_data:
                market_data = [s.get("text", "") for s in response["sources"]]

            return json.dumps({
                "success": True,
                "stock_symbol": stock_symbol,
                "data": "\n\n".join(market_data),
                "tool": "get_market_context"
            }, ensure_ascii=False)

        except Exception as e:
            logger.error(f"Error in get_market_context: {e}", exc_info=True)
            return json.dumps({"error": str(e)})


# Export for easy import
__all__ = ['EnhancedStockDataPlugin']
