import pytest
from sweep.sources.base import run_source, SourceResult

async def good_source():
    return {"value": 42}

async def bad_source():
    raise ValueError("network error")

async def test_run_source_success():
    result = await run_source("good", good_source)
    assert result.name == "good"
    assert result.status == "ok"
    assert result.data == {"value": 42}
    assert result.error is None
    assert result.duration_ms >= 0

async def test_run_source_failure():
    result = await run_source("bad", bad_source)
    assert result.name == "bad"
    assert result.status == "error"
    assert result.data is None
    assert "network error" in result.error
