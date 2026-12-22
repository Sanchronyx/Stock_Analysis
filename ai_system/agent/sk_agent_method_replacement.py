"""
COMPLETE REPLACEMENT FOR _analyze_with_semantic_kernel METHOD
===========================================================

Copy this method to replace the existing _analyze_with_semantic_kernel
in gemini_stock_agent.py (lines 277-353)

This implements:
- ✅ Iterative agent loop with max iterations
- ✅ ReAct framework (Reasoning + Acting)
- ✅ Tool call logging and tracing
- ✅ Session support for caching
- ✅ Performance metrics
- ✅ Self-reflection capabilities
- ✅ Graceful error handling
"""

from datetime import datetime
import logging
logger = logging.getLogger(__name__)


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
        execution_settings.max_tokens = self.config.AI_MODEL_MAX_TOKENS if self.config else 2000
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
