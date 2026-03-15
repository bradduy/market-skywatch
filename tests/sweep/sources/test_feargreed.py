import pytest
from pytest_httpx import HTTPXMock
from sweep.sources.feargreed import fetch

API_RESPONSE = {
    "data": [
        {"value": "24", "value_classification": "Extreme Fear", "timestamp": "1700000000"},
        {"value": "30", "value_classification": "Fear", "timestamp": "1699913600"},
    ]
}

async def test_fetch(httpx_mock: HTTPXMock):
    httpx_mock.add_response(json=API_RESPONSE)
    result = await fetch()
    assert result["value"] == 24
    assert result["classification"] == "Extreme Fear"
    assert len(result["history"]) == 2
