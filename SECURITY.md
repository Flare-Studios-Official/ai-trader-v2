# AI Trader V2 — Security (`SECURITY.md`)

- **No secrets in frontend or Git:** Only `VITE_API_BASE_URL` / `VITE_WS_URL` / `VITE_DATA_MODE` exist in client env. Never use `VITE_` for broker keys or Supabase service-role keys.
- **Secret setup:** Run `python scripts/configure_secrets.py` locally to enter masked credentials into gitignored `backend/.env`.
- **Log redaction:** `backend/app/logging_setup.py` scrubs secret-like key/value fields automatically.
- **Database protection:** RLS enabled on all 17 tables in Supabase `xuuqwhgckjjzuxfhqtlu`.
- **Real-money protection:** Permanently disabled in DB CHECK constraint, backend config, API responses, and UI.
- **Mutating endpoints:** `/api/v1/auto-trade/{enable,disable}` and `/api/v1/replay/{start,full}` support `API_ADMIN_TOKEN` header protection (`X-Admin-Token` or `Authorization: Bearer`).
