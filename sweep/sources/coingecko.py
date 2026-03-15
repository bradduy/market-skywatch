from __future__ import annotations
import httpx
from config import settings

BASE = "https://api.coingecko.com/api/v3"
ID_MAP = {
    "BTC": "bitcoin", "ETH": "ethereum", "BNB": "binancecoin",
    "SOL": "solana", "XRP": "ripple", "ADA": "cardano",
    "AVAX": "avalanche-2", "DOT": "polkadot", "MATIC": "matic-network",
}

async def fetch(symbols: list[str] | None = None) -> dict:
    syms = symbols or settings.crypto_watchlist
    ids = ",".join(ID_MAP.get(s, s.lower()) for s in syms)
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(
                f"{BASE}/coins/markets",
                params={"vs_currency": "usd", "ids": ids, "per_page": 50, "page": 1},
            )
            r.raise_for_status()
            rows = r.json()
            id_to_sym = {v: k for k, v in ID_MAP.items()}
            prices = [
                {
                    "symbol": id_to_sym.get(row["id"], row["symbol"].upper()),
                    "price": row["current_price"],
                    "change_24h": row.get("price_change_percentage_24h", 0),
                    "mcap": row.get("market_cap", 0),
                    "volume": row.get("total_volume", 0),
                }
                for row in rows
            ]
            return {"prices": prices}
    except Exception as e:
        return {"error": str(e)}
