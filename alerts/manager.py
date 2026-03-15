from __future__ import annotations
from engine.delta import Alert
from alerts.telegram import send_telegram
from alerts.discord import send_discord
from config import settings

SEVERITY_EMOJI = {"high": "🚨", "medium": "⚠️", "low": "ℹ️"}

class AlertManager:
    def __init__(self, telegram_enabled: bool | None = None, discord_enabled: bool | None = None):
        self.telegram_enabled = telegram_enabled if telegram_enabled is not None else bool(settings.telegram_bot_token)
        self.discord_enabled = discord_enabled if discord_enabled is not None else bool(settings.discord_webhook_url)

    async def dispatch(self, alerts: list[Alert]) -> None:
        for alert in alerts:
            emoji = SEVERITY_EMOJI.get(alert.severity, "•")
            text = f"{emoji} <b>NEXUS ALERT</b>\n{alert.message}\nSeverity: {alert.severity}"
            if self.telegram_enabled:
                await send_telegram(text)
            if self.discord_enabled:
                await send_discord(text.replace("<b>", "**").replace("</b>", "**"))
