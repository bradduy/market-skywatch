# tests/sweep/sources/test_binance_ws.py
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock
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


def test_run_kline_stream_reconnects_on_disconnect():
    """run_kline_stream() should reconnect after a connection failure."""

    async def fake_on_kline(symbol, candle, is_closed):
        pass

    async def run():
        import sweep.sources.binance_ws as bws

        connect_calls = 0

        class FakeWS:
            async def __aenter__(self):
                nonlocal connect_calls
                connect_calls += 1
                if connect_calls < 3:
                    raise ConnectionError("simulated disconnect")
                # On 3rd connect, cancel to stop the loop
                raise asyncio.CancelledError()
            async def __aexit__(self, *args):
                pass

        with patch("sweep.sources.binance_ws.asyncio.sleep", new_callable=AsyncMock), \
             patch("websockets.connect", return_value=FakeWS()):
            try:
                await asyncio.wait_for(
                    bws.run_kline_stream(["BTC"], fake_on_kline),
                    timeout=2.0
                )
            except (asyncio.TimeoutError, asyncio.CancelledError):
                pass
        assert connect_calls >= 2, f"Expected at least 2 connect attempts, got {connect_calls}"

    asyncio.run(run())
