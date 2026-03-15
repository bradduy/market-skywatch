from __future__ import annotations
import asyncio
import yfinance as yf

TICKERS = {"dxy": "DX-Y.NYB", "eurusd": "EURUSD=X", "usdjpy": "JPY=X", "usdcny": "CNY=X"}

async def fetch() -> dict:
    def _fetch():
        result = {}
        for name, ticker in TICKERS.items():
            try:
                t = yf.Ticker(ticker)
                info = t.fast_info
                result[name] = {
                    "value": round(float(info.last_price), 4),
                    "change": round(float(info.last_price) - float(info.previous_close), 4) if info.previous_close else 0,
                }
            except Exception as e:
                result[name] = {"error": str(e)}
        return result
    return await asyncio.to_thread(_fetch)
