import yfinance as yf
import requests
from datetime import datetime, timedelta

def fetch_yahoo_data(stock_id):
    try:
        ticker = yf.Ticker(stock_id + ".TW") 
        info = ticker.info
        
        end_date = datetime.today()
        start_date = end_date - timedelta(days=180)
        hist = ticker.history(start=start_date, end=end_date)

        dates = [str(date.date()) for date in hist.index]
        prices = [round(price, 2) for price in hist['Close']]

        return {
            "currentPrice": info.get("currentPrice", "N/A"),
            "marketCap": info.get("marketCap", "N/A"),
            "forwardPE": info.get("forwardPE", "N/A"),
            "dividendYield": info.get("dividendYield", "N/A"),
            "sector": info.get("sector", "N/A"),
            "summary": info.get("longBusinessSummary", "N/A"),
            "price_history":{
                "dates": dates,
                "prices": prices
            }
        }
    except Exception as e:
        return {"error": str(e)}
