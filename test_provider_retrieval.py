"""
Test that all provider data is being retrieved correctly from ChromaDB
"""
import sys
import os
sys.path.insert(0, os.path.abspath('ai_system'))

import logging
logging.basicConfig(level=logging.WARNING)

from rag.modular_stock_rag import modular_stock_rag

TEST_STOCK = "2330"  # Stock with all providers working

print("=" * 80)
print("TESTING PROVIDER DATA RETRIEVAL")
print("=" * 80)

# Initialize RAG system
print("\n1. Initializing RAG system...")
rag_system = modular_stock_rag()

# Index the stock
print(f"\n2. Indexing stock {TEST_STOCK}...")
indexing_result = rag_system['indexing_pipeline'].run({'symbol': TEST_STOCK})

if indexing_result.get('success'):
    docs_added = indexing_result.get('documents_added', 0)
    print(f"   Successfully indexed {docs_added} documents")
else:
    print(f"   [ERROR] Indexing failed: {indexing_result.get('error')}")
    sys.exit(1)

# Test different query types to see what gets retrieved
test_queries = [
    ("General analysis", f"Should I buy stock {TEST_STOCK}?"),
    ("ML specific", f"What is the ML model prediction for stock {TEST_STOCK}?"),
    ("Technical specific", f"What are the technical indicators for stock {TEST_STOCK}?"),
    ("News specific", f"What is the latest news about stock {TEST_STOCK}?"),
    ("Fundamental specific", f"What are the financial ratios for stock {TEST_STOCK}?"),
    ("Price specific", f"What is the current price of stock {TEST_STOCK}?"),
]

print(f"\n3. Testing retrieval with different queries...")
print("=" * 80)

all_doc_types_retrieved = set()
provider_retrieval_count = {}

for query_type, query in test_queries:
    print(f"\n--- Query Type: {query_type} ---")
    print(f"Query: {query}")

    result = rag_system['query_pipeline'].run({
        'query': query,
        'symbol': TEST_STOCK
    })

    sources = result.get('sources', [])
    print(f"Documents retrieved: {len(sources)}")

    # Analyze what was retrieved
    doc_types = {}
    providers = {}

    for source in sources:
        doc_type = source.get('type', 'unknown')
        provider = source.get('provider', 'unknown')

        all_doc_types_retrieved.add(doc_type)

        if doc_type not in doc_types:
            doc_types[doc_type] = 0
        doc_types[doc_type] += 1

        if provider not in providers:
            providers[provider] = 0
        providers[provider] += 1

        if provider not in provider_retrieval_count:
            provider_retrieval_count[provider] = 0
        provider_retrieval_count[provider] += 1

    # Show top document types retrieved
    print(f"\nTop document types:")
    for doc_type, count in sorted(doc_types.items(), key=lambda x: x[1], reverse=True)[:10]:
        print(f"  - {doc_type:30} ({count} docs)")

    # Show providers
    print(f"\nProviders represented:")
    for provider, count in sorted(providers.items(), key=lambda x: x[1], reverse=True):
        print(f"  - {provider:25} ({count} docs)")

print("\n" + "=" * 80)
print("RETRIEVAL SUMMARY")
print("=" * 80)

print(f"\nUnique document types retrieved across all queries: {len(all_doc_types_retrieved)}")
for doc_type in sorted(all_doc_types_retrieved):
    print(f"  - {doc_type}")

print(f"\n\nProvider retrieval frequency (total across all queries):")
for provider, count in sorted(provider_retrieval_count.items(), key=lambda x: x[1], reverse=True):
    print(f"  {provider:25} {count:3} retrievals")

# Check if all critical providers are represented
critical_providers = ['yu_cheng_predictor', 'twse', 'finmind', 'news_api', 'fred']
missing_providers = [p for p in critical_providers if p not in provider_retrieval_count]

print("\n" + "=" * 80)
print("CRITICAL PROVIDER CHECK")
print("=" * 80)

for provider in critical_providers:
    count = provider_retrieval_count.get(provider, 0)
    status = "[OK]" if count > 0 else "[MISSING]"
    print(f"{status} {provider:25} {count} retrievals")

if missing_providers:
    print(f"\n[WARNING] These critical providers were never retrieved: {', '.join(missing_providers)}")
    print("This might indicate:")
    print("  - Low semantic similarity scores for their documents")
    print("  - Documents not indexed properly")
    print("  - Need to adjust retrieval k value or search strategy")
else:
    print("\n[OK] All critical providers successfully retrieved!")

print("\n" + "=" * 80)
print("TEST COMPLETE")
print("=" * 80)
