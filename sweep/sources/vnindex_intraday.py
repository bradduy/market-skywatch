# sweep/sources/vnindex_intraday.py
from __future__ import annotations
import asyncio
from datetime import datetime, timezone, timedelta

ICT = timezone(timedelta(hours=7))
_OPEN  = (9, 0)
_CLOSE = (14, 30)


def is_market_hours(now: datetime | None = None) -> bool:
    """Return True if `now` (ICT-aware) falls within VN market hours."""
    if now is None:
        now = datetime.now(ICT)
    local = now.astimezone(ICT)
    if local.weekday() >= 5:          # Saturday=5, Sunday=6
        return False
    t = (local.hour, local.minute)
    return _OPEN <= t <= _CLOSE


def _fetch_sync() -> dict:
    from vnstock import Quote
    from datetime import date
    today = date.today().strftime("%Y-%m-%d")
    df = Quote(symbol="VNINDEX", source="VCI").history(
        start=today, end=today, interval="1"
    )
    if df is None or df.empty:
        return {"candles": [], "is_market_open": False}
    candles = []
    for _, row in df.iterrows():
        import pandas as pd
        t = row["time"]
        if isinstance(t, str):
            from datetime import datetime as dt
            naive = dt.strptime(f"{today} {t}", "%Y-%m-%d %H:%M:%S")
        else:
            naive = pd.Timestamp(t).to_pydatetime()
        ict_dt = naive.replace(tzinfo=ICT)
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
