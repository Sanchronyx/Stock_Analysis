"""
Data Provider Modules

Each provider is an independent, swappable component that fetches
and formats data for the RAG system.

Base Provider Interface:
    - fetch_data(symbol: str) → Dict[str, Any]
    - format_for_rag(data: Dict) → List[Document]
    - get_metadata() → Dict[str, Any]
"""

from .base_provider import BaseDataProvider, ProviderResult, ProviderStatus
from .yahoo_finance_fetcher import YFinanceProvider
from .news_api_provider import NewsAPIProvider
from .marketstack_provider import MarketStackProvider
from .yu_cheng_provider import YuChengPredictorProvider
from .fred_provider import FREDProvider
from .twse_provider import TWSEProvider
from .finmind_provider import FinMindProvider

__all__ = [
    "BaseDataProvider",
    "ProviderResult",
    "ProviderStatus",
    "YFinanceProvider",
    "NewsAPIProvider",
    "MarketStackProvider",
    "YuChengPredictorProvider",
    "FREDProvider",
    "TWSEProvider",
    "FinMindProvider"
]
