"""
Test script for FinMind advanced volume indicators
"""
import sys
from pathlib import Path

# Add ai_system/rag to path
sys.path.insert(0, str(Path(__file__).parent / 'ai_system' / 'rag'))

from data_providers.finmind_provider import FinMindProvider

def test_volume_indicators():
    """Test FinMind volume indicators for TSMC (2330)"""

    # Initialize provider
    print("Initializing FinMind provider...")
    provider = FinMindProvider()
    print(f"Provider enabled: {provider.enabled}")

    if not provider.enabled:
        print("ERROR: FinMind provider is not enabled!")
        return

    # Fetch data for TSMC (2330)
    print("\nFetching data for TSMC (2330)...")
    data = provider.fetch_data('2330')
    print(f"Data status: {data.get('status')}")

    # Check technical indicators
    if 'technical_indicators' in data:
        indicators = data['technical_indicators']
        print(f"\nTotal indicators: {len(indicators)}")

        print("\n" + "="*60)
        print("ADVANCED VOLUME INDICATORS")
        print("="*60)

        # Define expected volume indicators
        volume_indicators = [
            ('obv', 'OBV (On-Balance Volume)'),
            ('obv_trend', 'OBV Trend'),
            ('ad_line', 'A/D Line (Accumulation/Distribution)'),
            ('ad_trend', 'A/D Trend'),
            ('cmf', 'Chaikin Money Flow'),
            ('cmf_signal', 'CMF Signal'),
            ('vpt', 'Volume Price Trend'),
            ('vpt_trend', 'VPT Trend'),
            ('volume_oscillator', 'Volume Oscillator'),
            ('vol_osc_signal', 'Volume Oscillator Signal'),
            ('volume_surge', 'Volume Surge Detected'),
            ('volume_z_score', 'Volume Z-Score'),
            ('volume_surge_level', 'Volume Surge Level')
        ]

        found_count = 0
        for key, label in volume_indicators:
            if key in indicators:
                value = indicators[key]
                if isinstance(value, float):
                    print(f"[OK] {label}: {value:,.2f}")
                else:
                    print(f"[OK] {label}: {value}")
                found_count += 1
            else:
                print(f"[MISSING] {label}: NOT FOUND")

        print("\n" + "="*60)
        print(f"Found {found_count}/{len(volume_indicators)} volume indicators")
        print("="*60)

        # Test RAG formatting
        print("\n" + "="*60)
        print("RAG DOCUMENT FORMATTING TEST")
        print("="*60)

        documents = provider.format_for_rag(data, '2330')
        print(f"\nGenerated {len(documents)} RAG documents")

        # Find technical indicators document
        tech_doc = None
        for doc in documents:
            if doc['metadata'].get('type') == 'technical_indicators':
                tech_doc = doc
                break

        if tech_doc:
            print("\nTechnical Indicators Document Preview:")
            print("-" * 60)
            lines = tech_doc['text'].split('\n')
            # Show lines containing volume indicators
            volume_lines = [line for line in lines if any(term in line.lower() for term in ['obv', 'volume', 'cmf', 'vpt', 'chaikin', 'accumulation'])]
            for line in volume_lines:
                print(line)
        else:
            print("ERROR: No technical indicators document found!")

    else:
        print("ERROR: No technical indicators found in data!")
        print(f"Available keys: {list(data.keys())}")

if __name__ == "__main__":
    test_volume_indicators()
