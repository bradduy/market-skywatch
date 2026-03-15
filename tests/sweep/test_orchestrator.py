import json
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from sweep.orchestrator import run_sweep, SOURCE_REGISTRY

async def test_run_sweep_returns_structure(tmp_path):
    # Mock all sources to return immediately
    async def mock_fetch():
        return {"ok": True}

    mock_registry = [(name, mock_fetch) for name, _ in SOURCE_REGISTRY]

    with patch("sweep.orchestrator.SOURCE_REGISTRY", mock_registry), \
         patch("sweep.orchestrator.RUNS_DIR", tmp_path):
        result = await run_sweep()

    assert "meta" in result
    assert "sources" in result
    assert "health" in result
    assert result["meta"]["sources_queried"] == len(SOURCE_REGISTRY)
    assert result["meta"]["sources_ok"] == len(SOURCE_REGISTRY)
    assert result["meta"]["sources_failed"] == 0

async def test_run_sweep_writes_json(tmp_path):
    async def mock_fetch():
        return {"data": 1}

    mock_registry = [("test_source", mock_fetch)]

    with patch("sweep.orchestrator.SOURCE_REGISTRY", mock_registry), \
         patch("sweep.orchestrator.RUNS_DIR", tmp_path):
        await run_sweep()

    assert (tmp_path / "latest.json").exists()
    data = json.loads((tmp_path / "latest.json").read_text())
    assert data["sources"]["test_source"] == {"data": 1}
