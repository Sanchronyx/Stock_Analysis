"""
Yu Cheng Extra Data Provider

Provides comprehensive dividend yield and EPS data from Yu Cheng's curated CSV files:
- Developer_Version.csv: Complete developer dataset with all metrics
- Dividend_Rate_Sort.csv: Stocks sorted by dividend yield (配息殖利率)
- Last_Year_EPS_Ratesort.csv: Stocks sorted by last year EPS yield (去年EPS殖利率)
- Predicted_Dividend_Rate_sort.csv: Stocks sorted by predicted dividend yield (預估殖利率)

These files contain calculated metrics not available from other providers.
"""

from typing import Dict, Any, List, Optional
import os
import pandas as pd
import logging
from .base_provider import BaseDataProvider

logger = logging.getLogger(__name__)


class YuChengExtraDataProvider(BaseDataProvider):
    """Provider for Yu Cheng's extra dividend/EPS data from CSV files"""

    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)

        # Locate Extra_Data directory
        self.extra_data_dir = self._find_extra_data_dir()

        # CSV file paths
        self.csv_files = {
            'developer': 'Developer_Version.csv',
            'dividend_rate': 'Dividend_Rate_Sort.csv',
            'last_year_eps': 'Last_Year_EPS_Ratesort.csv',
            'predicted_dividend': 'Predicted_Dividend_Rate_sort.csv'
        }

        # Cache for loaded CSV data (loads once at initialization)
        self._data_cache = {}
        self._load_all_csv_files()

        self.enabled = len(self._data_cache) > 0

        if self.enabled:
            logger.info(f"YuChengExtraData: Initialized with {len(self._data_cache)} CSV files loaded")
        else:
            logger.warning("YuChengExtraData: No CSV files found, provider disabled")

    def _find_extra_data_dir(self) -> str:
        """Find the Extra_Data directory location"""
        current_dir = os.path.dirname(__file__)  # data_providers/
        rag_dir = os.path.dirname(current_dir)   # rag/

        extra_data_path = os.path.join(rag_dir, "Yu_Cheng_System", "Extra_Data")

        if os.path.exists(extra_data_path):
            logger.info(f"YuChengExtraData: Found Extra_Data at {extra_data_path}")
            return extra_data_path

        logger.warning(f"YuChengExtraData: Extra_Data directory not found at {extra_data_path}")
        return ""

    def _load_all_csv_files(self):
        """Load all CSV files into memory cache at initialization"""
        if not self.extra_data_dir:
            return

        for key, filename in self.csv_files.items():
            filepath = os.path.join(self.extra_data_dir, filename)

            if not os.path.exists(filepath):
                logger.warning(f"YuChengExtraData: CSV file not found: {filename}")
                continue

            try:
                # Read CSV with proper encoding
                df = pd.read_csv(filepath, encoding='utf-8-sig')

                # Convert 代號 (stock code) to string for easier lookup
                if '代號' in df.columns:
                    df['代號'] = df['代號'].astype(str)

                self._data_cache[key] = df
                logger.info(f"YuChengExtraData: Loaded {filename} ({len(df)} rows)")

            except Exception as e:
                logger.error(f"YuChengExtraData: Error loading {filename}: {e}")

    def fetch_data(self, symbol: str, **kwargs) -> Dict[str, Any]:
        """
        Fetch dividend/EPS data from cached CSV files for a specific stock

        Args:
            symbol: Stock symbol (Taiwan stocks, e.g., '2330')
            **kwargs: Additional parameters

        Returns:
            Dictionary with dividend yield and EPS data from all CSV files
        """
        if not self.enabled:
            return {"status": "disabled", "message": "YuChengExtraData not available"}

        # Only support Taiwan stocks (4-digit numeric)
        if not (symbol.isdigit() and len(symbol) == 4):
            logger.debug(f"YuChengExtraData: Skipping non-Taiwan stock {symbol}")
            return {"status": "unsupported", "message": "Only Taiwan stocks supported"}

        try:
            result = {
                "status": "ok",
                "symbol": symbol,
                "data_sources": []
            }

            # Search for stock in each CSV file
            for key, df in self._data_cache.items():
                stock_row = df[df['代號'] == symbol]

                if not stock_row.empty:
                    # Found stock in this CSV
                    row_data = stock_row.iloc[0].to_dict()

                    # Clean NaN values
                    cleaned_data = {}
                    for k, v in row_data.items():
                        if pd.isna(v):
                            cleaned_data[k] = None
                        elif isinstance(v, (int, float)):
                            cleaned_data[k] = float(v) if not pd.isna(v) else None
                        else:
                            cleaned_data[k] = str(v)

                    result[key] = cleaned_data
                    result["data_sources"].append(key)
                    logger.debug(f"YuChengExtraData: Found {symbol} in {key}")

            if not result["data_sources"]:
                logger.info(f"YuChengExtraData: Stock {symbol} not found in any CSV file")
                return {"status": "no_data", "symbol": symbol}

            logger.info(f"YuChengExtraData: Successfully fetched data for {symbol} from {len(result['data_sources'])} sources")
            return result

        except Exception as e:
            logger.error(f"YuChengExtraData: Error fetching data for {symbol}: {e}")
            return {"status": "error", "message": str(e)}

    def format_for_rag(self, data: Dict[str, Any], symbol: str) -> List[Dict[str, Any]]:
        """
        Format Yu Cheng extra data into RAG documents

        Args:
            data: Raw data from fetch_data
            symbol: Stock symbol

        Returns:
            List of formatted documents for RAG system
        """
        if data.get('status') != 'ok':
            return []

        documents = []

        # Document 1: Developer version data (comprehensive)
        if 'developer' in data:
            dev_data = data['developer']
            text_parts = [
                f"Yu Cheng Developer Data for {symbol} ({dev_data.get('名稱', 'N/A')}):",
                f"Reference Price (from CSV): NT${dev_data.get('股價', 'N/A')}",
                f"Note: This is reference/historical data. Use FinMind data for most recent prices.",
                ""
            ]

            # Dividend yields
            if dev_data.get('預估殖利率'):
                text_parts.append(f"Predicted Dividend Yield: {dev_data.get('預估殖利率')}")
            if dev_data.get('配息殖利率'):
                text_parts.append(f"Dividend Yield: {dev_data.get('配息殖利率')}")
            if dev_data.get('去年EPS殖利率'):
                text_parts.append(f"Last Year EPS Yield: {dev_data.get('去年EPS殖利率')}")

            text_parts.append("")

            # EPS data
            if dev_data.get('預估EPS'):
                text_parts.append(f"Predicted EPS: {dev_data.get('預估EPS')}")
            if dev_data.get('去年EPS'):
                text_parts.append(f"Last Year EPS: {dev_data.get('去年EPS')}")

            text_parts.append("")

            # Dividend data
            if dev_data.get('今年配息'):
                text_parts.append(f"This Year Dividend: NT${dev_data.get('今年配息')}")
            if dev_data.get('去年配息'):
                text_parts.append(f"Last Year Dividend: NT${dev_data.get('去年配息')}")
            if dev_data.get('五年均配息率'):
                text_parts.append(f"5-Year Average Dividend Rate: {dev_data.get('五年均配息率')}")

            text_parts.append("")

            # Additional info
            if dev_data.get('股數（張）'):
                text_parts.append(f"Outstanding Shares: {dev_data.get('股數（張）')} lots")
            if dev_data.get('備註'):
                text_parts.append(f"Notes: {dev_data.get('備註')}")

            documents.append({
                "content": "\n".join(text_parts),
                "metadata": {
                    "source": "yu_cheng_extra_data",
                    "data_type": "developer_comprehensive",
                    "symbol": symbol,
                    "name": dev_data.get('名稱', 'N/A')
                }
            })

        # Document 2: Dividend yield ranking context
        if 'dividend_rate' in data:
            div_data = data['dividend_rate']
            text_parts = [
                f"Dividend Yield Analysis for {symbol}:",
                f"This stock has a dividend yield of {div_data.get('配息殖利率', 'N/A')}, "
                f"making it noteworthy among high dividend-paying stocks."
            ]

            if div_data.get('備註'):
                text_parts.append(f"Important Notes: {div_data.get('備註')}")

            documents.append({
                "content": "\n".join(text_parts),
                "metadata": {
                    "source": "yu_cheng_extra_data",
                    "data_type": "dividend_yield_ranking",
                    "symbol": symbol
                }
            })

        # Document 3: EPS yield ranking context
        if 'last_year_eps' in data:
            eps_data = data['last_year_eps']
            text_parts = [
                f"EPS Yield Analysis for {symbol}:",
                f"Last Year EPS Yield: {eps_data.get('去年EPS殖利率', 'N/A')}"
            ]

            if eps_data.get('去年EPS'):
                text_parts.append(f"Last Year EPS: {eps_data.get('去年EPS')}")
            if eps_data.get('預估EPS'):
                text_parts.append(f"Predicted EPS: {eps_data.get('預估EPS')}")

            documents.append({
                "content": "\n".join(text_parts),
                "metadata": {
                    "source": "yu_cheng_extra_data",
                    "data_type": "eps_yield_ranking",
                    "symbol": symbol
                }
            })

        # Document 4: Predicted dividend yield
        if 'predicted_dividend' in data:
            pred_data = data['predicted_dividend']
            text_parts = [
                f"Predicted Dividend Yield for {symbol}:",
                f"Predicted Yield: {pred_data.get('預估殖利率', 'N/A')}"
            ]

            if pred_data.get('預估EPS'):
                text_parts.append(f"Based on Predicted EPS: {pred_data.get('預估EPS')}")

            documents.append({
                "content": "\n".join(text_parts),
                "metadata": {
                    "source": "yu_cheng_extra_data",
                    "data_type": "predicted_dividend_yield",
                    "symbol": symbol
                }
            })

        logger.info(f"YuChengExtraData: Generated {len(documents)} RAG documents for {symbol}")
        return documents

    def get_metadata(self) -> Dict[str, Any]:
        """Get provider metadata (required by BaseDataProvider)"""
        return {
            "name": "YuCheng Extra Data",
            "description": "Dividend yield, EPS, and fundamental metrics from Yu Cheng's curated CSV files",
            "version": "1.0",
            "data_types": [
                "dividend_yield",
                "eps_yield",
                "predicted_dividend_yield",
                "comprehensive_fundamentals"
            ],
            "enabled": self.enabled,
            "csv_files_loaded": list(self._data_cache.keys()),
            "total_stocks": {
                key: len(df) for key, df in self._data_cache.items()
            }
        }

    def get_provider_info(self) -> Dict[str, Any]:
        """Get information about this provider (alias for get_metadata)"""
        return self.get_metadata()
