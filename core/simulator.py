from __future__ import annotations

import math
import random
import threading
import time
from collections import deque
from copy import deepcopy
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from .settings_store import SettingsStore, is_trading_hours_active


@dataclass
class Position:
    ticket: int
    symbol: str
    direction: str
    lot: float
    entry: float
    sl: float
    tp: float
    profit: float = 0.0
    opened_at: float = 0.0


@dataclass
class PendingOrder:
    ticket: int
    symbol: str
    direction: str
    order_type: str
    lot: float
    price: float
    sl: float
    tp: float
    created_at: float


BRAIN_NAMES = [
    "Trend Brain",
    "Momentum Brain",
    "Volatility Brain",
    "Pattern Brain",
    "Liquidity Brain",
    "Sentiment Brain",
    "News Brain",
    "Correlation Brain",
    "Volume Brain",
    "Risk Brain",
    "Time Brain",
    "Cycle Brain",
    "Divergence Brain",
    "Adaptive Brain",
    "Machine Learning Brain",
    "Quantum Brain",
]

BASES = {
    "EURUSD": 1.08763,
    "GBPUSD": 1.27215,
    "USDJPY": 156.842,
    "AUDUSD": 0.65421,
    "NZDUSD": 0.61242,
    "USDCHF": 0.89312,
    "USDCAD": 1.37452,
    "EURJPY": 170.221,
    "GBPJPY": 199.852,
    "EURGBP": 0.85421,
    "XAUUSD": 2331.45,
    "XAGUSD": 29.842,
    "BTCUSD": 67345.0,
    "ETHUSD": 3542.50,
    "UKOIL": 82.45,
    "USOIL": 78.395,
}

VOLATILITY = {
    "FOREX": 0.00032,
    "JPY": 0.038,
    "GOLD": 1.7,
    "SILVER": 0.09,
    "BTC": 145.0,
    "ETH": 18.0,
    "OIL": 0.18,
}

SEED_SCORES = {
    "EURUSD": 92,
    "XAUUSD": 88,
    "GBPUSD": 85,
    "USDJPY": 82,
    "BTCUSD": 78,
    "AUDUSD": 75,
    "USDCAD": 72,
    "NZDUSD": 70,
    "EURJPY": 68,
    "XAGUSD": 65,
    "USDCHF": 58,
    "GBPJPY": 55,
    "EURGBP": 52,
    "UKOIL": 48,
    "USOIL": 45,
    "ETHUSD": 74,
}


class MarketSimulator:
    """Demo market/state engine used by the web UI.

    The simulator intentionally behaves like a live terminal while remaining
    disconnected from any broker. Live trading is handled by mt5_bridge.py.
    """

    def __init__(self, settings: SettingsStore):
        self.settings = settings
        self._lock = threading.RLock()
        self._rng = random.Random(20260729)
        self._running = True
        self._ticket = 260729001
        self.balance = 25430.68
        self.equity = 26187.42
        self.today_profit = 782.36
        self.total_profit = 4187.42
        self.prices = dict(BASES)
        self.previous_prices = dict(BASES)
        self.scores = dict(SEED_SCORES)
        self.brain_scores: dict[str, list[int]] = {}
        self.chart_data: dict[str, deque[dict[str, float | int]]] = {}
        self.positions: list[Position] = []
        self.pending_orders: list[PendingOrder] = []
        self.last_autotrade = 0.0
        self._seed_charts()
        self._seed_positions()
        self._recompute_brains()
        self._thread = threading.Thread(target=self._loop, name="nexora-market-simulator", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False

    def _next_ticket(self) -> int:
        self._ticket += 1
        return self._ticket

    @staticmethod
    def _digits(symbol: str) -> int:
        if symbol.endswith("JPY"):
            return 3
        if symbol in {"XAUUSD", "XAGUSD", "UKOIL", "USOIL", "ETHUSD"}:
            return 2
        if symbol == "BTCUSD":
            return 1
        return 5

    @staticmethod
    def _group(symbol: str) -> str:
        if symbol in {"XAUUSD", "XAGUSD"}:
            return "GOLD"
        if symbol in {"BTCUSD", "ETHUSD"}:
            return "CRYPTO"
        if symbol in {"UKOIL", "USOIL"}:
            return "OIL"
        return "FOREX"

    @staticmethod
    def _volatility(symbol: str) -> float:
        if symbol.endswith("JPY"):
            return VOLATILITY["JPY"]
        if symbol == "XAUUSD":
            return VOLATILITY["GOLD"]
        if symbol == "XAGUSD":
            return VOLATILITY["SILVER"]
        if symbol == "BTCUSD":
            return VOLATILITY["BTC"]
        if symbol == "ETHUSD":
            return VOLATILITY["ETH"]
        if symbol in {"UKOIL", "USOIL"}:
            return VOLATILITY["OIL"]
        return VOLATILITY["FOREX"]

    def _seed_charts(self) -> None:
        now = int(time.time())
        for symbol, base in BASES.items():
            rows: deque[dict[str, float | int]] = deque(maxlen=140)
            price = base * 0.994
            vol = self._volatility(symbol)
            drift = vol * 0.04
            for i in range(120):
                open_price = price
                move = self._rng.gauss(drift, vol * 0.32)
                close = max(0.00001, open_price + move)
                high = max(open_price, close) + abs(self._rng.gauss(0, vol * 0.18))
                low = min(open_price, close) - abs(self._rng.gauss(0, vol * 0.18))
                rows.append(
                    {
                        "time": now - (120 - i) * 900,
                        "open": round(open_price, self._digits(symbol)),
                        "high": round(high, self._digits(symbol)),
                        "low": round(low, self._digits(symbol)),
                        "close": round(close, self._digits(symbol)),
                        "volume": int(max(70, self._rng.gauss(720, 260))),
                    }
                )
                price = close
            self.chart_data[symbol] = rows
            self.prices[symbol] = float(rows[-1]["close"])
            self.previous_prices[symbol] = float(rows[-2]["close"])

    def _seed_positions(self) -> None:
        initial = [
            ("EURUSD", "BUY", 0.50),
            ("GBPUSD", "BUY", 0.30),
            ("XAUUSD", "BUY", 0.20),
            ("USDJPY", "SELL", 0.30),
            ("BTCUSD", "BUY", 0.10),
        ]
        for symbol, direction, lot in initial:
            price = self.prices[symbol]
            atr = self._atr(symbol)
            sign = 1 if direction == "BUY" else -1
            entry = price - sign * atr * self._rng.uniform(0.2, 0.8)
            self.positions.append(
                Position(
                    ticket=self._next_ticket(),
                    symbol=symbol,
                    direction=direction,
                    lot=lot,
                    entry=round(entry, self._digits(symbol)),
                    sl=round(entry - sign * atr, self._digits(symbol)),
                    tp=round(entry + sign * atr * 2, self._digits(symbol)),
                    opened_at=time.time() - self._rng.randint(600, 7200),
                )
            )
        self._mark_positions()

    def _atr(self, symbol: str) -> float:
        candles = list(self.chart_data[symbol])[-14:]
        ranges = [float(c["high"]) - float(c["low"]) for c in candles]
        atr = sum(ranges) / max(1, len(ranges))
        return max(atr, self._volatility(symbol) * 0.45)

    def _recompute_brains(self) -> None:
        for symbol, score in self.scores.items():
            values = []
            for idx in range(16):
                modifier = math.sin((idx + 1) * 0.71 + len(symbol)) * 5.5
                values.append(int(max(25, min(99, score + modifier + self._rng.uniform(-3, 3)))))
            self.brain_scores[symbol] = values

    def _loop(self) -> None:
        tick = 0
        while self._running:
            time.sleep(1.2)
            tick += 1
            with self._lock:
                for symbol in self.prices:
                    self.previous_prices[symbol] = self.prices[symbol]
                    vol = self._volatility(symbol)
                    recent = list(self.chart_data[symbol])[-10:]
                    momentum = float(recent[-1]["close"]) - float(recent[0]["close"])
                    drift = max(-vol * 0.08, min(vol * 0.08, momentum * 0.025))
                    price = max(0.00001, self.prices[symbol] + self._rng.gauss(drift, vol * 0.08))
                    self.prices[symbol] = round(price, self._digits(symbol))

                    if tick % 10 == 0:
                        last = self.chart_data[symbol][-1]
                        new_open = float(last["close"])
                        move = self._rng.gauss(drift, vol * 0.34)
                        close = max(0.00001, new_open + move)
                        high = max(new_open, close) + abs(self._rng.gauss(0, vol * 0.15))
                        low = min(new_open, close) - abs(self._rng.gauss(0, vol * 0.15))
                        self.chart_data[symbol].append(
                            {
                                "time": int(time.time()),
                                "open": round(new_open, self._digits(symbol)),
                                "high": round(high, self._digits(symbol)),
                                "low": round(low, self._digits(symbol)),
                                "close": round(close, self._digits(symbol)),
                                "volume": int(max(70, self._rng.gauss(720, 260))),
                            }
                        )
                    else:
                        last = self.chart_data[symbol][-1]
                        last["close"] = self.prices[symbol]
                        last["high"] = max(float(last["high"]), self.prices[symbol])
                        last["low"] = min(float(last["low"]), self.prices[symbol])
                        last["volume"] = int(last["volume"]) + self._rng.randint(1, 18)

                    score_change = self._rng.choice([-1, 0, 0, 0, 1])
                    self.scores[symbol] = int(max(35, min(98, self.scores[symbol] + score_change)))

                self._mark_positions()
                self._recompute_brains()
                self._trigger_pending_orders()
                self._autotrade_tick()

    def _mark_positions(self) -> None:
        floating = 0.0
        for pos in self.positions:
            current = self.prices[pos.symbol]
            delta = current - pos.entry
            if pos.direction == "SELL":
                delta *= -1
            multiplier = self._profit_multiplier(pos.symbol)
            pos.profit = round(delta * multiplier * pos.lot, 2)
            floating += pos.profit
        self.equity = round(self.balance + floating, 2)
        self.total_profit = round(4187.42 + floating, 2)

    @staticmethod
    def _profit_multiplier(symbol: str) -> float:
        if symbol.endswith("JPY"):
            return 700.0
        if symbol in {"EURUSD", "GBPUSD", "AUDUSD", "NZDUSD", "USDCHF", "USDCAD", "EURGBP"}:
            return 100000.0
        if symbol in {"XAUUSD", "XAGUSD"}:
            return 100.0
        if symbol == "BTCUSD":
            return 0.9
        if symbol == "ETHUSD":
            return 4.0
        return 100.0

    def _trigger_pending_orders(self) -> None:
        triggered: list[PendingOrder] = []
        for order in self.pending_orders:
            current = self.prices[order.symbol]
            if order.order_type == "BUY_LIMIT" and current <= order.price:
                triggered.append(order)
            elif order.order_type == "SELL_LIMIT" and current >= order.price:
                triggered.append(order)
            elif order.order_type == "BUY_STOP" and current >= order.price:
                triggered.append(order)
            elif order.order_type == "SELL_STOP" and current <= order.price:
                triggered.append(order)
        for order in triggered:
            self.positions.append(
                Position(
                    ticket=order.ticket,
                    symbol=order.symbol,
                    direction=order.direction,
                    lot=order.lot,
                    entry=order.price,
                    sl=order.sl,
                    tp=order.tp,
                    opened_at=time.time(),
                )
            )
            self.pending_orders.remove(order)

    def _autotrade_tick(self) -> None:
        """AutoTrade engine — ทำงานภายใน _loop ที่ถือ self._lock อยู่แล้ว.
        เปิดเทรด 1 ออเดอร์ต่อกลุ่ม Priority ต่อรอบ (P1 → P2 → P3)
        """
        try:
            config = self.settings.get()
            if not config.get("autotrade"):
                return

            # ——— TP Target: ปิดออเดอร์ทั้งหมดถ้ากำไร float ถึงเป้า ———
            target = float(config.get("tp_target_usd", 0) or 0)
            floating = sum(p.profit for p in self.positions)
            if target > 0 and floating >= target:
                realized = sum(p.profit for p in self.positions)
                self.balance = round(self.balance + realized, 2)
                self.today_profit = round(self.today_profit + realized, 2)
                self.positions.clear()
                self._mark_positions()
                self.last_autotrade = time.time()
                return

            # ——— Cooldown ———
            cooldown = int(config.get("cooldown_seconds", 5))
            if time.time() - self.last_autotrade < cooldown:
                return

            # ——— จำกัดจำนวน Position ———
            max_pos = int(config.get("max_positions", 5))
            if len(self.positions) >= max_pos:
                return

            # ——— เช็คเวลาเทรด (Trading Hours) ———
            if not is_trading_hours_active(config):
                return

            # ——— แบ่ง threshold แต่ละ Priority ———
            pri = config.get("priority_confidence", {})
            p1_min = int(pri.get("PRIORITY_1", 85))
            p2_min = int(pri.get("PRIORITY_2", 65))
            p3_min = int(pri.get("PRIORITY_3", 62))

            enabled = {a["symbol"] for a in config["assets"] if a.get("enabled")}
            held    = {p.symbol for p in self.positions}
            lot     = float(config.get("default_lot", 0.10))

            # ——— จัดกลุ่ม candidates ตาม Priority จริง ๆ ———
            # P1: score >= p1_min
            # P2: p2_min <= score < p1_min
            # P3: p3_min <= score < p2_min
            def group_of(score: int) -> str:
                if score >= p1_min:
                    return "P1"
                if score >= p2_min:
                    return "P2"
                if score >= p3_min:
                    return "P3"
                return "NONE"

            groups: dict[str, list[str]] = {"P1": [], "P2": [], "P3": []}
            for sym, score in self.scores.items():
                if sym not in enabled or sym in held:
                    continue
                g = group_of(score)
                if g != "NONE":
                    groups[g].append(sym)

            # ——— ตรวจว่ากลุ่มไหนมี position อยู่แล้ว ———
            held_groups: set[str] = set()
            for p in self.positions:
                held_groups.add(group_of(self.scores.get(p.symbol, 0)))

            # ——— เปิดเทรด 1 ออเดอร์ต่อกลุ่มที่ยังไม่มี position ———
            opened = 0
            for group_key in ("P1", "P2", "P3"):
                if len(self.positions) + opened >= max_pos:
                    break
                # ถ้ากลุ่มนี้มี position แล้ว ข้ามไป
                if group_key in held_groups:
                    continue
                candidates = groups[group_key]
                if not candidates:
                    continue
                # เลือกตัวที่ score สูงสุดในกลุ่มนั้น
                symbol = max(candidates, key=lambda s: self.scores[s])
                direction = "BUY" if self.prices[symbol] >= self.previous_prices[symbol] else "SELL"
                self._open_market_locked(symbol, direction, lot)
                held_groups.add(group_key)   # mark ว่ากลุ่มนี้เปิดแล้ว
                held.add(symbol)
                opened += 1

            if opened > 0:
                self.last_autotrade = time.time()

        except Exception:
            pass  # ป้องกัน loop หยุดถ้า autotrade error


    def _open_market_locked(self, symbol: str, direction: str, lot: float) -> dict[str, Any]:
        """เปิด Market Order โดยสมมติว่า self._lock ถูกถือไว้แล้ว (ใช้ใน _autotrade_tick)."""
        if symbol not in self.prices:
            raise ValueError(f"Unknown symbol: {symbol}")
        direction = direction.upper()
        if direction not in {"BUY", "SELL"}:
            raise ValueError("direction must be BUY or SELL")
        lot = max(0.01, min(float(lot), 10.0))
        price = self.prices[symbol]
        atr = self._atr(symbol)
        sign = 1 if direction == "BUY" else -1
        pos = Position(
            ticket=self._next_ticket(),
            symbol=symbol,
            direction=direction,
            lot=round(lot, 2),
            entry=price,
            sl=round(price - sign * atr, self._digits(symbol)),
            tp=round(price + sign * atr * 2, self._digits(symbol)),
            opened_at=time.time(),
        )
        self.positions.append(pos)
        self._mark_positions()
        return asdict(pos)

    def open_market(self, symbol: str, direction: str, lot: float) -> dict[str, Any]:
        """เปิด Market Order จาก API (ขอ lock เอง)."""
        with self._lock:
            return self._open_market_locked(symbol, direction, lot)

    def create_pending(
        self,
        symbol: str,
        order_type: str,
        lot: float,
        price: float | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            order_type = order_type.upper()
            if order_type not in {"BUY_LIMIT", "SELL_LIMIT", "BUY_STOP", "SELL_STOP"}:
                raise ValueError("Unsupported pending order type")
            current = self.prices[symbol]
            atr = self._atr(symbol)
            if price is None:
                if order_type in {"BUY_LIMIT", "SELL_STOP"}:
                    price = current - atr * 0.7
                else:
                    price = current + atr * 0.7
            direction = "BUY" if order_type.startswith("BUY") else "SELL"
            sign = 1 if direction == "BUY" else -1
            pending = PendingOrder(
                ticket=self._next_ticket(),
                symbol=symbol,
                direction=direction,
                order_type=order_type,
                lot=round(max(0.01, min(float(lot), 10.0)), 2),
                price=round(float(price), self._digits(symbol)),
                sl=round(float(price) - sign * atr, self._digits(symbol)),
                tp=round(float(price) + sign * atr * 2, self._digits(symbol)),
                created_at=time.time(),
            )
            self.pending_orders.append(pending)
            return asdict(pending)

    def close_position(self, ticket: int) -> dict[str, Any]:
        with self._lock:
            for pos in list(self.positions):
                if pos.ticket == int(ticket):
                    self.balance = round(self.balance + pos.profit, 2)
                    self.today_profit = round(self.today_profit + pos.profit, 2)
                    self.positions.remove(pos)
                    self._mark_positions()
                    return asdict(pos)
        raise ValueError("Position not found")

    def close_all(self) -> dict[str, Any]:
        with self._lock:
            closed = [asdict(p) for p in self.positions]
            realized = round(sum(p.profit for p in self.positions), 2)
            self.balance = round(self.balance + realized, 2)
            self.today_profit = round(self.today_profit + realized, 2)
            self.positions.clear()
            self._mark_positions()
            return {"closed": closed, "realized": realized}

    def chart(self, symbol: str) -> dict[str, Any]:
        with self._lock:
            if symbol not in self.chart_data:
                raise ValueError("Unknown symbol")
            candles = deepcopy(list(self.chart_data[symbol])[-100:])
            closes = [float(c["close"]) for c in candles]
            ema20 = self._ema(closes, 20)
            ema50 = self._ema(closes, 50)
            ema200 = self._ema(closes, min(100, len(closes)))
            rsi = self._rsi(closes, 14)
            macd, signal, hist = self._macd(closes)
            atr = self._atr(symbol)
            current = self.prices[symbol]
            trend_up = ema20[-1] >= ema50[-1]
            tp = current + atr * 2 if trend_up else current - atr * 2
            sl = current - atr if trend_up else current + atr
            return {
                "symbol": symbol,
                "candles": candles,
                "ema20": ema20,
                "ema50": ema50,
                "ema200": ema200,
                "rsi": rsi,
                "macd": macd,
                "macd_signal": signal,
                "macd_hist": hist,
                "atr": round(atr, self._digits(symbol)),
                "tp": round(tp, self._digits(symbol)),
                "sl": round(sl, self._digits(symbol)),
                "direction": "BUY" if trend_up else "SELL",
            }

    @staticmethod
    def _ema(values: list[float], period: int) -> list[float]:
        if not values:
            return []
        alpha = 2 / (period + 1)
        result = [values[0]]
        for value in values[1:]:
            result.append(alpha * value + (1 - alpha) * result[-1])
        return result

    @staticmethod
    def _rsi(values: list[float], period: int) -> list[float]:
        if len(values) < 2:
            return [50.0] * len(values)
        gains = [0.0]
        losses = [0.0]
        for previous, current in zip(values, values[1:]):
            change = current - previous
            gains.append(max(0.0, change))
            losses.append(max(0.0, -change))
        result: list[float] = []
        avg_gain = 0.0
        avg_loss = 0.0
        for idx in range(len(values)):
            start = max(0, idx - period + 1)
            window_gains = gains[start : idx + 1]
            window_losses = losses[start : idx + 1]
            avg_gain = sum(window_gains) / max(1, len(window_gains))
            avg_loss = sum(window_losses) / max(1, len(window_losses))
            if avg_loss == 0:
                result.append(100.0 if avg_gain > 0 else 50.0)
            else:
                rs = avg_gain / avg_loss
                result.append(100 - 100 / (1 + rs))
        return result

    def _macd(self, values: list[float]) -> tuple[list[float], list[float], list[float]]:
        ema12 = self._ema(values, 12)
        ema26 = self._ema(values, 26)
        macd = [a - b for a, b in zip(ema12, ema26)]
        signal = self._ema(macd, 9)
        hist = [a - b for a, b in zip(macd, signal)]
        return macd, signal, hist

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            config = self.settings.get()
            enabled_map = {a["symbol"]: bool(a.get("enabled")) for a in config["assets"]}
            assets = []
            for symbol, price in self.prices.items():
                change = price - self.previous_prices[symbol]
                change_pct = (change / self.previous_prices[symbol] * 100) if self.previous_prices[symbol] else 0.0
                brains = self.brain_scores[symbol]
                assets.append(
                    {
                        "symbol": symbol,
                        "group": self._group(symbol),
                        "enabled": enabled_map.get(symbol, True),
                        "price": price,
                        "change": round(change, self._digits(symbol)),
                        "change_pct": round(change_pct, 3),
                        "score": self.scores[symbol],
                        "direction": "BUY" if price >= self.previous_prices[symbol] else "SELL",
                        "brain_scores": brains,
                        "brain_average": round(sum(brains) / len(brains), 1),
                    }
                )
            ranked = sorted([a for a in assets if a["enabled"]], key=lambda x: x["score"], reverse=True)
            priority_groups = {
                "PRIORITY_1": ranked[:5],
                "PRIORITY_2": ranked[5:10],
                "PRIORITY_3": ranked[10:],
            }
            floating = round(sum(p.profit for p in self.positions), 2)
            buy_count = sum(1 for a in assets if a["direction"] == "BUY")
            sell_count = len(assets) - buy_count
            buy_ratio = round(buy_count / max(1, len(assets)) * 100)
            return {
                "mode": "DEMO",
                "connected": True,
                "server": "NEXORA-SIM",
                "account": {
                    "balance": self.balance,
                    "equity": self.equity,
                    "total_profit": self.total_profit,
                    "today_profit": self.today_profit,
                    "floating_profit": floating,
                    "currency": "USD",
                },
                "buy_sell_ratio": {"buy": buy_ratio, "sell": 100 - buy_ratio},
                "assets": assets,
                "priorities": priority_groups,
                "positions": [asdict(p) for p in self.positions],
                "pending_orders": [asdict(p) for p in self.pending_orders],
                "settings": {
                    "priority_confidence": config["priority_confidence"],
                    "tp_target_usd": config["tp_target_usd"],
                    "risk_percent": config["risk_percent"],
                    "default_lot": config["default_lot"],
                    "max_positions": config["max_positions"],
                    "cooldown_seconds": config.get("cooldown_seconds", 5),
                    "autotrade": config["autotrade"],
                    "trading_hours": config.get("trading_hours", {"start": "00:00", "end": "23:59"}),
                    "telegram": {
                        "enabled": config["telegram"].get("enabled", False),
                        "chat_id": config["telegram"].get("chat_id", ""),
                        "token_set": bool(config["telegram"].get("bot_token")),
                    },
                },
                "brains": [
                    {"id": index + 1, "name": name, "score": round(sum(v[index] for v in self.brain_scores.values()) / len(self.brain_scores))}
                    for index, name in enumerate(BRAIN_NAMES)
                ],
                "sessions": self._get_sessions(),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    def _get_sessions(self) -> list[dict[str, Any]]:
        tz = timezone(timedelta(hours=7))
        now = datetime.now(tz)
        current_m = now.hour * 60 + now.minute

        # Forex Market Sessions in Thailand Time (UTC+7)
        raw = [
            {"name": "Sydney", "start": "05:00", "end": "14:00"},
            {"name": "Tokyo", "start": "07:00", "end": "16:00"},
            {"name": "London", "start": "14:00", "end": "23:00"},
            {"name": "New York", "start": "19:00", "end": "04:00"},
        ]

        result = []
        for s in raw:
            sh, sm = map(int, s["start"].split(":"))
            eh, em = map(int, s["end"].split(":"))
            start_m = sh * 60 + sm
            end_m = eh * 60 + em

            if start_m <= end_m:
                is_open = start_m <= current_m < end_m
            else:
                is_open = current_m >= start_m or current_m < end_m

            if is_open:
                status = "OPEN"
            elif current_m < start_m:
                status = "UPCOMING"
            else:
                status = "CLOSED"

            result.append({
                "name": s["name"],
                "start": s["start"],
                "end": s["end"],
                "status": status
            })

        return result

