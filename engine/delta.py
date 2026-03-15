from __future__ import annotations
from dataclasses import dataclass
from typing import Any

@dataclass
class Alert:
    field: str
    prev: Any
    current: Any
    change_pct: float
    severity: str
    message: str

def _get(d: dict, path: str) -> Any:
    keys = path.split(".")
    for k in keys:
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d

def compute_delta(current: dict, previous: dict) -> list[Alert]:
    alerts: list[Alert] = []

    def check(path: str, threshold_abs: float | None = None, threshold_pct: float | None = None,
               low_trigger: float | None = None, high_trigger: float | None = None,
               severity: str = "medium"):
        curr_val = _get(current, path)
        prev_val = _get(previous, path)
        if curr_val is None or prev_val is None or prev_val == 0:
            return
        change = curr_val - prev_val
        change_pct = abs(change / prev_val * 100)
        triggered = False
        if threshold_abs and abs(change) >= threshold_abs:
            triggered = True
        if threshold_pct and change_pct >= threshold_pct:
            triggered = True
        if low_trigger is not None and curr_val <= low_trigger and prev_val > low_trigger:
            triggered = True
        if high_trigger is not None and curr_val >= high_trigger and prev_val < high_trigger:
            triggered = True
        if triggered:
            alerts.append(Alert(
                field=path, prev=prev_val, current=curr_val,
                change_pct=round(change_pct, 2), severity=severity,
                message=f"{path}: {prev_val} → {curr_val}",
            ))

    check("rates.vix.value",         threshold_abs=3,  high_trigger=25, severity="high")
    check("crypto.fear_greed.value", low_trigger=20,   high_trigger=80, severity="high")
    check("rates.us.curve_spread",   low_trigger=0,    severity="high")
    check("commodities.gold.price",  threshold_pct=1.5, severity="medium")
    check("commodities.wti.price",   threshold_pct=2.0, severity="medium")

    return alerts
