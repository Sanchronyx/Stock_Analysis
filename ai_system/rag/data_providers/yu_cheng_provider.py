"""
Yu Cheng ML Prediction Provider

Provides machine learning-based trading signal predictions using ensemble models:
- MACD-based models (MomentumSet, StructureSet)
- RSI-based model
- KD (Stochastic) model
- Bollinger Band model
- BIAS (Moving Average Deviation) model

Combines 6 models with dynamic weighted voting based on recent performance.
"""

from typing import Dict, Any, List, Optional
import sys
import os
import subprocess
import json
import csv
from datetime import datetime, timedelta
import pandas as pd

from .base_provider import BaseDataProvider
import logging

logger = logging.getLogger(__name__)

# Try to import predict_core for direct Python API
try:
    # Add Yu_Cheng_System/ML_System to path
    ml_system_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        "Yu_Cheng_System",
        "ML_System"
    )
    if ml_system_path not in sys.path:
        sys.path.insert(0, ml_system_path)

    from predict_core import predict_signal, predict_row_text  # type: ignore[import-not-found]
    PREDICT_CORE_AVAILABLE = True
    logger.info("YuCheng: predict_core Python API available")
except ImportError as e:
    PREDICT_CORE_AVAILABLE = False
    logger.warning(f"YuCheng: predict_core not available, will use subprocess: {e}")


class YuChengPredictorProvider(BaseDataProvider):
    """Yu Cheng ML ensemble predictor for trading signals"""

    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)

        # Locate predict_daily.py
        self.predict_script = self._find_predict_script()
        self.mode = self.config.get('mode', 'latest')
        self.include_confidence = self.config.get('include_confidence', True)
        self.include_historical = self.config.get('include_historical', True)
        self.historical_days = self.config.get('historical_days', 30)

    def _find_predict_script(self) -> str:
        """Find the predict_daily.py script location"""
        # Current file is at: ai_system/rag/data_providers/yu_cheng_provider.py
        # Needed: ai_system/rag/Yu_Cheng_System/ML_System/predict_daily.py
        current_dir = os.path.dirname(__file__)  # data_providers/
        rag_dir = os.path.dirname(current_dir)   # rag/

        possible_paths = [
            os.path.join(rag_dir, "Yu_Cheng_System", "ML_System", "predict_daily.py"),
            os.path.join(rag_dir, "Yu_Cheng_System", "股票預測系統", "predict_daily.py"),
            os.path.join(rag_dir, "Yu_Cheng_System", "predict_daily.py"),
        ]

        for path in possible_paths:
            if os.path.exists(path):
                logger.info(f"YuCheng: Found predict script at {path}")
                return path

        # Try to find using glob as fallback
        import glob
        pattern = os.path.join(rag_dir, "Yu_Cheng_System", "**", "predict_daily.py")
        results = glob.glob(pattern, recursive=True)

        if results:
            logger.info(f"YuCheng: Found predict script at {results[0]}")
            return results[0]

        logger.warning(f"YuCheng: Could not find predict_daily.py script. Searched in {rag_dir}")
        return ""

    def fetch_data(self, symbol: str, **kwargs) -> Dict[str, Any]:
        """
        Fetch ML prediction data for a stock

        Args:
            symbol: Stock symbol (e.g., '2330', '1101')
            **kwargs: Additional parameters
                - date: Specific date to predict (YYYYMMDD format)

        Returns:
            Dictionary with prediction data and historical signals
        """
        try:
            # Get prediction date
            pred_date = kwargs.get('date', None)

            # Initialize output variable for both paths
            output = None

            # Use predict_core Python API (preferred - cleaner error handling)
            if PREDICT_CORE_AVAILABLE:
                logger.info(f"YuCheng: Running prediction for {symbol}")
                # Use mode="latest" for flexibility
                # Note: This requires pre-existing weekly CSV and trained models
                signal = predict_signal(symbol, date_yyyymmdd=pred_date, mode="latest")
                logger.info(f"YuCheng: Successfully generated prediction for {symbol}")
                output = f"Python API: predict_signal({symbol}) completed successfully"

            # Fallback to subprocess (if predict_core import failed)
            else:
                logger.info(f"YuCheng: Using subprocess for {symbol}")

                if not self.predict_script:
                    raise FileNotFoundError("Yu Cheng predict_daily.py script not found")

                # Build command
                if pred_date:
                    cmd = ["python", self.predict_script, str(pred_date), symbol]
                else:
                    cmd = ["python", self.predict_script, symbol]

                # Run prediction script
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=self.config.get('timeout', 30),
                    encoding='utf-8',
                    errors='replace'
                )

                if result.returncode != 0:
                    logger.error(f"YuCheng: Prediction failed: {result.stderr}")
                    raise RuntimeError(f"Prediction script failed: {result.stderr}")

                # Parse subprocess output (only for subprocess path)
                output = result.stdout.strip()
                logger.debug(f"YuCheng: Prediction output: {output}")

            # Read the generated CSV file
            csv_path = self._find_signal_csv(symbol)
            prediction_data = self._parse_signal_csv(csv_path, symbol)

            # Load ensemble weights
            weights = self._load_ensemble_weights(symbol)

            # Load model metadata
            model_info = self._load_model_metadata(symbol)

            data = {
                "symbol": symbol,
                "latest_prediction": prediction_data.get("latest"),
                "historical_predictions": prediction_data.get("historical", []),
                "ensemble_weights": weights,
                "model_info": model_info,
                "raw_output": output
            }

            logger.info(f"YuCheng: Successfully fetched prediction for {symbol}")
            return data

        except Exception as e:
            # Check if it's a "no data" error vs actual failure
            error_msg = str(e)
            error_type = type(e).__name__

            # Check for missing data file indicators (in various encodings)
            is_missing_data = (
                "找不到週檔" in error_msg or
                "FileNotFoundError" in error_type or
                "FileNotFoundError" in error_msg or
                ".csv" in error_msg  # Missing CSV file
            )

            if is_missing_data:
                logger.info(f"YuCheng: No trained models available for stock {symbol} - skipping (this stock doesn't have pre-trained ML data)")
                # Return None to indicate graceful skip (no data available)
                return None
            else:
                logger.error(f"YuCheng: Error fetching prediction for {symbol}: {error_type}: {e}")
                raise

    def _find_signal_csv(self, symbol: str) -> str:
        """Find the signal CSV file for a stock"""
        base_dir = os.path.dirname(self.predict_script)
        csv_path = os.path.join(base_dir, "AllRawData", symbol, f"{symbol}_daily_signal.csv")

        if os.path.exists(csv_path):
            return csv_path

        logger.warning(f"YuCheng: Signal CSV not found at {csv_path}")
        return ""

    def _parse_signal_csv(self, csv_path: str, symbol: str) -> Dict[str, Any]:
        """Parse the signal CSV file"""
        if not csv_path or not os.path.exists(csv_path):
            return {"latest": None, "historical": []}

        try:
            df = pd.read_csv(csv_path)

            # Get latest prediction
            latest = None
            if len(df) > 0:
                latest_row = df.iloc[-1]
                latest = {
                    "date": latest_row.get("Date"),
                    "signal": int(latest_row.get("Signal", 0)),
                    "confidence": float(latest_row.get("Confidence", 0)),
                    "close_price": float(latest_row.get("Close", 0)),
                    "signal_text": self._signal_to_text(int(latest_row.get("Signal", 0)))
                }

            # Get historical predictions (last N days)
            historical = []
            if self.include_historical and len(df) > 0:
                recent_df = df.tail(self.historical_days)
                for _, row in recent_df.iterrows():
                    historical.append({
                        "date": row.get("Date"),
                        "signal": int(row.get("Signal", 0)),
                        "confidence": float(row.get("Confidence", 0)),
                        "close_price": float(row.get("Close", 0))
                    })

            return {
                "latest": latest,
                "historical": historical
            }

        except Exception as e:
            logger.error(f"YuCheng: Error parsing CSV {csv_path}: {e}")
            return {"latest": None, "historical": []}

    def _load_ensemble_weights(self, symbol: str) -> Dict[str, float]:
        """Load ensemble model weights"""
        try:
            base_dir = os.path.dirname(self.predict_script)
            weights_path = os.path.join(base_dir, "AllRawData", symbol, "ensemble_weights.json")

            if os.path.exists(weights_path):
                with open(weights_path, 'r', encoding='utf-8') as f:
                    weights_data = json.load(f)

                # Handle new format: {"ticker": "1101", "weights": {...}}
                if isinstance(weights_data, dict) and "weights" in weights_data:
                    return weights_data["weights"]

                # Handle old format: {"model1": 0.16, "model2": 0.17, ...}
                return weights_data

            logger.warning(f"YuCheng: Ensemble weights not found for {symbol}")
            return {}

        except Exception as e:
            logger.error(f"YuCheng: Error loading ensemble weights: {e}")
            return {}

    def _load_model_metadata(self, symbol: str) -> Dict[str, Any]:
        """Load model metadata files"""
        try:
            base_dir = os.path.dirname(self.predict_script)
            model_dir = os.path.join(base_dir, "AllRawData", symbol)

            models = {}
            model_types = [
                "MACD_MomentumSet",
                "MACD_StructureSet",
                "RSI_MomentumSet",
                "KD_MomentumSet",
                "BBAND_MomentumSet",
                "BIAS_signal"
            ]

            for model_type in model_types:
                meta_path = os.path.join(model_dir, f"{symbol}_{model_type}_model_meta.json")
                if os.path.exists(meta_path):
                    try:
                        with open(meta_path, 'r', encoding='utf-8') as f:
                            models[model_type] = json.load(f)
                    except UnicodeDecodeError:
                        # Skip files with encoding issues
                        logger.warning(f"YuCheng: Could not decode {meta_path}, skipping")
                        continue

            return models

        except Exception as e:
            logger.error(f"YuCheng: Error loading model metadata: {e}")
            return {}

    def _signal_to_text(self, signal: int) -> str:
        """Convert signal integer to text"""
        mapping = {
            -1: "SELL",
            0: "HOLD",
            1: "BUY"
        }
        return mapping.get(signal, "UNKNOWN")

    def format_for_rag(self, data: Dict[str, Any], symbol: str) -> List[Dict[str, Any]]:
        """
        Format Yu Cheng prediction data for RAG

        Args:
            data: Raw prediction data
            symbol: Stock symbol

        Returns:
            List of formatted documents
        """
        documents = []

        if not data:
            return documents

        # Document 1: Latest Prediction
        latest = data.get("latest_prediction")
        if latest:
            text_parts = [
                f"ML Trading Signal Prediction for {symbol}:",
                f"Date: {latest['date']}",
                f"Signal: {latest['signal_text']} ({latest['signal']})",
                f"Confidence: {latest['confidence']:.2%}",
                f"Close Price: ${latest['close_price']:.2f}",
                "",
                "This prediction is generated by an ensemble of 6 machine learning models:",
                "- MACD MomentumSet: Analyzes MACD momentum features",
                "- MACD StructureSet: Analyzes MACD structural patterns",
                "- RSI MomentumSet: Analyzes RSI trend and momentum",
                "- KD MomentumSet: Analyzes Stochastic oscillator patterns",
                "- Bollinger Bands MomentumSet: Analyzes price position within bands",
                "- BIAS Signal: Analyzes moving average deviations",
                "",
                "All models use SMOTE for balanced training and are weighted by recent F1 performance."
            ]

            documents.append({
                "text": "\n".join(text_parts),
                "metadata": {
                    "symbol": symbol,
                    "type": "ml_prediction",
                    "source": "yu_cheng_predictor",
                    "data_provider": "yu_cheng_predictor",
                    "signal": latest["signal"],
                    "confidence": latest["confidence"],
                    "prediction_date": latest["date"]
                }
            })

        # Document 2: Ensemble Weights
        weights = data.get("ensemble_weights", {})
        if weights:
            text_parts = [
                f"ML Model Ensemble Weights for {symbol}:",
                "",
                "Dynamic weights based on recent 120-day weighted F1 score:"
            ]

            for model_name, weight in sorted(weights.items(), key=lambda x: x[1], reverse=True):
                text_parts.append(f"- {model_name}: {weight:.3f} ({weight*100:.1f}%)")

            text_parts.append("")
            text_parts.append("Higher weights indicate better recent performance for that specific model.")

            documents.append({
                "text": "\n".join(text_parts),
                "metadata": {
                    "symbol": symbol,
                    "type": "ml_ensemble_weights",
                    "source": "yu_cheng_predictor",
                    "data_provider": "yu_cheng_predictor"
                }
            })

        # Document 3: Historical Signal Performance
        historical = data.get("historical_predictions", [])
        if historical and len(historical) >= 5:
            # Analyze recent signal distribution
            recent_signals = [h["signal"] for h in historical[-30:]]
            buy_count = sum(1 for s in recent_signals if s == 1)
            hold_count = sum(1 for s in recent_signals if s == 0)
            sell_count = sum(1 for s in recent_signals if s == -1)

            # Calculate signal trend
            very_recent = [h["signal"] for h in historical[-5:]]
            trend = "Bullish" if sum(very_recent) > 0 else "Bearish" if sum(very_recent) < 0 else "Neutral"

            text_parts = [
                f"Historical ML Signal Analysis for {symbol} (Last 30 Days):",
                "",
                f"Signal Distribution:",
                f"- BUY signals: {buy_count} ({buy_count/len(recent_signals)*100:.1f}%)",
                f"- HOLD signals: {hold_count} ({hold_count/len(recent_signals)*100:.1f}%)",
                f"- SELL signals: {sell_count} ({sell_count/len(recent_signals)*100:.1f}%)",
                "",
                f"Recent Trend (Last 5 Days): {trend}",
                "",
                f"Latest {min(5, len(historical))} Predictions:"
            ]

            for h in historical[-5:]:
                signal_text = self._signal_to_text(h["signal"])
                text_parts.append(
                    f"  {h['date']}: {signal_text} (Confidence: {h['confidence']:.2%}, Price: ${h['close_price']:.2f})"
                )

            documents.append({
                "text": "\n".join(text_parts),
                "metadata": {
                    "symbol": symbol,
                    "type": "ml_historical_signals",
                    "source": "yu_cheng_predictor",
                    "data_provider": "yu_cheng_predictor",
                    "buy_ratio": buy_count / len(recent_signals),
                    "hold_ratio": hold_count / len(recent_signals),
                    "sell_ratio": sell_count / len(recent_signals)
                }
            })

        # DEBUG: Log formatted documents
        if documents:
            logger.debug(f"\n{'='*80}")
            logger.debug(f"YU CHENG FORMATTED DOCUMENTS for {symbol}:")
            logger.debug(f"Total documents: {len(documents)}")
            for i, doc in enumerate(documents, 1):
                logger.debug(f"\n--- Document {i}: {doc['metadata']['type']} ---")
                logger.debug(f"Text preview: {doc['text'][:150]}...")
                if 'signal' in doc['metadata']:
                    logger.debug(f"Signal: {doc['metadata']['signal']}, Confidence: {doc['metadata']['confidence']:.2%}")
            logger.debug(f"{'='*80}\n")

        return documents

    def get_metadata(self) -> Dict[str, Any]:
        """Get provider metadata"""
        return {
            "name": "YuChengPredictorProvider",
            "version": "1.0.0",
            "data_source": "Yu Cheng ML Ensemble System",
            "capabilities": [
                "trading_signal_prediction",
                "ensemble_ml_models",
                "confidence_scores",
                "historical_signals"
            ],
            "models": [
                "MACD MomentumSet (SMOTE + Fundamentals)",
                "MACD StructureSet (SMOTE + Fundamentals)",
                "RSI MomentumSet (SMOTE + Fundamentals)",
                "KD MomentumSet (SMOTE + Fundamentals)",
                "Bollinger Bands MomentumSet (SMOTE + Fundamentals)",
                "BIAS Signal (Moving Average Deviation)"
            ],
            "signal_types": ["BUY (1)", "HOLD (0)", "SELL (-1)"],
            "ensemble_method": "Weighted voting by recent F1 score (120-day window)",
            "update_frequency": "Daily",
            "training_method": "SMOTE for class imbalance + Fundamental data integration",
            "cache_duration": "24 hours"
        }
