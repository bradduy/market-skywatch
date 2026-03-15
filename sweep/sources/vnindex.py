from __future__ import annotations
import asyncio
from datetime import datetime, timedelta


def _fetch_sync() -> dict:
    from vnstock import Quote
    end = datetime.today().strftime("%Y-%m-%d")
    start = (datetime.today() - timedelta(days=30)).strftime("%Y-%m-%d")
    df = Quote(symbol="VNINDEX", source="VCI").history(start=start, end=end, interval="1D")
    if df is None or df.empty:
        return {"error": "no data"}
    closes = df["close"].tolist()
    volumes = df["volume"].tolist()
    times = df["time"].astype(str).tolist()
    price = closes[-1]
    prev = closes[-2] if len(closes) > 1 else price
    return {
        "price": round(float(price), 2),
        "change_pct": round((price - prev) / prev * 100, 2) if prev else 0,
        "volume": float(volumes[-1]) if volumes else 0,
        "ohlc": [{"t": t, "c": c} for t, c in zip(times[-30:], closes[-30:])],
    }


async def fetch() -> dict:
    try:
        return await asyncio.to_thread(_fetch_sync)
    except Exception as e:
        return {"error": str(e)}
