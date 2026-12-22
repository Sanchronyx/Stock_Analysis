"""
Test script for new FRED and TWSE providers

Run this to verify the new providers are working correctly.
"""

import os
import sys

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ai_system.rag.data_providers import FREDProvider, TWSEProvider, YFinanceProvider
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


def test_fred_provider():
    """Test FRED macroeconomic provider"""
    print("=" * 80)
    print("TESTING FRED PROVIDER")
    print("=" * 80)

    try:
        fred = FREDProvider()
        print(f"✓ FRED Provider initialized")
        print(f"  Metadata: {fred.get_metadata()['name']}")

        # Fetch data for Taiwan stock (macro data is global)
        print("\nFetching macroeconomic data...")
        data = fred.fetch_data("2330", lookback_days=30)

        if data.get('status') == 'ok':
            print(f"✓ Successfully fetched FRED data")

            # Show indicators
            indicators = data.get('indicators', {})
            print(f"\n  Available indicators: {len(indicators)}")

            for name, indicator in indicators.items():
                if 'error' not in indicator:
                    latest_value = indicator.get('latest_value')
                    latest_date = indicator.get('latest_date')
                    print(f"    • {name}: {latest_value} (as of {latest_date})")

            # Format for RAG
            documents = fred.format_for_rag(data, "2330")
            print(f"\n  Generated {len(documents)} RAG documents")

        else:
            print(f"✗ FRED fetch failed: {data.get('status')}")

    except Exception as e:
        print(f"✗ FRED Provider error: {e}")
        import traceback
        traceback.print_exc()

    print()


def test_twse_provider():
    """Test TWSE market sentiment provider"""
    print("=" * 80)
    print("TESTING TWSE PROVIDER")
    print("=" * 80)

    try:
        twse = TWSEProvider()
        print(f"✓ TWSE Provider initialized")
        print(f"  Metadata: {twse.get_metadata()['name']}")

        # Fetch data for a Taiwan stock
        print("\nFetching market sentiment data for 2330...")
        data = twse.fetch_data("2330", lookback_days=10)

        if data.get('status') == 'ok':
            print(f"✓ Successfully fetched TWSE data")

            # Show institutional data
            institutional = data.get('institutional_data', {})
            if institutional:
                print(f"\n  Institutional Trading:")
                print(f"    Foreign Net: {institutional.get('foreign_investors_net', 0) / 1000:.0f}K shares")
                print(f"    Sentiment: {institutional.get('sentiment', 'N/A')}")

            # Show market data
            market = data.get('market_data', {})
            if market:
                print(f"\n  Market (TAIEX):")
                print(f"    Latest: {market.get('latest_close', 0):,.0f}")
                print(f"    Change: {market.get('latest_change_pct', 0):+.2f}%")

            # Show sentiment indicators
            sentiment = data.get('sentiment_indicators', {})
            if sentiment:
                print(f"\n  Composite Sentiment:")
                print(f"    Score: {sentiment.get('composite_sentiment', 0):+.2f}")
                print(f"    Signal: {sentiment.get('sentiment_signal', 'N/A')}")

            # Format for RAG
            documents = twse.format_for_rag(data, "2330")
            print(f"\n  Generated {len(documents)} RAG documents")

        else:
            print(f"✗ TWSE fetch failed: {data.get('status')}")

    except Exception as e:
        print(f"✗ TWSE Provider error: {e}")
        import traceback
        traceback.print_exc()

    print()


def test_enhanced_yfinance():
    """Test enhanced YFinance with VWAP, MFI, benchmark"""
    print("=" * 80)
    print("TESTING ENHANCED YFINANCE PROVIDER")
    print("=" * 80)

    try:
        yf = YFinanceProvider()
        print(f"✓ YFinance Provider initialized")

        print("\nFetching enhanced stock data for 2330.TW...")
        data = yf.fetch_data("2330")

        if data:
            print(f"✓ Successfully fetched YFinance data")

            # Check for new indicators
            tech_indicators = data.get('technical_indicators', {})

            print(f"\n  New Technical Indicators:")
            if 'vwap_20' in tech_indicators:
                print(f"    ✓ VWAP (20d): ${tech_indicators['vwap_20']:.2f}")
                if 'price_vs_vwap' in tech_indicators:
                    print(f"      Price vs VWAP: {tech_indicators['price_vs_vwap']:+.2f}%")

            if 'mfi' in tech_indicators:
                print(f"    ✓ Money Flow Index: {tech_indicators['mfi']:.1f}")

            # Check benchmark analysis
            benchmark = data.get('benchmark_analysis', {})
            if benchmark:
                print(f"\n  Benchmark Comparison:")
                print(f"    ✓ Benchmark: {benchmark.get('benchmark_name', 'N/A')}")
                if 'alpha_pct' in benchmark:
                    print(f"      Alpha: {benchmark['alpha_pct']:+.2f}%")
                if 'beta' in benchmark:
                    print(f"      Beta: {benchmark['beta']:.2f}")

            # Check RAG documents
            documents = yf.format_for_rag(data, "2330")
            print(f"\n  Generated {len(documents)} RAG documents")

            # Check if benchmark document exists
            benchmark_docs = [d for d in documents if d.get('metadata', {}).get('type') == 'benchmark_comparison']
            if benchmark_docs:
                print(f"    ✓ Benchmark comparison document included")

        else:
            print(f"✗ YFinance fetch failed")

    except Exception as e:
        print(f"✗ YFinance Provider error: {e}")
        import traceback
        traceback.print_exc()

    print()


def test_integration():
    """Test all providers together via aggregator"""
    print("=" * 80)
    print("TESTING INTEGRATION (Data Aggregator)")
    print("=" * 80)

    try:
        from ai_system.rag.data_aggregator import DataAggregator
        from ai_system.rag.config import default_config

        # Create aggregator with all providers
        aggregator = DataAggregator(default_config)

        print(f"✓ Data Aggregator initialized")
        print(f"  Enabled providers: {list(aggregator.providers.keys())}")

        # Check if new providers are loaded
        if 'fred' in aggregator.providers:
            print(f"  ✓ FRED provider registered")
        if 'twse' in aggregator.providers:
            print(f"  ✓ TWSE provider registered")

        print("\nAggregating data for 2330 (this may take a moment)...")
        result = aggregator.aggregate_data("2330", parallel=True)

        if result.success:
            print(f"✓ Aggregation successful!")
            print(f"  Total documents: {result.metadata['total_documents']}")
            print(f"  Successful providers: {result.metadata['successful_providers']}")
            print(f"  Failed providers: {result.metadata['failed_providers']}")

            # Show provider stats
            print(f"\n  Provider Statistics:")
            for provider, stats in result.metadata['provider_stats'].items():
                status = stats['status']
                doc_count = stats['document_count']
                exec_time = stats['execution_time']
                print(f"    {provider}: {status} ({doc_count} docs, {exec_time:.2f}s)")

        else:
            print(f"✗ Aggregation failed: {result.error}")

    except Exception as e:
        print(f"✗ Integration test error: {e}")
        import traceback
        traceback.print_exc()

    print()


if __name__ == "__main__":
    print("\n")
    print("╔" + "=" * 78 + "╗")
    print("║" + " " * 20 + "NEW PROVIDERS TEST SUITE" + " " * 34 + "║")
    print("╚" + "=" * 78 + "╝")
    print()

    # Run individual provider tests
    test_fred_provider()
    test_twse_provider()
    test_enhanced_yfinance()

    # Run integration test
    test_integration()

    print("=" * 80)
    print("TESTING COMPLETE")
    print("=" * 80)
    print("\nIf all tests show ✓, the new providers are working correctly!")
    print("If any tests show ✗, check the error messages above.\n")
