from __future__ import annotations

import time
from typing import Any


class RiskManager:
    """Enterprise Risk Management and Dynamic Lot Sizing Engine for NEXORA."""

    def __init__(self) -> None:
        self.symbol_loss_cooldown: dict[str, float] = {}
        self.daily_closed_loss = 0.0
        self.last_daily_reset = time.strftime("%Y-%m-%d")

    def reset_daily_if_new_day(self) -> None:
        today = time.strftime("%Y-%m-%d")
        if today != self.last_daily_reset:
            self.daily_closed_loss = 0.0
            self.last_daily_reset = today
            self.symbol_loss_cooldown.clear()

    def record_loss(self, symbol: str, loss_amount: float, cooldown_minutes: int = 15) -> None:
        """Record a closed loss and activate post-loss cooldown for the symbol."""
        self.reset_daily_if_new_day()
        if loss_amount < 0:
            self.daily_closed_loss += abs(loss_amount)
        self.symbol_loss_cooldown[symbol] = time.time() + (cooldown_minutes * 60)

    def is_symbol_in_cooldown(self, symbol: str) -> tuple[bool, int]:
        """Check if symbol is currently in post-loss cooldown."""
        expire_time = self.symbol_loss_cooldown.get(symbol, 0.0)
        remaining = int(expire_time - time.time())
        if remaining > 0:
            return True, remaining
        return False, 0

    def check_daily_loss_limit(self, config: dict[str, Any], floating_profit: float = 0.0) -> tuple[bool, str]:
        """Check if daily loss exceeds configured limit (closed loss + current floating loss)."""
        self.reset_daily_if_new_day()
        limit = float(config.get("daily_loss_limit_usd", 0) or 0)
        if limit <= 0:
            return False, ""

        current_loss = self.daily_closed_loss
        if floating_profit < 0:
            current_loss += abs(floating_profit)

        if current_loss >= limit:
            return True, f"Daily Loss Limit Reached (${current_loss:.2f} >= ${limit:.2f})"
        return False, ""

    def check_basket_sl(self, config: dict[str, Any], floating_profit: float) -> tuple[bool, str]:
        """Check if total floating loss hit the Basket Stop Loss threshold."""
        basket_sl = float(config.get("sl_target_usd", 0) or 0)
        if basket_sl > 0 and floating_profit <= -abs(basket_sl):
            return True, f"Basket Stop Loss Hit (${floating_profit:.2f} <= -${basket_sl:.2f})"
        return False, ""

    def check_basket_tp(self, config: dict[str, Any], floating_profit: float) -> tuple[bool, str]:
        """Check if total floating profit hit the Basket Take Profit threshold."""
        basket_tp = float(config.get("tp_target_usd", 0) or 0)
        if basket_tp > 0 and floating_profit >= basket_tp:
            return True, f"Basket Take Profit Reached (${floating_profit:.2f} >= ${basket_tp:.2f})"
        return False, ""

    def calculate_lot_size(
        self,
        symbol: str,
        account_equity: float,
        sl_distance_price: float,
        symbol_info: Any,
        config: dict[str, Any],
    ) -> float:
        """คำนวณขนาด Lot ตามหลัก Money Management ที่ปลอดภัย.
        
        Formula:
        Risk USD = Equity * (Risk % / 100)
        Points = SL Distance / Point
        Lot = Risk USD / (Points * TickValue / (TickSize / Point))
        """
        use_dynamic = bool(config.get("use_dynamic_lot", True))
        default_lot = float(config.get("default_lot", 0.05))

        if not use_dynamic or account_equity <= 0 or sl_distance_price <= 0 or symbol_info is None:
            return self._clamp_lot(default_lot, symbol_info)

        risk_pct = max(0.1, min(5.0, float(config.get("risk_percent", 0.5))))
        risk_usd = account_equity * (risk_pct / 100.0)

        point = float(symbol_info.point) if getattr(symbol_info, "point", None) else 0.00001
        tick_size = float(symbol_info.trade_tick_size) if getattr(symbol_info, "trade_tick_size", None) else point
        tick_value = float(symbol_info.trade_tick_value) if getattr(symbol_info, "trade_tick_value", None) else 1.0

        if point <= 0 or tick_size <= 0 or tick_value <= 0:
            return self._clamp_lot(default_lot, symbol_info)

        # คำนวณจำนวน ticks/points
        points = sl_distance_price / point
        value_per_point_per_lot = (tick_value / (tick_size / point))

        if value_per_point_per_lot <= 0 or points <= 0:
            return self._clamp_lot(default_lot, symbol_info)

        calculated_lot = risk_usd / (points * value_per_point_per_lot)

        # Asset-specific sanity capping to prevent oversized margin requirements
        upper_lot_cap = default_lot * 2.5
        if symbol in {"XAUUSD", "XAUUSDm", "GOLD"}:
            upper_lot_cap = min(upper_lot_cap, account_equity / 500.0 * 0.05 + 0.01)
        elif symbol in {"BTCUSD", "BTCUSDm", "ETHUSD", "ETHUSDm"}:
            upper_lot_cap = min(upper_lot_cap, 0.05)

        lot = min(calculated_lot, max(default_lot, upper_lot_cap))
        return self._clamp_lot(lot, symbol_info)

    def _clamp_lot(self, lot: float, symbol_info: Any) -> float:
        if symbol_info is None:
            return max(0.01, round(lot, 2))

        vol_min = float(getattr(symbol_info, "volume_min", 0.01)) or 0.01
        vol_max = float(getattr(symbol_info, "volume_max", 10.0)) or 10.0
        vol_step = float(getattr(symbol_info, "volume_step", 0.01)) or 0.01

        lot = max(vol_min, min(vol_max, lot))
        steps = round(lot / vol_step)
        clamped = round(steps * vol_step, 4)
        return max(vol_min, clamped)
