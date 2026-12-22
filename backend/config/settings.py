"""
Configuration management for the stock analysis backend application.

This module now delegates entirely to the unified configuration system.
All configuration is managed in config/unified_config.py to prevent duplication.
"""

import sys
from pathlib import Path

# Import unified configuration and re-export for backward compatibility
sys.path.insert(0, str(Path(__file__).parent.parent.parent / 'config'))
from unified_config import (
    config,
    get_config,
    DevelopmentConfig,
    ProductionConfig,
    TestingConfig,
    get_flask_config
)

# Alias for backward compatibility with existing code
Config = type(config)

# Re-export everything for backward compatibility
__all__ = [
    'config',
    'get_config',
    'Config',
    'DevelopmentConfig',
    'ProductionConfig',
    'TestingConfig',
    'get_flask_config'
]
