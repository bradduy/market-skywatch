from __future__ import annotations
import httpx
from config import settings

BASE = "https://data-api.binance.vision/api/v3"
SYMBOL_MAP = {
    "BTC": "BTCUSDT", "ETH": "ETHUSDT", "BNB": "BNBUSDT",
    "SOL": "SOLUSDT", "XRP": "XRPUSDT", "ADA": "ADAUSDT",
    "AVAX": "AVAXUSDT", "DOT": "DOTUSDT", "MATIC": "MATICUSDT",
}


async def fetch(symbols: list[str] | None = None) -> dict:
    syms = symbols or settings.crypto_watchlist
    pairs = [SYMBOL_MAP.get(s, f"{s}USDT") for s in syms]
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            # 24h ticker for price + change
            r = await client.get(
                f"{BASE}/ticker/24hr",
                params={"symbols": str(pairs).replace("'", '"')},
            )
            r.raise_for_status()
            tickers = {row["symbol"]: row for row in r.json()}

            # klines for BTC and ETH (used by dashboard candlestick chart)
            ohlc: dict[str, list] = {}
            for sym, pair in zip(syms[:2], pairs[:2]):
                kr = await client.get(
                    f"{BASE}/klines",
                    params={"symbol": pair, "interval": "1D", "limit": 30},
                )
                if kr.status_code == 200:
                    ohlc[sym] = [
                        {"t": int(k[0]) // 1000, "o": float(k[1]),
                         "h": float(k[2]), "l": float(k[3]), "c": float(k[4]),
                         "v": float(k[5])}
                        for k in kr.json()
                    ]

        prices = []
        for sym, pair in zip(syms, pairs):
            row = tickers.get(pair, {})
            prices.append({
                "symbol": sym,
                "price": float(row.get("lastPrice", 0)),
                "change_24h": float(row.get("priceChangePercent", 0)),
                "volume": float(row.get("quoteVolume", 0)),
                "ohlc": ohlc.get(sym, []),
            })
        return {"prices": prices}
    except Exception as e:
        return {"error": str(e)}
