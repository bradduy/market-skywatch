from __future__ import annotations
import pandas as pd

def compute_indicators(symbol: str, closes: list[float]) -> dict:
    if len(closes) < 20:
        return {}
    try:
        s = pd.Series(closes, dtype=float)

        # RSI (14)
        delta = s.diff()
        gain = delta.clip(lower=0).rolling(14).mean()
        loss = (-delta.clip(upper=0)).rolling(14).mean()
        rs = gain / loss.replace(0, float("nan"))
        rsi = 100 - (100 / (1 + rs))

        # MACD (12, 26, 9)
        ema12 = s.ewm(span=12, adjust=False).mean()
        ema26 = s.ewm(span=26, adjust=False).mean()
        macd_line = ema12 - ema26
        signal_line = macd_line.ewm(span=9, adjust=False).mean()

        # Bollinger Bands (20, 2)
        sma20 = s.rolling(20).mean()
        std20 = s.rolling(20).std()
        bb_upper = sma20 + 2 * std20
        bb_lower = sma20 - 2 * std20

        def last(series):
            v = series.iloc[-1]
            return round(float(v), 4) if pd.notna(v) else None

        return {
            "rsi": last(rsi),
            "macd": last(macd_line),
            "macd_signal": last(signal_line),
            "bb_upper": last(bb_upper),
            "bb_lower": last(bb_lower),
            "bb_mid": last(sma20),
        }
    except Exception:
        return {}
