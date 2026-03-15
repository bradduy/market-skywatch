from engine.signals import generate_signals

V2_HIGH_VIX = {
    "rates": {"vix": {"value": 28.0}, "us": {"curve_spread": -0.1}},
    "crypto": {"fear_greed": {"value": 18}, "funding": [{"symbol": "BTCUSDT", "rate": -0.08}]},
    "commodities": {"gold": {"price": 2400}},
}

def test_generates_signals_for_high_vix():
    signals = generate_signals(V2_HIGH_VIX)
    labels = [s["label"] for s in signals]
    assert any("volatility" in l.lower() or "vix" in l.lower() for l in labels)

def test_returns_list():
    assert isinstance(generate_signals({}), list)
