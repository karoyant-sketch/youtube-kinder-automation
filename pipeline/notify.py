"""Telegram notifications (optional; silently skipped when not configured)."""
from __future__ import annotations

import os

import requests

from .common import log


def send(text: str) -> None:
    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not (tok and chat):
        log.info("Telegram not configured; message: %s", text[:200])
        return
    try:
        requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", timeout=20,
                      json={"chat_id": chat, "text": text[:4000], "disable_web_page_preview": True})
    except Exception as exc:
        log.warning("Telegram failed: %s", exc)
