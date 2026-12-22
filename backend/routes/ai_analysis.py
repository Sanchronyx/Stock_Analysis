"""
AI Analysis Routes

Provides AI-powered stock analysis, recommendations, and predictions using RAG + Gemini.
"""

from flask import Blueprint, jsonify, request
from datetime import datetime
import logging
import json
import re
from services.stock_service import get_available_stocks
from services.stock_analysis_db import get_stock_analysis_db

# Import query templates and metrics for ChromaDB optimization
try:
    from ai_system.rag.prompts.prompt_templates import (
        get_stock_analysis_query,
        get_price_prediction_query,
        QueryMetrics
    )
    QUERY_TEMPLATES_AVAILABLE = True
    query_metrics = QueryMetrics()
except ImportError:
    QUERY_TEMPLATES_AVAILABLE = False
    query_metrics = None
    logger = logging.getLogger(__name__)
    logger.warning("Query templates not available - using fallback queries")

# Import session management for request-scoped caching
try:
    from ai_system.rag.data_provider_session import create_session
    SESSION_AVAILABLE = True
except ImportError:
    SESSION_AVAILABLE = False
    create_session = None

logger = logging.getLogger(__name__)

ai_analysis_bp = Blueprint('ai_analysis', __name__)


@ai_analysis_bp.route('/api/regenerate/<stock_id>', methods=['POST'])
def regenerate_ai(stock_id):
    """Regenerate AI insight for a stock using AI Agent"""
    try:
        # Import here to avoid circular dependency
        try:
            from app import AI_AGENT_AVAILABLE, sync_get_recommendation
        except:
            AI_AGENT_AVAILABLE = False
            sync_get_recommendation = None

        logger.info(f"Regenerating AI insight for stock {stock_id}")

        db_service = get_stock_analysis_db()

        # Invalidate database cache first
        db_service.invalidate_cache(stock_id)

        if AI_AGENT_AVAILABLE and sync_get_recommendation:
            # Get real-time stock price from TWSE MIS API
            from services.twse_api import get_twse_service
            twse_service = get_twse_service()

            # Try to get real-time price first
            realtime_data = twse_service.get_stock_price(stock_id)

            if realtime_data and realtime_data.get('closing_price', 0) > 0:
                # Use real-time price (only if it's valid and > 0)
                current_price_value = realtime_data.get('closing_price', 0)
                current_price = f"NT${current_price_value}"
                stock_name = realtime_data.get('name', stock_id)
                logger.info(f"Using real-time TWSE price for regenerate {stock_id}: {current_price}")
            else:
                # Fallback to daily price
                df = get_available_stocks()
                stock_row = df[df['stock_id'].astype(str) == stock_id]
                if stock_row.empty:
                    return jsonify({"error": "Stock not found"}), 404

                stock_data = stock_row.iloc[0].to_dict()
                current_price = stock_data.get('stock_price', 'N/A')
                stock_name = stock_data.get('stock_name', stock_id)
                logger.info(f"Using daily closing price for regenerate {stock_id}: {current_price}")

            stock_data = {'stock_name': stock_name, 'stock_price': current_price}

            if stock_data:

                # Extract numeric value from "NT$XXX.XX" format
                current_price_numeric = current_price
                if current_price and isinstance(current_price, str) and current_price.startswith('NT$'):
                    current_price_numeric = current_price.replace('NT$', '').replace(',', '')

                # Create session for request-scoped caching (prevents duplicate API calls)
                session = create_session(stock_id) if SESSION_AVAILABLE else None
                if session:
                    logger.info(f"Created DataProviderSession for regenerate request: {stock_id}")

                # CRITICAL: Inject authoritative price at the start of query
                price_injection = f"""
                ═══════════════════════════════════════════════════════════════════
                ⚠️ AUTHORITATIVE CURRENT PRICE FOR STOCK {stock_id} ⚠️
                ═══════════════════════════════════════════════════════════════════
                REAL-TIME PRICE (TWSE MIS API): {current_price}

                YOU MUST USE THIS PRICE AS YOUR "current_price" FIELD IN THE JSON RESPONSE.
                DO NOT USE ANY OTHER PRICE FROM THE CONTEXT BELOW.
                ═══════════════════════════════════════════════════════════════════

                """

                # Use optimized query template from prompt_templates
                if QUERY_TEMPLATES_AVAILABLE:
                    base_query = get_stock_analysis_query(
                        stock_id=stock_id,
                        stock_name=stock_data.get('stock_name', ''),
                        current_price=current_price
                    )
                else:
                    # Fallback query if templates not available
                    base_query = f"""Provide comprehensive investment analysis for Taiwan stock {stock_id} ({stock_data.get('stock_name', '')}).
Current market price is {current_price}. Analyze technical indicators including RSI, MACD, moving averages, and Bollinger Bands.
Evaluate institutional investor trading patterns from foreign investors, investment trusts, and dealers.
Consider fundamental metrics like P/E ratio, revenue growth, and profitability.
Review ML model predictions and market sentiment. Recommend BUY, HOLD, or WAIT with specific price targets and risk assessment."""

                # Prepend authoritative price injection to query
                unified_query = price_injection + base_query

                # Execute unified query with stock_analysis type
                analysis_result = sync_get_recommendation(stock_id, unified_query, session=session, analysis_type="stock_analysis")

                # Log query metrics with RAG retrieval results
                if query_metrics and analysis_result.get('rag_sources'):
                    query_metrics.log_query(
                        query_template="stock_analysis",
                        query_text=unified_query,
                        stock_id=stock_id,
                        retrieval_results={'sources': analysis_result['rag_sources']},
                        variant="default"
                    )

                # Log session statistics
                if session:
                    session_stats = session.get_stats()
                    logger.info(f"Session stats for {stock_id}: {session_stats}")

                if not analysis_result.get('error'):
                    new_analysis = {
                        "ai_response": analysis_result.get('recommendation', ''),
                        "stock_name": stock_data.get('stock_name', ''),
                        "price_prediction": None  # Now integrated in ai_response
                    }

                    # Save new analysis to database
                    db_service.save_stock_analysis(
                        stock_id=stock_id,
                        stock_name=stock_data.get('stock_name', ''),
                        ai_summary="",
                        ai_investment_advice=new_analysis.get("ai_response", ""),
                        ai_pros_cons="",
                        model_used="gemini-2.5-flash-lite",
                        data_sources={"csv_data": True, "yahoo_finance": True, "trading_signals": True, "rag": True, "regenerated": True}
                    )

                    return jsonify({
                        "message": "AI insight regenerated successfully",
                        "analysis": new_analysis
                    }), 200
                else:
                    return jsonify({
                        "message": "AI Agent error",
                        "error": analysis_result.get('error')
                    }), 500
            else:
                return jsonify({"error": "Stock not found"}), 404
        else:
            return jsonify({
                "message": "AI service not available",
                "error": "AI Agent not initialized or Gemini API key missing"
            }), 503

    except Exception as e:
        logger.error(f"Error in regenerate_ai: {e}")
        return jsonify({"error": "Failed to regenerate AI insight"}), 500


@ai_analysis_bp.route('/api/taiwan-stock-recommendation/<stock_id>', methods=['GET'])
def get_taiwan_stock_recommendation(stock_id):
    """Get AI-powered Taiwan stock recommendation with 3-day price prediction"""
    try:
        # Import here to avoid circular dependency
        try:
            from app import AI_AGENT_AVAILABLE, sync_get_recommendation
        except:
            AI_AGENT_AVAILABLE = False
            sync_get_recommendation = None

        logger.info(f"Getting Taiwan stock recommendation for {stock_id}")

        if not AI_AGENT_AVAILABLE or not sync_get_recommendation:
            return jsonify({
                "error": "AI Agent not available",
                "recommendation": "AI recommendations temporarily unavailable"
            }), 503

        # Get real-time stock price from TWSE MIS API
        from services.twse_api import get_twse_service
        twse_service = get_twse_service()

        # Try to get real-time price first
        realtime_data = twse_service.get_stock_price(stock_id)

        if realtime_data:
            # Use real-time price (intraday, updated every 5 seconds)
            current_price_value = realtime_data.get('closing_price', 0)
            current_price = f"NT${current_price_value}"
            stock_name = realtime_data.get('name', stock_id)
            logger.info(f"Using real-time TWSE price for {stock_id}: {current_price} (as of {realtime_data.get('time', 'N/A')})")
        else:
            # Fallback to daily closing price
            df = get_available_stocks()
            stock_row = df[df['stock_id'].astype(str) == stock_id]
            if stock_row.empty:
                return jsonify({"error": "Taiwan stock not found"}), 404

            stock_data = stock_row.iloc[0].to_dict()
            current_price = stock_data.get('stock_price', '')
            stock_name = stock_data.get('stock_name', stock_id)
            logger.info(f"Using daily closing price for {stock_id}: {current_price}")

        stock_data = {'stock_name': stock_name, 'stock_price': current_price}

        # Create session for request-scoped caching
        session = create_session(stock_id) if SESSION_AVAILABLE else None
        if session:
            logger.info(f"Created DataProviderSession for recommendation request: {stock_id}")

        # CRITICAL: Inject authoritative price at the start of query
        # This ensures the AI sees the correct price before any RAG context
        price_injection = f"""
        ═══════════════════════════════════════════════════════════════════
        ⚠️ AUTHORITATIVE CURRENT PRICE FOR STOCK {stock_id} ⚠️
        ═══════════════════════════════════════════════════════════════════
        REAL-TIME PRICE (TWSE MIS API): {current_price}

        YOU MUST USE THIS PRICE AS YOUR "current_price" FIELD IN THE JSON RESPONSE.
        DO NOT USE ANY OTHER PRICE FROM THE CONTEXT BELOW.
        ═══════════════════════════════════════════════════════════════════

        """

        # Use optimized query template from prompt_templates
        if QUERY_TEMPLATES_AVAILABLE:
            base_query = get_stock_analysis_query(
                stock_id=stock_id,
                stock_name=stock_data.get('stock_name', ''),
                current_price=current_price
            )
        else:
            # Fallback query if templates not available
            base_query = f"""Provide comprehensive investment analysis for Taiwan stock {stock_id} ({stock_data.get('stock_name', '')}).
Current market price is {current_price}. Analyze technical indicators including RSI, MACD, moving averages, and Bollinger Bands.
Evaluate institutional investor trading patterns from foreign investors, investment trusts, and dealers.
Consider fundamental metrics like P/E ratio, revenue growth, and profitability.
Review ML model predictions and market sentiment. Recommend BUY, HOLD, or WAIT with specific price targets and risk assessment."""

        # Prepend authoritative price injection to query
        taiwan_query = price_injection + base_query

        # Get AI agent recommendation with unified stock_analysis type
        recommendation_result = sync_get_recommendation(stock_id, taiwan_query, session=session, analysis_type="stock_analysis")

        # Log query metrics with RAG retrieval results
        if query_metrics and recommendation_result.get('rag_sources'):
            query_metrics.log_query(
                query_template="stock_analysis",
                query_text=taiwan_query,
                stock_id=stock_id,
                retrieval_results={'sources': recommendation_result['rag_sources']},
                variant="default"
            )

        # Log session statistics
        if session:
            session_stats = session.get_stats()
            logger.info(f"Session stats for {stock_id}: {session_stats}")

        logger.debug(f"Recommendation result for {stock_id}: {recommendation_result}")

        if recommendation_result.get('error'):
            logger.error(f"AI recommendation error: {recommendation_result['error']}")
            # Check for quota error
            error_detail = recommendation_result.get('error', '')
            if "429" in str(error_detail) or "quota" in str(error_detail).lower():
                return jsonify({
                    "error": "quota_exceeded",
                    "recommendation": "⚠️ OpenAI API 配額已用完，請稍後再試。系統暫時無法生成 AI 投資建議，但基本股票資訊仍可正常使用。",
                    "message": "API quota exceeded - please try again later"
                }), 200  # Return 200 so frontend can display the message
            return jsonify({
                "error": "Failed to generate recommendation",
                "details": error_detail
            }), 500

        # Format response for Taiwan stock context
        response = {
            "stock_id": stock_id,
            "stock_name": stock_data.get('stock_name', ''),
            "current_price": current_price,  # Already has NT$ prefix from line 203
            "recommendation": recommendation_result.get('recommendation', ''),
            "market_context": "Taiwan Stock Exchange (TWSE/TPEx)",
            "analysis_type": "Taiwan Stock Analysis with 3-Day Prediction",
            "ai_provider": recommendation_result.get('ai_provider', 'unknown'),
            "failover_enabled": recommendation_result.get('failover_enabled', False),
            "timestamp": datetime.now().isoformat(),
            "currency": "TWD (New Taiwan Dollar)"
        }

        return jsonify(response)

    except Exception as e:
        logger.error(f"Error in Taiwan stock recommendation: {e}")
        return jsonify({
            "error": "Failed to generate Taiwan stock recommendation",
            "details": str(e)
        }), 500


@ai_analysis_bp.route('/api/taiwan-stock-prediction/<stock_id>', methods=['GET'])
def get_taiwan_stock_prediction(stock_id):
    """Get next-day price prediction for Taiwan stock"""
    try:
        # Import here to avoid circular dependency
        try:
            from app import AI_AGENT_AVAILABLE, sync_get_recommendation
        except:
            AI_AGENT_AVAILABLE = False
            sync_get_recommendation = None

        logger.info(f"Getting next-day price prediction for Taiwan stock {stock_id}")

        if not AI_AGENT_AVAILABLE or not sync_get_recommendation:
            return jsonify({
                "error": "AI Agent not available",
                "prediction": "Educational price scenarios temporarily unavailable"
            }), 503

        # Get real-time stock price from TWSE MIS API
        from services.twse_api import get_twse_service
        twse_service = get_twse_service()

        # Try to get real-time price first
        realtime_data = twse_service.get_stock_price(stock_id)

        if realtime_data:
            # Use real-time price
            current_price = realtime_data.get('closing_price', 0)
            stock_name = realtime_data.get('name', stock_id)
            logger.info(f"Using real-time TWSE price for prediction: NT${current_price} (as of {realtime_data.get('time', 'N/A')})")
        else:
            # Fallback to daily price
            df = get_available_stocks()
            stock_row = df[df['stock_id'].astype(str) == stock_id]
            if stock_row.empty:
                return jsonify({"error": "Taiwan stock not found"}), 404

            stock_data = stock_row.iloc[0].to_dict()
            current_price_str = stock_data.get('stock_price', 'N/A')
            stock_name = stock_data.get('stock_name', stock_id)

            # Extract numeric value from "NT$XXX.XX" format
            if current_price_str and current_price_str.startswith('NT$'):
                current_price = current_price_str.replace('NT$', '').replace(',', '')
            else:
                current_price = "N/A"
            logger.info(f"Using daily closing price for prediction: NT${current_price}")

        stock_data = {'stock_name': stock_name}

        # Create session for request-scoped caching
        session = create_session(stock_id) if SESSION_AVAILABLE else None
        if session:
            logger.info(f"Created DataProviderSession for prediction request: {stock_id}")

        # Use optimized query template from prompt_templates
        if QUERY_TEMPLATES_AVAILABLE:
            prediction_query = get_price_prediction_query(
                stock_id=stock_id,
                stock_name=stock_data.get('stock_name', ''),
                current_price=f"NT${current_price}"
            )
        else:
            # Fallback query if templates not available
            prediction_query = f"""Predict next-day price movement for Taiwan stock {stock_id} ({stock_data.get('stock_name', '')}).
Current trading price is NT${current_price}. Analyze short-term technical momentum indicators like RSI and MACD crossovers.
Review recent institutional trading flows and volume patterns. Consider ML model buy/sell signals and confidence scores.
Evaluate support and resistance levels. Provide specific predicted price target with technical reasoning."""

        # Get AI prediction using sync_get_recommendation with unified stock_analysis type
        prediction_result = sync_get_recommendation(stock_id, prediction_query, session=session, analysis_type="stock_analysis")

        # Log session statistics
        if session:
            session_stats = session.get_stats()
            logger.info(f"Session stats for {stock_id}: {session_stats}")

        if prediction_result.get('error'):
            error_detail = prediction_result.get('error', '')
            return jsonify({
                "error": "Failed to generate educational scenario",
                "details": error_detail
            }), 500

        # Parse unified JSON response
        full_prediction = prediction_result.get('recommendation', '')

        # Log the raw AI response for debugging
        logger.info(f"Raw AI prediction response for {stock_id}: {full_prediction[:500]}")

        try:
            # Extract JSON from response
            json_match = re.search(r'\{[\s\S]*\}', full_prediction)
            if json_match:
                json_str = json_match.group(0)
                pred_data = json.loads(json_str)

                # Extract prices from unified format
                prices = pred_data.get('prices', {})
                current_price_from_ai = prices.get('current_price', f"NT${current_price}")
                next_day_prediction = prices.get('next_day_prediction', 'N/A')
                three_day_prediction = prices.get('three_day_prediction', 'N/A')
                # Backward compatibility: if old format exists
                predicted_price = prices.get('predicted_price', next_day_prediction)

                # Fallback calculation if AI didn't provide 3-day prediction
                if (three_day_prediction == 'N/A' or not three_day_prediction) and next_day_prediction != 'N/A':
                    try:
                        # Extract numeric values from prices
                        current_numeric = float(current_price_from_ai.replace('NT$', '').replace(',', '').strip())
                        next_day_numeric = float(next_day_prediction.replace('NT$', '').replace(',', '').strip())

                        # Calculate the 1-day percentage change
                        one_day_change = (next_day_numeric - current_numeric) / current_numeric

                        # Estimate 3-day prediction based on the 1-day trend
                        # Use a conservative 2.5x multiplier (not quite 3x to account for mean reversion)
                        three_day_change = one_day_change * 2.5
                        three_day_numeric = current_numeric * (1 + three_day_change)

                        # Format as NT$ price
                        three_day_prediction = f"NT${three_day_numeric:.2f}"
                        logger.info(f"Calculated fallback 3-day prediction for {stock_id}: {three_day_prediction} (based on 1-day change: {one_day_change:.2%})")
                    except (ValueError, AttributeError) as e:
                        logger.warning(f"Could not calculate fallback 3-day prediction for {stock_id}: {e}")
                        three_day_prediction = 'N/A'

                logger.info(f"Final prices for {stock_id} - Current: {current_price_from_ai}, Next-day: {next_day_prediction}, 3-day: {three_day_prediction}")

                # Build reasoning from reasons array
                reasons = pred_data.get('reasons', [])
                reasoning = ' | '.join(reasons) if reasons else pred_data.get('reasoning', '')

                response = {
                    "stock_id": stock_id,
                    "stock_name": stock_data.get('stock_name', ''),
                    "current_price": current_price_from_ai,
                    "next_day_prediction": next_day_prediction,
                    "three_day_prediction": three_day_prediction,
                    "predicted_price": predicted_price,  # Backward compatibility
                    "target_price": predicted_price,  # Backward compatibility
                    "rating": pred_data.get('rating', ''),
                    "reasoning": reasoning,
                    "risk_level": pred_data.get('risk_level', ''),
                    "time_horizon": pred_data.get('time_horizon', ''),
                    "market": "Taiwan (TWSE/TPEx)",
                    "timestamp": datetime.now().isoformat(),
                    "disclaimer": "Educational demonstration only. Not actual investment advice. Do not use for real trading decisions."
                }

                return jsonify(response)
            else:
                return jsonify({
                    "error": "Failed to parse prediction format",
                    "raw_response": full_prediction[:500]
                }), 500

        except Exception as e:
            logger.warning(f"Failed to parse prediction JSON: {e}")
            return jsonify({
                "error": "Failed to parse educational scenario",
                "details": str(e)
            }), 500

    except Exception as e:
        logger.error(f"Error in Taiwan stock prediction: {e}")
        return jsonify({
            "error": "Failed to generate Taiwan stock educational scenario",
            "details": str(e)
        }), 500
