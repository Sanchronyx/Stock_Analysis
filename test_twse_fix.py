"""Test TWSE provider with fixes"""
import sys
import logging
from datetime import datetime

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(levelname)s:%(name)s:%(message)s'
)

from ai_system.rag.data_providers.twse_provider import TWSEProvider

# Test the provider
provider = TWSEProvider()

print("Testing TWSE Provider with stock 1605...")
print("=" * 60)

try:
    data = provider.fetch_data("1605", lookback_days=7)

    print(f"\nStatus: {data.get('status')}")
    print(f"Symbol: {data.get('symbol')}")
    print(f"\nData sections:")
    print(f"  - Institutional data: {'Yes' if data.get('institutional_data') else 'No'}")
    print(f"  - Market data: {'Yes' if data.get('market_data') else 'No'}")
    print(f"  - Breadth data: {'Yes' if data.get('breadth_data') else 'No'}")
    print(f"  - Sentiment indicators: {'Yes' if data.get('sentiment_indicators') else 'No'}")

    if data.get('institutional_data'):
        inst = data['institutional_data']
        print(f"\nInstitutional Data:")
        print(f"  Period: {inst.get('period_days')} days")
        print(f"  Total net: {inst.get('total_institutional_net', 0):,.0f}")
        print(f"  Sentiment: {inst.get('sentiment')}")

    if data.get('sentiment_indicators'):
        sent = data['sentiment_indicators']
        print(f"\nSentiment Indicators:")
        print(f"  Composite: {sent.get('composite_sentiment', 0):.3f}")
        print(f"  Signal: {sent.get('sentiment_signal')}")
        print(f"  Market regime: {sent.get('market_regime')}")

    # Test RAG formatting
    print(f"\n{'='*60}")
    print("Testing RAG document formatting...")
    docs = provider.format_for_rag(data, "1605")
    print(f"Generated {len(docs)} documents")
    for i, doc in enumerate(docs):
        print(f"\nDocument {i+1}: {doc['metadata'].get('type')}")
        print(f"  Length: {len(doc['text'])} chars")

    print(f"\n{'='*60}")
    print("✓ TWSE Provider test completed successfully")

except Exception as e:
    print(f"\n✗ Test failed with error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
