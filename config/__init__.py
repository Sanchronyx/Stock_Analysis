"""
Unified Configuration Package

This package provides unified configuration management for the entire
Stock Analysis system, replacing the previous dual config approach.
"""

from .unified_config import config, get_config, get_flask_config
from .unified_config import DevelopmentConfig, ProductionConfig, TestingConfig

__all__ = [
    'config',
    'get_config',
    'get_flask_config',
    'DevelopmentConfig',
    'ProductionConfig',
    'TestingConfig'
]