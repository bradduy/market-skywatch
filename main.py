from __future__ import annotations
import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config import settings
from sweep.orchestrator import run_sweep, run_price_sweep
from engine.synthesize import synthesize
from engine.signals import generate_signals
from engine.delta import compute_delta
from alerts.manager import AlertManager
from sweep.sources import vnindex_intraday
from sweep.sources.binance_ws import run_kline_stream

_latest_v2: dict = {}
_connected: list[WebSocket] = []
_alert_manager = AlertManager()

async def _broadcast(msg: dict) -> None:
    dead = []
    for ws in list(_connected):
        try:
            await ws.send_text(json.dumps(msg, default=str))
        except Exception:
            dead.append(ws)
    for ws in dead:
        if ws in _connected:
            _connected.remove(ws)

async def _do_full_sweep() -> None:
    global _latest_v2
    raw = await run_sweep()
    v2 = synthesize(raw)
    v2["signals"] = generate_signals(v2)
    prev = _latest_v2
    alerts = compute_delta(v2, prev) if prev else []
    _latest_v2 = v2
    await _broadcast({"type": "full", "payload": v2})
    if alerts:
        await _alert_manager.dispatch(alerts)
        await _broadcast({"type": "delta", "payload": [
            {"field": a.field, "prev": a.prev, "current": a.current,
             "change_pct": a.change_pct, "severity": a.severity}
            for a in alerts
        ]})

async def _do_price_sweep() -> None:
    if not _latest_v2:
        return
    prices = await run_price_sweep()
    patch = {}
    if "coingecko" in prices:
        patch["crypto_prices"] = prices["coingecko"].get("prices", [])
    if "metals" in prices:
        patch["commodities_metals"] = prices["metals"]
    if "vnindex" in prices:
        patch["vnindex"] = prices["vnindex"]
    if patch:
        await _broadcast({"type": "price_tick", "payload": patch})

async def _on_kline(symbol: str, candle: dict, is_closed: bool) -> None:
    await _broadcast({
        "type": "kline",
        "payload": {"symbol": symbol, "candle": candle, "is_closed": is_closed},
    })

async def _do_vni_intraday() -> None:
    data = await vnindex_intraday.fetch()
    if data.get("candles"):
        await _broadcast({"type": "vni_intraday", "payload": data})

@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler = AsyncIOScheduler()
    scheduler.add_job(_do_full_sweep, "interval", minutes=settings.sweep_interval_minutes, id="full_sweep")
    scheduler.add_job(_do_price_sweep, "interval", seconds=settings.price_refresh_seconds, id="price_sweep")
    scheduler.add_job(_do_vni_intraday, "interval", seconds=60, id="vni_intraday")
    scheduler.start()
    kline_task = asyncio.create_task(run_kline_stream(settings.crypto_watchlist, _on_kline))
    asyncio.create_task(_do_full_sweep())
    yield
    kline_task.cancel()
    try:
        await kline_task
    except asyncio.CancelledError:
        pass
    scheduler.shutdown()

app = FastAPI(title="Nexus Intelligence Engine", lifespan=lifespan)

DASHBOARD = Path(__file__).parent / "dashboard" / "public"
if DASHBOARD.exists():
    app.mount("/static", StaticFiles(directory=str(DASHBOARD)), name="static")

@app.get("/")
async def index():
    html_path = DASHBOARD / "nexus.html"
    if html_path.exists():
        return HTMLResponse(html_path.read_text())
    return HTMLResponse("<h1>Nexus</h1><p>Dashboard not built yet.</p>")

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    _connected.append(ws)
    if _latest_v2:
        await ws.send_text(json.dumps({"type": "full", "payload": _latest_v2}, default=str))
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        if ws in _connected:
            _connected.remove(ws)

@app.post("/brief")
async def brief_endpoint(body: dict = {}):
    from llm.briefing import stream_briefing
    focus = body.get("focus")
    async def generate() -> AsyncIterator[bytes]:
        async for token in stream_briefing(_latest_v2, focus=focus):
            yield f"data: {json.dumps({'token': token})}\n\n".encode()
        yield b"event: done\ndata: {}\n\n"
    return StreamingResponse(generate(), media_type="text/event-stream")

@app.get("/sweep")
async def manual_sweep():
    await _do_full_sweep()
    return {"status": "ok", "sources_ok": _latest_v2.get("meta", {}).get("sources_ok", 0)}

@app.get("/health")
async def health():
    return {"status": "ok", "clients": len(_connected), "has_data": bool(_latest_v2)}
