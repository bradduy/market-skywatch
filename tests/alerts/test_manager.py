import pytest
from unittest.mock import AsyncMock, patch
from engine.delta import Alert
from alerts.manager import AlertManager

async def test_dispatch_calls_telegram_and_discord():
    alert = Alert(field="rates.vix.value", prev=18.0, current=28.0, change_pct=55.5, severity="high", message="VIX: 18 → 28")
    with patch("alerts.manager.send_telegram", new_callable=AsyncMock) as tg, \
         patch("alerts.manager.send_discord", new_callable=AsyncMock) as dc:
        manager = AlertManager(telegram_enabled=True, discord_enabled=True)
        await manager.dispatch([alert])
        tg.assert_called_once()
        dc.assert_called_once()

async def test_dispatch_empty_list_does_nothing():
    with patch("alerts.manager.send_telegram", new_callable=AsyncMock) as tg:
        manager = AlertManager(telegram_enabled=True, discord_enabled=False)
        await manager.dispatch([])
        tg.assert_not_called()
