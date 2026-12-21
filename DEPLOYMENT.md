# AI Trader V2 — Deployment Guide (`DEPLOYMENT.md`)

## Components
1. **Frontend (GitHub Pages):** Automatically built & deployed via `.github/workflows/deploy-pages.yml` (`base: './'`, `HashRouter`).
2. **Database (Supabase V2):** Project `xuuqwhgckjjzuxfhqtlu` (`ai-trader-v2`, `eu-west-1`, PG 17.12). Migration `ai_trader_v2_schema` already applied with RLS on all 17 tables.
3. **REST API (Vercel Python Serverless):** `api/index.py` + `vercel.json` expose `/api/v1/*` from `backend/main.py`.
4. **Persistent 7-Second Worker:** Requires a persistent container host (`backend/Dockerfile` or `render.yaml`). **Cannot** run continuously on Vercel Hobby Serverless or Supabase `pg_cron`.

## Required Backend Environment Variables
Set strictly on backend hosts (never in `VITE_*` frontend variables):
- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY`
- `ANGEL_API_KEY`
- `ANGEL_CLIENT_CODE`
- `ANGEL_PIN`
- `ANGEL_TOTP_SECRET`
- `ANGEL_CLIENT_PUBLIC_IP`
- `API_ADMIN_TOKEN` (recommended when API is publicly reachable)
- `CORS_ORIGINS` (e.g., `https://flare-studios-official.github.io,http://localhost:5173`)
