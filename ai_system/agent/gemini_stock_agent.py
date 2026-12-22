"""
Simplified Gemini Stock Analysis Agent with Standard Prompts

This module provides a streamlined stock analysis agent using Google Gemini AI
with standardized prompts for different analysis types.

Supports two modes:
1. RAG-only mode (default): Fast, single-shot RAG + LLM
2. Semantic Kernel mode: Multi-step agent with planning and tool calling
"""

import logging
import sys
from pathlib import Path
from typing import Dict, Any, Optional, TYPE_CHECKING
from dataclasses import dataclass
import google.generativeai as genai

# Semantic Kernel imports (optional - only used when USE_SEMANTIC_KERNEL=true)
try:
    from semantic_kernel import Kernel
    from semantic_kernel.functions import kernel_function
    from semantic_kernel.connectors.ai.google.google_ai import GoogleAIChatCompletion
    from semantic_kernel.connectors.ai.function_choice_behavior import FunctionChoiceBehavior
    from semantic_kernel.connectors.ai.chat_completion_client_base import ChatCompletionClientBase
    from semantic_kernel.contents.chat_history import ChatHistory
    SEMANTIC_KERNEL_AVAILABLE = True
except ImportError:
    SEMANTIC_KERNEL_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.info("Semantic Kernel not available. Agent will use RAG-only mode.")

if TYPE_CHECKING:
    from ..rag.data_provider_session import DataProviderSession

# Import prompt templates
from ..rag.prompts.prompt_templates import (
    get_prompt_template,
    get_system_prompt,
    get_stock_analysis_query,
    get_comparison_query
)

logger = logging.getLogger(__name__)

# Import complete agent functionality
from .sk_agent_complete import CompleteSKAgentMixin, AgentTrace
from datetime import datetime


@dataclass
class AnalysisRequest:
    """Data class for analysis requests."""
    user_query: str
    stock_symbol: Optional[str] = None
    analysis_type: str = "comprehensive"
    context: Optional[Dict[str, Any]] = None


class GeminiStockAgent(CompleteSKAgentMixin):
    """
    Simplified stock analysis agent using Google Gemini AI.

    This agent uses a single, optimized fixed prompt for all stock analysis tasks.
    No complex prompt generation or ranking - just straightforward Gemini AI analysis.
    """

    def __init__(self, gemini_api_key: str, modular_rag_service=None, config=None):
        """
        Initialize the Gemini stock analysis agent.

        Args:
            gemini_api_key: Google Gemini API key
            modular_rag_service: ModularRAGService for retrieving stock data context
            config: UnifiedConfig instance for agent settings
        """
        self.gemini_api_key = gemini_api_key
        self.modular_rag_service = modular_rag_service
        self.config = config
        self.model_name = getattr(config, "GEMINI_MODEL", "gemini-2.5-flash-lite")
        self.model = None
        self.is_initialized = False

        # Semantic Kernel components (only initialized if enabled)
        self.kernel = None
        self.chat_service = None
        self.use_semantic_kernel = False

        # Determine if SK should be used
        if config and hasattr(config, 'USE_SEMANTIC_KERNEL'):
            self.use_semantic_kernel = config.USE_SEMANTIC_KERNEL and SEMANTIC_KERNEL_AVAILABLE

        mode = "Semantic Kernel Agent" if self.use_semantic_kernel else "RAG-only"
        logger.info(f"Gemini Stock Agent created in {mode} mode")

    async def initialize(self):
        """Initialize the Gemini agent (and optionally Semantic Kernel)."""
        try:
            logger.info(f"Initializing Gemini Stock Agent (SK enabled: {self.use_semantic_kernel})...")

            # Always configure direct Gemini (used for RAG-only mode or fallback)
            genai.configure(api_key=self.gemini_api_key)
            self.model = genai.GenerativeModel(self.model_name)

            # If Semantic Kernel is enabled, initialize kernel and plugins
            if self.use_semantic_kernel:
                await self._initialize_semantic_kernel()

            self.is_initialized = True
            logger.info("Gemini Stock Agent initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize Gemini Stock Agent: {e}")
            raise RuntimeError(f"Agent initialization failed: {e}") from e

    async def _initialize_semantic_kernel(self):
        """Initialize Semantic Kernel components."""
        if not SEMANTIC_KERNEL_AVAILABLE:
            logger.warning("Semantic Kernel not available, falling back to RAG-only mode")
            self.use_semantic_kernel = False
            return

        try:
            logger.info("Initializing Semantic Kernel...")

            # Create kernel
            self.kernel = Kernel()

            # Add Google AI chat completion service
            service_id = "gemini"
            self.chat_service = GoogleAIChatCompletion(
                gemini_model_id=self.model_name,
                api_key=self.gemini_api_key,
                service_id=service_id
            )
            self.kernel.add_service(self.chat_service)

            # Register plugins (tools that the agent can use)
            self._register_sk_plugins()

            logger.info("Semantic Kernel initialized with stock analysis plugins")

        except Exception as e:
            logger.error(f"Failed to initialize Semantic Kernel: {e}")
            logger.warning("Falling back to RAG-only mode")
            self.use_semantic_kernel = False
            self.kernel = None
            self.chat_service = None

    def _register_sk_plugins(self):
        """Register Semantic Kernel plugins (tools) for the agent."""
        if not self.kernel:
            return

        # Import enhanced plugin with session support
        from .sk_plugins_enhanced import EnhancedStockDataPlugin

        # Create and register enhanced stock data plugin
        stock_plugin = EnhancedStockDataPlugin(self.modular_rag_service)
        self.kernel.add_plugin(stock_plugin, plugin_name="stock_data")

        logger.info("Registered SK plugins: stock_data (enhanced with session support)")

    def _get_rag_context(self, query: str, stock_symbol: Optional[str] = None,
                        session: Optional['DataProviderSession'] = None) -> tuple[str, list]:
        """
        Get relevant context from RAG system if available.
        Now uses modular RAG service if available, fallback to old RAG.

        Args:
            query: User query
            stock_symbol: Stock symbol for context

        Returns:
            Tuple of (formatted context string, list of sources with metadata)
        """
        # Try modular RAG first
        if self.modular_rag_service:
            try:
                # Ensure stock is indexed
                if stock_symbol:
                    indexing_result = self.modular_rag_service.index_stock(stock_symbol, session=session)
                    logger.info(f"Indexing result for {stock_symbol}: {indexing_result}")

                # Query the modular RAG
                response = self.modular_rag_service.query(
                    query=query,
                    stock_symbol=stock_symbol,
                    analysis_type="general",
                    session=session
                )
                logger.info(f"RAG query response: sources={len(response.get('sources', []))}, answer_length={len(response.get('answer', ''))}")

                if response.get("sources"):
                    # Format context from sources
                    context_parts = ["相關背景資料："]
                    for i, source in enumerate(response["sources"], 1):
                        text = source.get("preview", "")
                        provider = source.get("provider", "unknown")
                        doc_type = source.get("type", "unknown")
                        context_parts.append(f"\n{i}. [{provider}/{doc_type}] {text}")

                    return "\n".join(context_parts), response.get("sources", [])

            except Exception as e:
                logger.warning(f"Error retrieving modular RAG context: {e}")

        return "", []

    async def analyze_stock(self, request: AnalysisRequest,
                           session: Optional['DataProviderSession'] = None) -> Dict[str, Any]:
        """
        Analyze a stock based on the request.

        Supports two execution modes:
        1. RAG-only mode (default): Single-shot RAG + LLM (fast, predictable)
        2. Semantic Kernel mode: Multi-step agent with planning and tool calling

        Args:
            request: Analysis request with query and stock symbol
            session: Optional DataProviderSession for request-scoped caching

        Returns:
            Analysis result dictionary
        """
        try:
            if not self.is_initialized:
                return {
                    "error": "Agent not initialized",
                    "status": "failed"
                }

            logger.info(f"Processing analysis request for {request.stock_symbol} (SK mode: {self.use_semantic_kernel})")

            # Route to appropriate execution mode
            if self.use_semantic_kernel and self.kernel:
                return await self._analyze_with_semantic_kernel(request, session)
            else:
                return await self._analyze_with_rag_only(request, session)

        except Exception as e:
            logger.error(f"Error in stock analysis: {type(e).__name__}")
            return {
                "error": str(e),
                "status": "failed",
                "stock_symbol": request.stock_symbol
            }

    async def _analyze_with_rag_only(self, request: AnalysisRequest,
                                      session: Optional['DataProviderSession'] = None) -> Dict[str, Any]:
        """
        Original RAG-only analysis mode (fast, single-shot).

        This is the default mode - fetches all RAG context upfront and
        does a single LLM call with comprehensive prompt.
        """
        # Get context from RAG system
        rag_context, rag_sources = self._get_rag_context(request.user_query, request.stock_symbol, session=session)

        # Get system prompt from prompt_templates
        system_prompt = get_system_prompt("gemini")

        # Build user prompt
        user_prompt = self._build_user_prompt(request, rag_context)

        # Generate response with Gemini
        full_prompt = f"{system_prompt}\n\n{user_prompt}"
        response = self.model.generate_content(full_prompt)

        analysis_result = response.text if response.text else "無法生成分析結果"

        logger.info("Analysis completed successfully (RAG-only mode)")

        return {
            "analysis": analysis_result,
            "status": "success",
            "stock_symbol": request.stock_symbol,
            "query": request.user_query,
            "ai_provider": "gemini",
            "execution_mode": "rag_only",
            "has_rag_context": bool(rag_context),
            "rag_sources": rag_sources
        }

    async def _analyze_with_semantic_kernel(self, request, session=None):
        """
        Complete Semantic Kernel agent with iterative reasoning (ReAct framework).
    
        The agent performs multi-step analysis:
        1. Thinks about what information it needs
        2. Calls tools to gather data
        3. Observes and analyzes tool results
        4. Repeats until it has sufficient information
        5. Provides final recommendation
    
        Uses ReAct (Reasoning + Acting) framework for transparent agent behavior.
        """
        logger.info("=== Starting Semantic Kernel Iterative Agent (ReAct Framework) ===")
    
        try:
            from .sk_agent_complete import AgentTrace
    
            # Initialize agent trace for debugging and transparency
            agent_trace = AgentTrace()
            agent_trace.start_time = datetime.now().isoformat()
    
            # Import necessary SK components
            from semantic_kernel.contents.chat_history import ChatHistory
            from semantic_kernel.connectors.ai.function_choice_behavior import FunctionChoiceBehavior
    
            # Create chat history with ReAct framework
            chat_history = ChatHistory()
    
            # Add system message with agent instructions
            system_prompt = self._build_agent_system_prompt()
            chat_history.add_system_message(system_prompt)
    
            # Add initial user message with ReAct structure
            user_message = self._build_react_user_prompt(request)
            chat_history.add_user_message(user_message)
    
            # Configure execution settings
            execution_settings = self.kernel.get_prompt_execution_settings_from_service_id("gemini")
            execution_settings.function_choice_behavior = FunctionChoiceBehavior.Auto()
            execution_settings.max_output_tokens = self.config.AI_MODEL_MAX_TOKENS if self.config else 2000
            execution_settings.temperature = self.config.AI_MODEL_TEMPERATURE if self.config else 0.3
    
            # Get chat completion service
            chat_service = self.kernel.get_service("gemini")
    
            # Iterative agent loop (ReAct)
            max_iterations = self.config.AGENT_MAX_ITERATIONS if self.config else 5
            final_answer = None
    
            logger.info(f"Starting agent loop: max {max_iterations} iterations")
    
            for iteration in range(max_iterations):
                iteration_start = datetime.now()
                iteration_num = iteration + 1
    
                logger.info(f"--- Agent Iteration {iteration_num}/{max_iterations} ---")
    
                try:
                    # Agent reasoning step - invoke the LLM
                    response = await chat_service.get_chat_message_contents(
                        chat_history=chat_history,
                        settings=execution_settings,
                        kernel=self.kernel
                    )
    
                    if not response or len(response) == 0:
                        logger.warning(f"No response in iteration {iteration_num}, stopping")
                        agent_trace.reasoning_steps.append(f"Iteration {iteration_num}: No response from LLM")
                        break
    
                    last_message = response[-1]
    
                    # Log iteration
                    iteration_data = {
                        "iteration": iteration_num,
                        "timestamp": iteration_start.isoformat(),
                        "duration_ms": (datetime.now() - iteration_start).total_seconds() * 1000,
                        "message_content_preview": str(last_message.content)[:150] if last_message.content else "",
                    }
    
                    # Extract reasoning if agent provided "Thought:"
                    if last_message.content and "Thought:" in last_message.content:
                        thought_text = last_message.content.split("Thought:")[1].split("\n")[0].strip()
                        agent_trace.reasoning_steps.append(f"[Iter {iteration_num}] {thought_text}")
                        logger.info(f"Agent Thought: {thought_text}")
    
                    # Check for function calls in response
                    function_calls = []
    
                    # SK function call detection (check items in response for function calls)
                    for msg_item in response:
                        if hasattr(msg_item, 'items'):
                            for item in msg_item.items:
                                if hasattr(item, 'function_call') and item.function_call:
                                    function_calls.append(item.function_call)
    
                    if function_calls:
                        # Agent wants to call tool(s)
                        iteration_data["function_calls_count"] = len(function_calls)
                        iteration_data["tools_called"] = []
    
                        for func_call in function_calls:
                            tool_name = func_call.name
                            tool_args_raw = func_call.arguments
    
                            # Parse arguments (may be string or dict)
                            if isinstance(tool_args_raw, str):
                                import json
                                try:
                                    tool_args = json.loads(tool_args_raw)
                                except Exception:
                                    tool_args = {"stock_symbol": request.stock_symbol}
                            else:
                                tool_args = tool_args_raw or {}
    
                            logger.info(f"Agent calling tool: {tool_name} with args: {tool_args}")
    
                            # Execute the tool
                            tool_result = await self._execute_agent_tool(
                                tool_name,
                                tool_args,
                                session,
                                agent_trace
                            )

                            # Log full tool result for debugging
                            logger.info(f"Tool {tool_name} returned: {str(tool_result)[:500]}...")

                            iteration_data["tools_called"].append({
                                "name": tool_name,
                                "args": tool_args,
                                "result_preview": str(tool_result)[:100]
                            })
    
                            # Add tool result to chat history for agent to see
                            tool_result_str = str(tool_result) if not isinstance(tool_result, str) else tool_result
                            chat_history.add_function_message(
                                name=tool_name,
                                content=tool_result_str
                            )
    
                            agent_trace.reasoning_steps.append(
                                f"[Iter {iteration_num}] Action: {tool_name}({list(tool_args.keys())})"
                            )
                            agent_trace.reasoning_steps.append(
                                f"[Iter {iteration_num}] Observation: {tool_result_str[:80]}..."
                            )
    
                    else:
                        # No function calls - agent provided final answer
                        final_answer = last_message.content
                        iteration_data["final_answer"] = True
                        agent_trace.iterations.append(iteration_data)
    
                        logger.info(f"✓ Agent provided final answer after {iteration_num} iterations")
                        agent_trace.reasoning_steps.append(
                            f"[Iter {iteration_num}] Final Answer provided (no more tool calls)"
                        )
                        break
    
                    agent_trace.iterations.append(iteration_data)
    
                except Exception as iter_error:
                    logger.error(f"Error in iteration {iteration_num}: {iter_error}", exc_info=True)
                    iteration_data["error"] = str(iter_error)
                    agent_trace.iterations.append(iteration_data)
                    agent_trace.reasoning_steps.append(f"[Iter {iteration_num}] Error: {str(iter_error)}")
                    break
    
            # If no final answer, extract from last message
            if final_answer is None:
                if len(chat_history.messages) > 0:
                    final_answer = chat_history.messages[-1].content
                    logger.info("Extracted final answer from last chat message")
                else:
                    final_answer = "Agent did not provide a final answer within iteration limit"
                    logger.warning("No final answer available")
    
            # Finalize trace
            agent_trace.end_time = datetime.now().isoformat()
    
            logger.info(f"=== Agent Complete: {len(agent_trace.iterations)} iterations, {len(agent_trace.tools_called)} tools called ===")
    
            # Format response with complete trace
            return self._format_agent_response_for_output(
                final_answer,
                request,
                agent_trace
            )
    
        except Exception as e:
            logger.error(f"Critical error in Semantic Kernel agent: {e}", exc_info=True)
            logger.warning("Falling back to RAG-only mode")
            return await self._analyze_with_rag_only(request, session)

    def _build_user_prompt(self, request: AnalysisRequest, rag_context: str) -> str:
        """
        Build the user prompt from request and context using standardized prompt templates.

        Args:
            request: Analysis request
            rag_context: Context from RAG system

        Returns:
            Formatted user prompt
        """
        # Map analysis types to prompt template keys
        # Note: investment_recommendation and price_prediction now both use unified stock_analysis
        analysis_to_template = {
            "stock_analysis": "stock_analysis",
            "investment_recommendation": "stock_analysis",  # Unified prompt
            "price_prediction": "stock_analysis",  # Unified prompt
            "comprehensive": "comprehensive",
            "technical": "technical",
            "fundamental": "fundamental",
            "sentiment": "sentiment"
        }

        template_key = analysis_to_template.get(request.analysis_type, "general")

        # Get the appropriate prompt template
        prompt_template = get_prompt_template(template_key)

        # Format the template with context and query
        if prompt_template and "{context}" in prompt_template and "{query}" in prompt_template:
            # Use the standardized prompt template
            formatted_prompt = prompt_template.format(
                context=rag_context if rag_context else "No additional context available.",
                query=request.user_query
            )
            return formatted_prompt
        else:
            # Fallback to original format if template not found
            parts = []

            if rag_context:
                parts.append(rag_context)
                parts.append("")

            if request.stock_symbol:
                parts.append(f"股票代號：{request.stock_symbol}")
                parts.append("")

            analysis_type_map = {
                "comprehensive": "全面分析",
                "technical": "技術分析",
                "fundamental": "基本面分析",
                "sentiment": "市場情緒分析",
                "investment_recommendation": "投資建議"
            }
            analysis_type_zh = analysis_type_map.get(request.analysis_type, request.analysis_type)
            parts.append(f"分析類型：{analysis_type_zh}")
            parts.append("")

            parts.append(f"問題：{request.user_query}")

            return "\n".join(parts)

    async def get_investment_recommendation(self, stock_symbol: str, user_context: str = "",
                                           session: Optional['DataProviderSession'] = None,
                                           analysis_type: str = "stock_analysis") -> Dict[str, Any]:
        """
        Get unified stock analysis (investment recommendation + price prediction).

        Args:
            stock_symbol: Stock symbol to analyze
            user_context: Additional user context (or full query if provided)
            session: Optional DataProviderSession for request-scoped caching
            analysis_type: Type of analysis (stock_analysis by default, supports legacy types)

        Returns:
            Unified stock analysis dictionary with rating and price predictions
        """
        # If user_context is provided, use it as the full query (it already contains detailed instructions)
        # Otherwise, use a generic query
        if user_context:
            query = user_context
        else:
            # Use optimized query template
            query = get_stock_analysis_query(
                stock_id=stock_symbol,
                stock_name=stock_symbol,  # Placeholder - ideally get actual name
                current_price="current market price"
            )

        request = AnalysisRequest(
            user_query=query,
            stock_symbol=stock_symbol,
            analysis_type=analysis_type
        )

        result = await self.analyze_stock(request, session=session)

        # Reformat for investment recommendation
        if result.get("status") == "success":
            return {
                "recommendation": result.get("analysis", ""),
                "status": "success",
                "stock_symbol": stock_symbol,
                "ai_provider": "gemini",
                "rag_sources": result.get("rag_sources", [])  # Pass through RAG sources
            }
        else:
            return result

    async def compare_stocks(self, stock_symbols: list) -> Dict[str, Any]:
        """
        Compare multiple stocks.

        Args:
            stock_symbols: List of stock symbols to compare

        Returns:
            Comparison result dictionary
        """
        # Use optimized query template for better ChromaDB retrieval
        # Extract stock names if available (would need to be passed in for full optimization)
        stock_names = [symbol for symbol in stock_symbols]  # Placeholder - ideally get actual names
        query = get_comparison_query(stock_symbols, stock_names)

        request = AnalysisRequest(
            user_query=query,
            stock_symbol=stock_symbols[0] if stock_symbols else None,
            analysis_type="comprehensive"
        )

        result = await self.analyze_stock(request)

        if result.get("status") == "success":
            return {
                "comparison": result.get("analysis", ""),
                "status": "success",
                "stocks": stock_symbols,
                "ai_provider": "gemini"
            }
        else:
            return result

    async def answer_stock_question(self, question: str) -> Dict[str, Any]:
        """
        Answer a general stock market question.

        Args:
            question: User's question

        Returns:
            Answer dictionary
        """
        request = AnalysisRequest(
            user_query=question,
            analysis_type="comprehensive"
        )

        result = await self.analyze_stock(request)

        if result.get("status") == "success":
            return {
                "answer": result.get("analysis", ""),
                "status": "success",
                "question": question,
                "ai_provider": "gemini"
            }
        else:
            return result

    def get_available_capabilities(self) -> Dict[str, Any]:
        """
        Get agent capabilities.

        Returns:
            Capabilities dictionary
        """
        return {
            "stock_analysis": True,
            "investment_recommendations": True,
            "stock_comparison": True,
            "question_answering": True,
            "modular_rag_enabled": self.modular_rag_service is not None,
            "ai_provider": "gemini",
            "model": self.model_name
        }

    async def get_system_status(self) -> Dict[str, Any]:
        """
        Get system status.

        Returns:
            System status dictionary
        """
        return {
            "agent_initialized": self.is_initialized,
            "ai_provider": "gemini",
            "model": self.model_name,
            "modular_rag_available": self.modular_rag_service is not None,
            "semantic_kernel_enabled": self.use_semantic_kernel,
            "capabilities": self.get_available_capabilities()
        }


# ============================================================================
# SEMANTIC KERNEL PLUGINS
# ============================================================================
