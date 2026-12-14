"""Telegram first, Discord webhook as fallback."""
from __future__ import annotations

import logging
import os

import requests

log = logging.getLogger(__name__)


def send_telegram(text: str, token: str, chat_id: str) -> bool:
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text, "disable_web_page_preview": False},
            timeout=15,
        )
        if r.status_code == 200 and r.json().get("ok"):
            return True
        log.warning("telegram send failed: %s %s", r.status_code, r.text[:200])
    except requests.RequestException as e:
        log.warning("telegram error: %s", e)
    return False


def send_discord(text: str, webhook_url: str) -> bool:
    try:
        r = requests.post(webhook_url, json={"content": text[:2000]}, timeout=15)
        if r.status_code in (200, 204):
            return True
        log.warning("discord send failed: %s %s", r.status_code, r.text[:200])
    except requests.RequestException as e:
        log.warning("discord error: %s", e)
    return False


def send_alert(text: str) -> str | None:
    """Returns the channel that delivered the alert, or None if all failed."""
    tg_token, tg_chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if tg_token and tg_chat and send_telegram(text, tg_token, tg_chat):
        return "telegram"
    hook = os.getenv("DISCORD_WEBHOOK_URL")
    if hook and send_discord(text, hook):
        return "discord"
    return None
