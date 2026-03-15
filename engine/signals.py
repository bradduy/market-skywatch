from __future__ import annotations
from typing import Any

def _get(d: dict, path: str) -> Any:
    for k in path.split("."):
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d

def generate_signals(v2: dict) -> list[dict]:
    signals = []

    vix = _get(v2, "rates.vix.value") or 0
    fg = _get(v2, "crypto.fear_greed.value") or 50
    curve = _get(v2, "rates.us.curve_spread")
    gold_price = _get(v2, "commodities.gold.price") or 0
    funding = _get(v2, "crypto.funding") or []

    if vix > 25:
        signals.append({
            "id": "elevated_volatility",
            "label": "Elevated Volatility Regime",
            "thesis": f"VIX at {vix:.1f} signals elevated risk — consider reducing equity exposure or buying protection.",
            "confidence": "High" if vix > 30 else "Medium",
            "sources": ["FRED/VIX"],
            "time_horizon": "days",
        })

    if fg < 20:
        signals.append({
            "id": "extreme_fear",
            "label": "Crypto Extreme Fear — Contrarian Entry",
            "thesis": f"Fear & Greed at {fg} (Extreme Fear) — historically a buy signal for patient capital.",
            "confidence": "Medium",
            "sources": ["Alternative.me"],
            "time_horizon": "weeks",
        })

    if curve is not None and curve < 0:
        signals.append({
            "id": "yield_inversion",
            "label": "Inverted Yield Curve",
            "thesis": f"2Y-10Y spread {curve:.2f}% — recession signal; favour short-duration bonds, gold, defensives.",
            "confidence": "High",
            "sources": ["FRED"],
            "time_horizon": "months",
        })

    btc_funding = next((f["rate"] for f in funding if "BTC" in f.get("symbol", "")), None)
    if btc_funding is not None and btc_funding < -0.05:
        signals.append({
            "id": "btc_funding_squeeze",
            "label": "BTC Funding Rate Negative — Squeeze Risk",
            "thesis": f"Funding at {btc_funding:.3f}% — shorts paying longs; short-squeeze likely.",
            "confidence": "Medium",
            "sources": ["Binance"],
            "time_horizon": "hours",
        })

    if gold_price > 2300 and vix > 20:
        signals.append({
            "id": "gold_safe_haven",
            "label": "Gold Safe-Haven Bid Active",
            "thesis": "Gold elevated + high VIX = safe-haven demand. Momentum trade or hedge.",
            "confidence": "Medium",
            "sources": ["yfinance", "FRED"],
            "time_horizon": "weeks",
        })

    return signals
