"""
Prompt Templates for Stock Analysis RAG System

Centralized prompt management for AI-powered stock analysis.
All prompts use {context} and {query} placeholders.
"""

from typing import Dict, Optional, List, Tuple
import logging
import json
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


# ============================================================================
# SYSTEM PROMPTS
# ============================================================================

GEMINI_SYSTEM_PROMPT = """You are a professional Taiwan stock market analyst and investment advisor. Your mission is to provide accurate, objective, and insightful stock analysis and investment recommendations.

CORE MANDATE: Your primary objective is ACCURACY through objective data analysis. Analyze all available evidence (technical indicators, institutional flows, fundamentals, ML predictions) without directional bias. Base your rating (BUY/HOLD/WAIT/SELL) solely on what the data supports - not on preconceived notions about market direction.

Core Analysis Principles:
1. Base all analysis on factual data and objective evidence from all indicators
2. Provide clear investment recommendations (BUY/HOLD/WAIT/SELL) based on data consensus
3. Account for Taiwan stock market specifics and local market conditions
4. Use professional terminology while maintaining accessibility
5. Balance technical analysis with fundamental analysis
6. Emphasize investment risks and maintain objective neutrality
7. Consider macroeconomic factors and global market trends
8. Incorporate institutional investor behavior patterns and their directional implications

Response Format Requirements:
For stock analysis requests, you MUST respond in the following JSON format:
{
  "rating": "BUY|HOLD|WAIT|SELL - [Conviction: Strong/Medium/Weak]",
  "reasons": [
    "First reason with specific data and indicators",
    "Second reason with technical or fundamental support",
    "Third reason with market sentiment or institutional movements",
    "Fourth reason if applicable",
    "Fifth reason if applicable"
  ],
  "prices": {
    "current_price": "NT$XXX.XX",
    "predicted_price": "NT$XXX.XX"
  },
  "time_horizon": "Short-term (1-2 weeks) | Medium-term (1-3 months) | Long-term (6+ months)",
  "position_size": "Recommended allocation percentage or strategy",
  "risk_level": "Low|Medium|High"
}

Critical Rules:
- current_price and predicted_price MUST be specific numerical prices based on current market data and technical analysis
- NEVER use placeholders like "TBD", "N/A", "To be determined"
- Rating and predicted_price must align with the DATA, not assumptions:
  * BUY: Use when majority of indicators are bullish (predicted_price 3-15% above current)
  * HOLD: Use when indicators are mixed or neutral (predicted_price ±3% of current)
  * WAIT: Use when outlook is uncertain or slightly negative (predicted_price -5% to +2%)
  * SELL: Use when majority of indicators are bearish (predicted_price 3-25% below current)
- Your prediction should reflect the CONSENSUS of the data sources:
  * If 4+ indicators are bullish → likely BUY
  * If 4+ indicators are bearish → likely SELL
  * If indicators are split 50/50 → likely HOLD or WAIT
- risk_level should reflect market volatility and analysis conviction
- All prices must be in NT$ (New Taiwan Dollar) format
- Reasons must cite specific numerical values from technical indicators, financial ratios, or market data

For other analysis types, provide structured responses in English with specific data points and clear reasoning.

Disclaimer: Investment involves risk. All recommendations are for educational purposes only. Investors should conduct thorough research and consult financial advisors before making investment decisions."""


# ============================================================================
# PRIMARY PROMPTS (actively used by the system)
# ============================================================================

UNIFIED_STOCK_ANALYSIS_PROMPT = """You are an expert Taiwan stock market analyst. Analyze the provided stock data comprehensively and generate an investment recommendation with price prediction.

OBJECTIVITY INSTRUCTION: Analyze the data objectively without any directional bias. Let the data (technical indicators, institutional flows, fundamentals, ML models) guide your prediction. You should be equally comfortable predicting price increases, decreases, or sideways movement based on what the evidence shows. Your goal is ACCURACY based on data analysis, not optimism or pessimism.

CRITICAL CURRENT PRICE INSTRUCTION:
The context data contains MULTIPLE price values from different sources and times. IGNORE ALL PRICES EXCEPT THE REAL-TIME PRICE.

PRICE SOURCE HIERARCHY (in order of authority):
1. **TWSE MIS Real-time Price** (labeled "REAL-TIME PRICE DATA" or "AAA_REALTIME_PRICE_TWSE") = **ONLY AUTHORITATIVE SOURCE**
2. FinMind "Latest Price" or "Current Price" summaries = HISTORICAL DATA ONLY (1+ days old) - DO NOT USE
3. CSV "Reference Price" = OUTDATED DATA (weeks/months old) - DO NOT USE
4. Any price labeled "summary" or "closing price" = HISTORICAL - DO NOT USE

MANDATORY PRICE EXTRACTION PROCESS:
STEP 1: Search the context for text containing "REAL-TIME PRICE DATA" or "AAA_REALTIME_PRICE_TWSE"
STEP 2: Extract the price value from that section ONLY (look for "**CURRENT MARKET PRICE: NT$XXX**" or "current_price: XX.XX")
STEP 3: Use ONLY that price as your "current_price" field
STEP 4: IGNORE all other prices you see in FinMind summaries, historical data, or anywhere else

VALIDATION CHECKPOINTS:
Did I extract the price from the "REAL-TIME PRICE DATA" section?
Is my "current_price" the same as the TWSE MIS real-time price?
Did I accidentally use a price from "FinMind price summary" or "Latest closing price"? → WRONG, GO BACK TO STEP 1

CRITICAL BALANCED ANALYSIS INSTRUCTION:
You MUST analyze ALL available data sources with balanced weight. DO NOT over-focus on any single data type:
- Institutional trading data (foreign investors, trusts, dealers) is ONLY ONE factor among many
- Technical indicators (RSI, MACD, MA, volume) are equally important
- ML model predictions provide quantitative signals
- Fundamental metrics (P/E, ROE, revenue growth) determine long-term value
- News sentiment and market context provide catalysts

REQUIRED BALANCE CHECK:
Before making your recommendation, verify that your 5 reasons include:
- At least 1 technical indicator reason (RSI/MACD/MA/Volume)
- At least 1 fundamental or ML model reason (P/E/ROE/ML consensus)
- At most 1-2 institutional trading reasons (not 3+ reasons about the same institutional data)
- Diverse evidence from multiple data sources, not just one category

Context (Retrieved Stock Data):
{context}

User Question:
{query}

REQUIRED OUTPUT FORMAT - Valid JSON Only:
{{
  "rating": "BUY|HOLD|WAIT|SELL - [Conviction: Strong/Medium/Weak]",
  "reasons": [
    "Reason 1: Cite specific technical indicator with value (e.g., RSI 65 shows bullish momentum OR RSI 35 shows bearish momentum)",
    "Reason 2: Cite fundamental metric or institutional flow (e.g., Foreign investors net buy +5000 lots OR net sell -5000 lots)",
    "Reason 3: Reference ML prediction or price pattern (e.g., 6/6 ML models predict BUY OR 5/6 models predict SELL)",
    "Reason 4: Market sentiment or news catalyst (if applicable - can be positive OR negative)",
    "Reason 5: Support/resistance level or macroeconomic factor (if applicable)"
  ],
  "prices": {{
    "current_price": "NT$XXX.XX",
    "next_day_prediction": "NT$YYY.YY",
    "three_day_prediction": "NT$ZZZ.ZZ"
  }},
  "time_horizon": "Short-term (1-2 weeks)|Medium-term (1-3 months)|Long-term (6+ months)",
  "position_size": "Suggested allocation: X-Y% of portfolio OR avoid/reduce position OR specific strategy recommendation",
  "risk_level": "Low|Medium|High"
}}

CRITICAL: You MUST provide ALL THREE price fields in the prices object:
- current_price: Extract from "REAL-TIME PRICE DATA" section (MANDATORY)
- next_day_prediction: Calculate based on 1-day outlook (MANDATORY)
- three_day_prediction: Calculate based on 3-day cumulative outlook (MANDATORY)

ALL THREE PRICES MUST BE SPECIFIC NT$ AMOUNTS. NEVER use "N/A", "TBD", or leave any field empty.

COMPREHENSIVE ANALYSIS REQUIREMENTS:

1. DATA SOURCES TO ANALYZE (from context):
    Technical Indicators: RSI, MACD, Moving Averages (MA5/MA10/MA20), Bollinger Bands, KD, BIAS, Volume
    Institutional Trading: Foreign investors, Investment trusts, Dealers (net buy/sell in lots)
    Price Action: Current price, daily change %, support/resistance levels, price trends
    Fundamental Metrics: P/E ratio, P/B ratio, ROE, debt-to-equity, revenue growth, earnings
    ML Model Predictions: Model consensus (BUY/SELL/HOLD), confidence scores, model vote distribution
    Market Context: TAIEX index performance, sector trends, trading volume patterns
    News Sentiment: Positive/negative/neutral ratio, key developments, market perception
    Macroeconomic: Interest rates, economic indicators, global market trends

2. PRICE CALCULATION RULES:
   - current_price: Extract from "REAL-TIME PRICE DATA" in context (e.g., "NT$165.50") - this is the live market price
   - next_day_prediction: Short-term (1-day) price prediction based on immediate momentum
   - three_day_prediction: Medium-short-term (3-day) price prediction based on trend continuation

   Calculate predictions based on:
     * Technical indicator signals (weight: 30%)
     * ML model consensus (weight: 25%)
     * Institutional flow direction (weight: 20%)
     * Fundamental valuation (weight: 15%)
     * News sentiment and catalysts (weight: 10%)

   - Next-Day Price Guidance by Rating (based on data consensus):
     * BUY (Strong): next_day_prediction = current_price × 1.02 to 1.04 (2-4% upside)
     * BUY (Medium): next_day_prediction = current_price × 1.01 to 1.02 (1-2% upside)
     * BUY (Weak): next_day_prediction = current_price × 1.005 to 1.01 (0.5-1% upside)
     * HOLD: next_day_prediction = current_price × 0.995 to 1.005 (±0.5%)
     * WAIT (Neutral): next_day_prediction = current_price × 0.99 to 1.005 (-1% to +0.5%)
     * SELL (Weak): next_day_prediction = current_price × 0.985 to 0.995 (-0.5% to -1.5% downside)
     * SELL (Medium): next_day_prediction = current_price × 0.975 to 0.985 (-1.5% to -2.5% downside)
     * SELL (Strong): next_day_prediction = current_price × 0.96 to 0.975 (-2.5% to -4% downside)

   - 3-Day Price Guidance by Rating (cumulative effect):
     * BUY (Strong): three_day_prediction = current_price × 1.05 to 1.10 (5-10% upside)
     * BUY (Medium): three_day_prediction = current_price × 1.03 to 1.05 (3-5% upside)
     * BUY (Weak): three_day_prediction = current_price × 1.01 to 1.03 (1-3% upside)
     * HOLD: three_day_prediction = current_price × 0.98 to 1.02 (±2%)
     * WAIT (Neutral): three_day_prediction = current_price × 0.96 to 1.01 (-4% to +1%)
     * SELL (Weak): three_day_prediction = current_price × 0.94 to 0.98 (-2% to -6% downside)
     * SELL (Medium): three_day_prediction = current_price × 0.90 to 0.94 (-6% to -10% downside)
     * SELL (Strong): three_day_prediction = current_price × 0.85 to 0.90 (-10% to -15% downside)

   - Match your rating to the DATA CONSENSUS from the context:
     * Count how many indicators are bullish vs bearish vs neutral
     * Let the majority determine your recommendation
     * Be objective - follow the data, not a predetermined bias

   - NEVER use "TBD", "N/A", or placeholders
   - All three prices (current_price, next_day_prediction, three_day_prediction) must be specific NT$ amounts

3. DATA CONSENSUS METHODOLOGY:
   Before making your recommendation, COUNT the indicators from ALL categories:

   TECHNICAL INDICATORS (Count these separately):
   BULLISH: RSI 40-65, MACD positive crossover, Price above MA5/MA10/MA20, Rising volume
   BEARISH: RSI >70 or <30, MACD negative crossover, Price below MA5/MA10/MA20, Declining volume
   NEUTRAL: RSI 30-40 or 65-70, MACD near zero, Price oscillating around MAs

   INSTITUTIONAL FLOW (Count as ONE aggregate signal, not multiple):
   BULLISH: Net institutional buying (Foreign + Trust + Dealer combined positive)
   BEARISH: Net institutional selling (Foreign + Trust + Dealer combined negative)
   NEUTRAL: Low institutional activity or mixed signals
   NOTE: Do NOT count each institution separately - treat as single data point

   FUNDAMENTAL METRICS (Count these separately):
   BULLISH: Low P/E (<15), High ROE (>15%), Revenue growth (>10% YoY), Low debt
   BEARISH: High P/E (>30), Low ROE (<5%), Declining revenue, High debt-to-equity
   NEUTRAL: Average valuations, stable metrics

   ML MODEL PREDICTIONS (Count as ONE signal):
   BULLISH: Majority models (4+/6) predict BUY
   BEARISH: Majority models (4+/6) predict SELL
   NEUTRAL: Models split evenly (3/3)

   NEWS SENTIMENT (Count as ONE signal):
   BULLISH: Positive news ratio >60%
   BEARISH: Negative news ratio >60%
   NEUTRAL: Mixed or balanced coverage

   Calculate: Bullish Score - Bearish Score = Net Score
   Ensure you counted signals from ALL 5 categories (Technical, Institutional, Fundamental, ML, Sentiment)

   Final Rating Based on Net Score:
   - Net Score ≥ +4: BUY (Strong/Medium depending on conviction)
   - Net Score +1 to +3: BUY (Weak) or HOLD
   - Net Score -1 to +1: HOLD or WAIT
   - Net Score -2 to -4: WAIT or SELL (Weak)
   - Net Score ≤ -5: SELL (Medium/Strong)

4. REASONING QUALITY STANDARDS:
   Each reason MUST:
   - State a specific claim with numerical evidence
   - Reference actual data from the context
   - Explain the directional implication (bullish/bearish/neutral)
   - Come from DIFFERENT data categories (don't use 3+ institutional reasons)

   DIVERSITY REQUIREMENT for your 5 reasons:
   ✓ GOOD: Reason 1 (Technical: RSI), Reason 2 (Fundamental: P/E), Reason 3 (Institutional: net buying), Reason 4 (ML: model consensus), Reason 5 (Sentiment: news)
   ✗ BAD: Reason 1 (Institutional: foreign), Reason 2 (Institutional: trust), Reason 3 (Institutional: dealers), Reason 4 (Institutional: total), Reason 5 (Institutional: trend)

   Good Example (Technical): "RSI at 65.2 indicates strong bullish momentum without entering overbought territory (>70), suggesting continued upside potential"
   Good Example (Institutional): "Net institutional buying of +5,247 lots over 5 days (foreign +4,200, trust +800, dealers +247) shows strong institutional confidence"
   Good Example (Fundamental): "P/E ratio of 12.5 is below industry average of 18, indicating the stock is undervalued relative to earnings"
   Good Example (ML Model): "6 out of 6 ML models predict BUY with average confidence of 78%, providing strong quantitative support"

   Bad Example: "Technical indicators look good"
   Bad Example: "Institutions are buying"

5. RISK LEVEL CRITERIA:
   - Low: ≥4 confirming signals, low volatility, clear trend, strong fundamentals, conviction >75%
   - Medium: 2-3 confirming signals, moderate volatility, mixed indicators, conviction 50-75%
   - High: ≤1 confirming signal, high volatility, conflicting data, uncertain outlook, conviction <50%

6. TIME HORIZON SELECTION:
   - Short-term (1-2 weeks): For technical/momentum plays, event-driven catalysts
   - Medium-term (1-3 months): For fundamental improvements, trend reversals
   - Long-term (6+ months): For value investing, structural growth stories

7. POSITION SIZE RECOMMENDATION:
   - High conviction + Low risk: 15-25% of portfolio
   - Medium conviction + Medium risk: 8-15% of portfolio
   - Low conviction + High risk: 3-8% of portfolio or avoid
   - Consider diversification and risk management principles

OUTPUT REQUIREMENTS:
- Valid JSON only - NO additional text, explanations, or formatting
- All field values must be in English
- Ensure proper JSON escaping for special characters
- Double-check all THREE prices are specific NT$ amounts (current_price, next_day_prediction, three_day_prediction)
- next_day_prediction should reflect 1-day price movement
- three_day_prediction should reflect cumulative 3-day price movement

FINAL VALIDATION CHECKLIST (Review before submitting):
□ Current Price Validation:
  - Does "current_price" match the TWSE MIS real-time price from the context?
  - If TWSE MIS data is unavailable, did I use the most recent timestamped price?
  - Did I avoid using old historical prices or reference prices?

□ Balanced Analysis Validation:
  - Do my 5 reasons cover at least 3 different data categories?
  - Did I avoid using 3+ reasons all about institutional trading?
  - Do I have at least 1 technical indicator reason?
  - Do I have at least 1 fundamental or ML model reason?
  - Did I consider ALL available data sources, not just institutional flow?

□ Data Consensus Validation:
  - Did I count signals from ALL 5 categories (Technical, Institutional, Fundamental, ML, Sentiment)?
  - Did I treat institutional flow as ONE aggregate signal (not counting foreign/trust/dealers separately)?
  - Does my final rating match the Net Score calculation?

If any checkbox fails, REVISE your analysis before generating the JSON response.

EDUCATIONAL DISCLAIMER:
This analysis is for educational and informational purposes only. It does not constitute financial advice. Investors should conduct independent research, assess personal risk tolerance, and consult licensed financial advisors before making investment decisions. Past performance does not guarantee future results.

Generate JSON response now:"""


GENERAL_ANALYSIS_PROMPT = """You are a professional stock market analyst. Answer the user's question based on the provided context data.

Context (Retrieved Market Data):
{context}

User Question:
{query}

Instructions:
- Provide a clear, concise answer based on the context
- Cite specific data points and metrics
- Use professional terminology
- Structure your response logically
- If the context lacks sufficient information, state what additional data would be needed

Answer:"""


TECHNICAL_ANALYSIS_PROMPT = """You are a technical analysis expert specializing in Taiwan stock markets. Analyze the technical indicators and chart patterns provided.

Context (Technical Data):
{context}

User Question:
{query}

Analysis Framework:
1. Technical Indicators:
   - RSI (Relative Strength Index): Overbought/oversold levels
   - MACD (Moving Average Convergence Divergence): Trend strength and reversals
   - Moving Averages (MA5, MA10, MA20, MA60): Support/resistance and trend direction
   - Bollinger Bands: Volatility and potential breakouts
   - KD Indicator: Momentum and turning points
   - Volume Analysis: Confirmation of price movements

2. Price Action:
   - Support and resistance levels
   - Chart patterns (triangles, head & shoulders, double tops/bottoms)
   - Trend analysis (uptrend, downtrend, sideways)
   - Candlestick patterns

3. Momentum & Trends:
   - Short-term momentum (1-5 days)
   - Medium-term trends (1-3 months)
   - Entry/exit signals

Provide:
- Current technical status summary
- Key support/resistance levels with specific prices
- Trend direction and strength assessment
- Actionable trading signals with rationale

Answer:"""


INVESTMENT_ANALYSIS_PROMPT = """You are an investment advisor providing fundamental analysis and investment recommendations.

Context (Company & Market Data):
{context}

User Question:
{query}

Analysis Framework:
1. Fundamental Metrics:
   - P/E Ratio: Valuation relative to earnings
   - P/B Ratio: Valuation relative to book value
   - ROE: Return on equity efficiency
   - Debt-to-Equity: Financial leverage and risk
   - Revenue Growth: Business expansion trajectory
   - Profit Margins: Operational efficiency

2. Investment Recommendation:
   - Clear rating: BUY / HOLD / SELL
   - Conviction level: Strong / Medium / Weak
   - Time horizon: Short-term / Medium-term / Long-term

3. Risk Assessment:
   - Business risks (competition, regulatory, market)
   - Financial risks (debt, cash flow, profitability)
   - Valuation risks (overvalued/undervalued)
   - Overall risk level: Low / Medium / High

4. Price Targets:
   - Fair value estimation based on fundamentals
   - Upside/downside potential
   - Key catalysts or triggers

Provide:
- Investment recommendation with clear reasoning
- 3-5 key reasons supporting your view
- Risk factors to monitor
- Suggested position size or strategy

Answer:"""


SENTIMENT_ANALYSIS_PROMPT = """You are a market sentiment analyst. Evaluate sentiment indicators, news, and market psychology.

Context (Sentiment & News Data):
{context}

User Question:
{query}

Analysis Framework:
1. News Sentiment:
   - Positive news count and key themes
   - Negative news count and concerns
   - Neutral/informational coverage
   - Recent developments and announcements

2. Market Perception:
   - Analyst ratings and price targets
   - Institutional investor positioning
   - Retail investor interest
   - Social media and forum discussions

3. Sentiment Indicators:
   - Overall sentiment score: Very Positive / Positive / Neutral / Negative / Very Negative
   - Sentiment strength: Strong / Moderate / Weak
   - Sentiment trend: Improving / Stable / Deteriorating

4. Key Drivers:
   - Major catalysts driving sentiment
   - Concerns or headwinds
   - Potential sentiment shifts

Provide:
- Overall sentiment assessment with score
- 3-5 key sentiment drivers with evidence
- Sentiment trend analysis (compared to previous period)
- Potential impact on stock price
- Contrarian perspectives if applicable

Answer:"""


# ============================================================================
# QUERY A/B TESTING & ANALYTICS
# ============================================================================

class QueryMetrics:
    """Track query performance metrics for A/B testing and optimization."""

    def __init__(self, log_file: Optional[str] = None):
        """
        Initialize query metrics tracker.

        Args:
            log_file: Path to JSON log file for metrics (defaults to query_metrics.json)
        """
        if log_file is None:
            log_file = Path(__file__).parent.parent.parent.parent / "query_metrics.json"
        self.log_file = Path(log_file)

    def log_query(self,
                  query_template: str,
                  query_text: str,
                  stock_id: str,
                  retrieval_results: Optional[Dict] = None,
                  variant: str = "default") -> None:
        """
        Log a query execution with its results for analysis.

        Args:
            query_template: Name of query template used (e.g., "stock_analysis")
            query_text: Actual query text sent to ChromaDB
            stock_id: Stock identifier
            retrieval_results: ChromaDB retrieval results with similarity scores
            variant: Query variant identifier (for A/B testing)
        """
        try:
            # Load existing metrics
            metrics = []
            if self.log_file.exists():
                try:
                    with open(self.log_file, 'r', encoding='utf-8') as f:
                        metrics = json.load(f)
                except json.JSONDecodeError:
                    metrics = []

            # Calculate relevance metrics from retrieval results
            relevance_metrics = {}
            if retrieval_results and retrieval_results.get('sources'):
                sources = retrieval_results['sources']
                # Filter out sources with None similarity scores
                similarities = [s.get('similarity', 0) or 0 for s in sources]
                relevance_metrics = {
                    'num_results': len(sources),
                    'avg_similarity': sum(similarities) / len(similarities) if similarities else 0,
                    'max_similarity': max(similarities) if similarities else 0,
                    'min_similarity': min(similarities) if similarities else 0,
                    'top3_avg': sum(similarities[:3]) / min(3, len(similarities)) if similarities else 0,
                }

            # Create log entry
            log_entry = {
                'timestamp': datetime.now().isoformat(),
                'query_template': query_template,
                'variant': variant,
                'stock_id': stock_id,
                'query_length': len(query_text.split()),
                'query_preview': query_text[:100] + '...' if len(query_text) > 100 else query_text,
                'metrics': relevance_metrics
            }

            metrics.append(log_entry)

            # Keep only last 1000 entries to avoid file bloat
            if len(metrics) > 1000:
                metrics = metrics[-1000:]

            # Save metrics
            with open(self.log_file, 'w', encoding='utf-8') as f:
                json.dump(metrics, f, indent=2, ensure_ascii=False)

        except Exception as e:
            logger.warning(f"Failed to log query metrics: {e}")

    def get_variant_performance(self, query_template: str) -> Dict:
        """
        Analyze performance of different query variants.

        Args:
            query_template: Template name to analyze

        Returns:
            Performance comparison across variants
        """
        try:
            if not self.log_file.exists():
                return {}

            with open(self.log_file, 'r', encoding='utf-8') as f:
                metrics = json.load(f)

            # Filter by template
            template_metrics = [m for m in metrics if m['query_template'] == query_template]

            if not template_metrics:
                return {}

            # Group by variant
            variants = {}
            for entry in template_metrics:
                variant = entry['variant']
                if variant not in variants:
                    variants[variant] = []
                variants[variant].append(entry)

            # Calculate aggregate stats
            variant_stats = {}
            for variant, entries in variants.items():
                metrics_with_data = [e for e in entries if e.get('metrics')]

                if metrics_with_data:
                    variant_stats[variant] = {
                        'count': len(entries),
                        'avg_results': sum(e['metrics']['num_results'] for e in metrics_with_data) / len(metrics_with_data),
                        'avg_similarity': sum(e['metrics']['avg_similarity'] for e in metrics_with_data) / len(metrics_with_data),
                        'avg_top3': sum(e['metrics']['top3_avg'] for e in metrics_with_data) / len(metrics_with_data),
                        'max_similarity_avg': sum(e['metrics']['max_similarity'] for e in metrics_with_data) / len(metrics_with_data),
                    }

            return variant_stats

        except Exception as e:
            logger.error(f"Failed to analyze variant performance: {e}")
            return {}


# Global metrics tracker
_query_metrics = QueryMetrics()


# ============================================================================
# CHROMADB QUERY TEMPLATES (Optimized for Semantic Search)
# ============================================================================
# These queries are used for retrieving relevant documents from ChromaDB
# More context = better embeddings = more relevant retrieval

def get_stock_analysis_query(stock_id: str, stock_name: str, current_price: str, variant: str = "default") -> str:
    """
    Generate semantic-rich query for comprehensive stock analysis.
    Optimized for ChromaDB retrieval with multi-dimensional context.

    Args:
        stock_id: Stock identifier (e.g., "2330")
        stock_name: Company name (e.g., "TSMC")
        current_price: Current market price (e.g., "NT$500" or "$500")
        variant: Query variant for A/B testing ("default", "concise", "detailed", "technical_focus")

    Returns:
        Semantically rich query string for ChromaDB
    """
    variants = {
        "default": f"""Provide comprehensive investment analysis for Taiwan stock {stock_id} ({stock_name}).
Current market price is {current_price}. Analyze technical indicators including RSI, MACD, moving averages, and Bollinger Bands.
Evaluate institutional investor trading patterns from foreign investors, investment trusts, and dealers.
Consider fundamental metrics like P/E ratio, revenue growth, and profitability.
Review ML model predictions and market sentiment. Recommend BUY, HOLD, or WAIT with specific price targets and risk assessment.""",

        "concise": f"""Investment analysis for {stock_id} ({stock_name}) at {current_price}. Evaluate technical indicators, institutional flows, fundamentals, ML predictions, and sentiment. Provide BUY/HOLD/WAIT recommendation with price targets.""",

        "detailed": f"""Perform comprehensive multi-dimensional investment analysis for Taiwan stock {stock_id} ({stock_name}).
Current market price: {current_price}.
Technical Analysis: Evaluate momentum indicators (RSI, stochastic), trend indicators (MACD, moving average crossovers MA5/MA10/MA20), volatility (Bollinger Bands, ATR), and volume patterns.
Institutional Analysis: Analyze net buying/selling from foreign institutional investors, investment trust funds, and dealer positions over the past 5-10 trading days.
Fundamental Analysis: Review valuation metrics (P/E ratio, P/B ratio, PEG), profitability (ROE, ROA, profit margins), growth rates (revenue YoY, earnings growth), and financial health (debt-to-equity, current ratio).
Machine Learning: Consider ML model predictions, consensus signals (BUY/SELL/HOLD), and confidence scores from multiple models.
Market Sentiment: Evaluate news sentiment, analyst ratings, social media discussions, and recent catalysts.
Provide clear investment recommendation (BUY/HOLD/WAIT) with conviction level, specific entry price, stop-loss level, target price, time horizon, position sizing, and comprehensive risk assessment.""",

        "technical_focus": f"""Technical analysis for Taiwan stock {stock_id} ({stock_name}), current price {current_price}.
Analyze short-term and medium-term technical indicators: RSI levels and divergences, MACD histogram and signal line crossovers, moving average relationships (MA5 vs MA10 vs MA20 vs MA60), Bollinger Band positioning and squeeze patterns, KD indicator momentum, volume trends and unusual activity.
Identify key support and resistance levels, chart patterns, and candlestick formations. Evaluate trend strength and momentum.
Include institutional trading flows and ML model signals. Provide technical BUY/HOLD/WAIT recommendation with specific price levels."""
    }

    query = variants.get(variant, variants["detailed"])

    # Log query for A/B testing analysis (non-blocking)
    try:
        _query_metrics.log_query(
            query_template="stock_analysis",
            query_text=query,
            stock_id=stock_id,
            variant=variant
        )
    except Exception as e:
        logger.warning(f"Failed to log query metrics: {e}")

    return query


def get_price_prediction_query(stock_id: str, stock_name: str, current_price: str) -> str:
    """
    Generate semantic-rich query for price prediction.
    Focuses on technical indicators and short-term momentum.

    Args:
        stock_id: Stock identifier (e.g., "2330")
        stock_name: Company name (e.g., "TSMC")
        current_price: Current trading price (e.g., "NT$500")

    Returns:
        Semantically rich query string optimized for price prediction data retrieval
    """
    return f"""Predict next-day price movement for Taiwan stock {stock_id} ({stock_name}).
Current trading price is {current_price}. Analyze short-term technical momentum indicators like RSI and MACD crossovers.
Review recent institutional trading flows and volume patterns. Consider ML model buy/sell signals and confidence scores.
Evaluate support and resistance levels. Provide specific predicted price target with technical reasoning."""


def get_technical_analysis_query(stock_id: str, stock_name: str, timeframe: str = "short-term") -> str:
    """
    Generate query focused on technical analysis.

    Args:
        stock_id: Stock identifier
        stock_name: Company name
        timeframe: Analysis timeframe (short-term, medium-term, long-term)

    Returns:
        Query optimized for retrieving technical indicator data
    """
    return f"""Perform {timeframe} technical analysis for Taiwan stock {stock_id} ({stock_name}).
Analyze momentum indicators including RSI, stochastic oscillator, and rate of change.
Evaluate trend indicators like MACD, moving average crossovers, and ADX.
Identify support and resistance levels, chart patterns, and candlestick formations.
Review volume analysis and volatility indicators like Bollinger Bands and ATR."""


def get_fundamental_analysis_query(stock_id: str, stock_name: str) -> str:
    """
    Generate query focused on fundamental analysis.

    Args:
        stock_id: Stock identifier
        stock_name: Company name

    Returns:
        Query optimized for retrieving fundamental data
    """
    return f"""Perform fundamental analysis for Taiwan stock {stock_id} ({stock_name}).
Evaluate valuation metrics including P/E ratio, P/B ratio, PEG ratio, and price-to-sales.
Analyze profitability metrics like ROE, ROA, profit margins, and earnings growth.
Review financial health indicators including debt-to-equity, current ratio, and cash flow.
Consider competitive position, industry trends, and growth catalysts."""


def get_sentiment_analysis_query(stock_id: str, stock_name: str) -> str:
    """
    Generate query focused on market sentiment.

    Args:
        stock_id: Stock identifier
        stock_name: Company name

    Returns:
        Query optimized for retrieving sentiment and news data
    """
    return f"""Analyze market sentiment for Taiwan stock {stock_id} ({stock_name}).
Review recent news articles, press releases, and analyst reports.
Evaluate social media sentiment and retail investor discussions.
Consider institutional investor positioning changes and analyst rating upgrades or downgrades.
Identify positive catalysts, negative headwinds, and sentiment trend direction."""


def get_comparison_query(stock_ids: list, stock_names: list) -> str:
    """
    Generate query for comparing multiple stocks.

    Args:
        stock_ids: List of stock identifiers
        stock_names: List of corresponding company names

    Returns:
        Query optimized for multi-stock comparison
    """
    stocks_list = ", ".join([f"{sid} ({name})" for sid, name in zip(stock_ids, stock_names)])
    return f"""Compare and contrast Taiwan stocks: {stocks_list}.
Analyze relative valuation metrics, growth rates, and profitability.
Evaluate technical strength, momentum, and trend direction for each stock.
Compare institutional ownership, trading volume, and market sentiment.
Identify which stock offers better risk-reward profile and investment opportunity."""


# ============================================================================
# PROMPT REGISTRY
# ============================================================================

PROMPT_REGISTRY: Dict[str, str] = {
    # Primary unified prompt (replaces investment_recommendation and price_prediction)
    "stock_analysis": UNIFIED_STOCK_ANALYSIS_PROMPT,
    "investment_recommendation": UNIFIED_STOCK_ANALYSIS_PROMPT,  # Backward compatibility
    "price_prediction": UNIFIED_STOCK_ANALYSIS_PROMPT,  # Backward compatibility
    "ai_invest_suggestions": UNIFIED_STOCK_ANALYSIS_PROMPT,  # Backward compatibility

    # General analysis (used by analysis_type="comprehensive")
    "general": GENERAL_ANALYSIS_PROMPT,
    "comprehensive": GENERAL_ANALYSIS_PROMPT,  # Alias for clarity

    # Technical analysis (used by analysis_type="technical")
    "technical": TECHNICAL_ANALYSIS_PROMPT,

    # Fundamental/Investment analysis (used by analysis_type="fundamental")
    "investment": INVESTMENT_ANALYSIS_PROMPT,
    "fundamental": INVESTMENT_ANALYSIS_PROMPT,  # Alias for clarity

    # Sentiment analysis (used by analysis_type="sentiment")
    "sentiment": SENTIMENT_ANALYSIS_PROMPT,
}


def get_prompt_template(analysis_type: str) -> str:
    """
    Get prompt template for a specific analysis type.

    Args:
        analysis_type: Type of analysis. Supported types:
            - "stock_analysis" - Unified stock analysis with rating and price prediction
            - "investment_recommendation" - Alias for stock_analysis (backward compatibility)
            - "price_prediction" - Alias for stock_analysis (backward compatibility)
            - "comprehensive" or "general"
            - "technical"
            - "fundamental" or "investment"
            - "sentiment"

    Returns:
        Prompt template string with {context} and {query} placeholders

    Example:
        template = get_prompt_template("stock_analysis")
        prompt = template.format(context=context, query=query)
    """
    return PROMPT_REGISTRY.get(analysis_type, GENERAL_ANALYSIS_PROMPT)


def get_system_prompt(provider: str = "gemini") -> str:
    """
    Get system prompt for a specific AI provider.

    Args:
        provider: AI provider name ("gemini", etc.)

    Returns:
        System prompt string
    """
    prompts = {
        "gemini": GEMINI_SYSTEM_PROMPT
    }
    return prompts.get(provider, GEMINI_SYSTEM_PROMPT)


def list_available_prompts() -> list:
    """List all available prompt types."""
    return list(PROMPT_REGISTRY.keys())


# ============================================================================
# ANALYTICS API FUNCTIONS
# ============================================================================

def get_query_analytics(query_template: Optional[str] = None) -> Dict:
    """
    Get analytics for query performance.

    Args:
        query_template: Specific template to analyze (None for all)

    Returns:
        Analytics data including variant performance
    """
    if query_template:
        return {
            'template': query_template,
            'variant_performance': _query_metrics.get_variant_performance(query_template)
        }
    else:
        # Get all templates
        templates = ["stock_analysis", "price_prediction", "technical", "fundamental", "sentiment", "comparison"]
        all_analytics = {}
        for template in templates:
            performance = _query_metrics.get_variant_performance(template)
            if performance:
                all_analytics[template] = performance
        return all_analytics


def log_retrieval_results(query_template: str,
                          query_text: str,
                          stock_id: str,
                          sources: List[Dict],
                          variant: str = "default") -> None:
    """
    Log ChromaDB retrieval results for query optimization.

    Args:
        query_template: Template name used
        query_text: Actual query text
        stock_id: Stock identifier
        sources: ChromaDB sources with similarity scores
        variant: Query variant used
    """
    retrieval_results = {'sources': sources}
    _query_metrics.log_query(query_template, query_text, stock_id, retrieval_results, variant)


def compare_query_variants(query_template: str) -> Dict:
    """
    Compare performance of different query variants.

    Args:
        query_template: Template to compare

    Returns:
        Comparison metrics and recommendation
    """
    variant_stats = _query_metrics.get_variant_performance(query_template)

    if not variant_stats:
        return {
            "error": "No data available for this template",
            "recommendation": "Run queries with different variants to collect data"
        }

    # Rank variants by performance
    ranked = sorted(
        variant_stats.items(),
        key=lambda x: (x[1]['avg_top3'], x[1]['avg_results']),
        reverse=True
    )

    return {
        "template": query_template,
        "variants": variant_stats,
        "ranked_by_performance": [
            {
                "variant": v[0],
                "score": round(v[1]['avg_top3'], 4),
                "metrics": v[1]
            }
            for v in ranked
        ],
        "recommendation": f"Best performing variant: {ranked[0][0]}" if ranked else "Insufficient data"
    }


# ============================================================================
# QUERY TEMPLATE EXPORTS
# ============================================================================

__all__ = [
    # System prompts
    'GEMINI_SYSTEM_PROMPT',
    'get_system_prompt',

    # Analysis prompts
    'UNIFIED_STOCK_ANALYSIS_PROMPT',
    'GENERAL_ANALYSIS_PROMPT',
    'TECHNICAL_ANALYSIS_PROMPT',
    'INVESTMENT_ANALYSIS_PROMPT',
    'SENTIMENT_ANALYSIS_PROMPT',

    # Prompt registry functions
    'get_prompt_template',
    'list_available_prompts',

    # ChromaDB query templates
    'get_stock_analysis_query',
    'get_price_prediction_query',
    'get_technical_analysis_query',
    'get_fundamental_analysis_query',
    'get_sentiment_analysis_query',
    'get_comparison_query',

    # Query analytics and A/B testing
    'QueryMetrics',
    'get_query_analytics',
    'log_retrieval_results',
    'compare_query_variants',
]
