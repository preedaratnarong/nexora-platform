from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


class TelegramService:
    @staticmethod
    def send_message(bot_token: str, chat_id: str, text: str) -> dict[str, Any]:
        if not bot_token or not chat_id:
            raise ValueError("Telegram Bot Token and Chat ID are required")
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        body = urllib.parse.urlencode({"chat_id": chat_id, "text": text, "parse_mode": "HTML"}).encode("utf-8")
        request = urllib.request.Request(url, data=body, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=12) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Telegram HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Telegram connection failed: {exc.reason}") from exc
        if not payload.get("ok"):
            raise RuntimeError(payload.get("description", "Telegram API returned an error"))
        return payload
