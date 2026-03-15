import pytest
from unittest.mock import patch, MagicMock
import pandas as pd
from sweep.sources.vnindex import fetch


def _make_df():
    return pd.DataFrame({
        "time": pd.to_datetime(["2024-01-01", "2024-01-02"]),
        "open": [1200.0, 1210.0],
        "high": [1220.0, 1230.0],
        "low":  [1190.0, 1200.0],
        "close": [1210.0, 1215.0],
        "volume": [500_000_000, 600_000_000],
    })


async def test_fetch_returns_price():
    with patch("sweep.sources.vnindex._fetch_sync", return_value={
        "price": 1215.0,
        "change_pct": 0.41,
        "volume": 600_000_000.0,
        "ohlc": [{"t": "2024-01-01", "c": 1210.0}, {"t": "2024-01-02", "c": 1215.0}],
    }):
        result = await fetch()
    assert result["price"] == 1215.0
    assert "ohlc" in result
    assert len(result["ohlc"]) == 2


async def test_fetch_handles_error():
    with patch("sweep.sources.vnindex._fetch_sync", side_effect=Exception("network error")):
        result = await fetch()
    assert "error" in result
