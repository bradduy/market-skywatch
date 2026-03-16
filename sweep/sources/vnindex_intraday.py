# sweep/sources/vnindex_intraday.py
from __future__ import annotations
import asyncio
from datetime import datetime, timezone, timedelta
import pandas as pd

ICT = timezone(timedelta(hours=7))
_OPEN  = (9, 0)
_CLOSE = (14, 30)


def is_market_hours(now: datetime | None = None) -> bool:
    """Return True if `now` (ICT-aware) falls within VN market hours."""
    if now is not None and now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    if now is None:
        now = datetime.now(ICT)
    local = now.astimezone(ICT)
    if local.weekday() >= 5:          # Saturday=5, Sunday=6
        return False
    t = (local.hour, local.minute)
    return _OPEN <= t <= _CLOSE


def _fetch_sync() -> dict:
    from vnstock import Quote
    today = datetime.now(ICT).date().strftime("%Y-%m-%d")
    df = Quote(symbol="VNINDEX", source="VCI").history(
        start=today, end=today, interval="1"
    )
    if df is None or df.empty:
        return {"candles": [], "is_market_open": True}
    candles = []
    for _, row in df.iterrows():
        t = row["time"]
        if isinstance(t, str):
            naive = datetime.strptime(f"{today} {t}", "%Y-%m-%d %H:%M:%S")
            ict_dt = naive.replace(tzinfo=ICT)
        else:
            aware_dt = pd.Timestamp(t).to_pydatetime()
            if aware_dt.tzinfo is not None:
                ict_dt = aware_dt.astimezone(ICT)
            else:
                ict_dt = aware_dt.replace(tzinfo=ICT)
        unix = int(ict_dt.timestamp())
        candles.append({
            "time": unix,
            "open":  float(row["open"]),
            "high":  float(row["high"]),
            "low":   float(row["low"]),
            "close": float(row["close"]),
            "volume": float(row.get("volume", 0)),
        })
    return {"candles": candles, "is_market_open": True}


async def fetch() -> dict:
    if not is_market_hours():
        return {"candles": [], "is_market_open": False}
    try:
        return await asyncio.to_thread(_fetch_sync)
    except Exception as e:
        return {"candles": [], "is_market_open": False, "error": str(e)}
