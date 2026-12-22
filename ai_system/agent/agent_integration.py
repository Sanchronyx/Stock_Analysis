"""
Gemini Agent Integration Module

This module provides integration between the Gemini AI agent
and the existing RAG system and backend services.
"""

import os
import sys
import asyncio
import logging
from typing import Dict, Any, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from ..rag.data_provider_session import DataProviderSession

# Add the parent directories to the path for imports
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
root_dir = os.path.dirname(parent_dir)
backend_dir = os.path.join(root_dir, 'backend', 'services')
config_dir = os.path.join(root_dir, 'config')

# Add to path
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)
if config_dir not in sys.path:
    sys.path.insert(0, config_dir)

# Import from agent module
from .gemini_stock_agent import GeminiStockAgent, AnalysisRequest

# Import unified config (now config_dir is in sys.path, so we can import directly)
from unified_config import get_config

logger = logging.getLogger(__name__)


class AgentIntegrationService:
    """
    Service for integrating the Gemini AI agent with existing systems.

    This service provides a bridge between the AI agent and the Flask backend,
    RAG system, and other components.
    """

    def __init__(self, gemini_api_key: str, marketstack_key: Optional[str] = None,
                 alphavantage_key: Optional[str] = None, finnhub_key: Optional[str] = None):
        """
        Initialize the integration service.

        Args:
            gemini_api_key: Google Gemini API key for the agent
            marketstack_key: MarketStack API key (optional)
            alphavantage_key: Alpha Vantage API key (optional)
            finnhub_key: Finnhub API key (optional)
        """
        self.gemini_api_key = gemini_api_key
        self.agent: Optional[GeminiStockAgent] = None
        self.modular_rag_service = None
        self.external_data_service = None
        self.is_initialized = False

        # Store API keys for external data
        self.marketstack_key = marketstack_key
        self.alphavantage_key = alphavantage_key
        self.finnhub_key = finnhub_key

        logger.info("Agent Integration Service created with Gemini AI")

    async def initialize(self):
        """Initialize the integration service and all components."""
        try:
            logger.info("Initializing Agent Integration Service with Gemini...")

            # Initialize external data service
            await self._initialize_external_data_service()

            # Initialize the modular RAG system
            await self._initialize_modular_rag()

            # Get unified config for agent settings
            config = get_config()

            # Initialize the Gemini agent with modular RAG and config
            self.agent = GeminiStockAgent(
                gemini_api_key=self.gemini_api_key,
                modular_rag_service=self.modular_rag_service,
                config=config  # Pass config for USE_SEMANTIC_KERNEL setting
            )

            await self.agent.initialize()

            self.is_initialized = True
            logger.info("Agent Integration Service initialized successfully with Gemini")

        except Exception as e:
            logger.error(f"Failed to initialize Agent Integration Service: {e}")
            raise RuntimeError(f"Integration service initialization failed: {e}") from e

    async def _initialize_modular_rag(self):
        """Initialize the modular RAG system."""
        try:
            logger.info("Initializing Modular RAG system...")

            from ..rag.modular_agent_integration import ModularRAGService

            # Initialize modular RAG service
            self.modular_rag_service = ModularRAGService(gemini_api_key=self.gemini_api_key)
            self.modular_rag_service.initialize()

            logger.info("Modular RAG system initialized successfully")

        except Exception as e:
            logger.warning(f"Failed to initialize modular RAG: {e}")
            self.modular_rag_service = None

    async def _initialize_external_data_service(self):
        """Initialize external data services - deprecated, now using data_providers."""
        # External data service has been deprecated and consolidated into data_providers
        # See ai_system/services/DEPRECATED.md for migration details
        logger.info("External data service deprecated - using modular data_providers instead")
        self.external_data_service = None

    async def process_user_query(self, query: str, stock_symbol: Optional[str] = None) -> Dict[str, Any]:
        """
        Process a user query using the AI agent.

        Args:
            query: User's natural language query
            stock_symbol: Optional stock symbol for context

        Returns:
            Processing result dictionary
        """
        try:
            if not self.is_initialized:
                return {
                    "error": "Agent integration service not initialized",
                    "status": "failed"
                }

            if not self.agent:
                return {
                    "error": "AI agent not available",
                    "status": "failed"
                }

            logger.info(f"Processing user query: {query[:50]}...")

            # Create analysis request
            request = AnalysisRequest(
                user_query=query,
                stock_symbol=stock_symbol,
                analysis_type="comprehensive"
            )

            # Process with the agent
            result = await self.agent.analyze_stock(request)

            logger.info("User query processed successfully")
            return result

        except Exception as e:
            logger.error(f"Error processing user query: {e}")
            return {
                "error": str(e),
                "status": "failed",
                "query": query
            }

    async def get_investment_recommendation(self, stock_symbol: str, user_context: str = "",
                                           session: Optional['DataProviderSession'] = None,
                                           analysis_type: str = "investment_recommendation") -> Dict[str, Any]:
        """
        Get investment recommendation for a stock using Gemini AI.

        Args:
            stock_symbol: Stock symbol to analyze
            user_context: Additional user context
            session: Optional DataProviderSession for request-scoped caching
            analysis_type: Type of analysis (investment_recommendation, price_prediction, etc.)

        Returns:
            Investment recommendation dictionary
        """
        try:
            if not self.agent:
                return {
                    "error": "AI agent not available",
                    "status": "failed"
                }

            logger.info(f"Getting {analysis_type} for {stock_symbol} with Gemini")

            result = await self.agent.get_investment_recommendation(stock_symbol, user_context, session=session, analysis_type=analysis_type)

            if not result.get("error"):
                logger.info(f"{analysis_type} generated successfully")
            return result

        except Exception as e:
            logger.error(f"Error getting {analysis_type}: {e}")
            return {
                "error": str(e),
                "status": "failed",
                "stock_symbol": stock_symbol
            }

    async def compare_stocks(self, stock_symbols: list) -> Dict[str, Any]:
        """
        Compare multiple stocks using the AI agent.

        Args:
            stock_symbols: List of stock symbols to compare

        Returns:
            Comparison result dictionary
        """
        try:
            if not self.agent:
                return {
                    "error": "AI agent not available",
                    "status": "failed"
                }

            logger.info(f"Comparing stocks: {stock_symbols}")

            result = await self.agent.compare_stocks(stock_symbols)

            logger.info("Stock comparison completed successfully")
            return result

        except Exception as e:
            logger.error(f"Error comparing stocks: {e}")
            return {
                "error": str(e),
                "status": "failed",
                "stocks": stock_symbols
            }

    async def answer_question(self, question: str) -> Dict[str, Any]:
        """
        Answer a specific question about stocks.

        Args:
            question: Natural language question

        Returns:
            Answer dictionary
        """
        try:
            if not self.agent:
                return {
                    "error": "AI agent not available",
                    "status": "failed"
                }

            logger.info(f"Answering question: {question[:50]}...")

            result = await self.agent.answer_stock_question(question)

            logger.info("Question answered successfully")
            return result

        except Exception as e:
            logger.error(f"Error answering question: {e}")
            return {
                "error": str(e),
                "status": "failed",
                "question": question
            }

    def get_agent_capabilities(self) -> Dict[str, Any]:
        """
        Get information about agent capabilities.

        Returns:
            Capabilities dictionary
        """
        try:
            if not self.agent:
                return {
                    "error": "AI agent not available",
                    "capabilities": {}
                }

            capabilities = self.agent.get_available_capabilities()

            return {
                "status": "available",
                "capabilities": capabilities,
                "rag_system_available": self.modular_rag_service is not None,
                "agent_initialized": self.is_initialized
            }

        except Exception as e:
            logger.error(f"Error getting agent capabilities: {e}")
            return {
                "error": str(e),
                "capabilities": {}
            }

    async def get_system_status(self) -> Dict[str, Any]:
        """
        Get comprehensive system status.

        Returns:
            System status dictionary
        """
        try:
            status = {
                "integration_service_initialized": self.is_initialized,
                "agent_available": self.agent is not None,
                "rag_system_available": self.modular_rag_service is not None
            }

            if self.agent:
                agent_status = await self.agent.get_system_status()
                status["agent_status"] = agent_status

            if self.modular_rag_service:
                try:
                    rag_stats = self.modular_rag_service.get_stats()
                    status["rag_system_status"] = rag_stats
                except Exception as rag_error:
                    status["rag_system_error"] = str(rag_error)

            return status

        except Exception as e:
            logger.error(f"Error getting system status: {e}")
            return {
                "error": str(e),
                "integration_service_initialized": self.is_initialized
            }


# Global instance for use in Flask backend
_agent_integration_service: Optional[AgentIntegrationService] = None


async def initialize_agent_service(gemini_api_key: str, marketstack_key: Optional[str] = None,
                                   alphavantage_key: Optional[str] = None,
                                   finnhub_key: Optional[str] = None) -> AgentIntegrationService:
    """
    Initialize the global agent integration service with Gemini and external APIs.

    Args:
        gemini_api_key: Google Gemini API key
        marketstack_key: MarketStack API key (optional)
        alphavantage_key: Alpha Vantage API key (optional)
        finnhub_key: Finnhub API key (optional)

    Returns:
        Initialized AgentIntegrationService instance
    """
    global _agent_integration_service

    try:
        logger.info("Initializing global agent integration service with Gemini...")

        service = AgentIntegrationService(
            gemini_api_key=gemini_api_key,
            marketstack_key=marketstack_key,
            alphavantage_key=alphavantage_key,
            finnhub_key=finnhub_key
        )
        await service.initialize()
        _agent_integration_service = service

        logger.info("Global agent integration service initialized successfully with Gemini")
        return _agent_integration_service

    except Exception as e:
        logger.error(f"Failed to initialize global agent service: {e}")
        raise


def get_agent_service() -> Optional[AgentIntegrationService]:
    """
    Get the global agent integration service instance.

    Returns:
        AgentIntegrationService instance or None if not initialized
    """
    global _agent_integration_service
    return _agent_integration_service


# Utility functions for synchronous access (for Flask integration)
def sync_process_query(query: str, stock_symbol: Optional[str] = None) -> Dict[str, Any]:
    """
    Synchronous wrapper for processing user queries.

    Args:
        query: User query
        stock_symbol: Optional stock symbol

    Returns:
        Processing result
    """
    try:
        service = get_agent_service()
        if not service:
            return {
                "error": "Agent service not initialized",
                "status": "failed"
            }

        # Run the async function
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result = loop.run_until_complete(
                service.process_user_query(query, stock_symbol)
            )
            return result
        finally:
            loop.close()

    except Exception as e:
        logger.error(f"Error in sync query processing: {e}")
        return {
            "error": str(e),
            "status": "failed"
        }


def sync_get_recommendation(stock_symbol: str, user_context: str = "",
                           session: Optional['DataProviderSession'] = None,
                           analysis_type: str = "investment_recommendation") -> Dict[str, Any]:
    """
    Synchronous wrapper for getting investment recommendations.

    Args:
        stock_symbol: Stock symbol
        user_context: User context
        session: Optional DataProviderSession for request-scoped caching
        analysis_type: Type of analysis (investment_recommendation, price_prediction, etc.)

    Returns:
        Recommendation result
    """
    try:
        service = get_agent_service()
        if not service:
            return {
                "error": "Agent service not initialized",
                "status": "failed"
            }

        # Run the async function
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result = loop.run_until_complete(
                service.get_investment_recommendation(stock_symbol, user_context, session=session, analysis_type=analysis_type)
            )
            return result
        finally:
            loop.close()

    except Exception as e:
        logger.error(f"Error in sync recommendation: {e}")
        return {
            "error": str(e),
            "status": "failed"
        }


def sync_get_system_status() -> Dict[str, Any]:
    """
    Synchronous wrapper for getting system status.

    Returns:
        System status
    """
    try:
        service = get_agent_service()
        if not service:
            return {
                "error": "Agent service not initialized",
                "status": "not_available"
            }

        # Run the async function
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result = loop.run_until_complete(service.get_system_status())
            return result
        finally:
            loop.close()

    except Exception as e:
        logger.error(f"Error in sync status check: {e}")
        return {
            "error": str(e),
            "status": "error"
        }