"""
MarketStack Data Provider

Provides historical and real-time stock market data from MarketStack.
Requires MARKET_STACK_API_KEY environment variable.

Free tier: 100 requests/month
"""

from typing import Dict, Any, List
import os
import requests
from .base_provider import BaseDataProvider
import logging

# Ensure .env is loaded
from dotenv import load_dotenv
load_dotenv()

logger = logging.getLogger(__name__)


class MarketStackProvider(BaseDataProvider):
    """MarketStack provider for historical market data"""

    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        # Check both possible environment variable names
        self.api_key = os.getenv('MARKET_STACK_API_KEY') or os.getenv('MARKETSTACK_API_KEY')
        self.base_url = "http://api.marketstack.com/v1"

    def fetch_data(self, symbol: str, **kwargs) -> Dict[str, Any]:
        """
        Fetch data from MarketStack

        Args:
            symbol: Stock symbol
            **kwargs: Additional parameters

        Returns:
            Dictionary with EOD (end of day) data
        """
        if not self.api_key:
            logger.warning("MarketStack: API key not found")
            return {"status": "no_api_key"}

        try:
            data = {}

            # Format symbol for MarketStack - Taiwan stocks need .TWSE suffix
            formatted_symbol = symbol
            if not ('.' in symbol):  # If no exchange specified
                # Taiwan stocks (4-digit numbers) need .TWSE
                if symbol.isdigit() and len(symbol) == 4:
                    formatted_symbol = f"{symbol}.TWSE"

            # Fetch EOD data
            if self.config.get('include_eod', True):
                eod_url = f"{self.base_url}/eod"
                params = {
                    'access_key': self.api_key,
                    'symbols': formatted_symbol,
                    'limit': self.config.get('limit', 100)
                }

                response = requests.get(eod_url, params=params, timeout=20)
                response.raise_for_status()
                data['eod'] = response.json()

            data['status'] = 'ok'
            return data

        except Exception as e:
            # Check if it's a 422 error (unsupported exchange/symbol)
            if '422' in str(e) or 'Unprocessable Entity' in str(e):
                logger.info(f"MarketStack: Stock {symbol} not available (free tier may not support Taiwan stocks)")
                return {"status": "unavailable", "error": "Stock not available in MarketStack"}
            logger.error(f"MarketStack: Error fetching data for {symbol}: {e}")
            raise

    def format_for_rag(self, data: Dict[str, Any], symbol: str) -> List[Dict[str, Any]]:
        """Format MarketStack data for RAG"""
        documents = []

        if data.get('status') != 'ok':
            return documents

        if 'eod' in data and data['eod'].get('data'):
            eod_data = data['eod']['data'][:10]  # Last 10 days

            text_parts = [f"MarketStack Historical Data for {symbol}:"]
            for entry in eod_data:
                text_parts.append(
                    f"Date: {entry.get('date', '')} | Open: ${entry.get('open', 0)} | "
                    f"High: ${entry.get('high', 0)} | Low: ${entry.get('low', 0)} | "
                    f"Close: ${entry.get('close', 0)} | Volume: {entry.get('volume', 0)}"
                )

            documents.append({
                "text": "\n".join(text_parts),
                "metadata": {
                    "symbol": symbol,
                    "type": "historical_eod",
                    "source": "marketstack",
                    "data_provider": "marketstack"
                }
            })

        return documents

    def get_metadata(self) -> Dict[str, Any]:
        """Get provider metadata"""
        return {
            "name": "MarketStackProvider",
            "version": "1.0.0",
            "data_source": "MarketStack API",
            "capabilities": ["historical_data", "eod_data", "intraday_data"],
            "requires_api_key": True,
            "rate_limit": "100 requests/month (free tier)",
            "cache_duration": "1 hour"
        }
