from __future__ import annotations
import httpx

URL = "https://www.sbv.gov.vn/TyGia/api/ExchangeRate"

async def fetch() -> dict:
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(URL)
            r.raise_for_status()
            rows = r.json()
            rates = {}
            for row in rows:
                code = row.get("CurrencyCode", "").upper()
                transfer = row.get("Transfer") or row.get("Sell") or "0"
                if code in ("USD", "EUR"):
                    rates[code.lower()] = float(str(transfer).replace(",", ""))
            return rates
    except Exception as e:
        return {"error": str(e)}
