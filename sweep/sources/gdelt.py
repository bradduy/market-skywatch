from __future__ import annotations
import httpx

BASE = "https://api.gdeltproject.org/api/v2/doc/doc"

async def fetch() -> dict:
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.get(BASE, params={
                "query": "Vietnam economy finance",
                "mode": "artlist",
                "maxrecords": "25",
                "format": "json",
                "timespan": "24h",
            })
            r.raise_for_status()
            articles = r.json().get("articles", [])
            return {
                "total_articles": len(articles),
                "vn_events": [{"title": a.get("title", ""), "url": a.get("url", ""), "date": a.get("seendate", "")} for a in articles[:10]],
            }
    except Exception as e:
        return {"error": str(e)}
