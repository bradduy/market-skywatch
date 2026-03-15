from __future__ import annotations
import ccxt.async_support as ccxt

async def fetch() -> dict:
    exchange = ccxt.binance()
    try:
        rates = await exchange.fetch_funding_rates()
        results = []
        for symbol, data in rates.items():
            rate = data.get("fundingRate")
            if rate is None:
                continue
            rate_f = float(rate) * 100
            results.append({
                "symbol": symbol,
                "rate": round(rate_f, 4),
                "signal": "squeeze_risk" if rate_f < -0.05 else ("overleveraged_longs" if rate_f > 0.1 else "neutral"),
            })
        return {"funding": sorted(results, key=lambda x: abs(x["rate"]), reverse=True)[:20]}
    except Exception as e:
        return {"error": str(e)}
    finally:
        await exchange.close()
