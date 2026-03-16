# sweep/sources/binance_ws.py
from __future__ import annotations
import asyncio
import json
import logging
from typing import Callable, Awaitable

logger = logging.getLogger(__name__)

_PAIR_TO_SYM: dict[str, str] = {
    "btcusdt": "BTC", "ethusdt": "ETH", "bnbusdt": "BNB",
    "solusdt": "SOL", "xrpusdt": "XRP", "adausdt": "ADA",
    "avaxusdt": "AVAX", "dotusdt": "DOT", "maticusdt": "MATIC",
}

KlineCallback = Callable[[str, dict, bool], Awaitable[None]]


def parse_kline_message(raw: dict) -> tuple[str, dict, bool]:
    """Parse a Binance combined-stream kline message.
    Returns (symbol, candle_dict, is_closed).
    """
    stream: str = raw["stream"]
    pair = stream.split("@")[0]
    symbol = _PAIR_TO_SYM.get(pair, pair.replace("usdt", "").upper())
    k = raw["data"]["k"]
    candle = {
        "time":   int(k["t"]) // 1000,
        "open":   float(k["o"]),
        "high":   float(k["h"]),
        "low":    float(k["l"]),
        "close":  float(k["c"]),
        "volume": float(k["v"]),
    }
    return symbol, candle, bool(k["x"])


async def run_kline_stream(
    symbols: list[str],
    on_kline: KlineCallback,
) -> None:
    """Persistent task: subscribes to 1-minute klines and calls on_kline().
    Auto-reconnects forever. Call via asyncio.create_task()."""
    import websockets

    streams = "/".join(f"{s.lower()}usdt@kline_1m" for s in symbols)
    url = f"wss://stream.binance.com:9443/stream?streams={streams}"

    while True:
        try:
            logger.info("Binance WS: connecting")
            async with websockets.connect(url, ping_interval=20, ping_timeout=20) as ws:
                logger.info("Binance WS: connected")
                async for raw_msg in ws:
                    try:
                        msg = json.loads(raw_msg)
                        if "stream" not in msg:
                            continue
                        symbol, candle, is_closed = parse_kline_message(msg)
                    except Exception as e:
                        logger.warning("Binance WS parse error: %s", e)
                        continue
                    try:
                        await on_kline(symbol, candle, is_closed)
                    except Exception as e:
                        logger.warning("Binance WS callback error: %s", e)
        except Exception as e:
            logger.warning("Binance WS disconnected: %s — reconnecting in 5s", e)
            await asyncio.sleep(5)
