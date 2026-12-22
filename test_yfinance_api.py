"""
Test yfinance API with the new get_info() method
"""
import yfinance as yf

def test_yfinance_api():
    """Test if get_info() works properly"""

    print("Testing yfinance API methods...")
    print(f"yfinance version: {yf.__version__}")
    print()

    # Test with TSMC (2330.TW)
    symbol = "2330.TW"
    print(f"Testing with {symbol}...")

    try:
        ticker = yf.Ticker(symbol)
        print("[OK] Created Ticker object")

        # Test get_info() method
        try:
            info = ticker.get_info()
            print(f"[OK] get_info() returned: {type(info)}")
            if info:
                print(f"  Keys available: {len(info)} fields")
                # Show sample fields
                sample_keys = ['symbol', 'longName', 'currentPrice', 'marketCap', 'trailingPE']
                print(f"  Sample data:")
                for key in sample_keys:
                    if key in info:
                        print(f"    {key}: {info[key]}")
            else:
                print("  WARNING: get_info() returned empty dict")
        except AttributeError as e:
            print(f"[FAIL] get_info() method not available: {e}")
            print("  Trying .info property instead...")
            try:
                info = ticker.info
                print(f"[OK] .info property works: {type(info)}")
                if info:
                    print(f"  Keys available: {len(info)} fields")
            except Exception as e2:
                print(f"[FAIL] .info property also failed: {e2}")
        except Exception as e:
            print(f"[FAIL] get_info() failed: {e}")

        # Check available methods
        print()
        print("Available Ticker methods/properties:")
        methods = [m for m in dir(ticker) if not m.startswith('_')]
        info_related = [m for m in methods if 'info' in m.lower() or 'get' in m.lower()]
        print(f"  Info-related: {info_related[:10]}")

    except Exception as e:
        print(f"[FAIL] Failed to create Ticker: {e}")

if __name__ == "__main__":
    test_yfinance_api()
