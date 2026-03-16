# tests/sweep/sources/test_binance_ws.py
import pytest

def test_parse_kline_message():
    from sweep.sources.binance_ws import parse_kline_message
    raw = {
        "stream": "btcusdt@kline_1m",
        "data": {
            "k": {
                "t": 1700000000000,
                "o": "50000.00", "h": "51000.00",
                "l": "49500.00", "c": "50800.00",
                "v": "123.45", "x": True,
            }
        }
    }
    symbol, candle, is_closed = parse_kline_message(raw)
    assert symbol == "BTC"
    assert candle["time"] == 1700000000   # ms → s
    assert candle["open"] == 50000.0
    assert candle["close"] == 50800.0
    assert is_closed is True

def test_parse_kline_message_unknown_symbol():
    from sweep.sources.binance_ws import parse_kline_message
    raw = {
        "stream": "xyzusdt@kline_1m",
        "data": {"k": {"t": 1700000000000, "o": "1", "h": "1", "l": "1", "c": "1", "v": "1", "x": False}}
    }
    symbol, candle, is_closed = parse_kline_message(raw)
    assert symbol == "XYZ"

def test_parse_kline_message_in_progress():
    from sweep.sources.binance_ws import parse_kline_message
    raw = {
        "stream": "ethusdt@kline_1m",
        "data": {"k": {"t": 1700000060000, "o": "3000", "h": "3010", "l": "2990", "c": "3005", "v": "50", "x": False}}
    }
    symbol, candle, is_closed = parse_kline_message(raw)
    assert symbol == "ETH"
    assert is_closed is False
