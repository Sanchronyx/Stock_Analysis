"""
Strategic Planner for Agent Analysis
===================================

Provides higher-level planning for complex stock analysis tasks.
While SK has built-in planners, this is a custom strategic planner
optimized for stock analysis workflows.
"""

import logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class AnalysisStrategy(Enum):
    """Analysis strategy types."""
    QUICK_CHECK = "quick_check"  # Price + basic momentum
    TECHNICAL_FOCUS = "technical_focus"  # Deep technical analysis
    FUNDAMENTAL_FOCUS = "fundamental_focus"  # Deep fundamental analysis
    COMPREHENSIVE = "comprehensive"  # All data sources
    COMPARATIVE = "comparative"  # Compare multiple stocks
    SENTIMENT_FOCUS = "sentiment_focus"  # Institutional + news


@dataclass
class AnalysisPlan:
    """A strategic plan for stock analysis."""
    strategy: AnalysisStrategy
    steps: List[Dict[str, Any]] = field(default_factory=list)
    estimated_tools: int = 0
    estimated_duration_sec: float = 0.0
    rationale: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "strategy": self.strategy.value,
            "steps": self.steps,
            "estimated_tools": self.estimated_tools,
            "estimated_duration_sec": self.estimated_duration_sec,
            "rationale": self.rationale
        }


class StrategicPlanner:
    """
    Creates strategic plans for stock analysis based on query analysis.

    This is NOT the SK planner - it's a custom strategic layer that decides:
    - Which analysis strategy to use
    - What order to execute tools
    - What depth of analysis is needed
    """

    def __init__(self):
        """Initialize strategic planner."""
        self.strategy_templates = self._load_strategy_templates()

    def _load_strategy_templates(self) -> Dict[AnalysisStrategy, List[str]]:
        """Load predefined strategy templates."""
        return {
            AnalysisStrategy.QUICK_CHECK: [
                "get_realtime_price",
                "get_technical_indicators"
            ],
            AnalysisStrategy.TECHNICAL_FOCUS: [
                "get_realtime_price",
                "get_technical_indicators",
                "get_institutional_flows"
            ],
            AnalysisStrategy.FUNDAMENTAL_FOCUS: [
                "get_realtime_price",
                "get_fundamental_data",
                "get_institutional_flows"
            ],
            AnalysisStrategy.COMPREHENSIVE: [
                "get_realtime_price",
                "get_technical_indicators",
                "get_fundamental_data",
                "get_institutional_flows"
            ],
            AnalysisStrategy.SENTIMENT_FOCUS: [
                "get_realtime_price",
                "get_institutional_flows"
            ]
        }

    def create_plan(
        self,
        query: str,
        stock_symbol: str,
        analysis_type: str = "general"
    ) -> AnalysisPlan:
        """
        Create a strategic analysis plan based on query.

        Args:
            query: User query
            stock_symbol: Stock to analyze
            analysis_type: Type of analysis requested

        Returns:
            AnalysisPlan with recommended steps
        """
        # Analyze query to determine strategy
        strategy = self._determine_strategy(query, analysis_type)

        # Get template steps
        tool_sequence = self.strategy_templates.get(strategy, [])

        # Build detailed steps
        steps = []
        for i, tool_name in enumerate(tool_sequence, 1):
            step = {
                "step_number": i,
                "action": "call_tool",
                "tool_name": tool_name,
                "arguments": {"stock_symbol": stock_symbol},
                "purpose": self._get_tool_purpose(tool_name),
                "required": i == 1  # First step is always required
            }
            steps.append(step)

        # Estimate metrics
        estimated_tools = len(steps)
        estimated_duration = estimated_tools * 2.0  # ~2 sec per tool

        # Create plan
        plan = AnalysisPlan(
            strategy=strategy,
            steps=steps,
            estimated_tools=estimated_tools,
            estimated_duration_sec=estimated_duration,
            rationale=self._get_strategy_rationale(strategy, query)
        )

        logger.info(f"Created {strategy.value} plan with {estimated_tools} steps for {stock_symbol}")

        return plan

    def _determine_strategy(self, query: str, analysis_type: str) -> AnalysisStrategy:
        """
        Determine analysis strategy based on query and type.

        Args:
            query: User query
            analysis_type: Analysis type

        Returns:
            AnalysisStrategy
        """
        query_lower = query.lower()

        # Check for explicit strategy keywords
        if any(word in query_lower for word in ["quick", "fast", "brief"]):
            return AnalysisStrategy.QUICK_CHECK

        if any(word in query_lower for word in ["technical", "chart", "momentum", "rsi", "macd"]):
            return AnalysisStrategy.TECHNICAL_FOCUS

        if any(word in query_lower for word in ["fundamental", "valuation", "pe ratio", "p/e", "revenue", "earnings"]):
            return AnalysisStrategy.FUNDAMENTAL_FOCUS

        if any(word in query_lower for word in ["institution", "foreign", "smart money", "sentiment"]):
            return AnalysisStrategy.SENTIMENT_FOCUS

        if any(word in query_lower for word in ["compare", "vs", "versus", "rank"]):
            return AnalysisStrategy.COMPARATIVE

        # Check analysis type
        if analysis_type == "technical":
            return AnalysisStrategy.TECHNICAL_FOCUS
        elif analysis_type == "fundamental":
            return AnalysisStrategy.FUNDAMENTAL_FOCUS

        # Default: comprehensive
        return AnalysisStrategy.COMPREHENSIVE

    def _get_tool_purpose(self, tool_name: str) -> str:
        """Get purpose description for a tool."""
        purposes = {
            "get_realtime_price": "Establish current market price and intraday momentum",
            "get_technical_indicators": "Analyze technical momentum, trend strength, and entry/exit signals",
            "get_fundamental_data": "Assess valuation, financial health, and growth prospects",
            "get_institutional_flows": "Gauge smart money sentiment and institutional positioning"
        }
        return purposes.get(tool_name, "Gather relevant stock data")

    def _get_strategy_rationale(self, strategy: AnalysisStrategy, query: str) -> str:
        """Get rationale for chosen strategy."""
        rationales = {
            AnalysisStrategy.QUICK_CHECK: "User requested quick analysis - focusing on price and basic momentum",
            AnalysisStrategy.TECHNICAL_FOCUS: "Query emphasizes technical analysis - prioritizing chart patterns and indicators",
            AnalysisStrategy.FUNDAMENTAL_FOCUS: "Query emphasizes fundamentals - prioritizing valuation and financial metrics",
            AnalysisStrategy.COMPREHENSIVE: "Performing comprehensive analysis across all dimensions",
            AnalysisStrategy.SENTIMENT_FOCUS: "Query emphasizes sentiment - focusing on institutional activity",
            AnalysisStrategy.COMPARATIVE: "Comparative analysis requested - gathering data for multi-stock comparison"
        }

        base_rationale = rationales.get(strategy, "Standard analysis approach")

        return f"{base_rationale}. Query: '{query[:50]}...'"

    def adapt_plan_based_on_results(
        self,
        plan: AnalysisPlan,
        completed_steps: List[str],
        results: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Adapt plan based on intermediate results (dynamic replanning).

        Args:
            plan: Current plan
            completed_steps: Steps already completed
            results: Results from completed steps

        Returns:
            List of remaining/additional steps
        """
        remaining_steps = [
            step for step in plan.steps
            if step["tool_name"] not in completed_steps
        ]

        # Check if we should add more steps based on results
        additional_steps = []

        # Example: If price showed strong movement, add technical analysis
        if "get_realtime_price" in completed_steps:
            price_result = results.get("get_realtime_price", {})
            if self._is_significant_movement(price_result):
                if not any(s["tool_name"] == "get_technical_indicators" for s in plan.steps):
                    additional_steps.append({
                        "step_number": len(plan.steps) + 1,
                        "action": "call_tool",
                        "tool_name": "get_technical_indicators",
                        "arguments": {},
                        "purpose": "Analyze cause of significant price movement",
                        "required": False,
                        "reason": "Added due to significant intraday price movement"
                    })

        return remaining_steps + additional_steps

    def _is_significant_movement(self, price_result: Dict[str, Any]) -> bool:
        """Check if price shows significant movement."""
        # Simple heuristic - check if data suggests large movement
        data_str = str(price_result.get("data", ""))

        # Look for percentage changes > 3%
        if any(indicator in data_str for indicator in ["+3%", "+4%", "+5%", "-3%", "-4%", "-5%"]):
            return True

        return False


# Singleton instance
_global_planner: Optional[StrategicPlanner] = None


def get_strategic_planner() -> StrategicPlanner:
    """Get or create global strategic planner instance."""
    global _global_planner

    if _global_planner is None:
        _global_planner = StrategicPlanner()

    return _global_planner


# Export
__all__ = [
    'StrategicPlanner',
    'AnalysisPlan',
    'AnalysisStrategy',
    'get_strategic_planner'
]
