"""Test YFinance retry logic with exponential backoff"""
import logging
from ai_system.rag.data_providers.yahoo_finance_fetcher import YahooFinanceFetcher, YFinanceProvider

# Setup logging to see retry attempts
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

print("=" * 80)
print("TESTING YFINANCE WITH RETRY LOGIC")
print("=" * 80)

# Test with YahooFinanceFetcher
fetcher = YahooFinanceFetcher()

print("\nTest 1: Fetch data for 2330 (TSMC)")
print("-" * 80)
data = fetcher.get_stock_info("2330")

if data and data.get('info'):
    info = data['info']
    print(f"\n[SUCCESS] Fetched data for 2330")
    print(f"Info fields: {len(info)}")

    # Check key fields
    pe_ratio = info.get('trailingPE')
    market_cap = info.get('marketCap')
    print(f"P/E Ratio: {pe_ratio}")
    print(f"Market Cap: {market_cap:,}" if market_cap else "Market Cap: N/A")
else:
    print(f"\n[PARTIAL] Data fetched but info is empty (likely rate limited)")
    print(f"Result keys: {list(data.keys()) if data else 'None'}")

# Test with YFinanceProvider
print("\n\nTest 2: Test provider's format_for_rag")
print("-" * 80)

provider = YFinanceProvider()
data2 = provider.fetch_data("2330")

if data2:
    docs = provider.format_for_rag(data2, "2330")
    print(f"\n[RESULT] Generated {len(docs)} documents")

    if docs:
        print(f"Document text length: {len(docs[0].get('text', ''))}")
        print(f"Document preview:\n{docs[0].get('text', '')[:300]}")
    else:
        print("[WARNING] No documents generated (info was empty)")
        print(f"This means rate limit was hit and retries exhausted")
else:
    print("[ERROR] No data returned")

print("\n" + "=" * 80)
print("TEST COMPLETE")
print("=" * 80)
print("\nExpected behavior:")
print("- If rate limit hit: Will retry up to 3 times with exponential backoff")
print("- Backoff delays: 20s, 40s, 80s")
print("- After 3 attempts: Returns empty info if still failing")
print("- Cache duration: 60 minutes (reduced API calls)")
print("- Min delay between requests: 20 seconds")
