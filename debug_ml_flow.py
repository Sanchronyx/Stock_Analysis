"""
Debug script to trace ML data flow from provider -> ChromaDB -> retrieval -> AI context
"""
import sys
import os
sys.path.insert(0, os.path.abspath('ai_system'))

import logging
logging.basicConfig(level=logging.INFO, format='%(name)s - %(levelname)s - %(message)s')

from rag.config import ModularRAGConfig
from rag.data_aggregator import DataAggregator
from rag.vector_stores.vector_store_factory import VectorStoreFactory
from rag.embeddings.embedding_factory import EmbeddingFactory

STOCK_ID = "3661"

print("=" * 80)
print("STEP 1: Test ML Provider Data Fetching")
print("=" * 80)

from rag.data_providers.yu_cheng_provider import YuChengPredictorProvider

provider = YuChengPredictorProvider()
raw_data = provider.fetch_data(STOCK_ID)

if raw_data:
    print(f"[OK] ML provider returned data")
    print(f"  Latest prediction: {raw_data.get('latest_prediction')}")
    formatted_docs = provider.format_for_rag(raw_data, STOCK_ID)
    print(f"  Formatted documents: {len(formatted_docs)}")
    for i, doc in enumerate(formatted_docs):
        print(f"    Doc {i+1}: type={doc['metadata']['type']}, length={len(doc['text'])} chars")
        print(f"    Preview: {doc['text'][:150]}...")
else:
    print(f"[FAIL] ML provider returned None - STOPPING HERE")
    sys.exit(1)

print("\n" + "=" * 80)
print("STEP 2: Test Data Aggregation")
print("=" * 80)

config = ModularRAGConfig()
aggregator = DataAggregator(config)

result = aggregator.aggregate_data(STOCK_ID, parallel=False)

print(f"Success: {result.success}")
print(f"Total documents: {len(result.documents)}")
print(f"Provider results: {list(result.provider_results.keys())}")

ml_docs = [d for d in result.documents if 'ml' in d.get('metadata', {}).get('type', '').lower()]
print(f"\nML documents in aggregation: {len(ml_docs)}")
if ml_docs:
    for doc in ml_docs:
        print(f"  - {doc['metadata']['type']}: {len(doc['text'])} chars")
        print(f"    Preview: {doc['text'][:100]}...")
else:
    print("  [FAIL] NO ML DOCUMENTS IN AGGREGATION - PROBLEM FOUND!")
    print("\nYu Cheng provider result:")
    yc_result = result.provider_results.get('yu_cheng_predictor')
    if yc_result:
        print(f"  Status: {yc_result.status}")
        print(f"  Documents: {len(yc_result.documents)}")
        print(f"  Error: {yc_result.error}")
    sys.exit(1)

print("\n" + "=" * 80)
print("STEP 3: Test ChromaDB Indexing")
print("=" * 80)

# Clear existing data for this stock
vector_store = VectorStoreFactory.create(config)
embedding_model = EmbeddingFactory.create(config)

print(f"Vector store type: {type(vector_store).__name__}")

# Try to delete existing documents for this stock
try:
    vector_store.delete(filter={"symbol": STOCK_ID})
    print(f"[OK] Cleared existing data for {STOCK_ID}")
except Exception:
    print(f"  (No existing data to clear)")

# Index the documents
print(f"\nIndexing {len(result.documents)} documents...")
indexed_count = 0
for doc in result.documents:
    try:
        # Create embedding
        embedding = embedding_model.embed_query(doc['text'])

        # Add to vector store
        vector_store.add_documents(
            documents=[doc],
            embeddings=[embedding]
        )
        indexed_count += 1

        # Check if it's an ML document
        if 'ml' in doc.get('metadata', {}).get('type', '').lower():
            print(f"  [OK] Indexed ML document: {doc['metadata']['type']}")
    except Exception as e:
        print(f"  [FAIL] Failed to index document: {e}")

print(f"\n[OK] Successfully indexed {indexed_count}/{len(result.documents)} documents")

print("\n" + "=" * 80)
print("STEP 4: Test ChromaDB Retrieval")
print("=" * 80)

# Test different query variations
queries = [
    f"ML prediction for stock {STOCK_ID}",
    f"Machine learning model analysis for {STOCK_ID}",
    f"Should I buy stock {STOCK_ID}?",
    f"Comprehensive investment analysis for stock {STOCK_ID}"
]

for query in queries:
    print(f"\nQuery: '{query}'")

    # Test without filter
    results = vector_store.search(query=query, k=20, search_type="similarity")
    print(f"  Results (no filter): {len(results)}")

    ml_results = [r for r in results if 'ml' in r.get('metadata', {}).get('type', '').lower()]
    print(f"  ML results: {len(ml_results)}")

    if ml_results:
        for r in ml_results:
            print(f"    [OK] {r['metadata']['type']} (similarity: {r.get('similarity', 'N/A')})")

    # Test with symbol filter
    results_filtered = vector_store.search(
        query=query,
        k=20,
        search_type="similarity",
        filter={"symbol": STOCK_ID}
    )
    print(f"  Results (with symbol filter): {len(results_filtered)}")

    ml_results_filtered = [r for r in results_filtered if 'ml' in r.get('metadata', {}).get('type', '').lower()]
    print(f"  ML results (filtered): {len(ml_results_filtered)}")

print("\n" + "=" * 80)
print("STEP 5: Check Top-K Retrieved Documents")
print("=" * 80)

analysis_query = f"Should I buy stock {STOCK_ID}? Provide comprehensive analysis including ML predictions."
print(f"Query: '{analysis_query}'")

retrieved = vector_store.search(query=analysis_query, k=20, search_type="similarity")
print(f"\nTop 20 retrieved documents:")
for i, doc in enumerate(retrieved[:20], 1):
    metadata = doc.get('metadata', {})
    doc_type = metadata.get('type', 'unknown')
    similarity = doc.get('similarity', 0)
    print(f"  {i}. {doc_type} (similarity: {similarity:.4f})")

ml_count = sum(1 for d in retrieved if 'ml' in d.get('metadata', {}).get('type', '').lower())
print(f"\n{'[OK]' if ml_count > 0 else '[FAIL]'} ML documents in top-20: {ml_count}")

if ml_count == 0:
    print("\n[WARN]  PROBLEM: ML documents are being indexed but NOT retrieved in top-20!")
    print("   This suggests ML document embeddings have low semantic similarity to the query.")
    print("\n   Let's check the actual ML document embeddings...")

    # Find ML documents directly
    all_docs = vector_store.search(query="ML machine learning prediction model", k=100)
    ml_in_db = [d for d in all_docs if 'ml' in d.get('metadata', {}).get('type', '').lower()]
    print(f"\n   ML documents found in DB (top 100): {len(ml_in_db)}")
    if ml_in_db:
        for doc in ml_in_db:
            print(f"     - {doc['metadata']['type']}: similarity={doc.get('similarity', 0):.4f}")

print("\n" + "=" * 80)
print("STEP 6: Test Actual Backend Query Flow")
print("=" * 80)

# Import the actual agent
from agent.gemini_stock_agent import GeminiStockAgent

agent = GeminiStockAgent()

# Create a mock request
from agent.gemini_stock_agent import AnalysisRequest

request = AnalysisRequest(
    stock_id=STOCK_ID,
    analysis_type="stock_analysis",
    use_modular_rag=True
)

print(f"Testing backend analysis for {STOCK_ID}...")
print("This will show what context is actually passed to the AI.\n")

# We can't easily run async, so let's check the retrieval method directly
context, sources = agent._get_modular_rag_context(STOCK_ID, "Should I buy?")

print(f"Context length: {len(context)} characters")
print(f"Sources retrieved: {len(sources)}")

# Check for ML in context
if 'ML' in context or 'machine learning' in context.lower() or 'ml_prediction' in context.lower():
    print("[OK] ML data IS in the context passed to AI")
    ml_mentions = context.lower().count('ml ')
    print(f"  'ML' mentioned {ml_mentions} times")
else:
    print("[FAIL] ML data is NOT in the context passed to AI - PROBLEM FOUND!")

print("\nFirst 1000 chars of context:")
print("-" * 80)
print(context[:1000])
print("-" * 80)

print("\nSources breakdown:")
for i, source in enumerate(sources[:20], 1):
    print(f"  {i}. {source.get('type', 'unknown')}")

print("\n" + "=" * 80)
print("DIAGNOSIS COMPLETE")
print("=" * 80)
