from __future__ import annotations
import httpx

async def fetch() -> dict:
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get("https://api.llama.fi/protocols")
            r.raise_for_status()
            protocols = r.json()
            total_tvl = sum(p.get("tvl", 0) or 0 for p in protocols)
            top = sorted(protocols, key=lambda p: p.get("tvl", 0) or 0, reverse=True)[:10]
            return {
                "total_tvl": round(total_tvl / 1e9, 2),
                "protocols": [{"name": p["name"], "tvl_b": round((p.get("tvl") or 0) / 1e9, 2)} for p in top],
            }
    except Exception as e:
        return {"error": str(e)}
