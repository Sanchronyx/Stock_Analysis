"""
AI System for Stock Analysis

A modular AI-powered stock analysis system combining:
- RAG (Retrieval-Augmented Generation) for context-aware responses
- Gemini AI agent for intelligent analysis
- Multiple data providers (YFinance, News, ML predictions, etc.)

Main Entry Points:
====================

RAG System (Main):
    from ai_system.rag import modular_stock_rag, ModularRAGService

    # Initialize RAG
    rag = modular_stock_rag({"llm.provider": "gemini"})

    # Or use service wrapper
    service = ModularRAGService(gemini_api_key="...")
    service.initialize()
    response = service.query("Analyze AAPL", "AAPL", "ai_invest_suggestions")

AI Agent:
    from ai_system.agent import initialize_agent_service

    # Initialize agent (includes RAG)
    agent = await initialize_agent_service(gemini_api_key="...")

    # Get recommendation
    result = await agent.get_investment_recommendation("AAPL")

Folder Structure:
=================
ai_system/
├── rag/                    # RAG System (modular architecture)
│   ├── modular_stock_rag.py    # Main entry point
│   ├── data_aggregator.py      # Data aggregation
│   ├── data_providers/         # YFinance, News, ML, etc.
│   ├── pipelines/              # Indexing & Query
│   ├── prompts/                # Prompt templates
│   ├── vector_stores/          # ChromaDB, FAISS
│   └── legacy/                 # Old LangChain RAG (fallback)
│
├── agent/                  # AI Agent
│   ├── gemini_stock_agent.py   # Gemini AI agent
│   └── agent_integration.py    # Integration service
│
├── services/               # Shared data services
│   ├── yahoo_finance_fetcher.py
│   ├── news_sentiment_service.py
│   └── external_data_service.py
│
└── config.py              # Legacy config (bridge)
"""

__version__ = "2.0.0"

# RAG System
from .rag import (
    modular_stock_rag,
    quick_stock_rag,
    ModularRAGService,
    DataAggregator,
    ModularRAGConfig,
)

# AI Agent
from .agent import (
    GeminiStockAgent,
    AgentIntegrationService,
    initialize_agent_service,
    get_agent_service,
)


__all__ = [
    # RAG System
    "modular_stock_rag",
    "quick_stock_rag",
    "ModularRAGService",
    "DataAggregator",
    "ModularRAGConfig",

    # AI Agent
    "GeminiStockAgent",
    "AgentIntegrationService",
    "initialize_agent_service",
    "get_agent_service",

    # Services
    "YahooFinanceFetcher",
    "NewsSentimentService",
    "ExternalDataService",
]
