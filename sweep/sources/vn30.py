from __future__ import annotations
import httpx

async def fetch() -> dict:
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(
                "https://dchart-api.vndirect.com.vn/dchart/v2/instrument/symbolList",
                params={"watchlist": "VN30"},
                headers={"Accept": "application/json"},
            )
            r.raise_for_status()
            rows = r.json().get("data", [])
            result = []
            for row in rows[:30]:
                result.append({
                    "ticker": row.get("code", ""),
                    "price": row.get("lastPrice", 0),
                    "change_pct": row.get("change", 0),
                    "foreign_net": row.get("foreignNetBuySell", 0),
                })
            return {"stocks": result}
    except Exception as e:
        return {"error": str(e)}
