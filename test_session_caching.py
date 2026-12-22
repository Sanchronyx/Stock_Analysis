"""
Test script to verify DataProviderSession caching is working correctly.

This script simulates how a single stock detail request should behave:
1. Creates a session
2. Calls providers multiple times
3. Verifies that duplicate calls use cached data
4. Measures performance improvement

Expected behavior:
- First call to each provider: Fetches from API (SESSION MISS)
- Second call to same provider: Uses cached data (SESSION HIT)
- Should see 50% reduction in API calls
"""

import logging
import time
from ai_system.rag.data_provider_session import create_session
from ai_system.rag.data_providers.yahoo_finance_fetcher import YahooFinanceFetcher
from ai_system.rag.data_providers.finmind_provider import FinMindProvider
from ai_system.rag.data_providers.twse_provider import TWSEProvider

# Setup logging to see SESSION HIT/MISS messages
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_session_caching():
    """Test session caching with multiple providers"""

    stock_id = "2330"  # TSMC

    print("=" * 80)
    print("TESTING DATAPROVIDER SESSION CACHING")
    print("=" * 80)
    print(f"\nStock: {stock_id}")
    print("\n" + "-" * 80)

    # Create session
    session = create_session(stock_id)
    print(f"[OK] Created session for {stock_id}\n")

    # Initialize providers
    yf_fetcher = YahooFinanceFetcher()
    finmind = FinMindProvider()
    twse = TWSEProvider()

    # Test 1: First call (should MISS cache and fetch from API)
    print("\n" + "=" * 80)
    print("TEST 1: First call to each provider (should MISS cache)")
    print("=" * 80 + "\n")

    start_time = time.time()

    print("[1/3] Calling YahooFinance...")
    yf_result1 = session.get_or_fetch(
        "yfinance",
        lambda: yf_fetcher.get_stock_info(stock_id)
    )

    print("[2/3] Calling FinMind...")
    fm_result1 = session.get_or_fetch(
        "finmind",
        lambda: finmind.fetch_data(stock_id)
    )

    print("[3/3] Calling TWSE...")
    twse_result1 = session.get_or_fetch(
        "twse",
        lambda: twse.fetch_data(stock_id)
    )

    first_call_time = time.time() - start_time
    print(f"\n[OK] First call completed in {first_call_time:.2f}s")

    # Test 2: Second call (should HIT cache)
    print("\n" + "=" * 80)
    print("TEST 2: Second call to same providers (should HIT cache)")
    print("=" * 80 + "\n")

    start_time = time.time()

    print("[1/3] Calling YahooFinance again...")
    yf_result2 = session.get_or_fetch(
        "yfinance",
        lambda: yf_fetcher.get_stock_info(stock_id)
    )

    print("[2/3] Calling FinMind again...")
    fm_result2 = session.get_or_fetch(
        "finmind",
        lambda: finmind.fetch_data(stock_id)
    )

    print("[3/3] Calling TWSE again...")
    twse_result2 = session.get_or_fetch(
        "twse",
        lambda: twse.fetch_data(stock_id)
    )

    second_call_time = time.time() - start_time
    print(f"\n[OK] Second call completed in {second_call_time:.2f}s")

    # Get session stats
    stats = session.get_stats()

    # Print results
    print("\n" + "=" * 80)
    print("RESULTS")
    print("=" * 80 + "\n")

    print(f"Session Symbol: {stats['stock_symbol']}")
    print(f"Cached Providers: {stats['cached_providers']}")
    print(f"Cache Size: {stats['cache_size']}")
    print(f"Total Fetch Time: {stats['total_fetch_time']:.2f}s")
    print(f"Session Age: {stats['session_age_seconds']:.2f}s")

    print(f"\nFetch times breakdown:")
    for provider, fetch_time in stats['fetch_times'].items():
        print(f"  - {provider}: {fetch_time:.2f}s")

    print(f"\nPerformance comparison:")
    print(f"  First call (3 API calls):  {first_call_time:.2f}s")
    print(f"  Second call (0 API calls): {second_call_time:.2f}s")

    if first_call_time > 0:
        improvement = ((first_call_time - second_call_time) / first_call_time) * 100
        print(f"  Speed improvement: {improvement:.1f}%")

        if second_call_time < 0.1:  # Should be near instant
            print(f"\n[SUCCESS] Session caching is working!")
            if second_call_time > 0:
                print(f"  Second call was {first_call_time/second_call_time:.0f}x faster")
            else:
                print(f"  Second call was instant (0.00s) - cache working perfectly!")
        else:
            print(f"\n[WARNING] Second call too slow, cache may not be working")

    # Verify data consistency
    print(f"\nData consistency check:")
    yf_match = (yf_result1 == yf_result2)
    fm_match = (fm_result1 == fm_result2)
    twse_match = (twse_result1 == twse_result2)

    print(f"  YahooFinance: {'[OK] Same data' if yf_match else '[FAIL] Different data'}")
    print(f"  FinMind: {'[OK] Same data' if fm_match else '[FAIL] Different data'}")
    print(f"  TWSE: {'[OK] Same data' if twse_match else '[FAIL] Different data'}")

    if yf_match and fm_match and twse_match:
        print(f"\n[OK] All providers returned consistent data from cache")

    print("\n" + "=" * 80)
    print("TEST COMPLETE")
    print("=" * 80)

if __name__ == "__main__":
    try:
        test_session_caching()
    except Exception as e:
        logger.error(f"Test failed: {e}", exc_info=True)
        print(f"\n[FAIL] TEST FAILED: {e}")
