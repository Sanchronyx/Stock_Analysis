"""
Quick test script for Yu Cheng Extra Data Provider
"""
import sys
sys.path.insert(0, 'ai_system')

from rag.data_providers.yu_cheng_extra_data_provider import YuChengExtraDataProvider

def test_provider():
    print("=== Testing Yu Cheng Extra Data Provider ===\n")

    # Initialize provider
    print("1. Initializing provider...")
    provider = YuChengExtraDataProvider()
    print(f"   Provider enabled: {provider.enabled}")
    print(f"   CSV files loaded: {list(provider._data_cache.keys())}")

    if not provider.enabled:
        print("   ERROR: Provider not enabled!")
        return

    print(f"   Total stocks per file:")
    for key, df in provider._data_cache.items():
        print(f"     - {key}: {len(df)} stocks")

    print("\n2. Testing stock 2330 (TSMC)...")
    data = provider.fetch_data('2330')
    print(f"   Status: {data.get('status')}")
    print(f"   Data sources: {data.get('data_sources')}")

    if 'developer' in data:
        dev = data['developer']
        print(f"\n   Stock Info:")
        print(f"     Name: {dev.get('名稱')}")
        print(f"     Price: NT${dev.get('股價')}")
        print(f"     Dividend Yield: {dev.get('配息殖利率')}")
        print(f"     Predicted Dividend Yield: {dev.get('預估殖利率')}")
        print(f"     Last Year EPS Yield: {dev.get('去年EPS殖利率')}")
        print(f"     This Year Dividend: NT${dev.get('今年配息')}")
        print(f"     Last Year Dividend: NT${dev.get('去年配息')}")

    print("\n3. Testing RAG document generation...")
    docs = provider.format_for_rag(data, '2330')
    print(f"   Generated {len(docs)} RAG documents")

    if docs:
        print(f"\n   First document preview:")
        print(f"   {'-' * 60}")
        print(docs[0]['content'][:400])
        print(f"   {'-' * 60}")
        print(f"   Metadata: {docs[0]['metadata']}")

    print("\n4. Testing stock 2603 (Evergreen)...")
    data2 = provider.fetch_data('2603')
    print(f"   Status: {data2.get('status')}")
    print(f"   Data sources: {data2.get('data_sources')}")

    if 'dividend_rate' in data2:
        div = data2['dividend_rate']
        print(f"   Dividend Yield: {div.get('配息殖利率')} (ranked in top dividend stocks)")

    print("\n5. Testing provider info...")
    info = provider.get_provider_info()
    print(f"   Provider Name: {info['name']}")
    print(f"   Description: {info['description']}")
    print(f"   Enabled: {info['enabled']}")
    print(f"   Total stocks by file: {info['total_stocks']}")

    print("\n✅ All tests completed successfully!")

if __name__ == "__main__":
    test_provider()
