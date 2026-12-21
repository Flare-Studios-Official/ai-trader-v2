# AI Trader V2 — Backend Integration Contract (PROPOSED)

> **Status:** PROPOSED contract for the separately developed backend (Claude). None of these endpoints are implemented inside this frontend repository.

## General Conventions
- **Base URL:** Configured via `VITE_API_BASE_URL` (e.g., `http://localhost:8000` or production HTTPS origin).
- **Content-Type:** `application/json`.
- **Timestamps:** ISO 8601 UTC strings (e.g., `"2026-12-21T09:15:00Z"`). Frontend displays in `Asia/Kolkata (IST)`.
- **Money & P&L:** Decimal-safe strings (e.g., `"30000.00"`, `"-345.00"`). Frontend never computes authoritative financial P&L.
- **Account Separation:** `accountMode` is either `"LIVE_PAPER"` or `"REPLAY"`. Separate accounts, positions, ledgers, and reports must be returned for each.
- **Security:** Angel One API keys, PINs, TOTP secrets, database passwords, and service-role keys MUST live strictly on the backend.
- **Real-Money Trading:** Permanently disabled (`realTradingEnabled: false`).

## Proposed REST Endpoints

| Method | Path | Response Type (`src/types/api.ts`) | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/health` | `SystemHealth` | Overall & subsystem health, 7s scheduler status, freshness |
| `GET` | `/api/v1/dashboard?accountMode=LIVE_PAPER\|REPLAY` | `DashboardSnapshot` | Complete dashboard payload |
| `GET` | `/api/v1/account/summary?accountMode=LIVE_PAPER\|REPLAY` | `AccountSummary` | Virtual balance, available, reserve, P&L, charges, win rate |
| `GET` | `/api/v1/markets` | `MarketSnapshot[]` | All 4 markets (`NIFTY`, `SENSEX`, `BANKNIFTY`, `BANKEX`) with exchange calendar session & signal |
| `GET` | `/api/v1/markets/{market}/candles?timeframe=1m\|5m\|15m` | `MarketCandlesResponse` | Candles (reconstructed from 1m base input on backend), markers, overlays |
| `GET` | `/api/v1/signals?market={market}` | `Signal[]` | ApexPulse V13 (1m) signals (`BUY`→`CE`, `SELL`→`PE`, `HOLD`) |
| `GET` | `/api/v1/positions/open?accountMode=LIVE_PAPER\|REPLAY` | `Position \| null` | Active position (max 1 system-wide) |
| `GET` | `/api/v1/trades?accountMode=&market=&result=&status=&dateFrom=&dateTo=` | `Trade[]` | Filtered trade history |
| `GET` | `/api/v1/transactions?accountMode=LIVE_PAPER\|REPLAY` | `Transaction[]` | Account ledger events |
| `GET` | `/api/v1/analytics?accountMode=LIVE_PAPER\|REPLAY&range=7D\|30D\|90D\|ALL` | `AnalyticsSnapshot` | Pre-computed analytics series |
| `GET` | `/api/v1/settings` | `BackendTradingSettings` | Read-only backend config (7s scheduler, ₹30k/₹5k, 15:20 force-close, provider status) |
| `GET` | `/api/v1/auto-trade/status` | `AutoTradeStatus` | Current Auto Trade state, policy, active/configured markets, next session |
| `POST` | `/api/v1/auto-trade/enable` | `AutoTradeActionResponse` | Request body: `AutoTradeConfig` |
| `POST` | `/api/v1/auto-trade/disable` | `AutoTradeActionResponse` | Stops new entries; does NOT close open position |
| `POST` | `/api/v1/replay/start` | `ReplaySession` | Starts one consolidated Previous Trading Day Replay across all 4 markets |
| `GET` | `/api/v1/replay/current` | `ReplaySession \| null` | Latest/active replay progress & market-by-market status |
| `GET` | `/api/v1/replay/history` | `ReplayHistoryItem[]` | Latest ~15 replay sessions |
| `GET` | `/api/v1/replay/{sessionId}` | `ReplaySession` | Specific replay session details |
| `GET` | `/api/v1/replay/{sessionId}/report` | `ReplayReport` | Consolidated report with data-quality flags & assumptions |

## Auto Trade Request Payload (`POST /api/v1/auto-trade/enable`)
```json
// Choices 1-4: Single market
{ "policy": "SINGLE_MARKET", "selectedMarket": "NIFTY", "selectedMarkets": ["NIFTY"] }

// Choice 5: Choose the best
{ "policy": "CHOOSE_BEST" }

// Choice 6: Trade when market is open with auto select
{ "policy": "AUTO_SELECT_ON_OPEN" }

// Choice 7: Trade when market open (second popup multi-select)
{ "policy": "SELECTED_MARKETS_ON_OPEN", "selectedMarkets": ["NIFTY", "BANKNIFTY"] }
```

## Error Format
Non-2xx responses should return JSON matching `ApiError`:
```json
{
  "code": "MARKET_CLOSED",
  "message": "NIFTY is currently closed for immediate trading.",
  "status": 409,
  "requestId": "req_abc123",
  "timestamp": "2026-12-21T10:30:00Z"
}
```

## Proposed Realtime Events (WebSocket / SSE)
Optional live push stream configured via `VITE_WS_URL`:
```json
{
  "type": "market.quote | signal.updated | position.updated | auto_trade.updated | system.health | replay.progress",
  "timestamp": "2026-12-21T09:15:07Z",
  "payload": {}
}
```

## Replay Integrity Contract
- `DataQualityStatus`:
  - `VERIFIED_ACTUAL`: Both index and required historical option contracts verified.
  - `INDEX_ONLY`: Underlying verified, option data missing.
  - `PARTIAL_COVERAGE`: Some required option data missing.
  - `MISSING_OPTION_DATA`: Required option contracts missing.
  - `RATE_LIMITED` / `PROVIDER_ERROR`: Provider failure.
  - `BLOCKED_MISSING_DATA`: Replay halted due to missing required historical data.
- Never return `state: "COMPLETED"` when required historical option contracts are missing. Use `"INCOMPLETE"` or `"BLOCKED"`.
