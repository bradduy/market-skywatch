from __future__ import annotations
import time
import httpx

async def fetch() -> dict:
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(
                "https://dchart-api.vndirect.com.vn/dchart/history",
                params={"resolution": "D", "symbol": "VNINDEX", "from": _days_ago(30), "to": _now()},
            )
            r.raise_for_status()
            data = r.json()
            closes = data.get("c", [])
            volumes = data.get("v", [])
            times = data.get("t", [])
            if not closes:
                return {"error": "no data"}
            price = closes[-1]
            prev = closes[-2] if len(closes) > 1 else price
            return {
                "price": round(price, 2),
                "change_pct": round((price - prev) / prev * 100, 2) if prev else 0,
                "volume": volumes[-1] if volumes else 0,
                "ohlc": [{"t": t, "c": c} for t, c in zip(times[-30:], closes[-30:])],
            }
    except Exception as e:
        return {"error": str(e)}

def _now() -> int:
    return int(time.time())

def _days_ago(n: int) -> int:
    return int(time.time()) - n * 86400
