"""
AI Agent Module

Gemini-powered stock analysis agent that uses RAG context to provide
intelligent investment recommendations and analysis.

Main Components:
- GeminiStockAgent: Core AI agent using Google Gemini
- AgentIntegrationService: Integration layer connecting agent with RAG systems

Usage:
    from ai_system.agent import AgentIntegrationService, initialize_agent_service

    # Initialize
    service = await initialize_agent_service(gemini_api_key="...")

    # Get recommendation
    result = await service.get_investment_recommendation("AAPL")
"""

from .gemini_stock_agent import GeminiStockAgent, AnalysisRequest
from .agent_integration import (
    AgentIntegrationService,
    initialize_agent_service,
    get_agent_service,
    sync_get_recommendation,
    sync_process_query
)

__all__ = [
    # Core agent
    "GeminiStockAgent",
    "AnalysisRequest",

    # Integration service
    "AgentIntegrationService",
    "initialize_agent_service",
    "get_agent_service",

    # Sync wrappers
    "sync_get_recommendation",
    "sync_process_query",
]
