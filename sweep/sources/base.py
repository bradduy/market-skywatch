from __future__ import annotations
import time
from dataclasses import dataclass
from typing import Any, Callable, Optional

@dataclass
class SourceResult:
    name: str
    status: str          # "ok" | "error"
    data: Optional[Any]
    error: Optional[str]
    duration_ms: float

async def run_source(name: str, fn: Callable, *args, **kwargs) -> SourceResult:
    t0 = time.perf_counter()
    try:
        data = await fn(*args, **kwargs)
        return SourceResult(
            name=name,
            status="ok",
            data=data,
            error=None,
            duration_ms=round((time.perf_counter() - t0) * 1000, 1),
        )
    except Exception as exc:
        return SourceResult(
            name=name,
            status="error",
            data=None,
            error=str(exc),
            duration_ms=round((time.perf_counter() - t0) * 1000, 1),
        )
