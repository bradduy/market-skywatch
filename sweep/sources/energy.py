from __future__ import annotations
import httpx
from config import settings

BASE = "https://api.eia.gov/v2"

async def fetch() -> dict:
    if not settings.eia_api_key:
        return {"error": "EIA_API_KEY not set"}
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            async def get_series(series_id: str):
                r = await client.get(
                    f"{BASE}/seriesid/{series_id}",
                    params={"api_key": settings.eia_api_key, "out": "json"},
                )
                r.raise_for_status()
                data = r.json().get("response", {}).get("data", [])
                return data[0]["value"] if data else None

            wti = await get_series("PET.RWTC.W")
            brent = await get_series("PET.RBRTE.W")
            natgas = await get_series("NG.RNGWHHD.W")
            return {
                "wti": float(wti) if wti else None,
                "brent": float(brent) if brent else None,
                "natgas": float(natgas) if natgas else None,
            }
    except Exception as e:
        return {"error": str(e)}
