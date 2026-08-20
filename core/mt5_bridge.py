from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from typing import Any

from .signal_engine import SignalEngine


class MT5Unavailable(RuntimeError):
    pass


class MT5Bridge:
    def __init__(self) -> None:
        self.mt5 = None
        self.connected = False
        self.last_message = "Not connected"
        self.live_enabled = os.getenv("ENABLE_LIVE_TRADING", "false").strip().lower() == "true"
        self.symbol_map = self._load_symbol_map(os.getenv("SYMBOL_MAP_JSON", "{}"))
        self.signal_engine = SignalEngine()

    @staticmethod
    def _load_symbol_map(raw: str) -> dict[str, str]:
        try:
            value = json.loads(raw)
            return value if isinstance(value, dict) else {}
        except json.JSONDecodeError:
            return {}

    def broker_symbol(self, symbol: str) -> str:
        return self.symbol_map.get(symbol, symbol)

    def connect(self) -> dict[str, Any]:
        try:
            import MetaTrader5 as mt5  # type: ignore
        except ImportError as exc:
            self.connected = False
            self.last_message = "MetaTrader5 package is not installed. Run INSTALL_LIVE_MT5.bat"
            raise MT5Unavailable(self.last_message) from exc

        self.mt5 = mt5
        path = os.getenv("MT5_TERMINAL_PATH", "").strip().strip('"').strip("'")
        login_raw = os.getenv("MT5_LOGIN", "").strip().strip('"').strip("'")
        password = os.getenv("MT5_PASSWORD", "").strip().strip('"').strip("'")
        server = os.getenv("MT5_SERVER", "").strip().strip('"').strip("'")

        kwargs: dict[str, Any] = {}
        if login_raw:
            try:
                kwargs["login"] = int(login_raw)
            except ValueError:
                pass
        if password:
            kwargs["password"] = password
        if server:
            kwargs["server"] = server

        initialized = False
        if path and os.path.exists(path):
            initialized = mt5.initialize(path, **kwargs)
        else:
            initialized = mt5.initialize(**kwargs)

        # Auto-scan for terminal64.exe if default initialize failed
        if not initialized and not path:
            candidate_paths = [
                r"C:\Program Files\MetaTrader 5\terminal64.exe",
                r"C:\Program Files\Exness MetaTrader 5\terminal64.exe",
                r"C:\Program Files\Exness MetaTrader 5 Terminal\terminal64.exe",
                r"C:\Program Files\XM MetaTrader 5\terminal64.exe",
                r"C:\Program Files\ICMarkets MetaTrader 5\terminal64.exe",
                r"C:\Program Files\FBS MetaTrader 5\terminal64.exe",
            ]
            pf = os.getenv("ProgramFiles", r"C:\Program Files")
            pf86 = os.getenv("ProgramFiles(x86)", r"C:\Program Files (x86)")
            for base in (pf, pf86):
                if os.path.exists(base):
                    for root, _, files in os.walk(base):
                        if "terminal64.exe" in files:
                            candidate_paths.append(os.path.join(root, "terminal64.exe"))

            for cand in candidate_paths:
                if os.path.exists(cand):
                    if mt5.initialize(cand, **kwargs):
                        initialized = True
                        break

        if not initialized:
            error = mt5.last_error()
            self.connected = False
            self.last_message = f"MT5 initialize failed: {error}. Please open MT5 app manually or check MT5_LOGIN/SERVER in .env"
            raise MT5Unavailable(self.last_message)

        account = mt5.account_info()
        if account is None:
            self.last_message = f"MT5 account_info failed: {mt5.last_error()}"
            mt5.shutdown()
            self.connected = False
            raise MT5Unavailable(self.last_message)

        self.connected = True
        self.last_message = f"Connected: {account.login} / {account.server}"
        return self.status()

    def shutdown(self) -> None:
        if self.mt5 is not None:
            self.mt5.shutdown()
        self.connected = False

    def status(self) -> dict[str, Any]:
        account = self.mt5.account_info() if self.connected and self.mt5 else None
        return {
            "connected": bool(self.connected and account is not None),
            "message": self.last_message,
            "live_enabled": self.live_enabled,
            "account": account._asdict() if account is not None else None,
        }

    def get_symbol_info(self, symbol: str) -> Any:
        if not self.connected or not self.mt5:
            return None
        broker_sym = self.broker_symbol(symbol)
        self.mt5.symbol_select(broker_sym, True)
        return self.mt5.symbol_info(broker_sym)

    def fetch_candles(self, symbol: str, timeframe: str = "M15", count: int = 100) -> list[dict[str, Any]]:
        if not self.connected or not self.mt5:
            return []
        tf_map = {
            "M1": self.mt5.TIMEFRAME_M1,
            "M5": self.mt5.TIMEFRAME_M5,
            "M15": self.mt5.TIMEFRAME_M15,
            "M30": self.mt5.TIMEFRAME_M30,
            "H1": self.mt5.TIMEFRAME_H1,
            "H4": self.mt5.TIMEFRAME_H4,
            "D1": self.mt5.TIMEFRAME_D1,
        }
        broker_sym = self.broker_symbol(symbol)
        self.mt5.symbol_select(broker_sym, True)
        tf = tf_map.get(timeframe, self.mt5.TIMEFRAME_M15)
        rates = self.mt5.copy_rates_from_pos(broker_sym, tf, 0, count)
        if rates is None or len(rates) == 0:
            return []
        return [
            {
                "time": int(row["time"]),
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
                "volume": int(row["tick_volume"]),
            }
            for row in rates
        ]

    def analyze_symbol(self, symbol: str) -> dict[str, Any]:
        """ดึงข้อมูลกราฟจริง M15, H1, H4 จาก MT5 และส่งให้ SignalEngine วิเคราะห์."""
        m15_candles = self.fetch_candles(symbol, "M15", 100)
        h1_candles = self.fetch_candles(symbol, "H1", 50)
        h4_candles = self.fetch_candles(symbol, "H4", 50)
        return self.signal_engine.analyze_symbol(symbol, m15_candles, h1_candles, h4_candles)

    def overlay_state(self, state: dict[str, Any]) -> dict[str, Any]:
        if not self.connected or not self.mt5:
            state["mode"] = "LIVE-OFFLINE"
            state["connected"] = False
            state["server"] = self.last_message
            return state

        account = self.mt5.account_info()
        positions = self.mt5.positions_get()
        if account is None:
            state["connected"] = False
            state["server"] = str(self.mt5.last_error())
            return state

        state["mode"] = "LIVE"
        state["connected"] = True
        state["server"] = account.server
        state["account"] = {
            "balance": float(account.balance),
            "equity": float(account.equity),
            "total_profit": float(account.profit),
            "today_profit": float(account.profit),
            "floating_profit": float(account.profit),
            "currency": account.currency,
        }
        state["positions"] = [self._position_dict(p) for p in (positions or [])]
        return state

    def _position_dict(self, p: Any) -> dict[str, Any]:
        direction = "BUY" if p.type == self.mt5.POSITION_TYPE_BUY else "SELL"
        return {
            "ticket": int(p.ticket),
            "symbol": str(p.symbol),
            "direction": direction,
            "lot": float(p.volume),
            "entry": float(p.price_open),
            "sl": float(p.sl),
            "tp": float(p.tp),
            "profit": float(p.profit),
            "opened_at": float(p.time),
        }

    def chart(self, symbol: str, timeframe: str = "M15", count: int = 100) -> dict[str, Any]:
        if not self.connected or not self.mt5:
            raise MT5Unavailable("MT5 is not connected")
        candles = self.fetch_candles(symbol, timeframe, count)
        if not candles:
            raise MT5Unavailable(f"Cannot fetch candles for {symbol}")
        closes = [c["close"] for c in candles]
        ema20 = self.signal_engine._ema(closes, 20)
        ema50 = self.signal_engine._ema(closes, 50)
        ema200 = self.signal_engine._ema(closes, min(200, len(closes)))
        atr = self.signal_engine._atr(candles, 14)
        current = closes[-1]
        trend_up = ema20[-1] >= ema50[-1]
        rsi = self.signal_engine._rsi(closes, 14)
        macd, signal, hist = self.signal_engine._macd(closes)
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
            "atr": atr,
            "tp": current + atr * 2.5 if trend_up else current - atr * 2.5,
            "sl": current - atr * 1.5 if trend_up else current + atr * 1.5,
            "direction": "BUY" if trend_up else "SELL",
        }

    def _get_atr(self, broker_symbol: str, period: int = 14) -> float:
        candles = self.fetch_candles(broker_symbol, "M15", period + 10)
        if not candles or len(candles) < 2:
            info = self.mt5.symbol_info(broker_symbol)
            return float(info.point) * 250 if info else 0.001
        return self.signal_engine._atr(candles, period)

    def market_order(
        self,
        symbol: str,
        direction: str,
        lot: float,
        atr_sl_mult: float = 1.5,
        atr_tp_mult: float = 2.5,
    ) -> dict[str, Any]:
        self._assert_live()
        broker_symbol = self.broker_symbol(symbol)
        if not self.mt5.symbol_select(broker_symbol, True):
            raise MT5Unavailable(f"Cannot select symbol {broker_symbol}")
        tick = self.mt5.symbol_info_tick(broker_symbol)
        info = self.mt5.symbol_info(broker_symbol)
        if tick is None or info is None:
            raise MT5Unavailable(f"No tick/info for {broker_symbol}")

        direction = direction.upper()
        order_type = self.mt5.ORDER_TYPE_BUY if direction == "BUY" else self.mt5.ORDER_TYPE_SELL
        price = tick.ask if direction == "BUY" else tick.bid
        volume = self._normalize_volume(lot, info)

        # คำนวณ ATR และตรวจเช็ค stops_level
        atr = self._get_atr(broker_symbol)
        digits = int(info.digits)
        point = float(info.point) or 0.00001
        stops_level = float(getattr(info, "trade_stops_level", 0)) * point

        sl_distance = max(atr * atr_sl_mult, stops_level + 5 * point)
        tp_distance = max(atr * atr_tp_mult, stops_level + 10 * point)

        sign = 1 if direction == "BUY" else -1
        sl = round(price - sign * sl_distance, digits)
        tp = round(price + sign * tp_distance, digits)

        request = {
            "action": self.mt5.TRADE_ACTION_DEAL,
            "symbol": broker_symbol,
            "volume": volume,
            "type": order_type,
            "price": price,
            "sl": sl,
            "tp": tp,
            "deviation": 25,
            "magic": 160016,
            "comment": "NEXORA RiskPro",
            "type_time": self.mt5.ORDER_TIME_GTC,
            "type_filling": self._filling_mode(info),
        }
        check = self.mt5.order_check(request)
        if check is None or check.retcode not in {0, self.mt5.TRADE_RETCODE_DONE}:
            raise MT5Unavailable(f"order_check failed: {check or self.mt5.last_error()}")
        result = self.mt5.order_send(request)
        if result is None or result.retcode != self.mt5.TRADE_RETCODE_DONE:
            raise MT5Unavailable(f"order_send failed: {result or self.mt5.last_error()}")
        return result._asdict()

    def pending_order(
        self,
        symbol: str,
        order_type: str,
        lot: float,
        price: float,
        atr_sl_mult: float = 1.5,
        atr_tp_mult: float = 2.5,
    ) -> dict[str, Any]:
        self._assert_live()
        broker_symbol = self.broker_symbol(symbol)
        self.mt5.symbol_select(broker_symbol, True)
        info = self.mt5.symbol_info(broker_symbol)
        if info is None:
            raise MT5Unavailable(f"No symbol info for {broker_symbol}")
        type_map = {
            "BUY_LIMIT": self.mt5.ORDER_TYPE_BUY_LIMIT,
            "SELL_LIMIT": self.mt5.ORDER_TYPE_SELL_LIMIT,
            "BUY_STOP": self.mt5.ORDER_TYPE_BUY_STOP,
            "SELL_STOP": self.mt5.ORDER_TYPE_SELL_STOP,
        }
        normalized_type = order_type.upper()
        if normalized_type not in type_map:
            raise MT5Unavailable("Unsupported pending order type")
        direction = 1 if normalized_type.startswith("BUY") else -1
        digits = int(info.digits)
        point = float(info.point) or 0.00001
        stops_level = float(getattr(info, "trade_stops_level", 0)) * point

        atr = self._get_atr(broker_symbol)
        sl_distance = max(atr * atr_sl_mult, stops_level + 5 * point)
        tp_distance = max(atr * atr_tp_mult, stops_level + 10 * point)

        request = {
            "action": self.mt5.TRADE_ACTION_PENDING,
            "symbol": broker_symbol,
            "volume": self._normalize_volume(lot, info),
            "type": type_map[normalized_type],
            "price": float(price),
            "sl": round(float(price) - direction * sl_distance, digits),
            "tp": round(float(price) + direction * tp_distance, digits),
            "deviation": 25,
            "magic": 160016,
            "comment": "NEXORA Pending",
            "type_time": self.mt5.ORDER_TIME_GTC,
            "type_filling": self._filling_mode(info),
        }
        check = self.mt5.order_check(request)
        if check is None or check.retcode not in {0, self.mt5.TRADE_RETCODE_DONE}:
            raise MT5Unavailable(f"order_check failed: {check or self.mt5.last_error()}")
        result = self.mt5.order_send(request)
        if result is None or result.retcode not in {self.mt5.TRADE_RETCODE_DONE, self.mt5.TRADE_RETCODE_PLACED}:
            raise MT5Unavailable(f"pending order failed: {result or self.mt5.last_error()}")
        return result._asdict()

    def close_position(self, ticket: int) -> dict[str, Any]:
        self._assert_live()
        positions = self.mt5.positions_get(ticket=int(ticket))
        if not positions:
            raise MT5Unavailable("Position not found")
        position = positions[0]
        symbol = position.symbol
        tick = self.mt5.symbol_info_tick(symbol)
        info = self.mt5.symbol_info(symbol)
        if tick is None or info is None:
            raise MT5Unavailable("No market data for close")
        is_buy = position.type == self.mt5.POSITION_TYPE_BUY
        request = {
            "action": self.mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": position.volume,
            "type": self.mt5.ORDER_TYPE_SELL if is_buy else self.mt5.ORDER_TYPE_BUY,
            "position": position.ticket,
            "price": tick.bid if is_buy else tick.ask,
            "deviation": 25,
            "magic": 160016,
            "comment": "NEXORA Close",
            "type_time": self.mt5.ORDER_TIME_GTC,
            "type_filling": self._filling_mode(info),
        }
        result = self.mt5.order_send(request)
        if result is None or result.retcode != self.mt5.TRADE_RETCODE_DONE:
            raise MT5Unavailable(f"close failed: {result or self.mt5.last_error()}")
        return result._asdict()

    def close_all(self) -> dict[str, Any]:
        self._assert_live()
        results = []
        for position in self.mt5.positions_get() or []:
            try:
                results.append(self.close_position(int(position.ticket)))
            except Exception:
                pass
        return {"closed": results}

    def _assert_live(self) -> None:
        if not self.connected or not self.mt5:
            raise MT5Unavailable("MT5 is not connected")
        if not self.live_enabled:
            raise MT5Unavailable("Live trading is locked. Set ENABLE_LIVE_TRADING=true only after testing on a demo account.")

    def _normalize_volume(self, lot: float, info: Any) -> float:
        value = max(float(info.volume_min), min(float(lot), float(info.volume_max)))
        step = float(info.volume_step) or 0.01
        return round(round(value / step) * step, 8)

    def _filling_mode(self, info: Any) -> int:
        mode = int(info.filling_mode)
        valid = {self.mt5.ORDER_FILLING_FOK, self.mt5.ORDER_FILLING_IOC, self.mt5.ORDER_FILLING_RETURN}
        return mode if mode in valid else self.mt5.ORDER_FILLING_IOC
