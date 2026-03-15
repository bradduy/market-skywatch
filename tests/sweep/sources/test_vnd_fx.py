import pytest
import httpx
from pytest_httpx import HTTPXMock
from sweep.sources.vnd_fx import fetch

SBV_RESPONSE = [
    {"CurrencyCode": "USD", "Buy": "25100", "Sell": "25450", "Transfer": "25380"},
    {"CurrencyCode": "EUR", "Buy": "27000", "Sell": "27500", "Transfer": "27400"},
]

async def test_fetch_returns_rates(httpx_mock: HTTPXMock):
    httpx_mock.add_response(json=SBV_RESPONSE)
    result = await fetch()
    assert result["usd"] == 25380.0
    assert result["eur"] == 27400.0

async def test_fetch_handles_error(httpx_mock: HTTPXMock):
    httpx_mock.add_exception(httpx.ReadTimeout("timeout"))
    result = await fetch()
    assert "error" in result
