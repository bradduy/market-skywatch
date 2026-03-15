from __future__ import annotations
from typing import Any

def synthesize(sweep: dict) -> dict:
    s = sweep.get("sources", {})

    def get(key: str) -> Any:
        return s.get(key) or {}

    cg = get("coingecko")
    metals = get("metals")
    energy = get("energy")
    fred = get("macro_fred")
    fx_data = get("fx")
    fg = get("feargreed")
    funding_data = get("funding")
    defi_data = get("defi")
    onchain_data = get("onchain")
    vni = get("vnindex")
    vn30_data = get("vn30")
    vnd = get("vnd_fx")
    sbv_data = get("sbv")
    vnmacro = get("vn_macro")
    news_data = get("news")
    reddit_data = get("reddit")
    gdelt_data = get("gdelt")

    indicators = fred.get("indicators", [])
    ind_map = {i["id"]: i for i in indicators}

    def ind_val(series_id: str):
        i = ind_map.get(series_id)
        return i["value"] if i else None

    return {
        "meta": sweep.get("meta", {}),
        "vn": {
            "vnindex": vni if vni else None,
            "vn30": vn30_data.get("stocks", []),
            "fx": {"usd": vnd.get("usd"), "eur": vnd.get("eur")},
            "sbv": sbv_data,
            "macro": vnmacro,
        },
        "crypto": {
            "prices": cg.get("prices", []),
            "onchain": onchain_data,
            "defi": defi_data,
            "fear_greed": fg if fg else None,
            "funding": funding_data.get("funding", []) if funding_data else [],
        },
        "commodities": {
            "gold": metals.get("gold"),
            "silver": metals.get("silver"),
            "wti": {"price": energy.get("wti"), "change_pct": None} if energy.get("wti") else None,
            "brent": {"price": energy.get("brent"), "change_pct": None} if energy.get("brent") else None,
            "natgas": {"price": energy.get("natgas"), "change_pct": None} if energy.get("natgas") else None,
        },
        "rates": {
            "us": {
                "2y": ind_val("DGS2"),
                "10y": ind_val("DGS10"),
                "30y": ind_val("DGS30"),
                "fed_funds": ind_val("FEDFUNDS"),
                "curve_spread": fred.get("curve_spread"),
            },
            "vix": {"value": ind_val("VIXCLS"), "change": ind_map.get("VIXCLS", {}).get("mom_change")},
            "hy_spread": {"value": ind_val("BAMLH0A0HYM2"), "change": ind_map.get("BAMLH0A0HYM2", {}).get("mom_change")},
            "dxy": fx_data.get("dxy"),
            "usd_cny": fx_data.get("usdcny"),
        },
        "macro": {
            "fred": indicators,
            "news": news_data.get("articles", []) if news_data else [],
            "gdelt": gdelt_data,
            "reddit": reddit_data.get("posts", []) if reddit_data else [],
        },
        "signals": [],
        "indicators": {},
        "delta": [],
        "health": sweep.get("health", []),
    }
