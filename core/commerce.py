"""NEXORA Commerce - accounts, 15-day trial, subscription packages.

Additive module. It never reads or writes data/settings.json or any file used by
the trading engine. All state lives in data/accounts.json and data/plans.json.
No payment credentials are ever collected or stored here: checkout only creates
an order reference, and the operator settles payment through their own channel.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import threading
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

TRIAL_DAYS = 15
SESSION_DAYS = 30
PBKDF2_ROUNDS = 200_000
COOKIE_NAME = "nx_session"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")

DEFAULT_PLANS: dict[str, Any] = {
    "currency": "THB",
    "currency_symbol": "฿",
    "trial_days": TRIAL_DAYS,
    "vendor": {
        "name": "NEXORA AI TECHNOLOGY",
        "product": "NEXORA AI 16 BRAINS",
        "support_email": "support@nexora.local",
        "support_line": "@nexora",
    },
    "payment": {
        "mode": "manual",
        "note": "ระบบจะออกรหัสอ้างอิงคำสั่งซื้อให้ ทีมงานจะยืนยันการชำระเงินและเปิดสิทธิ์ให้ภายใน 1 วันทำการ",
        "bank_name": "",
        "account_name": "",
        "account_no": "",
        "promptpay": "",
    },
    "plans": [
        {
            "id": "starter",
            "name": "STARTER",
            "tagline": "เริ่มต้นใช้งาน เรียนรู้ระบบด้วยโหมดจำลอง",
            "price_monthly": 990,
            "price_yearly": 9900,
            "popular": False,
            "limits": {"assets": 5, "instances": 1, "live_trading": False},
            "features": [
                "โหมดจำลอง (Demo) เต็มรูปแบบ",
                "สินทรัพย์ 5 รายการ",
                "แดชบอร์ดและกราฟเทคนิคครบชุด",
                "แจ้งเตือน Telegram 1 ห้อง",
                "ใช้งาน 1 เครื่อง",
                "อัปเดตเวอร์ชันตลอดอายุแพ็กเกจ",
            ],
        },
        {
            "id": "professional",
            "name": "PROFESSIONAL",
            "tagline": "สำหรับผู้ใช้งานจริงที่ต้องการเชื่อมต่อ MT5",
            "price_monthly": 2900,
            "price_yearly": 29000,
            "popular": True,
            "limits": {"assets": 16, "instances": 1, "live_trading": True},
            "features": [
                "ทุกอย่างในแพ็กเกจ STARTER",
                "สินทรัพย์ครบ 16 รายการ",
                "เชื่อมต่อ MetaTrader 5 ในเครื่องของคุณ",
                "โมดูลควบคุมความเสี่ยง (Risk Control) เต็มรูปแบบ",
                "AutoTrade พร้อมเพดานขาดทุนรายวัน",
                "ซัพพอร์ตทางอีเมลภายใน 24 ชั่วโมง",
            ],
        },
        {
            "id": "enterprise",
            "name": "ENTERPRISE",
            "tagline": "สำหรับทีมงานและการติดตั้งบน VPS หลายเครื่อง",
            "price_monthly": 7900,
            "price_yearly": 79000,
            "popular": False,
            "limits": {"assets": 16, "instances": 5, "live_trading": True},
            "features": [
                "ทุกอย่างในแพ็กเกจ PROFESSIONAL",
                "ใช้งานพร้อมกันได้ 5 อินสแตนซ์ / 5 พอร์ต",
                "แยกไฟล์ตั้งค่าของแต่ละผู้ใช้อิสระต่อกัน",
                "คู่มือและการช่วยติดตั้งบน VPS",
                "ช่องทางซัพพอร์ตแบบเร่งด่วน",
                "ใบเสนอราคา / ใบกำกับภาษีในนามนิติบุคคล",
            ],
        },
    ],
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.replace(microsecond=0).isoformat()


def _parse(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _days_left(target: datetime | None) -> int:
    if target is None:
        return 0
    seconds = (target - _now()).total_seconds()
    if seconds <= 0:
        return 0
    return max(1, -(-int(seconds) // 86400))


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ROUNDS)
    return digest.hex(), salt


def verify_password(password: str, stored_hash: str, salt: str) -> bool:
    if not stored_hash or not salt:
        return False
    candidate, _ = hash_password(password, salt)
    return hmac.compare_digest(candidate, stored_hash)


class CommerceError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


class JsonFile:
    """Small thread-safe JSON document with atomic writes.

    Re-reads the file whenever its mtime changed, so a running server picks up
    edits made by nexora_admin.py (or another instance) instead of overwriting
    them with a stale in-memory copy.
    """

    def __init__(self, path: str | Path, default: dict[str, Any]):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._default = deepcopy(default)
        self._data = deepcopy(default)
        self._stamp: tuple[float, int] | None = None
        if self.path.exists():
            self._reload()
        else:
            self.save()

    def _file_stamp(self) -> tuple[float, int] | None:
        try:
            stat = self.path.stat()
        except OSError:
            return None
        return (stat.st_mtime, stat.st_size)

    def _reload(self) -> None:
        stamp = self._file_stamp()
        if stamp is None or stamp == self._stamp:
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if isinstance(raw, dict):
            fresh = deepcopy(self._default)
            fresh.update(raw)
            self._data = fresh
            self._stamp = stamp

    def get(self) -> dict[str, Any]:
        with self._lock:
            self._reload()
            return deepcopy(self._data)

    def mutate(self, fn) -> Any:
        with self._lock:
            self._reload()
            result = fn(self._data)
            self.save()
            return result

    def save(self) -> None:
        with self._lock:
            temp = self.path.with_name(self.path.name + ".tmp")
            temp.write_text(json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8")
            temp.replace(self.path)
            self._stamp = self._file_stamp()


class CommerceService:
    """Accounts, trials and package orders. Read-only towards the trading engine."""

    def __init__(self, data_dir: str | Path):
        data_dir = Path(data_dir)
        self.plans = JsonFile(data_dir / "plans.json", DEFAULT_PLANS)
        self.accounts = JsonFile(
            data_dir / "accounts.json",
            {"users": {}, "sessions": {}, "orders": [], "seq": {"order": 1000}},
        )

    # ---------------------------------------------------------------- helpers
    def _plan_by_id(self, plan_id: str) -> dict[str, Any] | None:
        for plan in self.plans.get().get("plans", []):
            if plan.get("id") == plan_id:
                return plan
        return None

    def _trial_days(self) -> int:
        try:
            return max(1, int(self.plans.get().get("trial_days", TRIAL_DAYS)))
        except (TypeError, ValueError):
            return TRIAL_DAYS

    def entitlement(self, user: dict[str, Any]) -> dict[str, Any]:
        trial_end = _parse(user.get("trial_ends_at"))
        sub_end = _parse(user.get("subscription_ends_at"))
        plan = self._plan_by_id(user.get("plan_id") or "")

        if plan and sub_end and sub_end > _now():
            return {
                "status": "active",
                "source": "subscription",
                "plan_id": plan["id"],
                "plan_name": plan["name"],
                "billing_cycle": user.get("billing_cycle") or "monthly",
                "period_days": 365 if user.get("billing_cycle") == "yearly" else 30,
                "days_left": _days_left(sub_end),
                "expires_at": _iso(sub_end),
                "limits": plan.get("limits", {}),
                "headline": "แพ็กเกจ " + str(plan["name"]) + " ใช้งานได้ตามปกติ",
            }
        if trial_end and trial_end > _now():
            days = _days_left(trial_end)
            return {
                "status": "trial",
                "source": "trial",
                "plan_id": None,
                "plan_name": "ทดลองใช้ " + str(self._trial_days()) + " วัน",
                "billing_cycle": None,
                "period_days": self._trial_days(),
                "days_left": days,
                "expires_at": _iso(trial_end),
                "limits": {"assets": 16, "instances": 1, "live_trading": False},
                "headline": "เหลือเวลาทดลองใช้อีก " + str(days) + " วัน",
            }
        return {
            "status": "expired",
            "source": "none",
            "plan_id": user.get("plan_id"),
            "plan_name": "หมดอายุการใช้งาน",
            "billing_cycle": user.get("billing_cycle"),
            "period_days": self._trial_days(),
            "days_left": 0,
            "expires_at": _iso(sub_end or trial_end) if (sub_end or trial_end) else None,
            "limits": {"assets": 0, "instances": 0, "live_trading": False},
            "headline": "สิทธิ์การใช้งานหมดอายุ เลือกแพ็กเกจเพื่อใช้งานต่อ",
        }

    def public_user(self, user: dict[str, Any]) -> dict[str, Any]:
        return {
            "email": user.get("email"),
            "name": user.get("name"),
            "company": user.get("company", ""),
            "created_at": user.get("created_at"),
            "trial_ends_at": user.get("trial_ends_at"),
            "entitlement": self.entitlement(user),
        }

    def _find_session(self, token: str) -> dict[str, Any] | None:
        if not token:
            return None
        session = self.accounts.get().get("sessions", {}).get(token)
        if not session:
            return None
        expires = _parse(session.get("expires_at"))
        if not expires or expires <= _now():
            self.accounts.mutate(lambda d: d.get("sessions", {}).pop(token, None))
            return None
        return session

    def current_user(self, token: str) -> dict[str, Any] | None:
        session = self._find_session(token)
        if not session:
            return None
        return self.accounts.get().get("users", {}).get(session.get("email", ""))

    @staticmethod
    def token_from_headers(cookie_header: str, auth_header: str) -> str:
        if (auth_header or "").lower().startswith("bearer "):
            return auth_header[7:].strip()
        for chunk in (cookie_header or "").split(";"):
            name, _, value = chunk.strip().partition("=")
            if name == COOKIE_NAME:
                return value.strip()
        return ""

    # ----------------------------------------------------------------- actions
    def register(self, email: str, password: str, name: str, company: str) -> dict[str, Any]:
        email = email.strip().lower()
        name = name.strip()
        if not EMAIL_RE.match(email):
            raise CommerceError("รูปแบบอีเมลไม่ถูกต้อง")
        if len(password) < 8:
            raise CommerceError("รหัสผ่านต้องมีอย่างน้อย 8 ตัวอักษร")
        if not name:
            raise CommerceError("กรุณากรอกชื่อผู้ใช้งาน")

        digest, salt = hash_password(password)
        trial_days = self._trial_days()
        now = _now()
        record = {
            "email": email,
            "name": name,
            "company": company.strip(),
            "password_hash": digest,
            "password_salt": salt,
            "created_at": _iso(now),
            "trial_started_at": _iso(now),
            "trial_ends_at": _iso(now + timedelta(days=trial_days)),
            "plan_id": None,
            "billing_cycle": None,
            "subscription_ends_at": None,
        }

        def apply(data: dict[str, Any]) -> None:
            if email in data.get("users", {}):
                raise CommerceError("อีเมลนี้ลงทะเบียนไว้แล้ว กรุณาเข้าสู่ระบบ", 409)
            data.setdefault("users", {})[email] = record

        self.accounts.mutate(apply)
        return self._issue_session(email)

    def login(self, email: str, password: str) -> dict[str, Any]:
        email = email.strip().lower()
        user = self.accounts.get().get("users", {}).get(email)
        if not user or not verify_password(password, user.get("password_hash", ""), user.get("password_salt", "")):
            raise CommerceError("อีเมลหรือรหัสผ่านไม่ถูกต้อง", 401)
        return self._issue_session(email)

    def _issue_session(self, email: str) -> dict[str, Any]:
        token = secrets.token_urlsafe(32)
        expires = _now() + timedelta(days=SESSION_DAYS)

        def apply(data: dict[str, Any]) -> None:
            live = {
                key: value
                for key, value in data.get("sessions", {}).items()
                if (_parse(value.get("expires_at")) or _now()) > _now()
            }
            live[token] = {"email": email, "created_at": _iso(_now()), "expires_at": _iso(expires)}
            data["sessions"] = live

        self.accounts.mutate(apply)
        user = self.accounts.get()["users"][email]
        return {"token": token, "expires_at": _iso(expires), "user": self.public_user(user)}

    def logout(self, token: str) -> None:
        self.accounts.mutate(lambda d: d.get("sessions", {}).pop(token, None))

    def change_password(self, email: str, current_password: str, new_password: str) -> None:
        user = self.accounts.get().get("users", {}).get(email)
        if not user or not verify_password(current_password, user.get("password_hash", ""), user.get("password_salt", "")):
            raise CommerceError("รหัสผ่านปัจจุบันไม่ถูกต้อง", 401)
        if len(new_password) < 8:
            raise CommerceError("รหัสผ่านใหม่ต้องมีอย่างน้อย 8 ตัวอักษร")
        digest, salt = hash_password(new_password)

        def apply(data: dict[str, Any]) -> None:
            data["users"][email]["password_hash"] = digest
            data["users"][email]["password_salt"] = salt

        self.accounts.mutate(apply)

    def create_order(self, email: str, plan_id: str, cycle: str) -> dict[str, Any]:
        plan = self._plan_by_id(plan_id)
        if not plan:
            raise CommerceError("ไม่พบแพ็กเกจที่เลือก", 404)
        cycle = "yearly" if str(cycle).lower().startswith("year") else "monthly"
        amount = plan.get("price_yearly" if cycle == "yearly" else "price_monthly", 0)
        catalog = self.plans.get()

        def apply(data: dict[str, Any]) -> dict[str, Any]:
            seq = int(data.get("seq", {}).get("order", 1000)) + 1
            data.setdefault("seq", {})["order"] = seq
            order = {
                "reference": "NX-" + _now().strftime("%y%m") + "-" + str(seq),
                "email": email,
                "plan_id": plan["id"],
                "plan_name": plan["name"],
                "billing_cycle": cycle,
                "amount": amount,
                "currency": catalog.get("currency", "THB"),
                "status": "awaiting_payment",
                "created_at": _iso(_now()),
                "activated_at": None,
            }
            data.setdefault("orders", []).append(order)
            return deepcopy(order)

        order = self.accounts.mutate(apply)
        return {"order": order, "payment": catalog.get("payment", {}), "vendor": catalog.get("vendor", {})}

    def orders_for(self, email: str) -> list[dict[str, Any]]:
        return [o for o in self.accounts.get().get("orders", []) if o.get("email") == email]

    def activate_order(self, reference: str) -> dict[str, Any]:
        """Operator action: mark an order paid and extend the subscription."""

        def apply(data: dict[str, Any]) -> dict[str, Any]:
            for order in data.get("orders", []):
                if order.get("reference") != reference:
                    continue
                if order.get("status") == "active":
                    raise CommerceError("คำสั่งซื้อนี้เปิดใช้งานไปแล้ว", 409)
                user = data.get("users", {}).get(order["email"])
                if not user:
                    raise CommerceError("ไม่พบบัญชีของคำสั่งซื้อนี้", 404)
                days = 365 if order.get("billing_cycle") == "yearly" else 30
                current_end = _parse(user.get("subscription_ends_at"))
                base = current_end if current_end and current_end > _now() else _now()
                user["plan_id"] = order["plan_id"]
                user["billing_cycle"] = order["billing_cycle"]
                user["subscription_ends_at"] = _iso(base + timedelta(days=days))
                order["status"] = "active"
                order["activated_at"] = _iso(_now())
                return deepcopy(order)
            raise CommerceError("ไม่พบรหัสอ้างอิงคำสั่งซื้อ", 404)

        return self.accounts.mutate(apply)

    # ------------------------------------------------------------------ router
    def handle(self, method: str, path: str, payload: dict[str, Any], cookie_header: str, auth_header: str) -> dict[str, Any]:
        """Return {status, body, message, set_cookie?}. Raises CommerceError on failure."""
        token = self.token_from_headers(cookie_header, auth_header)
        route = path[len("/api/commerce"):] or "/"

        if method == "GET" and route == "/plans":
            catalog = self.plans.get()
            catalog.pop("payment", None)
            return {"status": 200, "body": catalog, "message": "Plan catalog"}

        if method == "GET" and route == "/session":
            user = self.current_user(token)
            if not user:
                return {"status": 200, "body": {"authenticated": False}, "message": "Guest"}
            return {"status": 200, "body": {"authenticated": True, "user": self.public_user(user)}, "message": "Signed in"}

        if method == "POST" and route == "/register":
            result = self.register(
                str(payload.get("email", "")),
                str(payload.get("password", "")),
                str(payload.get("name", "")),
                str(payload.get("company", "")),
            )
            return {
                "status": 200,
                "body": result,
                "message": "เริ่มทดลองใช้งาน " + str(self._trial_days()) + " วันแล้ว",
                "set_cookie": result["token"],
            }

        if method == "POST" and route == "/login":
            result = self.login(str(payload.get("email", "")), str(payload.get("password", "")))
            return {"status": 200, "body": result, "message": "เข้าสู่ระบบสำเร็จ", "set_cookie": result["token"]}

        if method == "POST" and route == "/logout":
            self.logout(token)
            return {"status": 200, "body": {"authenticated": False}, "message": "ออกจากระบบแล้ว", "set_cookie": ""}

        user = self.current_user(token)
        if not user:
            raise CommerceError("กรุณาเข้าสู่ระบบก่อนใช้งาน", 401)

        if method == "POST" and route == "/checkout":
            result = self.create_order(
                user["email"],
                str(payload.get("plan_id", "")),
                str(payload.get("billing_cycle", "monthly")),
            )
            return {"status": 200, "body": result, "message": "สร้างคำสั่งซื้อเรียบร้อย"}

        if method == "GET" and route == "/orders":
            return {"status": 200, "body": {"orders": self.orders_for(user["email"])}, "message": "Order history"}

        if method == "POST" and route == "/password":
            self.change_password(
                user["email"],
                str(payload.get("current_password", "")),
                str(payload.get("new_password", "")),
            )
            return {"status": 200, "body": {"changed": True}, "message": "เปลี่ยนรหัสผ่านเรียบร้อย"}

        raise CommerceError("Commerce endpoint not found", 404)
