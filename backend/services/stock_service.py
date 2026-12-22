"""
Stock Data Service

Provides utility functions for fetching and formatting stock data from TWSE API.
"""

import pandas as pd
import logging
from services.twse_api import get_twse_service
from services.column_mapper import get_column_mapper

logger = logging.getLogger(__name__)


def get_available_stocks():
    """Get list of available stocks from TWSE API (real-time data)"""
    try:
        twse_service = get_twse_service()
        all_stocks_data = twse_service.get_all_stocks()

        if not all_stocks_data:
            logger.warning("No stocks returned from TWSE API")
            return pd.DataFrame()

        # Convert to dataframe format with real TWSE data
        available_stocks = []
        for idx, stock in enumerate(all_stocks_data, 1):
            stock_code = stock.get('Code', '')
            stock_name = stock.get('Name', '')
            closing_price = stock.get('ClosingPrice', '0')
            change = stock.get('Change', '0')
            volume = stock.get('TradeVolume', '0')

            # Calculate change percentage
            try:
                price_float = float(str(closing_price).replace(',', ''))
                change_float = float(str(change).replace(',', ''))
                if price_float > 0 and price_float > change_float:
                    change_pct = (change_float / (price_float - change_float)) * 100
                else:
                    change_pct = 0
            except ValueError:
                change_pct = 0

            available_stocks.append({
                "stock_id": stock_code,
                "stock_name": stock_name,
                "stock_price": f"NT${closing_price}",
                "price_change": f"{change_pct:+.2f}%",
                "volume": volume,
                "market_cap": "-",
                "week_52_range": "-",
                "distance_from_high": "-",
                "rank": idx
            })

        logger.info(f"Fetched {len(available_stocks)} stocks from TWSE API")
        return pd.DataFrame(available_stocks)

    except Exception as e:
        logger.error(f"Error fetching stocks from TWSE API: {e}")
        # Fallback to empty dataframe
        return pd.DataFrame()


def format_stock_data(df):
    """Format dataframe rows to match frontend Stock interface using dynamic column mapping"""
    stocks = []

    # Check if this is TWSE data (has stock_price with NT$ prefix)
    if not df.empty and 'stock_price' in df.columns:
        first_price = df['stock_price'].iloc[0] if len(df) > 0 else ''
        if isinstance(first_price, str) and first_price.startswith('NT$'):
            # TWSE data - return as is (already formatted)
            logger.info("Detected TWSE formatted data, bypassing column mapper")
            return df.to_dict('records')

    # Database data - use column mapper
    column_mapper = get_column_mapper()

    for _, row in df.iterrows():
        # Convert CSV row to API format first, handling NaN values
        row_dict = row.to_dict()

        # Replace NaN, null, or empty values with "No information available"
        for key, value in row_dict.items():
            if pd.isna(value) or value in ['nan', 'NaN', 'null', None, '']:
                row_dict[key] = "No information available"

        api_data = column_mapper.map_csv_to_api(row_dict)

        # Then convert to frontend format
        frontend_data = column_mapper.map_api_to_frontend(api_data)

        stocks.append(frontend_data)

    return stocks
