from __future__ import annotations
import asyncio
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from sweep.sources.base import run_source, SourceResult
from sweep.sources import (
    vnindex, vn30, vnd_fx, sbv, vn_macro,
    coingecko, onchain, defi, feargreed, funding,
    metals, energy, macro_fred, fx,
    news, reddit, gdelt,
)

RUNS_DIR = Path(__file__).parent.parent / "runs"

SOURCE_REGISTRY = [
    ("vnindex",    vnindex.fetch),
    ("vn30",       vn30.fetch),
    ("vnd_fx",     vnd_fx.fetch),
    ("sbv",        sbv.fetch),
    ("vn_macro",   vn_macro.fetch),
    ("coingecko",  coingecko.fetch),
    ("onchain",    onchain.fetch),
    ("defi",       defi.fetch),
    ("feargreed",  feargreed.fetch),
    ("funding",    funding.fetch),
    ("metals",     metals.fetch),
    ("energy",     energy.fetch),
    ("macro_fred", macro_fred.fetch),
    ("fx",         fx.fetch),
    ("news",       news.fetch),
    ("reddit",     reddit.fetch),
    ("gdelt",      gdelt.fetch),
]

async def run_sweep() -> dict:
    t0 = time.perf_counter()
    tasks = [run_source(name, fn) for name, fn in SOURCE_REGISTRY]
    results: list[SourceResult] = await asyncio.gather(*tasks)
    duration = round((time.perf_counter() - t0) * 1000)

    sources = {r.name: r.data for r in results if r.status == "ok"}
    ok = sum(1 for r in results if r.status == "ok")
    failed = sum(1 for r in results if r.status == "error")

    payload = {
        "meta": {
            "version": "1.0.0",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "duration_ms": duration,
            "sources_queried": len(results),
            "sources_ok": ok,
            "sources_failed": failed,
        },
        "sources": sources,
        "health": [
            {"source": r.name, "status": r.status, "duration_ms": r.duration_ms, "error": r.error}
            for r in results
        ],
    }

    RUNS_DIR.mkdir(exist_ok=True)
    (RUNS_DIR / "latest.json").write_text(json.dumps(payload, indent=2, default=str))
    return payload

async def run_price_sweep() -> dict:
    """Lightweight fast-path: only price sources."""
    tasks = [
        run_source("coingecko", coingecko.fetch),
        run_source("metals", metals.fetch),
        run_source("vnindex", vnindex.fetch),
    ]
    results = await asyncio.gather(*tasks)
    return {r.name: r.data for r in results if r.status == "ok"}
