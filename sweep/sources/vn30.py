from __future__ import annotations
import asyncio


def _fetch_sync() -> dict:
    from vnstock import Listing, Trading
    symbols = Listing(source="VCI").symbols_by_group("VN30")
    if not symbols:
        return {"error": "no symbols"}
    df = Trading(source="VCI").price_board(symbols_list=symbols)
    if df is None or df.empty:
        return {"error": "no price data"}
    result = []
    for _, row in df.iterrows():
        ticker = row[("listing", "symbol")]
        price = row[("match", "match_price")]
        ref = row[("listing", "reference_price")]
        buy_vol = row[("match", "foreign_buy_volume")]
        sell_vol = row[("match", "foreign_sell_volume")]
        change_pct = round((price - ref) / ref * 100, 2) if ref else 0
        foreign_net = (buy_vol - sell_vol) if (buy_vol and sell_vol) else 0
        result.append({
            "ticker": str(ticker),
            "price": float(price) if price else 0,
            "change_pct": change_pct,
            "foreign_net": float(foreign_net),
        })
    return {"stocks": result}


async def fetch() -> dict:
    try:
        return await asyncio.to_thread(_fetch_sync)
    except Exception as e:
        return {"error": str(e)}
