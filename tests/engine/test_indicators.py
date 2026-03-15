from engine.indicators import compute_indicators

def test_compute_returns_keys():
    closes = list(range(1, 51))
    result = compute_indicators("TEST", closes)
    assert "rsi" in result
    assert "macd" in result
    assert "bb_upper" in result

def test_handles_insufficient_data():
    result = compute_indicators("TEST", [100, 101])
    assert result == {}
