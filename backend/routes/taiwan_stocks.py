"""
Taiwan Stock Discovery and External Data Integration Routes

This module provides API endpoints for:
1. Discovering Taiwan stocks from external APIs (Finnhub)
2. Enriching stock data with real-time external market data
3. Injecting external data into RAG system for better AI predictions
"""

from flask import Blueprint, jsonify, request
from datetime import datetime
import logging

# Create Blueprint
taiwan_stocks_bp = Blueprint('taiwan_stocks', __name__)
logger = logging.getLogger(__name__)


@taiwan_stocks_bp.route('/api/discover-taiwan-stocks', methods=['GET'])
def discover_taiwan_stocks():
    """
    Discover all Taiwan stocks using Finnhub API.
    Returns a comprehensive list of Taiwan Stock Exchange stocks.
    """
    try:
        logger.info("Discovering Taiwan stocks via external APIs...")

        # Get agent service
        from ai_system.agent import get_agent_service
        agent_service = get_agent_service()

        if not agent_service or not agent_service.external_data_service:
            return jsonify({
                "error": "External data service not available",
                "message": "Please ensure Finnhub API key is configured in .env file"
            }), 503

        # Discover Taiwan stocks using Finnhub (best option)
        taiwan_stocks = agent_service.external_data_service.discover_taiwan_stocks(api_source="finnhub")

        if not taiwan_stocks:
            return jsonify({
                "error": "No Taiwan stocks found",
                "message": "Unable to fetch Taiwan stocks from external APIs"
            }), 404

        logger.info(f"Successfully discovered {len(taiwan_stocks)} Taiwan stocks")

        return jsonify({
            "total_stocks": len(taiwan_stocks),
            "stocks": taiwan_stocks[:200],  # Return first 200 for performance
            "source": "finnhub",
            "market": "Taiwan Stock Exchange (TWSE)",
            "timestamp": datetime.now().isoformat()
        })

    except Exception as e:
        logger.error(f"Error discovering Taiwan stocks: {e}")
        return jsonify({
            "error": "Failed to discover Taiwan stocks",
            "details": str(e)
        }), 500


@taiwan_stocks_bp.route('/api/enrich-stock-data/<stock_id>', methods=['POST'])
def enrich_stock_data(stock_id):
    """
    Fetch comprehensive external data for a stock and inject into RAG system.
    This enriches the AI analysis with real-time market data.
    """
    try:
        logger.info(f"Enriching data for stock {stock_id} with external APIs...")

        # Get agent service
        from ai_system.agent import get_agent_service
        agent_service = get_agent_service()

        if not agent_service or not agent_service.external_data_service:
            return jsonify({
                "message": "External data service not available, using existing data",
                "enriched": False
            }), 200

        # Fetch comprehensive external data
        external_data = agent_service.external_data_service.get_comprehensive_stock_data(stock_id)

        # Format for RAG
        formatted_text = agent_service.external_data_service.format_for_rag(external_data)

        # Add to RAG system if available
        if agent_service.rag_system:
            from langchain_core.documents import Document
            doc = Document(
                page_content=formatted_text,
                metadata={
                    "stock_id": stock_id,
                    "source": "external_apis",
                    "timestamp": datetime.now().isoformat(),
                    "apis_used": external_data.get("sources", [])
                }
            )

            # Add to vector store
            agent_service.rag_system.vector_store.add_documents([doc])
            logger.info(f"Successfully added external data for {stock_id} to RAG system")

            return jsonify({
                "message": f"Successfully enriched data for {stock_id}",
                "enriched": True,
                "sources": external_data.get("sources", []),
                "data_points_added": len(formatted_text.split('\n'))
            })
        else:
            return jsonify({
                "message": "RAG system not available, data fetched but not stored",
                "enriched": False,
                "external_data_available": True
            })

    except Exception as e:
        logger.error(f"Error enriching stock data: {e}")
        return jsonify({
            "error": "Failed to enrich stock data",
            "details": str(e)
        }), 500


@taiwan_stocks_bp.route('/api/external-data/<stock_id>', methods=['GET'])
def get_external_data(stock_id):
    """
    Get external market data for a specific stock without storing in RAG.
    Returns real-time data from MarketStack, AlphaVantage, and Finnhub.
    """
    try:
        logger.info(f"Fetching external data for stock {stock_id}...")

        # Get agent service
        from ai_system.agent import get_agent_service
        agent_service = get_agent_service()

        if not agent_service or not agent_service.external_data_service:
            return jsonify({
                "error": "External data service not available",
                "message": "External API services not configured"
            }), 503

        # Fetch comprehensive external data
        external_data = agent_service.external_data_service.get_comprehensive_stock_data(stock_id)

        return jsonify({
            "stock_id": stock_id,
            "external_data": external_data,
            "timestamp": datetime.now().isoformat()
        })

    except Exception as e:
        logger.error(f"Error fetching external data: {e}")
        return jsonify({
            "error": "Failed to fetch external data",
            "details": str(e)
        }), 500


@taiwan_stocks_bp.route('/price-prediction/ml/<stock_id>', methods=['GET'])
def get_ml_price_prediction(stock_id):
    """
    Get ML-based price prediction from Yu Cheng's ensemble system
    Pure machine learning without AI interpretation
    """
    try:
        logger.info(f"Fetching ML price prediction for {stock_id}")

        from services.yu_cheng_prediction import get_yu_cheng_service

        yu_cheng_service = get_yu_cheng_service()
        prediction = yu_cheng_service.get_prediction(stock_id)

        return jsonify({
            "stock_id": stock_id,
            "prediction_type": "ml_ensemble",
            "prediction": prediction,
            "models_used": [
                "MACD MomentumSet",
                "MACD StructureSet",
                "RSI",
                "KD",
                "BBAND",
                "BIAS"
            ],
            "timestamp": datetime.now().isoformat()
        })

    except Exception as e:
        logger.error(f"Error getting ML prediction: {e}")
        return jsonify({
            "error": "Failed to get ML prediction",
            "details": str(e)
        }), 500


@taiwan_stocks_bp.route('/price-prediction/ai/<stock_id>', methods=['GET'])
def get_ai_price_prediction(stock_id):
    """
    Get AI-based price prediction using RAG + Gemini
    Combines ML predictions, technical analysis, news, and AI interpretation
    """
    try:
        logger.info(f"Fetching AI price prediction for {stock_id}")

        from ai_system.agent import get_agent_service
        agent_service = get_agent_service()

        if not agent_service:
            return jsonify({
                "error": "AI agent not available",
                "message": "AI prediction service is not initialized"
            }), 503

        # Use the AI agent with RAG context for educational price prediction
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        try:
            query = f"基於所有可用數據（包括ML預測、技術指標、新聞和基本面），提供{stock_id}的教育性價格預測分析。請說明可能的價格走勢、關鍵因素和風險。"

            result = loop.run_until_complete(
                agent_service.process_user_query(query, stock_symbol=stock_id)
            )

            return jsonify({
                "stock_id": stock_id,
                "prediction_type": "ai_rag_based",
                "prediction": {
                    "analysis": result.get("analysis", ""),
                    "data_sources": ["ML Models", "Technical Indicators", "News Sentiment", "Fundamental Data"],
                    "educational_note": "此預測僅供教育參考，不構成投資建議。投資有風險，請謹慎評估。"
                },
                "timestamp": datetime.now().isoformat()
            })

        finally:
            loop.close()

    except Exception as e:
        logger.error(f"Error getting AI prediction: {e}")
        return jsonify({
            "error": "Failed to get AI prediction",
            "details": str(e)
        }), 500


@taiwan_stocks_bp.route('/price-prediction/combined/<stock_id>', methods=['GET'])
def get_combined_price_prediction(stock_id):
    """
    Get both ML and AI price predictions together
    """
    try:
        logger.info(f"Fetching combined price predictions for {stock_id}")

        from services.yu_cheng_prediction import get_yu_cheng_service
        from ai_system.agent import get_agent_service

        # Get ML prediction
        yu_cheng_service = get_yu_cheng_service()
        ml_prediction = yu_cheng_service.get_prediction(stock_id)

        # Get AI prediction
        ai_prediction = {"available": False, "error": "AI service not initialized"}
        agent_service = get_agent_service()

        if agent_service:
            try:
                import asyncio
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)

                try:
                    query = f"基於所有可用數據，提供{stock_id}的綜合價格預測分析（包括ML信號: {ml_prediction.get('signal', 'UNKNOWN')}）"

                    result = loop.run_until_complete(
                        agent_service.process_user_query(query, stock_symbol=stock_id)
                    )

                    ai_prediction = {
                        "available": True,
                        "analysis": result.get("analysis", "")
                    }

                finally:
                    loop.close()

            except Exception as e:
                logger.warning(f"AI prediction failed: {e}")
                ai_prediction = {"available": False, "error": str(e)}

        return jsonify({
            "stock_id": stock_id,
            "ml_prediction": ml_prediction,
            "ai_prediction": ai_prediction,
            "timestamp": datetime.now().isoformat()
        })

    except Exception as e:
        logger.error(f"Error getting combined predictions: {e}")
        return jsonify({
            "error": "Failed to get combined predictions",
            "details": str(e)
        }), 500
