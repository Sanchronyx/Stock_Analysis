"""
Final verification that all fixes are working correctly
"""
import sys
import os
sys.path.insert(0, os.path.abspath('ai_system'))

import logging
logging.basicConfig(level=logging.WARNING)

from rag.modular_stock_rag import modular_stock_rag

TEST_STOCK = "2330"

print("=" * 80)
print("FINAL VERIFICATION TEST")
print("=" * 80)

print("\n1. Initializing RAG system...")
try:
    rag_system = modular_stock_rag()
    vector_store = rag_system['vector_store']
    config = rag_system['config']
    print("   [OK] RAG system initialized")
except Exception as e:
    print(f"   [FAIL] {e}")
    sys.exit(1)

# Check ChromaDB
print("\n2. Checking ChromaDB status...")
if hasattr(vector_store, 'use_chromadb'):
    if vector_store.use_chromadb:
        print("   [OK] ChromaDB is enabled and working")
        print(f"   Collection: {vector_store.collection_name}")
        if hasattr(vector_store, 'collection'):
            print(f"   Current documents: {vector_store.collection.count()}")
    else:
        print("   [WARNING] Using in-memory fallback")
else:
    print("   [INFO] ChromaDB status unknown")

# Check news article configuration
print("\n3. Checking news article configuration...")
news_config = config.providers.get('news_api')
if news_config:
    max_articles = news_config.config.get('max_articles', 'unknown')
    print(f"   Max articles configured: {max_articles}")
    if max_articles == 12:
        print("   [OK] News articles reduced to 12 (from 20)")
    elif max_articles == 20:
        print("   [FAIL] News articles still at 20 - config not applied!")
    else:
        print(f"   [WARNING] Unexpected value: {max_articles}")

# Index stock
print(f"\n4. Indexing stock {TEST_STOCK}...")
try:
    result = rag_system['indexing_pipeline'].run({'symbol': TEST_STOCK})
    if result.get('success'):
        docs = result.get('documents_added', 0)
        print(f"   [OK] Indexed {docs} documents")

        # Count news articles
        metadata = result.get('metadata', {})
        agg_data = metadata.get('aggregation', {})
        provider_stats = agg_data.get('provider_stats', {})
        news_stats = provider_stats.get('news_api', {})
        news_doc_count = news_stats.get('document_count', 0)

        print(f"   News articles indexed: {news_doc_count}")
        if news_doc_count == 12:
            print("   [OK] News article reduction working!")
        elif news_doc_count == 20:
            print("   [FAIL] Still indexing 20 news articles!")
        else:
            print(f"   [INFO] Indexed {news_doc_count} news articles")
    else:
        print(f"   [FAIL] Indexing failed: {result.get('error')}")
except Exception as e:
    print(f"   [FAIL] {e}")
    sys.exit(1)

# Test retrieval
print(f"\n5. Testing retrieval...")
try:
    query_result = rag_system['query_pipeline'].run({
        'query': f'Should I buy stock {TEST_STOCK}?',
        'symbol': TEST_STOCK
    })

    sources = query_result.get('sources', [])
    print(f"   Documents retrieved: {len(sources)}")

    # Count by provider
    provider_counts = {}
    for source in sources:
        provider = source.get('provider', 'unknown')
        provider_counts[provider] = provider_counts.get(provider, 0) + 1

    print(f"\n   Retrieval breakdown:")
    for provider, count in sorted(provider_counts.items(), key=lambda x: x[1], reverse=True):
        pct = count / len(sources) * 100 if sources else 0
        print(f"     - {provider:25} {count:2} docs ({pct:5.1f}%)")

    # Check ML presence
    ml_sources = [s for s in sources if 'ml' in s.get('type', '').lower()]
    if ml_sources:
        print(f"\n   [OK] ML predictions present ({len(ml_sources)} documents)")
    else:
        print(f"\n   [WARNING] ML predictions not retrieved")

    # Check news dominance
    news_count = provider_counts.get('news_api', 0)
    news_pct = news_count / len(sources) * 100 if sources else 0
    if news_pct < 40:
        print(f"   [OK] News articles are {news_pct:.1f}% of results (reduced from ~57%)")
    elif news_pct > 50:
        print(f"   [WARNING] News still dominates at {news_pct:.1f}%")
    else:
        print(f"   [INFO] News articles are {news_pct:.1f}% of results")

except Exception as e:
    print(f"   [FAIL] {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Summary
print("\n" + "=" * 80)
print("VERIFICATION SUMMARY")
print("=" * 80)

checks = [
    ("ChromaDB working", vector_store.use_chromadb if hasattr(vector_store, 'use_chromadb') else False),
    ("News reduced to 12", max_articles == 12),
    ("Documents indexed", docs > 0),
    ("ML data retrieved", len(ml_sources) > 0),
    ("News dominance reduced", news_pct < 50),
]

passed = sum(1 for _, status in checks if status)
total = len(checks)

print(f"\nTests passed: {passed}/{total}\n")

for check_name, status in checks:
    symbol = "[OK]" if status else "[FAIL]"
    print(f"{symbol} {check_name}")

if passed == total:
    print("\n" + "=" * 80)
    print("ALL VERIFICATIONS PASSED!")
    print("=" * 80)
    sys.exit(0)
else:
    print("\n" + "=" * 80)
    print(f"SOME CHECKS FAILED ({total - passed} failures)")
    print("=" * 80)
    sys.exit(1)
