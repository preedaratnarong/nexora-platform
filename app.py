from __future__ import annotations

import argparse
import json
import mimetypes
import os
import signal
import sys
import threading
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from core.commerce import COOKIE_NAME, CommerceError, CommerceService
from core.mt5_bridge import MT5Bridge, MT5Unavailable
from core.stripe_handler import StripeHandler
from core.risk_manager import RiskManager
from core.settings_store import SettingsStore, is_trading_hours_active
from core.simulator import MarketSimulator
from core.telegram_service import TelegramService

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


def load_env_file(path: Path, override: bool = False) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if override or key not in os.environ:
            os.environ[key] = value


# 1. โหลด .env หลักก่อนเสมอ เพื่อให้ os.getenv() ได้ค่าที่ถูกต้อง
load_env_file(BASE_DIR / ".env")

parser = argparse.ArgumentParser(description="NEXORA AI 16 BRAINS Server")
parser.add_argument("--port", "-p", type=int, default=None, help="Port number (default: from .env or 8765)")
parser.add_argument("--host", type=str, default=None, help="Host address (default: from .env or 127.0.0.1)")
parser.add_argument("--user", "-u", type=str, default=os.getenv("NEXORA_USER", ""), help="User/Instance ID (e.g. user1)")
parser.add_argument("--settings", type=str, default=os.getenv("NEXORA_SETTINGS_FILE", ""), help="Settings JSON file")
parser.add_argument("--env-file", type=str, default=os.getenv("NEXORA_ENV_FILE", ""), help="Custom .env file")
parser.add_argument("--mode", type=str, choices=["demo", "live"], default=None, help="Trading mode (demo or live)")
parser.add_argument("--open-browser", action="store_true", default=False, help="Automatically open browser")
args, _ = parser.parse_known_args()

# 2. หากระบุ custom env file หรือ user ให้โหลดทับ
env_path = BASE_DIR / ".env"
if args.env_file:
    env_path = Path(args.env_file)
    load_env_file(env_path, override=True)
elif args.user and (BASE_DIR / f".env.{args.user}").exists():
    env_path = BASE_DIR / f".env.{args.user}"
    load_env_file(env_path, override=True)

# 3. กำหนดค่า PORT, HOST, MODE อย่างถูกต้อง (ถ้า CLI มีค่าให้ใช้ CLI ถ้าไม่มีให้อ่านจาก .env หรือ fallback)
PORT = args.port if args.port is not None else int(os.getenv("PORT", "8765"))
HOST = args.host if args.host is not None else os.getenv("HOST", "127.0.0.1")
MODE = (args.mode or os.getenv("NEXORA_MODE", "demo")).strip().lower()
USER_ID = args.user or os.getenv("NEXORA_USER", "default")

# Determine settings file
if args.settings:
    settings_path = Path(args.settings)
elif args.user:
    settings_path = BASE_DIR / "data" / f"settings_{args.user}.json"
else:
    settings_path = BASE_DIR / "data" / "settings.json"

settings = SettingsStore(settings_path)
simulator = MarketSimulator(settings)
mt5 = MT5Bridge()
risk_manager = RiskManager()

# Commerce layer (accounts / 15-day trial / packages). Stores its own JSON files
# in data/ and never touches the trading settings above.
commerce = CommerceService(BASE_DIR / "data")
stripe_handler = StripeHandler()
REQUIRE_LOGIN = os.getenv("NEXORA_REQUIRE_LOGIN", "false").strip().lower() in {"1", "true", "yes", "on"}
PAGE_ALIASES = {
    "/login": "login.html",
    "/signup": "login.html",
    "/pricing": "pricing.html",
    "/packages": "pricing.html",
    "/dashboard": "dashboard.html",
    "/account": "dashboard.html",
    "/console": "index.html",
}

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

if MODE == "live":
    try:
        mt5.connect()
        print(f"[MT5 STATUS] Connected: {mt5.last_message}")
    except Exception as exc:
        mt5.last_message = str(exc)
        print(f"[MT5 STATUS] Connection Failed: {exc}")


class LiveAutoTrader:
    """Enterprise Live AutoTrade engine with Real MT5 Analysis and Risk Protection."""

    def __init__(self) -> None:
        self._running = False
        self._thread: threading.Thread | None = None
        self._last_trade = 0.0

    def start(self) -> None:
        self._running = True
        self._thread = threading.Thread(target=self._loop, name="nexora-live-autotrade", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False

    def _loop(self) -> None:
        while self._running:
            try:
                self._tick()
            except Exception as exc:
                print(f"[LiveAutoTrader Error] {exc}")
            import time as _time
            _time.sleep(5.0)

    def _tick(self) -> None:
        config = settings.get()
        if not config.get("autotrade"):
            return
        if not mt5.connected or not mt5.live_enabled:
            return

        import time as _time

        # ดึง positions จริงจาก MT5
        try:
            positions = mt5.mt5.positions_get() or []
            account = mt5.mt5.account_info()
        except Exception:
            return

        total_profit = sum(float(p.profit) for p in positions)

        # ——— 1. CIRCUIT BREAKER: ตรวจสอบ Daily Loss Limit ———
        daily_hit, daily_msg = risk_manager.check_daily_loss_limit(config, total_profit)
        if daily_hit:
            if positions:
                mt5.close_all()
            notify_trade(f"🛑 <b>CIRCUIT BREAKER ACTIVATED</b>\n{daily_msg}\nปิดทุกออเดอร์และหยุด AutoTrade ชั่วคราว")
            return

        # ——— 2. BASKET TAKE PROFIT: ปิดรวบเมื่อกำไรถึงเป้า ———
        tp_hit, tp_msg = risk_manager.check_basket_tp(config, total_profit)
        if tp_hit and positions:
            try:
                mt5.close_all()
                notify_trade(f"🎯 <b>BASKET TAKE PROFIT</b>\nกำไร ${total_profit:.2f}\nปิดทุก Position เรียบร้อย")
            except Exception:
                pass
            self._last_trade = _time.time()
            return

        # ——— 3. BASKET STOP LOSS: ตัดขาดทุนรวบเมื่อพอร์ตติดลบถึงเกณฑ์ ———
        sl_hit, sl_msg = risk_manager.check_basket_sl(config, total_profit)
        if sl_hit and positions:
            try:
                mt5.close_all()
                cooldown_min = int(config.get("loss_cooldown_minutes", 15))
                for p in positions:
                    risk_manager.record_loss(str(p.symbol), float(p.profit), cooldown_min)
                notify_trade(f"🛡️ <b>BASKET STOP LOSS TRIGGERED</b>\n{sl_msg}\nตัดขาดทุนเพื่อรักษาเงินต้นในพอร์ต")
            except Exception:
                pass
            self._last_trade = _time.time()
            return

        # ——— 4. ตรวจสอบเวลาเทรด (Trading Hours) ———
        if not is_trading_hours_active(config):
            return

        # ——— 5. ตรวจสอบ Cooldown ระหว่างเปิดไม้ ———
        cooldown = int(config.get("cooldown_seconds", 60))
        if _time.time() - self._last_trade < cooldown:
            return

        max_pos = int(config.get("max_positions", 3))
        if len(positions) >= max_pos:
            return

        # ——— 6. วิเคราะห์สัญญาณจากกราฟ MT5 จริง (Real MT5 Candles) ———
        enabled_symbols = [a["symbol"] for a in config.get("assets", []) if a.get("enabled")]
        held_symbols = {str(p.symbol) for p in positions}

        candidates = []
        for sym in enabled_symbols:
            if sym in held_symbols:
                continue
            in_cd, remaining = risk_manager.is_symbol_in_cooldown(sym)
            if in_cd:
                continue

            try:
                analysis = mt5.analyze_symbol(sym)
                if analysis and analysis.get("score", 0) > 0:
                    candidates.append(analysis)
            except Exception:
                continue

        if not candidates:
            return

        # ——— 7. กรองตาม Priority Thresholds ———
        pri = config.get("priority_confidence", {})
        p1_min = int(pri.get("PRIORITY_1", 85))
        p2_min = int(pri.get("PRIORITY_2", 75))
        p3_min = int(pri.get("PRIORITY_3", 65))

        def get_priority_group(score: int) -> str:
            if score >= p1_min:
                return "P1"
            if score >= p2_min:
                return "P2"
            if score >= p3_min:
                return "P3"
            return "NONE"

        valid_candidates = [c for c in candidates if get_priority_group(c["score"]) != "NONE"]
        valid_candidates.sort(key=lambda x: x["score"], reverse=True)

        opened = 0
        equity = float(account.equity) if account else 1000.0
        atr_sl_mult = float(config.get("atr_sl_mult", 1.5))
        atr_tp_mult = float(config.get("atr_tp_mult", 2.5))

        # ตรวจสอบว่ากลุ่มไหนมี position อยู่แล้ว
        held_groups: set[str] = set()
        for p in positions:
            # ดึง score ล่าสุดของ position
            p_score = next((c["score"] for c in candidates if c["symbol"] == str(p.symbol)), 70)
            held_groups.add(get_priority_group(p_score))

        for item in valid_candidates:
            if len(positions) + opened >= max_pos:
                break
            sym = item["symbol"]
            score = item["score"]
            group = get_priority_group(score)

            if group in held_groups:
                continue

            direction = item["direction"]
            if direction not in {"BUY", "SELL"}:
                continue

            # คำนวณ Lot Size ตามหลัก Dynamic Money Management
            sym_info = mt5.get_symbol_info(sym)
            sl_distance = item.get("sl_distance", item.get("atr", 0.001) * atr_sl_mult)
            lot = risk_manager.calculate_lot_size(sym, equity, sl_distance, sym_info, config)

            try:
                mt5.market_order(
                    symbol=sym,
                    direction=direction,
                    lot=lot,
                    atr_sl_mult=atr_sl_mult,
                    atr_tp_mult=atr_tp_mult,
                )
                notify_trade(
                    f"🤖 <b>AutoTrade LIVE [{group}]</b>\n"
                    f"📍 {direction} <b>{sym}</b>\n"
                    f"💰 Lot: {lot:.2f} (Risk Managed)\n"
                    f"🔥 Confluence Score: {score}%\n"
                    f"🛡️ SL: {atr_sl_mult}× ATR | TP: {atr_tp_mult}× ATR"
                )
                held_groups.add(group)
                held_symbols.add(sym)
                opened += 1
            except Exception as exc:
                notify_trade(f"⚠️ AutoTrade [{group}] {sym} ล้มเหลว: {exc}")

        if opened > 0:
            self._last_trade = _time.time()


live_autotrader = LiveAutoTrader()
if MODE == "live":
    live_autotrader.start()


def state_payload() -> dict[str, Any]:
    snapshot = simulator.snapshot()
    if MODE == "live":
        snapshot = mt5.overlay_state(snapshot)
        # Overlay Real Asset Analysis if connected
        if mt5.connected:
            config = settings.get()
            enabled_map = {a["symbol"]: bool(a.get("enabled")) for a in config.get("assets", [])}
            live_assets = []
            for asset in snapshot.get("assets", []):
                sym = asset["symbol"]
                if enabled_map.get(sym, True):
                    try:
                        an = mt5.analyze_symbol(sym)
                        asset["score"] = an["score"]
                        asset["direction"] = an["direction"]
                        asset["brain_scores"] = an["brain_scores"]
                        asset["brain_average"] = round(sum(an["brain_scores"]) / len(an["brain_scores"]), 1)
                        if an.get("price"):
                            asset["price"] = an["price"]
                    except Exception:
                        pass
                live_assets.append(asset)
            snapshot["assets"] = live_assets

    # Overlay Risk Management Details
    snapshot["risk_status"] = {
        "daily_closed_loss": round(risk_manager.daily_closed_loss, 2),
        "daily_loss_limit_usd": settings.get().get("daily_loss_limit_usd", 50.0),
        "sl_target_usd": settings.get().get("sl_target_usd", 30.0),
        "use_dynamic_lot": settings.get().get("use_dynamic_lot", True),
        "risk_percent": settings.get().get("risk_percent", 0.5),
        "active_cooldowns": [
            {"symbol": s, "remaining_seconds": max(0, int(t - _time.time()))}
            for s, t in risk_manager.symbol_loss_cooldown.items()
            if t > _time.time()
        ],
    }
    return snapshot


def notify_trade(text: str) -> None:
    config = settings.get()["telegram"]
    if not config.get("enabled"):
        return
    try:
        TelegramService.send_message(
            config.get("bot_token", ""),
            config.get("chat_id", ""),
            f"<b>NEXORA AI 16 BRAINS</b>\n{text}",
        )
    except Exception:
        pass


import time as _time


class NexoraHandler(BaseHTTPRequestHandler):
    server_version = "NEXORA/1.0"

    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stdout.write(f"[{self.log_date_time_string()}] {fmt % args}\n")

    def send_json(self, data: Any = None, message: str = "OK", status: int = 200, success: bool = True) -> None:
        payload = {"ok": success, "message": message, "data": data}
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def fail(self, message: str, status: int = 400, details: Any = None) -> None:
        payload = {"ok": False, "message": message, "details": details}
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            value = json.loads(raw.decode("utf-8"))
            return value if isinstance(value, dict) else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ValueError("Invalid JSON body")

    def do_HEAD(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path.startswith("/api/"):
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            return
        relative = "index.html" if parsed.path in {"", "/"} else parsed.path.lstrip("/")
        requested = (STATIC_DIR / relative).resolve()
        try:
            requested.relative_to(STATIC_DIR.resolve())
        except ValueError:
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        if not requested.exists() or not requested.is_file():
            requested = STATIC_DIR / "index.html"
        mime, _ = mimetypes.guess_type(str(requested))
        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(requested.stat().st_size))
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)
        if path == "/api/health":
            self.send_json({"mode": MODE.upper(), "mt5": mt5.status(), "version": "2.0.0"}, "NEXORA API is running")
            return
        if path == "/api/state":
            self.send_json(state_payload())
            return
        if path == "/api/chart":
            symbol = query.get("symbol", ["EURUSD"])[0].upper()
            timeframe = query.get("timeframe", ["M15"])[0].upper()
            try:
                data = mt5.chart(symbol, timeframe=timeframe) if MODE == "live" and mt5.connected else simulator.chart(symbol)
                self.send_json(data)
            except (ValueError, MT5Unavailable) as exc:
                self.fail(str(exc))
            return
        if path.startswith("/api/commerce/"):
            self.handle_commerce("GET", path, {})
            return
        if path.startswith("/api/"):
            self.fail("API endpoint not found", 404)
            return
        if REQUIRE_LOGIN and path in {"", "/", "/index.html", "/console"} and not self.commerce_user():
            self.redirect("/login")
            return
        self.serve_static(PAGE_ALIASES.get(path, path))

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            payload = self.read_json()
            if path.startswith("/api/commerce/"):
                self.handle_commerce("POST", path, payload)
            elif path == "/api/trade/market":
                self.post_trade_market(payload)
            elif path == "/api/trade/pending":
                self.post_trade_pending(payload)
            elif path == "/api/trade/close":
                self.post_close(payload)
            elif path == "/api/trade/close-all":
                self.post_close_all()
            elif path == "/api/autotrade":
                self.post_autotrade(payload)
            elif path == "/api/assets/toggle":
                self.post_asset_toggle(payload)
            elif path == "/api/settings":
                self.post_settings(payload)
            elif path == "/api/telegram/save":
                self.post_telegram_save(payload)
            elif path == "/api/telegram/test":
                self.post_telegram_test(payload)
            elif path == "/api/mt5/connect":
                self.post_mt5_connect()
            else:
                self.fail("API endpoint not found", 404)
        except ValueError as exc:
            self.fail(str(exc), 400)
        except Exception as exc:
            self.fail("Internal server error", 500, str(exc))

    def redirect(self, location: str) -> None:
        self.send_response(HTTPStatus.FOUND)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def commerce_user(self) -> dict[str, Any] | None:
        token = commerce.token_from_headers(
            self.headers.get("Cookie", "") or "",
            self.headers.get("Authorization", "") or "",
        )
        return commerce.current_user(token)

    def handle_commerce(self, method: str, path: str, payload: dict[str, Any]) -> None:
        # Handle Stripe routes separately
        if "/stripe/" in path:
            self.handle_stripe(method, path, payload)
            return

        try:
            result = commerce.handle(
                method,
                path,
                payload,
                self.headers.get("Cookie", "") or "",
                self.headers.get("Authorization", "") or "",
            )
        except CommerceError as exc:
            self.fail(exc.message, exc.status)
            return

        body = json.dumps(
            {"ok": True, "message": result.get("message", "OK"), "data": result.get("body")},
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        self.send_response(int(result.get("status", 200)))
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if "set_cookie" in result:
            token = result["set_cookie"]
            if token:
                self.send_header(
                    "Set-Cookie",
                    f"{COOKIE_NAME}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={30 * 24 * 3600}",
                )
            else:
                self.send_header("Set-Cookie", f"{COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0")
        self.end_headers()
        self.wfile.write(body)

    def handle_stripe(self, method: str, path: str, payload: dict[str, Any]) -> None:
        """Handle Stripe payment routes."""
        route = path[len("/api/commerce/stripe"):] or "/"
        token = commerce.token_from_headers(
            self.headers.get("Cookie", "") or "",
            self.headers.get("Authorization", "") or "",
        )

        try:
            if method == "GET" and route == "/publishable-key":
                if not stripe_handler.enabled:
                    self.fail("Stripe not configured")
                    return
                self.send_json({"publishable_key": stripe_handler.publishable_key})

            elif method == "POST" and route == "/checkout":
                user = commerce.current_user(token)
                if not user:
                    self.fail("Please sign in first", 401)
                    return
                plan_id = str(payload.get("plan_id", ""))
                cycle = str(payload.get("billing_cycle", "monthly"))
                result = commerce.create_order(user["email"], plan_id, cycle)
                order = result.get("order", {})
                amount_cents = order.get("amount", 0)
                if amount_cents <= 0:
                    self.fail("Invalid order amount")
                    return

                host = self.headers.get("Host", "localhost")
                protocol = "https" if "localhost" not in host else "http"
                base_url = f"{protocol}://{host}"
                success_url = f"{base_url}/stripe-success"
                cancel_url = f"{base_url}/pricing"

                checkout = stripe_handler.create_checkout_session(
                    order["reference"],
                    amount_cents * 100,  # Convert to satang
                    user["email"],
                    success_url,
                    cancel_url,
                )
                self.send_json({"order": order, "checkout": checkout}, "Checkout session created")

            elif method == "POST" and route == "/verify":
                session_id = str(payload.get("session_id", ""))
                verified = stripe_handler.verify_session(session_id)
                if not verified:
                    self.fail("Payment not found or not completed", 404)
                    return
                order_ref = verified["order_reference"]
                try:
                    activated = commerce.activate_order(order_ref)
                    self.send_json({"order": activated}, "Payment verified and order activated")
                except Exception as exc:
                    self.fail(str(exc))

            elif method == "POST" and route == "/webhook":
                sig_header = self.headers.get("X-Stripe-Signature", "")
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                event = stripe_handler.verify_webhook(body, sig_header)
                if not event:
                    self.fail("Invalid webhook signature", 401)
                    return
                stripe_handler.handle_webhook_event(event, commerce)
                self.send_json({"received": True}, "Webhook received")

            else:
                self.fail("Stripe endpoint not found", 404)

        except Exception as exc:
            self.fail(f"Stripe error: {exc}")

    def serve_static(self, request_path: str) -> None:
        relative = "index.html" if request_path in {"", "/"} else request_path.lstrip("/")
        requested = (STATIC_DIR / relative).resolve()
        try:
            requested.relative_to(STATIC_DIR.resolve())
        except ValueError:
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        if not requested.exists() or not requested.is_file():
            requested = STATIC_DIR / "index.html"
        content = requested.read_bytes()
        mime, _ = mimetypes.guess_type(str(requested))
        self.send_response(200)
        self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8" if (mime or "").startswith("text/") or mime in {"application/javascript", "application/json"} else (mime or "application/octet-stream"))
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-cache" if requested.name in {"index.html", "app.js", "styles.css", "login.html", "pricing.html", "dashboard.html", "portal.css", "portal.js"} else "public, max-age=86400")
        self.end_headers()
        self.wfile.write(content)

    def post_trade_market(self, payload: dict[str, Any]) -> None:
        symbol = str(payload.get("symbol", "EURUSD")).upper()
        direction = str(payload.get("direction", "BUY")).upper()
        lot = float(payload.get("lot", settings.get().get("default_lot", 0.02)))
        try:
            result = mt5.market_order(symbol, direction, lot) if MODE == "live" else simulator.open_market(symbol, direction, lot)
            notify_trade(f"{direction} {symbol} lot {lot:.2f}")
            self.send_json(result, f"{direction} order created")
        except (ValueError, MT5Unavailable) as exc:
            self.fail(str(exc))

    def post_trade_pending(self, payload: dict[str, Any]) -> None:
        symbol = str(payload.get("symbol", "EURUSD")).upper()
        order_type = str(payload.get("order_type", "BUY_LIMIT")).upper()
        lot = float(payload.get("lot", settings.get().get("default_lot", 0.02)))
        raw_price = payload.get("price")
        price = float(raw_price) if raw_price not in (None, "") else None
        try:
            if MODE == "live":
                if price is None:
                    self.fail("Pending price is required in LIVE mode")
                    return
                result = mt5.pending_order(symbol, order_type, lot, price)
            else:
                result = simulator.create_pending(symbol, order_type, lot, price)
            notify_trade(f"PENDING {order_type} {symbol} lot {lot:.2f}")
            self.send_json(result, "Pending order created")
        except (ValueError, MT5Unavailable) as exc:
            self.fail(str(exc))

    def post_close(self, payload: dict[str, Any]) -> None:
        ticket = payload.get("ticket")
        if ticket is None:
            self.fail("ticket is required")
            return
        try:
            result = mt5.close_position(int(ticket)) if MODE == "live" else simulator.close_position(int(ticket))
            notify_trade(f"CLOSE position #{ticket}")
            self.send_json(result, "Position closed")
        except (ValueError, MT5Unavailable) as exc:
            self.fail(str(exc))

    def post_close_all(self) -> None:
        try:
            result = mt5.close_all() if MODE == "live" else simulator.close_all()
            notify_trade("CLOSE ALL positions")
            self.send_json(result, "All positions closed")
        except (ValueError, MT5Unavailable) as exc:
            self.fail(str(exc))

    def post_autotrade(self, payload: dict[str, Any]) -> None:
        enabled = bool(payload.get("enabled"))
        if MODE == "live" and enabled and not mt5.live_enabled:
            self.fail("Live AutoTrade is locked. Test in DEMO mode first, then set ENABLE_LIVE_TRADING=true.")
            return
        updated = settings.update({"autotrade": enabled})
        self.send_json({"autotrade": updated["autotrade"]}, "AutoTrade setting updated")

    def post_asset_toggle(self, payload: dict[str, Any]) -> None:
        symbol = str(payload.get("symbol", "")).upper()
        enabled = bool(payload.get("enabled"))
        config = settings.get()
        for asset in config["assets"]:
            if asset["symbol"] == symbol:
                asset["enabled"] = enabled
                settings.update({"assets": config["assets"]})
                self.send_json({"symbol": symbol, "enabled": enabled}, "Asset updated")
                return
        self.fail("Unknown symbol")

    def post_settings(self, payload: dict[str, Any]) -> None:
        allowed: dict[str, Any] = {}
        if "priority_confidence" in payload:
            values = payload["priority_confidence"]
            if isinstance(values, dict):
                allowed["priority_confidence"] = {
                    "PRIORITY_1": max(0, min(100, int(float(values.get("PRIORITY_1", 85))))),
                    "PRIORITY_2": max(0, min(100, int(float(values.get("PRIORITY_2", 75))))),
                    "PRIORITY_3": max(0, min(100, int(float(values.get("PRIORITY_3", 65))))),
                }
        if "trading_hours" in payload:
            th = payload["trading_hours"]
            if isinstance(th, dict):
                start = str(th.get("start", "00:00")).strip()
                end = str(th.get("end", "23:59")).strip()
                allowed["trading_hours"] = {"start": start, "end": end}
        if "use_dynamic_lot" in payload:
            allowed["use_dynamic_lot"] = bool(payload["use_dynamic_lot"])
        if "ui" in payload:
            ui = payload["ui"]
            if isinstance(ui, dict):
                allowed["ui"] = ui
        for key, minimum, maximum, cast in [
            ("tp_target_usd", 0.0, 2000.0, float),
            ("sl_target_usd", 0.0, 2000.0, float),
            ("daily_loss_limit_usd", 0.0, 5000.0, float),
            ("risk_percent", 0.1, 5.0, float),
            ("default_lot", 0.01, 10.0, float),
            ("atr_sl_mult", 0.5, 5.0, float),
            ("atr_tp_mult", 0.5, 8.0, float),
            ("loss_cooldown_minutes", 1, 180, int),
            ("max_positions", 1, 30, int),
            ("cooldown_seconds", 0, 3600, int),
        ]:
            if key in payload and payload[key] is not None:
                try:
                    val = float(payload[key])
                    allowed[key] = max(minimum, min(maximum, cast(val)))
                except (ValueError, TypeError):
                    pass
        updated = settings.update(allowed)
        self.send_json(updated, "Settings saved")

    def post_telegram_save(self, payload: dict[str, Any]) -> None:
        current = settings.get()["telegram"]
        token = str(payload.get("bot_token") or current.get("bot_token", "")).strip()
        chat_id = str(payload.get("chat_id") or current.get("chat_id", "")).strip()
        enabled = bool(payload.get("enabled", current.get("enabled", False)))
        updated = settings.update({"telegram": {"bot_token": token, "chat_id": chat_id, "enabled": enabled}})
        self.send_json({"enabled": updated["telegram"]["enabled"], "chat_id": updated["telegram"]["chat_id"], "token_set": bool(updated["telegram"]["bot_token"])}, "Telegram settings saved locally")

    def post_telegram_test(self, payload: dict[str, Any]) -> None:
        config = settings.get()["telegram"]
        token = str(payload.get("bot_token") or config.get("bot_token") or "").strip()
        chat_id = str(payload.get("chat_id") or config.get("chat_id") or "").strip()
        text = str(payload.get("text") or "✅ NEXORA AI 16 BRAINS: Telegram connection is working.")
        try:
            result = TelegramService.send_message(token, chat_id, text)
            self.send_json({"message_id": result["result"]["message_id"]}, "Telegram test sent")
        except Exception as exc:
            self.fail(str(exc))

    def post_mt5_connect(self) -> None:
        try:
            self.send_json(mt5.connect(), "MT5 connected")
        except MT5Unavailable as exc:
            self.fail(str(exc))


def main() -> None:
    host = HOST
    port = PORT
    server = ThreadingHTTPServer((host, port), NexoraHandler)

    def shutdown_handler(_signum: int, _frame: Any) -> None:
        live_autotrader.stop()
        simulator.stop()
        mt5.shutdown()
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGINT, shutdown_handler)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, shutdown_handler)
    print("=" * 64)
    print(" NEXORA AI 16 BRAINS - Enterprise Risk-Managed Edition")
    print(f" User/Instance : {USER_ID}")
    print(f" Mode          : {MODE.upper()}")
    print(f" URL           : http://{host}:{port}")
    print(f" Settings File : {settings.path}")
    if MODE == "live":
        print(f" MT5 Status    : {'ONLINE' if mt5.connected else 'OFFLINE (' + mt5.last_message + ')'}")
    print(" Press Ctrl+C to stop")
    print("=" * 64)

    if args.open_browser:
        import webbrowser
        threading.Timer(0.8, lambda: webbrowser.open(f"http://{host}:{port}")).start()

    try:
        server.serve_forever(poll_interval=0.4)
    finally:
        live_autotrader.stop()
        simulator.stop()
        mt5.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
