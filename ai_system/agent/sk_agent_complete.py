"""
Complete Semantic Kernel Agent Implementation
=============================================

This module contains the full agentic implementation with:
- Iterative ReAct framework
- Tool call logging and tracing
- Session management
- Conversation memory
- Performance metrics
- Self-reflection capabilities

This should be integrated into gemini_stock_agent.py to replace the basic SK implementation.
"""

import logging
import json
from typing import TYPE_CHECKING, Dict, Any, Optional, List

if TYPE_CHECKING:
    from ..rag.data_provider_session import DataProviderSession
from datetime import datetime
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class AgentTrace:
    """Complete trace of agent execution for debugging and analysis."""
    iterations: List[Dict[str, Any]] = field(default_factory=list)
    tools_called: List[Dict[str, Any]] = field(default_factory=list)
    reasoning_steps: List[str] = field(default_factory=list)
    total_tokens: int = 0
    start_time: str = ""
    end_time: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "iterations": self.iterations,
            "tools_called": self.tools_called,
            "reasoning_steps": self.reasoning_steps,
            "total_tokens": self.total_tokens,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "total_iterations": len(self.iterations),
            "tools_called_count": len(self.tools_called),
            "avg_iteration_time_ms": self._calculate_avg_iteration_time()
        }

    def _calculate_avg_iteration_time(self) -> float:
        """Calculate average iteration time in milliseconds."""
        if not self.iterations:
            return 0.0
        durations = [it.get("duration_ms", 0) for it in self.iterations]
        return sum(durations) / len(durations) if durations else 0.0


class CompleteSKAgentMixin:
    """
    Mixin class containing complete agent functionality.

    Add this to GeminiStockAgent to enable full agent capabilities.
    """

    def _build_agent_system_prompt(self) -> str:
        """
        Build system prompt for agentic behavior with ReAct framework.

        Returns:
            System prompt string
        """
        from ..rag.prompts.prompt_templates import get_system_prompt

        base_prompt = get_system_prompt("gemini")

        agent_instructions = """

## AGENT EXECUTION FRAMEWORK (ReAct)

You are an autonomous stock analysis agent. Use the ReAct (Reasoning + Acting) framework:

**Thought:** Analyze what information you need next
**Action:** Call a tool to gather specific data
**Observation:** Review the tool's response
**... (repeat until you have enough information)**
**Thought:** I now have sufficient data to make a recommendation
**Final Answer:** Provide complete JSON recommendation

### Available Tools:
1. **get_complete_stock_data(stock_symbol)** - Get ALL data (prices, technicals, fundamentals, institutional, ML, news, market context) in one call
2. **get_price_data(stock_symbol)** - Get real-time and historical prices
3. **get_technical_analysis(stock_symbol)** - Get ALL technical indicators (RSI, MACD, MA, Bollinger, KD, Volume)
4. **get_fundamental_analysis(stock_symbol)** - Get complete financial metrics and statements
5. **get_institutional_trading(stock_symbol)** - Get Foreign/Trust/Dealer trading activity
6. **get_ml_predictions(stock_symbol)** - Get ML model predictions and signals
7. **get_news_and_sentiment(stock_symbol)** - Get news articles and sentiment analysis
8. **get_market_context(stock_symbol)** - Get market indices, breadth, margin/short data

### Tool Usage Strategy:
IMPORTANT: You MUST call tools to get data. Do NOT provide analysis without calling tools first.

Option A (Comprehensive - Recommended):
- Call get_complete_stock_data() to get ALL data at once
- This returns everything: prices, technicals, fundamentals, institutional, ML, news, market context

Option B (Selective):
- Start with get_price_data() to get current market price
- Call get_technical_analysis() for momentum and trend analysis
- Call get_fundamental_analysis() for valuation metrics
- Call get_institutional_trading() for smart money flows
- Call get_ml_predictions() for AI predictions
- Call get_news_and_sentiment() for market sentiment
- Call get_market_context() for overall market conditions

Always call at least ONE tool before providing your final recommendation.

### Important Rules:
1. ALWAYS start by stating your Thought
2. Call tools ONE AT A TIME (not all at once)
3. After each tool call, observe the results before deciding next step
4. Make strategic decisions about which tools to call based on the query
5. Provide Final Answer ONLY when you have sufficient data
6. Final Answer MUST be in the required JSON format

### Example Flow:
Thought: I need to analyze stock 2330. Let me start by getting the current price.
Action: get_realtime_price("2330")
Observation: Current price is NT$520, up 2.5% today
Thought: Good momentum. Now let me check technical indicators.
Action: get_technical_indicators("2330")
Observation: RSI is 65 (bullish), MACD positive crossover
Thought: Technicals are bullish. Let me check institutional activity.
Action: get_institutional_flows("2330")
...
Thought: I have enough data (price, technicals, institutional). I can now provide recommendation.
Final Answer: {JSON output}

Begin using this framework now.
"""

        return base_prompt + agent_instructions

    def _build_react_user_prompt(self, request) -> str:
        """
        Build user prompt formatted for ReAct framework.

        Args:
            request: AnalysisRequest with stock symbol and query

        Returns:
            ReAct-formatted user prompt
        """
        return f"""**ANALYSIS TASK**

Stock Symbol: {request.stock_symbol}
User Query: {request.user_query}

**YOUR OBJECTIVE:**
Provide a comprehensive investment analysis with BUY/HOLD/WAIT/SELL recommendation in JSON format.

**REQUIRED OUTPUT FORMAT:**
{{
  "rating": "BUY|HOLD|WAIT|SELL - [Conviction: Strong/Medium/Weak]",
  "reasons": [
    "Reason 1 with specific data",
    "Reason 2 with metrics",
    "Reason 3 with evidence",
    "Reason 4 (if applicable)",
    "Reason 5 (if applicable)"
  ],
  "prices": {{
    "current_price": "NT$XXX.XX",
    "predicted_price": "NT$YYY.YY"
  }},
  "time_horizon": "Short-term|Medium-term|Long-term",
  "position_size": "Recommended allocation",
  "risk_level": "Low|Medium|High"
}}

**START YOUR ANALYSIS USING ReAct FRAMEWORK**

Thought: """

    async def _execute_agent_tool(
        self,
        tool_name: str,
        tool_args: Dict[str, Any],
        session: Optional['DataProviderSession'],
        agent_trace: AgentTrace
    ) -> Dict[str, Any]:
        """
        Execute an agent tool call and log the execution.

        Args:
            tool_name: Name of the tool function
            tool_args: Arguments for the tool
            session: Optional session for caching
            agent_trace: Trace object for logging

        Returns:
            Tool execution result
        """
        tool_start = datetime.now()

        try:
            # Get the tool plugin
            plugin = self.kernel.get_plugin("stock_data")

            # Get the specific function
            if not hasattr(plugin, tool_name):
                error_msg = f"Tool '{tool_name}' not found"
                logger.error(error_msg)
                return {"error": error_msg}

            tool_function = getattr(plugin, tool_name)

            # Add session to args if the tool supports it
            if session:
                tool_args["session"] = session

            # Execute the tool
            logger.info(f"Executing tool: {tool_name} with args: {tool_args}")
            result = tool_function(**tool_args)

            # Parse result if it's a JSON string
            if isinstance(result, str):
                try:
                    result = json.loads(result)
                except json.JSONDecodeError:
                    result = {"raw_response": result}

            # Log tool execution
            tool_execution = {
                "tool_name": tool_name,
                "arguments": tool_args,
                "result_preview": str(result)[:200],
                "success": "error" not in result,
                "duration_ms": (datetime.now() - tool_start).total_seconds() * 1000,
                "timestamp": tool_start.isoformat()
            }

            agent_trace.tools_called.append(tool_execution)

            logger.info(f"Tool '{tool_name}' executed successfully in {tool_execution['duration_ms']:.2f}ms")

            return result

        except Exception as e:
            logger.error(f"Error executing tool '{tool_name}': {e}", exc_info=True)

            error_result = {
                "error": str(e),
                "tool_name": tool_name,
                "failed": True
            }

            agent_trace.tools_called.append({
                "tool_name": tool_name,
                "arguments": tool_args,
                "error": str(e),
                "success": False,
                "duration_ms": (datetime.now() - tool_start).total_seconds() * 1000
            })

            return error_result

    def _extract_rag_sources_from_trace(self, agent_trace: AgentTrace) -> List[Dict[str, Any]]:
        """
        Extract RAG sources from agent trace for compatibility with existing code.

        Args:
            agent_trace: Complete agent trace

        Returns:
            List of source dictionaries
        """
        sources = []

        for tool_call in agent_trace.tools_called:
            if tool_call.get("success"):
                sources.append({
                    "provider": "semantic_kernel_tool",
                    "type": tool_call.get("tool_name", "unknown"),
                    "preview": tool_call.get("result_preview", ""),
                    "timestamp": tool_call.get("timestamp", ""),
                    "tool_args": tool_call.get("arguments", {})
                })

        return sources

    def _should_agent_continue(
        self,
        iteration: int,
        max_iterations: int,
        last_message: Any,
        agent_trace: AgentTrace
    ) -> bool:
        """
        Determine if agent should continue iterating.

        Args:
            iteration: Current iteration number
            max_iterations: Maximum allowed iterations
            last_message: Last message from agent
            agent_trace: Current trace

        Returns:
            True if agent should continue, False otherwise
        """
        # Stop if max iterations reached
        if iteration >= max_iterations:
            logger.warning(f"Max iterations ({max_iterations}) reached")
            agent_trace.reasoning_steps.append(f"Stopped: Max iterations ({max_iterations}) reached")
            return False

        # Stop if agent provided final answer (no function calls)
        if hasattr(last_message, 'function_call') and last_message.function_call is None:
            logger.info("Agent provided final answer (no more function calls)")
            agent_trace.reasoning_steps.append("Agent decided to provide final answer")
            return False

        # Stop if we have tool results and agent hasn't called tools in last 2 iterations
        if len(agent_trace.tools_called) > 0 and iteration > 2:
            recent_iterations = agent_trace.iterations[-2:]
            if all(not it.get("tool_called") for it in recent_iterations):
                logger.info("Agent stopped calling tools, likely has enough data")
                agent_trace.reasoning_steps.append("Agent has sufficient data")
                return False

        return True

    def _format_agent_response_for_output(
        self,
        final_answer: str,
        request,
        agent_trace: AgentTrace
    ) -> Dict[str, Any]:
        """
        Format agent response with complete trace and metrics.

        Args:
            final_answer: Agent's final answer
            request: Original request
            agent_trace: Complete execution trace

        Returns:
            Formatted response dictionary
        """
        # Calculate performance metrics
        if agent_trace.start_time and agent_trace.end_time:
            start_dt = datetime.fromisoformat(agent_trace.start_time)
            end_dt = datetime.fromisoformat(agent_trace.end_time)
            total_duration_ms = (end_dt - start_dt).total_seconds() * 1000
        else:
            total_duration_ms = 0

        return {
            "analysis": final_answer,
            "status": "success",
            "stock_symbol": request.stock_symbol,
            "query": request.user_query,
            "ai_provider": "gemini_sk_react",
            "execution_mode": "semantic_kernel_iterative",

            # Agent trace and metrics
            "agent_trace": agent_trace.to_dict(),
            "agent_steps": len(agent_trace.iterations),
            "tools_called": agent_trace.tools_called,
            "tools_called_count": len(agent_trace.tools_called),
            "total_duration_ms": total_duration_ms,

            # Reasoning transparency
            "reasoning_steps": agent_trace.reasoning_steps,

            # RAG compatibility
            "has_rag_context": len(agent_trace.tools_called) > 0,
            "rag_sources": self._extract_rag_sources_from_trace(agent_trace),

            # Performance insights
            "performance": {
                "total_iterations": len(agent_trace.iterations),
                "successful_tool_calls": len([t for t in agent_trace.tools_called if t.get("success")]),
                "failed_tool_calls": len([t for t in agent_trace.tools_called if not t.get("success")]),
                "avg_iteration_time_ms": agent_trace._calculate_avg_iteration_time(),
                "total_duration_ms": total_duration_ms
            }
        }


# Export for easy import
__all__ = ['CompleteSKAgentMixin', 'AgentTrace']
