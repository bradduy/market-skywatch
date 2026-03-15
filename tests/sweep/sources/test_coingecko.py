import pytest
import httpx
from pytest_httpx import HTTPXMock
from sweep.sources.coingecko import fetch

TICKER_RESPONSE = [
    {"symbol": "BTCUSDT", "lastPrice": "67000.00", "priceChangePercent": "2.5",
     "quoteVolume": "30000000000.00"},
]

KLINES_RESPONSE = [
    [1700000000000, "66000", "68000", "65500", "67000", "1500", 1700003599999, "100000000", 5000, "750", "50000000", "0"],
]


async def test_fetch(httpx_mock: HTTPXMock):
    # First call: ticker/24hr
    httpx_mock.add_response(json=TICKER_RESPONSE)
    # Second call: klines for BTC
    httpx_mock.add_response(json=KLINES_RESPONSE)
    result = await fetch(["BTC"])
    assert result["prices"][0]["symbol"] == "BTC"
    assert result["prices"][0]["price"] == 67000.0
    assert result["prices"][0]["change_24h"] == 2.5
    assert len(result["prices"][0]["ohlc"]) == 1


async def test_fetch_handles_error(httpx_mock: HTTPXMock):
    httpx_mock.add_exception(httpx.ReadTimeout("timeout"))
    result = await fetch(["BTC"])
    assert "error" in result
