"""
Prompt Templates Module

All prompts are stored here in a modular, swappable way.
"""

from .prompt_templates import (
    get_prompt_template,
    list_available_prompts,
    PROMPT_REGISTRY,
    UNIFIED_STOCK_ANALYSIS_PROMPT,
    get_system_prompt,
    get_stock_analysis_query,
    get_price_prediction_query,
    get_query_analytics,
    compare_query_variants
)

__all__ = [
    "get_prompt_template",
    "list_available_prompts",
    "PROMPT_REGISTRY",
    "UNIFIED_STOCK_ANALYSIS_PROMPT",
    "get_system_prompt",
    "get_stock_analysis_query",
    "get_price_prediction_query",
    "get_query_analytics",
    "compare_query_variants"
]
