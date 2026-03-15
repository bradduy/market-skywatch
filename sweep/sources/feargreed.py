from __future__ import annotations
import httpx

URL = "https://api.alternative.me/fng/?limit=7"

async def fetch() -> dict:
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(URL)
            r.raise_for_status()
            data = r.json()["data"]
            latest = data[0]
            return {
                "value": int(latest["value"]),
                "classification": latest["value_classification"],
                "history": [
                    {"value": int(d["value"]), "classification": d["value_classification"]}
                    for d in data
                ],
            }
    except Exception as e:
        return {"error": str(e)}
