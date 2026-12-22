"""Debug script for TWSE institutional data fetch"""
from datetime import datetime, timedelta
import requests
import json

date = (datetime.now() - timedelta(days=1)).strftime('%Y%m%d')
url = 'https://www.twse.com.tw/rwd/zh/fund/T86'
params = {'date': date, 'selectType': 'ALL', 'response': 'json'}
headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}

output = []
output.append(f"Testing TWSE API for date: {date}")
output.append(f"URL: {url}")
output.append("")

try:
    r = requests.get(url, params=params, headers=headers, timeout=8)
    output.append(f"Status Code: {r.status_code}")

    if r.status_code == 200:
        data = r.json()
        output.append(f"\nResponse keys: {list(data.keys())}")

        if 'stat' in data:
            stat_value = data['stat']
            output.append(f"Stat: {stat_value}")
            if stat_value != 'OK':
                output.append(f"WARNING: Stat is not OK - likely no data available")

        if 'data' in data:
            output.append(f"Number of data rows: {len(data['data']) if data['data'] else 0}")
            if data['data']:
                output.append(f"First row sample: {data['data'][0][:3] if len(data['data'][0]) > 3 else data['data'][0]}")
        else:
            output.append("No 'data' key in response")

        if 'fields' in data:
            output.append(f"Fields: {data['fields'][:5] if len(data['fields']) > 5 else data['fields']}")

        # Test with stock 1605
        symbol = "1605"
        output.append(f"\nLooking for symbol {symbol}...")
        if 'data' in data and data['data']:
            for row in data['data']:
                stock_code = row[0].strip() if len(row) > 0 else ""
                if stock_code == symbol:
                    output.append(f"Found {symbol}!")
                    output.append(f"Row data: {row}")
                    break
            else:
                output.append(f"Symbol {symbol} not found in data")
                output.append(f"Sample stock codes: {[row[0] for row in data['data'][:10]]}")
        else:
            output.append("No data array to search")

        # Write full JSON to file for inspection
        with open('twse_response.json', 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        output.append("\nFull response saved to twse_response.json")

except Exception as e:
    output.append(f"Error: {e}")
    import traceback
    output.append(traceback.format_exc())

# Write to file to avoid encoding issues
with open('twse_debug_output.txt', 'w', encoding='utf-8') as f:
    f.write('\n'.join(output))

print("Results written to twse_debug_output.txt")
