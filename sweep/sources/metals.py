from __future__ import annotations
import asyncio
import yfinance as yf

TICKERS = {"gold": "GC=F", "silver": "SI=F"}

async def fetch() -> dict:
    def _fetch():
        result = {}
        for name, ticker in TICKERS.items():
            try:
                t = yf.Ticker(ticker)
                info = t.fast_info
                result[name] = {
                    "price": round(float(info.last_price), 2),
                    "change_pct": round(
                        (float(info.last_price) - float(info.previous_close)) / float(info.previous_close) * 100, 2
                    ) if info.previous_close else 0,
                }
            except Exception as e:
                result[name] = {"error": str(e)}
        return result
    return await asyncio.to_thread(_fetch)
