from __future__ import annotations

import json
import re
import threading
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


def get_config_timezone(config: dict[str, Any]) -> timezone:
    """Extract and parse timezone from config dictionary."""
    tz_str = config.get("ui", {}).get("timezone") or config.get("timezone") or "LOCAL"
    tz_str = str(tz_str).strip()

    if tz_str.upper() in {"LOCAL", "AUTO", "SYSTEM"}:
        local_tz = datetime.now().astimezone().tzinfo
        if isinstance(local_tz, timezone):
            return local_tz
        return timezone(datetime.now().astimezone().utcoffset() or timedelta(hours=7))

    match = re.match(r"^(?:UTC|GMT)?\s*([+-])\s*(\d{1,2})(?::?(\d{2}))?$", tz_str, re.IGNORECASE)
    if match:
        sign = -1 if match.group(1) == "-" else 1
        hours = int(match.group(2))
        minutes = int(match.group(3)) if match.group(3) else 0
        return timezone(sign * timedelta(hours=hours, minutes=minutes))

    if tz_str.upper() in {"UTC", "GMT", "Z"}:
        return timezone.utc

    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(tz_str)  # type: ignore
    except Exception:
        pass

    return timezone(datetime.now().astimezone().utcoffset() or timedelta(hours=7))


def is_trading_hours_active(config: dict[str, Any]) -> bool:
    """Check if the current time in configured timezone falls within trading hours."""
    th = config.get("trading_hours", {})
    start_raw = str(th.get("start", "00:00")).strip()
    end_raw = str(th.get("end", "23:59")).strip()

    if not start_raw:
        start_raw = "00:00"
    if not end_raw:
        end_raw = "23:59"

    start_parts = start_raw.split(":")
    end_parts = end_raw.split(":")

    start_hh = int(start_parts[0]) if start_parts[0].isdigit() else 0
    start_mm = int(start_parts[1]) if len(start_parts) > 1 and start_parts[1].isdigit() else 0

    end_hh = int(end_parts[0]) if end_parts[0].isdigit() else 23
    end_mm = int(end_parts[1]) if len(end_parts) > 1 and end_parts[1].isdigit() else 59

    start_str = f"{start_hh:02d}:{start_mm:02d}"
    end_str = f"{end_hh:02d}:{end_mm:02d}"

    tz = get_config_timezone(config)
    now = datetime.now(tz)
    now_str = now.strftime("%H:%M")

    if start_str <= end_str:
        return start_str <= now_str <= end_str
    return now_str >= start_str or now_str <= end_str


ASSETS = [
    {"symbol": "EURUSD", "group": "FOREX", "enabled": True},
    {"symbol": "GBPUSD", "group": "FOREX", "enabled": True},
    {"symbol": "USDJPY", "group": "FOREX", "enabled": True},
    {"symbol": "AUDUSD", "group": "FOREX", "enabled": True},
    {"symbol": "NZDUSD", "group": "FOREX", "enabled": True},
    {"symbol": "USDCHF", "group": "FOREX", "enabled": True},
    {"symbol": "USDCAD", "group": "FOREX", "enabled": True},
    {"symbol": "EURJPY", "group": "FOREX", "enabled": True},
    {"symbol": "GBPJPY", "group": "FOREX", "enabled": True},
    {"symbol": "EURGBP", "group": "FOREX", "enabled": True},
    {"symbol": "XAUUSD", "group": "GOLD", "enabled": True},
    {"symbol": "XAGUSD", "group": "GOLD", "enabled": True},
    {"symbol": "BTCUSD", "group": "CRYPTO", "enabled": True},
    {"symbol": "ETHUSD", "group": "CRYPTO", "enabled": True},
    {"symbol": "UKOIL", "group": "OIL", "enabled": True},
    {"symbol": "USOIL", "group": "OIL", "enabled": True},
]

DEFAULT_SETTINGS: dict[str, Any] = {
    "assets": ASSETS,
    "priority_confidence": {"PRIORITY_1": 85, "PRIORITY_2": 75, "PRIORITY_3": 65},
    "tp_target_usd": 10.0,
    "sl_target_usd": 15.0,
    "daily_loss_limit_usd": 20.0,
    "use_dynamic_lot": True,
    "risk_percent": 0.5,
    "default_lot": 0.01,
    "atr_sl_mult": 1.5,
    "atr_tp_mult": 2.5,
    "loss_cooldown_minutes": 15,
    "max_positions": 2,
    "cooldown_seconds": 60,
    "autotrade": False,
    "trading_hours": {
        "start": "00:00",
        "end": "23:59",
    },
    "telegram": {
        "enabled": False,
        "bot_token": "",
        "chat_id": "",
    },
    "ui": {
        "timezone": "UTC+7",
        "default_symbol": "EURUSD",
        "default_timeframe": "M15",
    },
}


class SettingsStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._data = deepcopy(DEFAULT_SETTINGS)
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            self.save()
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        self._merge(self._data, raw)

    @staticmethod
    def _merge(target: dict[str, Any], source: dict[str, Any]) -> None:
        for key, value in source.items():
            if isinstance(value, dict) and isinstance(target.get(key), dict):
                SettingsStore._merge(target[key], value)
            else:
                target[key] = value

    def get(self) -> dict[str, Any]:
        with self._lock:
            return deepcopy(self._data)

    def update(self, patch: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._merge(self._data, patch)
            self.save()
            return deepcopy(self._data)

    def save(self) -> None:
        with self._lock:
            temp = self.path.with_suffix(".tmp")
            temp.write_text(json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8")
            temp.replace(self.path)
