"""NEXORA operator console for the commerce layer.

Read-only towards the trading engine; only touches data/accounts.json and
data/plans.json.

Usage:
    python nexora_admin.py orders                 list every order
    python nexora_admin.py users                  list accounts and entitlement
    python nexora_admin.py activate NX-2608-1001  mark an order paid + extend access
    python nexora_admin.py extend user@mail.com professional 30
"""
from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.commerce import CommerceError, CommerceService, _iso, _now, _parse  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

BASE_DIR = Path(__file__).resolve().parent
service = CommerceService(BASE_DIR / "data")


def cmd_orders() -> None:
    orders = service.accounts.get().get("orders", [])
    if not orders:
        print("ยังไม่มีคำสั่งซื้อ")
        return
    print(f"{'REFERENCE':<16} {'EMAIL':<30} {'PLAN':<14} {'CYCLE':<8} {'AMOUNT':>10}  STATUS")
    print("-" * 96)
    for order in orders:
        print(
            f"{order['reference']:<16} {order['email']:<30} {order['plan_name']:<14} "
            f"{order['billing_cycle']:<8} {order['amount']:>10,}  {order['status']}"
        )


def cmd_users() -> None:
    users = service.accounts.get().get("users", {})
    if not users:
        print("ยังไม่มีบัญชีผู้ใช้")
        return
    print(f"{'EMAIL':<30} {'NAME':<22} {'STATUS':<10} {'PLAN':<22} DAYS LEFT")
    print("-" * 96)
    for user in users.values():
        ent = service.entitlement(user)
        print(
            f"{user['email']:<30} {(user.get('name') or '-'):<22} {ent['status']:<10} "
            f"{ent['plan_name']:<22} {ent['days_left']}"
        )


def cmd_activate(reference: str) -> None:
    order = service.activate_order(reference)
    print(f"เปิดใช้งานแล้ว: {order['reference']} -> {order['email']} ({order['plan_name']}, {order['billing_cycle']})")
    user = service.accounts.get()["users"][order["email"]]
    print(f"ใช้งานได้ถึง: {user['subscription_ends_at']}")


def cmd_extend(email: str, plan_id: str, days: int) -> None:
    email = email.strip().lower()
    plan = service._plan_by_id(plan_id)
    if plan is None:
        raise CommerceError(f"ไม่พบแพ็กเกจ '{plan_id}'")

    def apply(data):
        user = data.get("users", {}).get(email)
        if not user:
            raise CommerceError(f"ไม่พบบัญชี '{email}'")
        current_end = _parse(user.get("subscription_ends_at"))
        base = current_end if current_end and current_end > _now() else _now()
        user["plan_id"] = plan["id"]
        user["subscription_ends_at"] = _iso(base + timedelta(days=days))
        return user["subscription_ends_at"]

    until = service.accounts.mutate(apply)
    print(f"{email} -> แพ็กเกจ {plan['name']} ใช้งานได้ถึง {until}")


def main() -> int:
    argv = sys.argv[1:]
    if not argv:
        print(__doc__)
        return 1
    command = argv[0].lower()
    try:
        if command == "orders":
            cmd_orders()
        elif command == "users":
            cmd_users()
        elif command == "activate" and len(argv) >= 2:
            cmd_activate(argv[1])
        elif command == "extend" and len(argv) >= 4:
            cmd_extend(argv[1], argv[2], int(argv[3]))
        else:
            print(__doc__)
            return 1
    except CommerceError as exc:
        print(f"ผิดพลาด: {exc.message}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
