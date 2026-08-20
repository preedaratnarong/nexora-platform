# Stripe Payment Setup

NEXORA now supports **Stripe** payment processing for automated, instant order activation.

## Get Stripe Keys

1. Create account at https://stripe.com
2. Go to **Dashboard** → **API Keys**
3. Copy:
   - **Publishable Key** (starts with `pk_live_` or `pk_test_`)
   - **Secret Key** (starts with `sk_live_` or `sk_test_`)

## Configure Stripe in NEXORA

Add to your `.env` file:

```env
STRIPE_PUBLISHABLE_KEY=pk_test_...
STRIPE_SECRET_KEY=sk_test_...
STRIPE_WEBHOOK_SECRET=whsec_...
```

## Setup Webhook (for production)

1. In Stripe Dashboard, go to **Webhooks**
2. Add endpoint: `https://yourdomain.com/api/commerce/stripe/webhook`
3. Select events: `checkout.session.completed`
4. Copy webhook secret and add to `.env`

## How It Works

### Without Stripe (Manual Payment)
- Customer sees bank transfer details
- You manually verify payment in your bank
- You run: `python nexora_admin.py activate NX-2608-1001`
- Order activates after you confirm

### With Stripe (Automatic)
- Customer clicks **"Pay with Card (Stripe)"**
- Redirected to Stripe-hosted checkout (secure, PCI-compliant)
- Payment processes instantly
- Order auto-activates via webhook
- Customer gets access immediately

## Testing

Use Stripe **Test Keys** (starting with `pk_test_` / `sk_test_`)

Test card: **4242 4242 4242 4242**  
Expiry: any future date  
CVC: any 3 digits

## Production

1. Switch to **Live Keys** in Stripe Dashboard
2. Update `.env` with live keys
3. Restart server
4. Configure webhook with live domain
5. All Stripe events are processed automatically

## Monitoring

Check Stripe Dashboard for:
- **Payments** → Event history
- **Webhooks** → Delivery attempts
- **Settings** → Billing (if using live mode)

## Troubleshooting

| Issue | Solution |
|---|---|
| "Stripe not configured" | Check `.env` has `STRIPE_PUBLISHABLE_KEY` and `STRIPE_SECRET_KEY` |
| Webhook not firing | Verify webhook URL in Stripe Dashboard is accessible |
| Order not activating | Check webhook secret matches, restart server, check logs |
| Payment succeeded but order still pending | Run `python nexora_admin.py orders` to check status |

---

Both payment methods (Stripe + Manual) can coexist. Customers choose at checkout.
