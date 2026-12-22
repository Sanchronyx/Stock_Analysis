"""
Yu Cheng ML Prediction System

Ensemble machine learning models for stock trading signal prediction.
"""

# Make predict_core available for import
try:
    from .predict_core import predict_signal, predict_row_text
    __all__ = ['predict_signal', 'predict_row_text']
except ImportError:
    # If predict_core has dependencies that aren't installed, fail gracefully
    __all__ = []
