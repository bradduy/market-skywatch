from engine.synthesize import synthesize

MINIMAL_SWEEP = {
    "meta": {"version": "1.0.0", "timestamp": "2026-03-15T00:00:00Z", "duration_ms": 5000, "sources_ok": 3, "sources_failed": 0, "sources_queried": 3},
    "sources": {
        "coingecko": {"prices": [{"symbol": "BTC", "price": 67000, "change_24h": 2.5, "mcap": 1.3e12, "volume": 3e10}]},
        "metals": {"gold": {"price": 2400, "change_pct": 0.5}},
        "feargreed": {"value": 55, "classification": "Greed", "history": []},
        "macro_fred": {"indicators": [{"id": "DGS2", "label": "US 2Y Yield", "value": 4.8, "date": "2026-03-14", "mom_change": 0.05, "recent": [4.8]}], "curve_spread": 0.1},
        "energy": {"wti": 78.5, "brent": 82.0, "natgas": 2.1},
        "vnd_fx": {"usd": 25380.0, "eur": 27400.0},
    },
    "health": [],
}

def test_synthesize_produces_v2():
    v2 = synthesize(MINIMAL_SWEEP)
    assert "meta" in v2
    assert "crypto" in v2
    assert v2["crypto"]["prices"][0]["symbol"] == "BTC"
    assert v2["commodities"]["gold"]["price"] == 2400
    assert v2["rates"]["us"]["2y"] == 4.8
    assert v2["vn"]["fx"]["usd"] == 25380.0

def test_synthesize_handles_missing_sources():
    v2 = synthesize({"meta": MINIMAL_SWEEP["meta"], "sources": {}, "health": []})
    assert v2["crypto"]["prices"] == []
    assert v2["commodities"]["gold"] is None
