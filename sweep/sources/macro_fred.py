from __future__ import annotations
import httpx
from config import settings

BASE = "https://api.stlouisfed.org/fred/series/observations"

SERIES = [
    ("DGS2",     "US 2Y Yield"),
    ("DGS10",    "US 10Y Yield"),
    ("DGS30",    "US 30Y Yield"),
    ("FEDFUNDS", "Fed Funds Rate"),
    ("VIXCLS",   "VIX"),
    ("BAMLH0A0HYM2", "HY Spread"),
    ("CPIAUCSL", "CPI"),
    ("UNRATE",   "Unemployment"),
    ("M2SL",     "M2 Money Supply"),
]

async def fetch() -> dict:
    if not settings.fred_api_key:
        return {"error": "FRED_API_KEY not set"}
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            indicators = []
            for series_id, label in SERIES:
                r = await client.get(BASE, params={
                    "series_id": series_id,
                    "api_key": settings.fred_api_key,
                    "file_type": "json",
                    "sort_order": "desc",
                    "limit": 13,
                })
                r.raise_for_status()
                obs = [o for o in r.json().get("observations", []) if o["value"] != "."]
                if not obs:
                    continue
                latest = float(obs[0]["value"])
                prev = float(obs[1]["value"]) if len(obs) > 1 else latest
                indicators.append({
                    "id": series_id,
                    "label": label,
                    "value": latest,
                    "date": obs[0]["date"],
                    "mom_change": round(latest - prev, 4),
                    "recent": [float(o["value"]) for o in obs[:13]],
                })
            vals = {i["id"]: i["value"] for i in indicators}
            curve_spread = round(vals.get("DGS10", 0) - vals.get("DGS2", 0), 3)
            return {"indicators": indicators, "curve_spread": curve_spread}
    except Exception as e:
        return {"error": str(e)}
