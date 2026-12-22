"""
Test all data providers to ensure they're working correctly
"""
import sys
import os
sys.path.insert(0, os.path.abspath('ai_system'))

import logging
logging.basicConfig(level=logging.INFO, format='%(name)s - %(message)s')

from rag.config import ModularRAGConfig
from rag.data_aggregator import DataAggregator

# Test stocks - mix of stocks with and potentially without ML data
TEST_STOCKS = ["2330", "3661", "2317"]

print("=" * 80)
print("TESTING ALL DATA PROVIDERS")
print("=" * 80)

config = ModularRAGConfig()
aggregator = DataAggregator(config)

print(f"\nEnabled providers: {list(aggregator.providers.keys())}")
print(f"Total providers: {len(aggregator.providers)}\n")

all_results = {}

for stock_id in TEST_STOCKS:
    print("\n" + "=" * 80)
    print(f"Testing Stock: {stock_id}")
    print("=" * 80)

    result = aggregator.aggregate_data(stock_id, parallel=False)

    all_results[stock_id] = result

    print(f"\nAggregation Success: {result.success}")
    print(f"Total Documents: {len(result.documents)}")
    print(f"Successful Providers: {len([p for p in result.provider_results.values() if p.is_success()])}/{len(result.provider_results)}")

    print("\n--- Provider Results ---")
    for provider_name, provider_result in result.provider_results.items():
        status_symbol = "[OK]" if provider_result.is_success() else "[FAIL]" if provider_result.status.value == "failed" else "[PARTIAL]"
        doc_count = len(provider_result.documents) if provider_result.documents else 0

        print(f"{status_symbol} {provider_name:25} Status: {provider_result.status.value:10} Docs: {doc_count:3}")

        if provider_result.error:
            print(f"    Error: {provider_result.error}")

        # Show document types for successful providers
        if provider_result.documents and doc_count > 0:
            doc_types = [d.get('metadata', {}).get('type', 'unknown') for d in provider_result.documents]
            unique_types = list(set(doc_types))
            print(f"    Document types: {', '.join(unique_types[:5])}" + ("..." if len(unique_types) > 5 else ""))

    # Check for specific provider types
    print("\n--- Document Type Analysis ---")
    doc_types = {}
    for doc in result.documents:
        doc_type = doc.get('metadata', {}).get('type', 'unknown')
        provider = doc.get('metadata', {}).get('data_provider', 'unknown')

        if doc_type not in doc_types:
            doc_types[doc_type] = []
        doc_types[doc_type].append(provider)

    print(f"Unique document types: {len(doc_types)}")
    for doc_type, providers in sorted(doc_types.items()):
        print(f"  - {doc_type:30} (from {providers[0]})")

    # Check for critical data types
    critical_types = ['ml_prediction', 'realtime_price', 'technical_indicators', 'institutional_trading']
    print("\n--- Critical Data Types Check ---")
    for critical_type in critical_types:
        has_it = critical_type in doc_types
        symbol = "[OK]" if has_it else "[MISSING]"
        print(f"{symbol} {critical_type}")

print("\n" + "=" * 80)
print("SUMMARY ACROSS ALL STOCKS")
print("=" * 80)

# Summary table
print(f"\n{'Stock':<10} {'Total Docs':<12} {'Success Rate':<15} {'ML Data':<10} {'Price Data':<12}")
print("-" * 70)

for stock_id, result in all_results.items():
    total_docs = len(result.documents)
    success_count = len([p for p in result.provider_results.values() if p.is_success()])
    total_providers = len(result.provider_results)
    success_rate = f"{success_count}/{total_providers}"

    doc_types = [d.get('metadata', {}).get('type', '') for d in result.documents]
    has_ml = "YES" if any('ml' in t.lower() for t in doc_types) else "NO"
    has_price = "YES" if any('price' in t.lower() for t in doc_types) else "NO"

    print(f"{stock_id:<10} {total_docs:<12} {success_rate:<15} {has_ml:<10} {has_price:<12}")

# Check for provider consistency issues
print("\n" + "=" * 80)
print("PROVIDER CONSISTENCY CHECK")
print("=" * 80)

provider_stats = {}
for stock_id, result in all_results.items():
    for provider_name, provider_result in result.provider_results.items():
        if provider_name not in provider_stats:
            provider_stats[provider_name] = {
                'success': 0,
                'partial': 0,
                'failed': 0,
                'total': 0
            }

        provider_stats[provider_name]['total'] += 1
        if provider_result.status.value == 'success':
            provider_stats[provider_name]['success'] += 1
        elif provider_result.status.value == 'partial':
            provider_stats[provider_name]['partial'] += 1
        else:
            provider_stats[provider_name]['failed'] += 1

print(f"\n{'Provider':<25} {'Success':<10} {'Partial':<10} {'Failed':<10} {'Reliability':<12}")
print("-" * 70)

for provider_name, stats in sorted(provider_stats.items()):
    reliability = f"{stats['success']}/{stats['total']}"
    reliability_pct = f"({stats['success']/stats['total']*100:.0f}%)"

    status = "[OK]" if stats['failed'] == 0 else "[WARN]" if stats['success'] > stats['failed'] else "[FAIL]"

    print(f"{status} {provider_name:<22} {stats['success']:<10} {stats['partial']:<10} {stats['failed']:<10} {reliability:<6} {reliability_pct}")

print("\n" + "=" * 80)
print("POTENTIAL ISSUES")
print("=" * 80)

issues = []

# Check for providers with high failure rates
for provider_name, stats in provider_stats.items():
    if stats['failed'] > 0:
        issues.append(f"Provider '{provider_name}' has {stats['failed']} failures out of {stats['total']} attempts")

# Check for stocks missing critical data
for stock_id, result in all_results.items():
    doc_types = [d.get('metadata', {}).get('type', '') for d in result.documents]

    if not any('ml' in t.lower() for t in doc_types):
        issues.append(f"Stock {stock_id} is missing ML prediction data")

    if not any('price' in t.lower() for t in doc_types):
        issues.append(f"Stock {stock_id} is missing price data")

    if len(result.documents) < 15:
        issues.append(f"Stock {stock_id} has very few documents ({len(result.documents)}) - may have insufficient data")

if issues:
    for i, issue in enumerate(issues, 1):
        print(f"{i}. {issue}")
else:
    print("No critical issues detected!")

print("\n" + "=" * 80)
print("TEST COMPLETE")
print("=" * 80)
