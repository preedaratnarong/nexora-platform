"""Stripe payment integration for NEXORA Commerce.

Handles Stripe Checkout Sessions, webhook events, and payment confirmation.
Requires STRIPE_SECRET_KEY in .env
"""
from __future__ import annotations

import json
import os
from typing import Any

try:
    import stripe
except ImportError:
    stripe = None  # type: ignore


class StripeUnavailable(Exception):
    """Raised when Stripe is not configured or installed."""

    pass


class StripeHandler:
    """Stripe payment processor."""

    def __init__(self):
        self.secret_key = os.getenv("STRIPE_SECRET_KEY", "").strip()
        self.publishable_key = os.getenv("STRIPE_PUBLISHABLE_KEY", "").strip()
        self.enabled = bool(self.secret_key and self.publishable_key and stripe)

        if self.enabled:
            stripe.api_key = self.secret_key

    def create_checkout_session(
        self, order_reference: str, amount_cents: int, email: str, success_url: str, cancel_url: str
    ) -> dict[str, Any]:
        """Create a Stripe Checkout Session for payment.

        Args:
            order_reference: e.g. "NX-2608-1001"
            amount_cents: Price in cents (e.g. 29000 THB = 2,900,000 satang = 29000 if using subunits)
            email: Customer email
            success_url: Redirect after payment success
            cancel_url: Redirect if user cancels

        Returns:
            {"session_id": "...", "url": "https://checkout.stripe.com/..."}
        """
        if not self.enabled or not stripe:
            raise StripeUnavailable("Stripe not configured")

        try:
            session = stripe.checkout.Session.create(
                payment_method_types=["card"],
                line_items=[
                    {
                        "price_data": {
                            "currency": "thb",
                            "product_data": {
                                "name": "NEXORA AI 16 BRAINS Subscription",
                                "description": f"Order {order_reference}",
                            },
                            "unit_amount": amount_cents,
                        },
                        "quantity": 1,
                    }
                ],
                mode="payment",
                customer_email=email,
                metadata={"order_reference": order_reference},
                success_url=success_url + "?session_id={CHECKOUT_SESSION_ID}",
                cancel_url=cancel_url,
            )
            return {"session_id": session.id, "url": session.url or ""}
        except Exception as exc:
            raise StripeUnavailable(f"Stripe error: {exc}")

    def verify_session(self, session_id: str) -> dict[str, Any] | None:
        """Verify payment was successful and get order reference.

        Returns:
            {"order_reference": "NX-...", "amount": 29000, "email": "..."}
            or None if not found/paid
        """
        if not self.enabled or not stripe:
            return None

        try:
            session = stripe.checkout.Session.retrieve(session_id)
            if session.payment_status != "paid":
                return None
            order_ref = session.metadata.get("order_reference") if session.metadata else None
            if not order_ref:
                return None
            return {
                "order_reference": order_ref,
                "amount": (session.amount_total or 0) // 100,  # Convert back to THB
                "email": session.customer_email or "",
                "payment_status": session.payment_status,
            }
        except Exception:
            return None

    def verify_webhook(self, payload: bytes, sig_header: str) -> dict[str, Any] | None:
        """Verify Stripe webhook signature and return event.

        Args:
            payload: Raw request body
            sig_header: Stripe signature from X-Stripe-Signature header

        Returns:
            Event dict or None if signature invalid
        """
        if not self.enabled or not stripe:
            return None

        webhook_secret = os.getenv("STRIPE_WEBHOOK_SECRET", "").strip()
        if not webhook_secret:
            return None

        try:
            event = stripe.Webhook.construct_event(payload, sig_header, webhook_secret)
            return event
        except Exception:
            return None

    def handle_webhook_event(self, event: dict[str, Any], commerce_service) -> None:
        """Handle Stripe webhook events (e.g., payment.success.completed).

        For simplicity, we auto-activate the order when payment is confirmed.
        In production, you may want to add additional verification.
        """
        if not event or event.get("type") != "checkout.session.completed":
            return

        session = event.get("data", {}).get("object", {})
        if session.get("payment_status") != "paid":
            return

        order_ref = session.get("metadata", {}).get("order_reference")
        if not order_ref:
            return

        try:
            commerce_service.activate_order(order_ref)
        except Exception:
            pass  # Log in production
