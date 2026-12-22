"""
Compare .info property vs get_info() method in yfinance
"""
import yfinance as yf

def compare_methods():
    """Compare both methods"""
    symbol = "2330.TW"
    ticker = yf.Ticker(symbol)

    print(f"Testing {symbol} with yfinance {yf.__version__}")
    print("=" * 60)

    # Test .info property
    print("\n1. Testing .info property (old API):")
    try:
        info_property = ticker.info
        print(f"   [OK] .info returned: {type(info_property)}")
        print(f"   Keys: {len(info_property) if info_property else 0}")
    except Exception as e:
        print(f"   [FAIL] {e}")

    # Test get_info() method
    print("\n2. Testing get_info() method (new API):")
    try:
        info_method = ticker.get_info()
        print(f"   [OK] get_info() returned: {type(info_method)}")
        print(f"   Keys: {len(info_method) if info_method else 0}")
    except Exception as e:
        print(f"   [FAIL] {e}")

    # Compare results
    print("\n3. Comparing both approaches:")
    try:
        if info_property == info_method:
            print("   [OK] Both return identical data")
        else:
            print("   [INFO] Data differs slightly")
            # Check sample field
            if 'currentPrice' in info_property and 'currentPrice' in info_method:
                print(f"   .info currentPrice: {info_property.get('currentPrice')}")
                print(f"   get_info() currentPrice: {info_method.get('currentPrice')}")
    except Exception:
        print("   [INFO] Could not compare")

    print("\n4. Recommendation:")
    print("   Use get_info() method - it's the official API in yfinance 0.2.x")
    print("   The .info property may be deprecated in future versions")

if __name__ == "__main__":
    compare_methods()
