"""
Agent Reasoning Trace Visualization
==================================

Provides human-readable visualization of agent execution traces.
Converts AgentTrace into formatted text, HTML, or markdown for debugging and analysis.
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class TraceVisualizer:
    """
    Visualizes agent execution traces in various formats.

    Supports:
    - Plain text (console-friendly)
    - Markdown (documentation-friendly)
    - HTML (web-friendly)
    - JSON (API-friendly)
    """

    @staticmethod
    def to_text(agent_trace: Dict[str, Any], verbose: bool = False) -> str:
        """
        Convert agent trace to plain text format.

        Args:
            agent_trace: Agent trace dictionary
            verbose: Include full details

        Returns:
            Formatted text string
        """
        lines = []

        # Header
        lines.append("=" * 70)
        lines.append("AGENT EXECUTION TRACE")
        lines.append("=" * 70)
        lines.append("")

        # Summary
        lines.append("SUMMARY:")
        lines.append(f"  Total Iterations: {agent_trace.get('total_iterations', 0)}")
        lines.append(f"  Tools Called: {agent_trace.get('tools_called_count', 0)}")
        lines.append(f"  Start Time: {agent_trace.get('start_time', 'N/A')}")
        lines.append(f"  End Time: {agent_trace.get('end_time', 'N/A')}")

        if 'total_duration_ms' in agent_trace:
            duration_s = agent_trace['total_duration_ms'] / 1000
            lines.append(f"  Total Duration: {duration_s:.2f}s")

        lines.append("")

        # Reasoning Steps
        if agent_trace.get('reasoning_steps'):
            lines.append("AGENT REASONING:")
            lines.append("-" * 70)
            for step in agent_trace['reasoning_steps']:
                lines.append(f"  {step}")
            lines.append("")

        # Tool Calls
        if agent_trace.get('tools_called'):
            lines.append("TOOLS EXECUTED:")
            lines.append("-" * 70)
            for i, tool in enumerate(agent_trace['tools_called'], 1):
                lines.append(f"  [{i}] {tool.get('tool_name', 'Unknown')}")
                lines.append(f"      Args: {tool.get('arguments', {})}")
                lines.append(f"      Success: {tool.get('success', False)}")
                lines.append(f"      Duration: {tool.get('duration_ms', 0):.2f}ms")

                if verbose and tool.get('result_preview'):
                    lines.append(f"      Result: {tool['result_preview'][:100]}...")

                lines.append("")

        # Iterations (verbose only)
        if verbose and agent_trace.get('iterations'):
            lines.append("ITERATION DETAILS:")
            lines.append("-" * 70)
            for iteration in agent_trace['iterations']:
                lines.append(f"  Iteration {iteration.get('iteration', '?')}:")
                lines.append(f"    Duration: {iteration.get('duration_ms', 0):.2f}ms")

                if iteration.get('tool_called'):
                    lines.append(f"    Tool Called: {iteration['tool_called']}")

                if iteration.get('final_answer'):
                    lines.append(f"    Final Answer: YES")

                lines.append("")

        lines.append("=" * 70)

        return "\n".join(lines)

    @staticmethod
    def to_markdown(agent_trace: Dict[str, Any]) -> str:
        """
        Convert agent trace to Markdown format.

        Args:
            agent_trace: Agent trace dictionary

        Returns:
            Markdown string
        """
        lines = []

        # Header
        lines.append("# Agent Execution Trace\n")

        # Summary Table
        lines.append("## Summary\n")
        lines.append("| Metric | Value |")
        lines.append("|--------|-------|")
        lines.append(f"| Total Iterations | {agent_trace.get('total_iterations', 0)} |")
        lines.append(f"| Tools Called | {agent_trace.get('tools_called_count', 0)} |")
        lines.append(f"| Start Time | {agent_trace.get('start_time', 'N/A')} |")
        lines.append(f"| End Time | {agent_trace.get('end_time', 'N/A')} |")

        if 'total_duration_ms' in agent_trace:
            duration_s = agent_trace['total_duration_ms'] / 1000
            lines.append(f"| Duration | {duration_s:.2f}s |")

        lines.append("\n")

        # Reasoning Flow
        if agent_trace.get('reasoning_steps'):
            lines.append("## Agent Reasoning Flow\n")
            lines.append("```")
            for step in agent_trace['reasoning_steps']:
                lines.append(step)
            lines.append("```\n")

        # Tool Calls
        if agent_trace.get('tools_called'):
            lines.append("## Tools Executed\n")

            for i, tool in enumerate(agent_trace['tools_called'], 1):
                lines.append(f"### {i}. {tool.get('tool_name', 'Unknown')}\n")
                lines.append(f"- **Arguments:** `{tool.get('arguments', {})}`")
                lines.append(f"- **Success:** {'✅ Yes' if tool.get('success') else '❌ No'}")
                lines.append(f"- **Duration:** {tool.get('duration_ms', 0):.2f}ms")

                if tool.get('result_preview'):
                    lines.append(f"- **Result Preview:**")
                    lines.append(f"  ```")
                    lines.append(f"  {tool['result_preview'][:150]}...")
                    lines.append(f"  ```")

                lines.append("")

        return "\n".join(lines)

    @staticmethod
    def to_html(agent_trace: Dict[str, Any]) -> str:
        """
        Convert agent trace to HTML format.

        Args:
            agent_trace: Agent trace dictionary

        Returns:
            HTML string
        """
        html = []

        # Header
        html.append('<div class="agent-trace">')
        html.append('  <h2>Agent Execution Trace</h2>')

        # Summary
        html.append('  <div class="trace-summary">')
        html.append('    <h3>Summary</h3>')
        html.append('    <table>')
        html.append('      <tr><th>Metric</th><th>Value</th></tr>')
        html.append(f'      <tr><td>Total Iterations</td><td>{agent_trace.get("total_iterations", 0)}</td></tr>')
        html.append(f'      <tr><td>Tools Called</td><td>{agent_trace.get("tools_called_count", 0)}</td></tr>')
        html.append(f'      <tr><td>Start Time</td><td>{agent_trace.get("start_time", "N/A")}</td></tr>')

        if 'total_duration_ms' in agent_trace:
            duration_s = agent_trace['total_duration_ms'] / 1000
            html.append(f'      <tr><td>Duration</td><td>{duration_s:.2f}s</td></tr>')

        html.append('    </table>')
        html.append('  </div>')

        # Reasoning Steps
        if agent_trace.get('reasoning_steps'):
            html.append('  <div class="reasoning-steps">')
            html.append('    <h3>Agent Reasoning</h3>')
            html.append('    <ol>')
            for step in agent_trace['reasoning_steps']:
                html.append(f'      <li>{step}</li>')
            html.append('    </ol>')
            html.append('  </div>')

        # Tool Calls
        if agent_trace.get('tools_called'):
            html.append('  <div class="tool-calls">')
            html.append('    <h3>Tools Executed</h3>')

            for i, tool in enumerate(agent_trace['tools_called'], 1):
                success_class = 'success' if tool.get('success') else 'failure'

                html.append(f'    <div class="tool-call {success_class}">')
                html.append(f'      <h4>{i}. {tool.get("tool_name", "Unknown")}</h4>')
                html.append(f'      <p><strong>Arguments:</strong> <code>{tool.get("arguments", {})}</code></p>')
                html.append(f'      <p><strong>Duration:</strong> {tool.get("duration_ms", 0):.2f}ms</p>')

                if tool.get('result_preview'):
                    html.append(f'      <p><strong>Result:</strong></p>')
                    html.append(f'      <pre>{tool["result_preview"][:200]}...</pre>')

                html.append('    </div>')

            html.append('  </div>')

        html.append('</div>')

        return '\n'.join(html)

    @staticmethod
    def create_timeline_view(agent_trace: Dict[str, Any]) -> str:
        """
        Create a timeline visualization of agent execution.

        Args:
            agent_trace: Agent trace dictionary

        Returns:
            ASCII timeline string
        """
        lines = []

        lines.append("AGENT EXECUTION TIMELINE")
        lines.append("=" * 70)
        lines.append("")

        if not agent_trace.get('iterations'):
            lines.append("No iteration data available")
            return "\n".join(lines)

        start_time = agent_trace.get('start_time', '')
        start_dt = datetime.fromisoformat(start_time) if start_time else None

        for iteration in agent_trace['iterations']:
            iter_num = iteration.get('iteration', '?')
            duration_ms = iteration.get('duration_ms', 0)
            timestamp = iteration.get('timestamp', '')

            # Calculate time offset from start
            offset_str = ""
            if start_dt and timestamp:
                iter_dt = datetime.fromisoformat(timestamp)
                offset_ms = (iter_dt - start_dt).total_seconds() * 1000
                offset_str = f"+{offset_ms:.0f}ms"

            # Draw timeline entry
            lines.append(f"[{offset_str:>8}] Iteration {iter_num}")

            if iteration.get('tools_called'):
                for tool_call in iteration['tools_called']:
                    lines.append(f"            ├─ 🔧 {tool_call.get('name', 'Unknown')}")

            if iteration.get('final_answer'):
                lines.append(f"            └─ ✓ Final Answer")

            lines.append(f"            Duration: {duration_ms:.2f}ms")
            lines.append("")

        return "\n".join(lines)


def print_trace(agent_trace: Dict[str, Any], format: str = "text", verbose: bool = False):
    """
    Print agent trace to console.

    Args:
        agent_trace: Agent trace dictionary
        format: Output format (text, markdown, timeline)
        verbose: Include verbose details
    """
    visualizer = TraceVisualizer()

    if format == "text":
        output = visualizer.to_text(agent_trace, verbose=verbose)
    elif format == "markdown":
        output = visualizer.to_markdown(agent_trace)
    elif format == "timeline":
        output = visualizer.create_timeline_view(agent_trace)
    else:
        output = visualizer.to_text(agent_trace)

    print(output)


# Export
__all__ = ['TraceVisualizer', 'print_trace']
