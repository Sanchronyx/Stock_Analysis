"""
Stock Data Routes

Provides endpoints for fetching and displaying stock information.
"""

from flask import Blueprint, jsonify, request
import logging
from datetime import datetime, timezone, timedelta
from services.stock_service import get_available_stocks, format_stock_data
from services.stock_analysis_db import get_stock_analysis_db
from services.twse_api import get_twse_service

logger = logging.getLogger(__name__)

stocks_bp = Blueprint('stocks', __name__)


@stocks_bp.route('/api/get-stock-data', methods=['GET'])
def get_stock_data():
    """Get all stocks for search functionality"""
    try:
        df = get_available_stocks()
        if df.empty:
            return jsonify([])

        stocks = format_stock_data(df)
        return jsonify(stocks)
    except Exception as e:
        logger.error(f"Error in get_stock_data: {e}")
        return jsonify({"error": "Failed to load stock data"}), 500


@stocks_bp.route('/api/stock-list', methods=['GET'])
def get_stock_list():
    """Get paginated stock list with sorting"""
    try:
        df = get_available_stocks()
        if df.empty:
            return jsonify({
                "stocks": [],
                "page": 1,
                "totalPages": 1,
                "start": 1
            })

        # Get query parameters
        page = int(request.args.get('page', 1))
        sort_by = request.args.get('sort_by', 'rank')
        order = request.args.get('order', 'asc')
        per_page = 50

        # Sort data
        if sort_by in df.columns:
            ascending = order == 'asc'

            # Convert to numeric for proper sorting if needed
            if sort_by == 'stock_price':
                # Extract numeric value from "NT$XXX.XX" format
                def parse_price(x):
                    try:
                        val = str(x).replace('NT$', '').replace(',', '').strip()
                        return float(val) if val and val != '-' else 0
                    except:
                        return 0
                df['_sort_price'] = df['stock_price'].apply(parse_price)
                df = df.sort_values(by='_sort_price', ascending=ascending)
                df = df.drop(columns=['_sort_price'])
            elif sort_by == 'price_change':
                # Extract numeric value from "+X.XX%" format
                def parse_change(x):
                    try:
                        val = str(x).replace('%', '').replace('+', '').strip()
                        return float(val) if val and val != '-' else 0
                    except:
                        return 0
                df['_sort_change'] = df['price_change'].apply(parse_change)
                df = df.sort_values(by='_sort_change', ascending=ascending)
                df = df.drop(columns=['_sort_change'])
            elif sort_by == 'volume':
                # Extract numeric value from volume string
                def parse_volume(x):
                    try:
                        val = str(x).replace(',', '').strip()
                        return float(val) if val and val != '-' else 0
                    except:
                        return 0
                df['_sort_volume'] = df['volume'].apply(parse_volume)
                df = df.sort_values(by='_sort_volume', ascending=ascending)
                df = df.drop(columns=['_sort_volume'])
            else:
                df = df.sort_values(by=sort_by, ascending=ascending)

        # Calculate pagination
        total_stocks = len(df)
        total_pages = (total_stocks + per_page - 1) // per_page
        start_idx = (page - 1) * per_page
        end_idx = min(start_idx + per_page, total_stocks)

        # Get page data
        page_df = df.iloc[start_idx:end_idx]
        stocks = format_stock_data(page_df)

        return jsonify({
            "stocks": stocks,
            "page": page,
            "totalPages": total_pages,
            "start": start_idx + 1
        })
    except Exception as e:
        logger.error(f"Error in get_stock_list: {e}")
        return jsonify({"error": "Failed to load stock list"}), 500


@stocks_bp.route('/api/top12', methods=['GET'])
def get_top12():
    """Get top 12 stocks by trading volume (most actively traded)"""
    try:
        df = get_available_stocks()
        if df.empty:
            return jsonify([])

        # Sort by trading volume (most actively traded stocks)
        # Convert volume string to numeric for sorting
        def parse_top12_volume(x):
            try:
                val = str(x).replace(',', '').replace('K', '000').replace('M', '000000').replace('shares', '').strip()
                return float(val) if val and val != '-' else 0
            except:
                return 0
        df['volume_numeric'] = df['volume'].apply(parse_top12_volume)

        # Get top 12 by volume
        top_df = df.nlargest(12, 'volume_numeric')

        # Remove the temporary sorting column
        top_df = top_df.drop(columns=['volume_numeric'])

        # Add rank column
        top_df['rank'] = range(1, len(top_df) + 1)

        stocks = format_stock_data(top_df)

        logger.info(f"Returning top 12 stocks by trading volume")
        return jsonify(stocks)
    except Exception as e:
        logger.error(f"Error in get_top12: {e}")
        return jsonify({"error": "Failed to load top 12 stocks"}), 500


@stocks_bp.route('/api/stock/<stock_id>', methods=['GET'])
def get_stock_detail(stock_id):
    """Get detailed stock information with TWSE real-time data"""
    try:
        # Import here to avoid circular dependency
        try:
            from app import AI_AGENT_AVAILABLE, sync_get_recommendation
        except:
            AI_AGENT_AVAILABLE = False
            sync_get_recommendation = None

        df = get_available_stocks()
        if df.empty:
            return jsonify({"error": "No stocks available"}), 404

        # Find stock by ID
        stock_row = df[df['stock_id'].astype(str) == stock_id]
        if stock_row.empty:
            return jsonify({"error": "Stock not found"}), 404

        stock_data = stock_row.iloc[0].to_dict()

        # Create session for this request to prevent duplicate API calls
        from ai_system.rag.data_provider_session import create_session
        session = create_session(stock_id)
        logger.info(f"Created DataProviderSession for stock {stock_id}")

        # Extract TWSE real-time data (already in stock_data from get_available_stocks)
        # TWSE provides: stock_price (already formatted), price_change (%), volume
        # We need to get the raw TWSE data for high/low
        try:
            # Get fresh TWSE data for this specific stock to get high/low
            twse_service = get_twse_service()
            all_stocks = twse_service.get_all_stocks()

            # Find this stock in TWSE data
            twse_stock = next((s for s in all_stocks if s.get('Code') == stock_id), None)

            if twse_stock:
                # Parse TWSE data
                highest_price = twse_stock.get('HighestPrice', '0')
                lowest_price = twse_stock.get('LowestPrice', '0')
                volume_str = twse_stock.get('TradeVolume', '0')

                try:
                    high = float(highest_price.replace(',', '')) if highest_price else 0
                    low = float(lowest_price.replace(',', '')) if lowest_price else 0
                    volume = int(volume_str.replace(',', '')) if volume_str else 0
                except:
                    high = 0
                    low = 0
                    volume = 0

                # stock_data already has:
                # - stock_price: "NT$XXX" (from TWSE ClosingPrice)
                # - price_change: "+X.XX%" (from TWSE Change)

                # Add daily_change (already in stock_data as price_change, just rename)
                stock_data['daily_change'] = stock_data.get('price_change', 'N/A')
                logger.info(f"Set daily_change from TWSE: {stock_data['daily_change']}")

                # Add volume in thousands
                if volume > 0:
                    volume_k = volume / 1000
                    stock_data['volume'] = f"{volume_k:,.0f}K shares"
                else:
                    stock_data['volume'] = "N/A"
                logger.info(f"Set volume from TWSE: {stock_data['volume']}")

                # Add day range (high - low)
                if high > 0 and low > 0:
                    stock_data['day_range'] = f"NT${low:.2f} - NT${high:.2f}"
                else:
                    stock_data['day_range'] = "N/A"
                logger.info(f"Set day_range from TWSE: {stock_data['day_range']}")

            else:
                logger.warning(f"Stock {stock_id} not found in TWSE data")
                stock_data['daily_change'] = stock_data.get('price_change', 'N/A')
                stock_data['volume'] = "N/A"
                stock_data['day_range'] = "N/A"

        except Exception as e:
            logger.error(f"Error extracting TWSE data for {stock_id}: {e}")
            # Use whatever we have from get_available_stocks
            stock_data['daily_change'] = stock_data.get('price_change', 'N/A')
            stock_data['volume'] = "N/A"
            stock_data['day_range'] = "N/A"

        # Get price history from FinMind for chart
        price_history = {"dates": [], "prices": []}
        try:
            from ai_system.rag.data_providers.finmind_provider import FinMindProvider
            import pandas as pd

            finmind = FinMindProvider()
            finmind_data = finmind.fetch_data(stock_id)

            if finmind_data.get('status') == 'ok' and 'price' in finmind_data:
                price_df = finmind_data['price']
                if not price_df.empty:
                    # Get last 90 days of data for chart
                    chart_data = price_df.tail(90).copy()

                    # Convert date column to datetime if it's not already
                    chart_data['date'] = pd.to_datetime(chart_data['date'])

                    price_history['dates'] = chart_data['date'].dt.strftime('%Y-%m-%d').tolist()
                    price_history['prices'] = chart_data['close'].tolist()
                    logger.info(f"Loaded {len(price_history['dates'])} days of price history from FinMind")
        except Exception as e:
            logger.warning(f"Failed to load FinMind price history for chart: {e}")
            # Fallback to mock data
            price_history = {
                "dates": ["2024-01", "2024-02", "2024-03", "2024-04", "2024-05"],
                "prices": [100, 105, 98, 110, 108]
            }

        yahoo_data = {"price_history": price_history}

        # Get AI analysis using AI Agent (which uses RAG internally)
        db_service = get_stock_analysis_db()
        ai_analysis = db_service.get_cached_analysis(stock_id)

        if not ai_analysis:
            # Generate new AI analysis using AI Agent with RAG integration
            if AI_AGENT_AVAILABLE and sync_get_recommendation:
                # Investment Recommendation (JSON format for stable parsing)
                # Get current price from stock_data
                current_price_str = stock_data.get('stock_price', 'NT$0.00')

                investment_query = f"""分析台股 {stock_id} ({stock_data.get('stock_name', '')})。當前價格：{current_price_str}

僅輸出JSON格式（不要markdown）：

{{
  "prices": {{
    "current_price": "{current_price_str}",
    "next_day_prediction": "NT$XXX.XX",
    "three_day_prediction": "NT$XXX.XX"
  }},
  "rating": "買進/持有/賣出",
  "risk_level": "低/中/高",
  "time_horizon": "短期/中期/長期",
  "reasons": [
    "理由1（含具體數據）",
    "理由2（含具體數據）",
    "理由3（含具體數據）"
  ],
  "targets": {{
    "entry": "NT$XX",
    "stop_loss": "NT$XX",
    "target": "NT$XX"
  }}
}}

必須是有效JSON，預測價格需基於技術指標和歷史數據。"""

                # Execute query - pass session to prevent duplicate fetching
                investment_result = sync_get_recommendation(stock_id, investment_query, session=session)

                if not investment_result.get('error'):
                    ai_analysis = {
                        "ai_response": investment_result.get('recommendation', '')
                    }

                    # Save to database for caching
                    db_service.save_stock_analysis(
                        stock_id=stock_id,
                        stock_name=str(stock_data.get('stock_name', '')),
                        ai_summary="",
                        ai_investment_advice=ai_analysis.get("ai_response", ""),
                        ai_pros_cons="",
                        model_used="gemini-2.5-flash-lite",
                        data_sources={"csv_data": True, "yahoo_finance": True, "trading_signals": True, "rag": True}
                    )
                else:
                    ai_analysis = {
                        "ai_response": "AI 投資建議功能暫時無法使用"
                    }
            else:
                ai_analysis = {
                    "ai_response": "AI 投資建議功能暫時無法使用"
                }

        # Log session statistics
        session_stats = session.get_stats()
        logger.info(f"Session stats: {session_stats['cached_providers']}, "
                   f"total_fetch_time: {session_stats['total_fetch_time']:.2f}s")

        # Record stock view in user's history (if authenticated)
        try:
            auth_header = request.headers.get('Authorization')
            if auth_header:
                from auth import verify_jwt_token
                from database.database import UserStockHistory
                from database.db_config import get_db
                from sqlalchemy import and_

                token = auth_header.split(' ')[1] if ' ' in auth_header else None
                if token:
                    result = verify_jwt_token(token)
                    if result.get('valid'):
                        db = next(get_db())

                        # Check if this stock was viewed by this user in the last 5 minutes
                        # to prevent duplicate entries from page refreshes/re-renders
                        five_minutes_ago = datetime.now(timezone.utc) - timedelta(minutes=5)
                        recent_view = db.query(UserStockHistory).filter(
                            and_(
                                UserStockHistory.user_id == result['user_id'],
                                UserStockHistory.stock_id == stock_id,
                                UserStockHistory.viewed_at >= five_minutes_ago
                            )
                        ).first()

                        if not recent_view:
                            # Only record if no recent view exists
                            history_entry = UserStockHistory(
                                user_id=result['user_id'],
                                stock_id=stock_id,
                                stock_name=stock_data.get('stock_name', ''),
                                viewed_at=datetime.now(timezone.utc)
                            )
                            db.add(history_entry)
                            db.commit()
                            logger.info(f"Recorded stock view for user {result['user_id']}: {stock_id}")
                        else:
                            logger.debug(f"Skipped duplicate view for user {result['user_id']}: {stock_id}")

                        db.close()
                    else:
                        logger.warning(f"Token validation failed: {result.get('error')}")
                else:
                    logger.warning("No token found in Authorization header")
            else:
                logger.info("No Authorization header present")
        except Exception as e:
            logger.error(f"Failed to record stock view in history: {e}", exc_info=True)

        # Debug: Log what's in stock_data (avoid Unicode issues by not logging Chinese keys)
        logger.info(f"Stock data has {len(stock_data.keys())} keys")
        logger.info(f"daily_change value: {stock_data.get('daily_change')}")
        logger.info(f"volume value: {stock_data.get('volume')}")
        logger.info(f"day_range value: {stock_data.get('day_range')}")

        # Format basic stock data - ensure all values are safely converted to strings
        stock_detail = {
            "stock_id": str(stock_data.get('stock_id', '')),
            "stock_name": str(stock_data.get('stock_name', '')),
            "stock_price": str(stock_data.get('stock_price', '')),
            "daily_change": str(stock_data.get('daily_change', 'Data available on request')),
            "volume": str(stock_data.get('volume', 'Data available on request')),
            "day_range": str(stock_data.get('day_range', 'Data available on request')),
            "ai_response": str(ai_analysis.get("ai_response", "AI 投資建議生成中...")),
            "pros_cons": str(ai_analysis.get("pros_cons", "AI 優缺點分析生成中...")),
            "price_history": yahoo_data.get("price_history", {
                "dates": ["2024-01", "2024-02", "2024-03", "2024-04", "2024-05"],
                "prices": [100, 105, 98, 110, 108]  # Fallback mock data
            })
        }

        return jsonify(stock_detail)
    except Exception as e:
        # Handle Unicode encoding issues in error messages
        try:
            error_msg = str(e)
            logger.error(f"Error in get_stock_detail: {error_msg}", exc_info=True)
            return jsonify({"error": f"Failed to load stock details: {error_msg}"}), 500
        except UnicodeEncodeError:
            logger.error("Error in get_stock_detail: Unicode encoding error", exc_info=True)
            return jsonify({"error": "Failed to load stock details: Unicode encoding error"}), 500
