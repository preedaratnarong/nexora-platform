# Deploy NEXORA to Railway.app

Railway is a simple, modern platform for deploying apps. **No credit card required to start.**

## Quick Start (5 minutes)

### 1. Create Railway Account
Go to https://railway.app and sign up (GitHub login recommended)

### 2. Connect Repository
```bash
# Make sure your code is on GitHub
git push origin main
```

### 3. Deploy from GitHub
1. In Railway Dashboard, click **"New Project"**
2. Select **"Deploy from GitHub"**
3. Authorize Railway to access your GitHub
4. Select `PlatForms+16+Brains` repository
5. Click **"Deploy"**

Railway will automatically detect the `Dockerfile` and deploy.

## Environment Variables

Set these in **Railway Dashboard** → **Project Settings** → **Variables**:

```env
# Required
NEXORA_MODE=demo
HOST=0.0.0.0
PORT=8080

# Optional: Stripe payment
STRIPE_PUBLISHABLE_KEY=pk_test_...
STRIPE_SECRET_KEY=sk_test_...

# Optional: Custom settings
NEXORA_REQUIRE_LOGIN=false
```

## Persistent Storage (Data Directory)

By default, data is lost when container restarts. To persist:

1. In Railway Dashboard, add **PostgreSQL** or **MySQL** service (optional)
2. Or use Railway's **Volume** feature:
   - Go to **Project** → **Variables** → **Add Volume**
   - Mount path: `/app/data`
   - Size: 5GB (free tier)

Data files (`settings.json`, `accounts.json`, `plans.json`) will persist.

## Access Your App

Once deployed, Railway gives you a public URL:
```
https://nexora-production-xxx.railway.app
```

Visit it immediately to test.

## Custom Domain (Optional)

1. Buy domain from any registrar (GoDaddy, Namecheap, etc.)
2. In Railway Dashboard → **Settings** → **Custom Domain**
3. Add your domain
4. Update registrar DNS to Railway nameservers

## HTTPS & SSL

Railway automatically provides **free HTTPS** for all apps.

## Logs

Monitor your app:
1. Railway Dashboard → Select **Project**
2. Click **"Logs"** tab
3. See real-time output

## Scaling

**Free tier**: 1 container, 512MB RAM  
**Paid**: Scale up containers, more memory, faster CPU

To upgrade:
1. Click **"Upgrade"** in Dashboard
2. Select plan
3. Automatic scaling applies

## Environment-Specific Setup

### Demo Mode (Testing)
```env
NEXORA_MODE=demo
```
Safe for testing, uses simulated data.

### Live Mode (Production)
```env
NEXORA_MODE=live
MT5_TERMINAL_PATH=...  # Not applicable on Railway (no Windows)
```
Live mode requires MT5 on Windows; not available on Railway.  
For live trading, keep `NEXORA_MODE=demo` and handle MT5 separately.

## Manual Deployment (Advanced)

If you prefer CLI:

```bash
# Install Railway CLI
npm install -g @railway/cli

# Login
railway login

# Link to existing Railway project
railway link

# Deploy
railway up

# View logs
railway logs -f
```

## Troubleshooting

| Issue | Solution |
|---|---|
| "Build failed" | Check `Dockerfile` syntax, ensure `requirements.txt` has no errors |
| App crashes after deploy | Check **Logs** in Railway Dashboard, verify env vars |
| Port error | Railway requires `PORT` env var; Dockerfile sets it to 8080 |
| Can't access `/data` files | Enable Volume in Railway settings, remount to `/app/data` |
| Stripe webhook not firing | Update webhook URL to your Railway public URL |

## Cost

**Free tier**:
- 5 GB storage
- 500 MB RAM
- Limited CPU
- Enough for small teams

**Paid** ($5+/month):
- Unlimited storage
- 2GB+ RAM
- Better performance
- Auto-scaling

[Pricing details](https://railway.app/pricing)

## Next Steps

1. Deploy to Railway
2. Get public URL
3. Add SSL certificate (automatic)
4. Point custom domain (optional)
5. Configure Stripe (if using payments)
6. Set Telegram bot token
7. Monitor logs

---

**Official Railway Docs**: https://docs.railway.app/
