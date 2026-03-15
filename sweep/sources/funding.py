from __future__ import annotations
import httpx

FAPI = "https://fapi.binance.com/fapi/v1/premiumIndex"


async def fetch() -> dict:
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(FAPI)
            r.raise_for_status()
        results = []
        for row in r.json():
            rate_str = row.get("lastFundingRate")
            if rate_str is None:
                continue
            rate_f = float(rate_str) * 100
            results.append({
                "symbol": row["symbol"],
                "rate": round(rate_f, 4),
                "signal": (
                    "squeeze_risk" if rate_f < -0.05
                    else "overleveraged_longs" if rate_f > 0.1
                    else "neutral"
                ),
            })
        return {"funding": sorted(results, key=lambda x: abs(x["rate"]), reverse=True)[:20]}
    except Exception as e:
        return {"error": str(e)}
