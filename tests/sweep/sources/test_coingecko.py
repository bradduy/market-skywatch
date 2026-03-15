import pytest
from pytest_httpx import HTTPXMock
from sweep.sources.coingecko import fetch

MOCK = [
    {"id": "bitcoin", "symbol": "btc", "current_price": 67000,
     "price_change_percentage_24h": 2.5, "market_cap": 1300000000000, "total_volume": 30000000000},
]

async def test_fetch(httpx_mock: HTTPXMock):
    httpx_mock.add_response(json=MOCK)
    result = await fetch(["BTC"])
    assert result["prices"][0]["symbol"] == "BTC"
    assert result["prices"][0]["price"] == 67000
    assert result["prices"][0]["change_24h"] == 2.5
