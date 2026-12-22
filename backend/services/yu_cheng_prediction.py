"""
Yu Cheng ML Price Prediction Service

Pure machine learning prediction using the 6-model ensemble system:
- MACD MomentumSet
- MACD StructureSet
- RSI
- KD
- BBAND
- BIAS
"""

import os
import pandas as pd
from pathlib import Path
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class YuChengPredictionService:
    """Service to get ML-based price predictions from Yu Cheng's ensemble system"""

    def __init__(self):
        # Path to Yu_Cheng_System
        self.base_path = Path(__file__).parent.parent.parent / "ai_system" / "rag" / "Yu_Cheng_System" / "ML_System" / "AllRawData"

        # Model names
        self.models = [
            "SMOTE_MACD (MACD_MomentumSet) + Funamenta_signal",
            "SMOTE_MACD (MACD_StructureSet) + Funamenta_signal",
            "SMOTE_RSI + Funamenta_signal",
            "SMOTE_KD (KD_MomentumSet) + Funamenta_signal",
            "SMOTE_BBAND (BBAND_MomentumSet) + Funamenta_signal",
            "SMOTE_BIAS_signal + Funamenta_signal"
        ]

    def get_prediction(self, stock_symbol: str) -> Dict[str, Any]:
        """
        Get ML prediction for a stock symbol

        Args:
            stock_symbol: Stock symbol (e.g., "2330", "1101")

        Returns:
            Dictionary with prediction results
        """
        try:
            stock_path = self.base_path / stock_symbol

            if not stock_path.exists():
                return {
                    "available": False,
                    "error": "No ML predictions available for this stock",
                    "signal": "UNKNOWN",
                    "confidence": 0.0
                }

            # Try to read the daily signal file (ensemble result)
            daily_signal_file = stock_path / f"{stock_symbol}_daily_signal.csv"

            if daily_signal_file.exists():
                return self._parse_daily_signal(daily_signal_file, stock_symbol)

            # Fallback: aggregate individual model signals
            return self._aggregate_model_signals(stock_path, stock_symbol)

        except Exception as e:
            logger.error(f"Error getting Yu Cheng prediction for {stock_symbol}: {e}")
            return {
                "available": False,
                "error": str(e),
                "signal": "ERROR",
                "confidence": 0.0
            }

    def _parse_daily_signal(self, signal_file: Path, stock_symbol: str) -> Dict[str, Any]:
        """Parse the daily ensemble signal file"""
        try:
            df = pd.read_csv(signal_file)

            if df.empty:
                return {
                    "available": False,
                    "error": "Empty signal file",
                    "signal": "UNKNOWN",
                    "confidence": 0.0
                }

            # Get the latest signal
            latest = df.iloc[-1]

            # Extract signal and confidence
            signal = latest.get('signal', 'UNKNOWN')
            confidence = float(latest.get('confidence', 0.0)) if 'confidence' in latest else 0.0

            # Get date if available
            date = latest.get('date', 'N/A')

            # Calculate model agreement
            model_votes = self._get_individual_model_votes(stock_symbol)

            return {
                "available": True,
                "signal": signal,
                "confidence": confidence,
                "date": date,
                "model_votes": model_votes,
                "recommendation": self._generate_ml_recommendation(signal, confidence, model_votes),
                "interpretation": self._interpret_signal(signal, confidence)
            }

        except Exception as e:
            logger.error(f"Error parsing daily signal: {e}")
            return {
                "available": False,
                "error": str(e),
                "signal": "ERROR",
                "confidence": 0.0
            }

    def _aggregate_model_signals(self, stock_path: Path, stock_symbol: str) -> Dict[str, Any]:
        """Aggregate signals from individual models"""
        signals = {"BUY": 0, "SELL": 0, "HOLD": 0}
        total_models = 0

        for model_name in self.models:
            model_path = stock_path / model_name / f"{stock_symbol}_signal.csv"

            if model_path.exists():
                try:
                    df = pd.read_csv(model_path)
                    if not df.empty:
                        latest_signal = df.iloc[-1].get('signal', 'HOLD')
                        signals[latest_signal] = signals.get(latest_signal, 0) + 1
                        total_models += 1
                except Exception as e:
                    logger.warning(f"Error reading {model_name}: {e}")

        if total_models == 0:
            return {
                "available": False,
                "error": "No model signals found",
                "signal": "UNKNOWN",
                "confidence": 0.0
            }

        # Determine consensus signal
        max_votes = max(signals.values())
        consensus_signal = [sig for sig, votes in signals.items() if votes == max_votes][0]
        confidence = max_votes / total_models

        model_votes = {
            "buy_votes": signals["BUY"],
            "sell_votes": signals["SELL"],
            "hold_votes": signals["HOLD"],
            "total_models": total_models
        }

        return {
            "available": True,
            "signal": consensus_signal,
            "confidence": confidence,
            "model_votes": model_votes,
            "recommendation": self._generate_ml_recommendation(consensus_signal, confidence, model_votes),
            "interpretation": self._interpret_signal(consensus_signal, confidence)
        }

    def _get_individual_model_votes(self, stock_symbol: str) -> Dict[str, int]:
        """Get voting breakdown from individual models"""
        votes = {"BUY": 0, "SELL": 0, "HOLD": 0}
        stock_path = self.base_path / stock_symbol

        for model_name in self.models:
            model_path = stock_path / model_name / f"{stock_symbol}_signal.csv"

            if model_path.exists():
                try:
                    df = pd.read_csv(model_path)
                    if not df.empty:
                        signal = df.iloc[-1].get('signal', 'HOLD')
                        votes[signal] = votes.get(signal, 0) + 1
                except Exception:
                    pass

        return {
            "buy_votes": votes["BUY"],
            "sell_votes": votes["SELL"],
            "hold_votes": votes["HOLD"],
            "total_models": sum(votes.values())
        }

    def _generate_ml_recommendation(self, signal: str, confidence: float, model_votes: Dict) -> str:
        """Generate a recommendation based on ML signal"""
        total = model_votes.get("total_models", 6)
        buy = model_votes.get("buy_votes", 0)
        sell = model_votes.get("sell_votes", 0)

        if signal == "BUY":
            if confidence >= 0.8:
                return f"強烈買入信號 - {buy}/{total} 個模型建議買入 (信心度: {confidence*100:.0f}%)"
            elif confidence >= 0.6:
                return f"買入信號 - {buy}/{total} 個模型建議買入 (信心度: {confidence*100:.0f}%)"
            else:
                return f"偏多信號 - {buy}/{total} 個模型建議買入 (信心度較低: {confidence*100:.0f}%)"

        elif signal == "SELL":
            if confidence >= 0.8:
                return f"強烈賣出信號 - {sell}/{total} 個模型建議賣出 (信心度: {confidence*100:.0f}%)"
            elif confidence >= 0.6:
                return f"賣出信號 - {sell}/{total} 個模型建議賣出 (信心度: {confidence*100:.0f}%)"
            else:
                return f"偏空信號 - {sell}/{total} 個模型建議賣出 (信心度較低: {confidence*100:.0f}%)"

        else:  # HOLD
            return f"持有信號 - 模型意見分歧，建議觀望 (信心度: {confidence*100:.0f}%)"

    def _interpret_signal(self, signal: str, confidence: float) -> str:
        """Interpret the ML signal"""
        interpretations = {
            "BUY": "機器學習模型基於技術指標分析，認為此股票呈現上漲趨勢",
            "SELL": "機器學習模型基於技術指標分析，認為此股票呈現下跌趨勢",
            "HOLD": "機器學習模型認為此股票目前處於盤整階段，建議觀望"
        }

        base_interpretation = interpretations.get(signal, "無法判斷")

        if confidence >= 0.8:
            strength = "（高度確信）"
        elif confidence >= 0.6:
            strength = "（中等確信）"
        else:
            strength = "（低確信度，建議謹慎參考）"

        return f"{base_interpretation}{strength}"


# Global service instance
_yu_cheng_service = None


def get_yu_cheng_service() -> YuChengPredictionService:
    """Get or create the global Yu Cheng prediction service"""
    global _yu_cheng_service
    if _yu_cheng_service is None:
        _yu_cheng_service = YuChengPredictionService()
    return _yu_cheng_service
