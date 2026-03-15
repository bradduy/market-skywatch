import pytest
from unittest.mock import patch
from sweep.sources.vn30 import fetch


MOCK_STOCKS = {
    "stocks": [
        {"ticker": "VCB", "price": 85000.0, "change_pct": 1.2, "foreign_net": 50000.0},
        {"ticker": "VIC", "price": 42000.0, "change_pct": -0.5, "foreign_net": -10000.0},
    ]
}


async def test_fetch_returns_stocks():
    with patch("sweep.sources.vn30._fetch_sync", return_value=MOCK_STOCKS):
        result = await fetch()
    assert "stocks" in result
    assert len(result["stocks"]) == 2
    assert result["stocks"][0]["ticker"] == "VCB"
    assert result["stocks"][0]["price"] == 85000.0


async def test_fetch_handles_error():
    with patch("sweep.sources.vn30._fetch_sync", side_effect=Exception("api error")):
        result = await fetch()
    assert "error" in result
