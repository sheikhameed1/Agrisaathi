# Agrisaathi REST API Documentation (`/api/v1`)

Interactive OpenAPI/Swagger docs are served automatically in non-production environments at `/api/docs`.

## Authentication & Security Contract
- **Session cookie:** `agrisaathi_session` (`HttpOnly`, `SameSite=Strict`, `Secure=true` in production).
- **CSRF protection:** Every authenticated `POST`, `PUT`, `PATCH`, and `DELETE` request MUST include header `X-CSRF-Token` matching the session's `agrisaathi_csrf` cookie (also returned by `/auth/login`, `/auth/register`, and `/auth/me`).
- **Standard error envelope:**
  ```json
  {
    "code": "UNAUTHORIZED",
    "message": "Please log in to continue.",
    "details": {},
    "request_id": "uuid"
  }
  ```

## Endpoints

### Health
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/health` | Public | Liveness check (`status`, `env`, `service`). |
| `GET` | `/api/v1/ready` | Public | Readiness check (PostgreSQL + `pgvector` extension). |

### Auth
| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/v1/auth/register` | Public | Create farmer account (+ optional first plot) and issue session cookie + CSRF. |
| `POST` | `/api/v1/auth/login` | Public | Phone + 6-digit PIN login (Argon2id + lockout after failed attempts). |
| `GET` | `/api/v1/auth/me` | Session | Return current farmer profile & CSRF token. |
| `POST` | `/api/v1/auth/logout` | Session + CSRF | Revoke session in DB and clear cookies. |

### Plots, Constraints & Undo
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/crops` | Public | Data-driven crop configs (`wheat`, `paddy`, `potato`). |
| `GET` | `/api/v1/plots` | Session | List farmer's plots. |
| `POST` | `/api/v1/plots` | Session + CSRF | Create plot (converts local bigha/acre to hectares). |
| `GET` | `/api/v1/plots/{id}` | Session | Fetch one plot (enforces `farmer_id` ownership). |
| `PATCH` | `/api/v1/plots/{id}` | Session + CSRF | Update plot fields; records undo snapshot. |
| `POST` | `/api/v1/plots/{id}/select` | Session + CSRF | Mark plot as currently selected. |
| `DELETE` | `/api/v1/plots/{id}` | Session + CSRF | Delete owned plot. |
| `GET` | `/api/v1/constraints` | Session | List active (non-expired) constraints. |
| `POST` | `/api/v1/constraints` | Session + CSRF | Record constraint (`cash_needed`, `equipment_unavailable`, `storage_unavailable`, `labour_unavailable`, `other`). |
| `DELETE` | `/api/v1/constraints/{id}` | Session + CSRF | Remove constraint; records undo snapshot. |
| `POST` | `/api/v1/undo/last` | Session + CSRF | Revert the farmer's most recent reversible change. |

### Market, Calculator & Weather
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/prices` | Session | Saved mandi min/modal/max prices (`district`, `commodity`, `refresh`). `refresh=true` fetches live AGMARKNET data when `DATA_GOV_API_KEY` is configured and falls back to stored data if the fetch fails. Includes `is_stale` (> 3 days) and `is_demo`. |
| `GET` | `/api/v1/msp/{crop}` | Session | Stored MSP rate and procurement window status. |
| `POST` | `/api/v1/calculator/sell-store` | Session | Deterministic Sell / Store / Wait / MSP calculator with editable scenarios & cash-need split. |
| `GET` | `/api/v1/weather` | Session | Open-Meteo (non-government) forecast + irrigation/spray suitability rules (`weather_unavailable` if > 6 h stale). |

### Decisions, Memory, Alerts, Schemes, Outcomes & Advisories
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/recommendations` | Session | Fetch latest (or generate) Today Decision Card (`plot_id`, `fresh`). |
| `POST` | `/api/v1/recommendations` | Session + CSRF | Force-generate a fresh Decision Card. |
| `POST` | `/api/v1/recommendations/{id}/response` | Session + CSRF | Record `accept` / `reject` / `edit` / `remind`. With `confirm_constraint=true`, saves constraint and creates a linked revised card. |
| `GET` | `/api/v1/history` | Session | Past decision cards with last response/reason. |
| `GET` | `/api/v1/alerts/follow-ups` | Session | Flag open sell/store cards whose modal price moved ≥ `PRICE_ALERT_MOVE_PCT`. |
| `GET` | `/api/v1/outcomes` | Session | List recorded actual sales. |
| `POST` | `/api/v1/outcomes` | Session + CSRF | Log actual sale price/qty/costs compared with advice. |
| `GET` | `/api/v1/schemes/match` | Session | Match active UP schemes for selected plot ("may be eligible — verify on portal"). |
| `GET/POST` | `/api/v1/reminders` | Session (+CSRF) | List or create reminders. |
| `PATCH` | `/api/v1/reminders/{id}` | Session + CSRF | Mark reminder `done` or `dismissed`. |
| `GET` | `/api/v1/advisories` | Session | List approved ingested official advisory documents. |

### AI Chat, Voice Fallback & Pending Actions
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/chat/history` | Session | Recent transcript used to restore the chat screen. |
| `POST` | `/api/v1/chat` | Session + CSRF | Guarded chat with a streaming Gemini tool loop (≤ 5 rounds) or deterministic fallback card. |
| `POST` | `/api/v1/chat/stream` | Session + CSRF | SSE chat streams generated text (`token`) and tool status, cards, actions, suggestions, or errors with multi-turn memory. |
| `POST` | `/api/v1/voice/transcribe` | Session + CSRF | Ephemeral multipart audio STT fallback (RAM only, never saved). |
| `GET` | `/api/v1/actions/pending` | Session | List unexpired and recently expired pending actions for chat restore. |
| `POST` | `/api/v1/actions/{id}/confirm` | Session + CSRF | Execute single-use pending action (5-min expiry). |
| `POST` | `/api/v1/actions/{id}/cancel` | Session + CSRF | Cancel pending action. |

### Settings & Privacy (Manual, PIN-Gated for Sensitive Ops)
| Method | Path | Auth | Description |
|---|---|---|---|
| `PATCH` | `/api/v1/settings/preferences` | Session + CSRF | Update name, language, speech speed, text scale. |
| `POST` | `/api/v1/settings/pin` | Session + CSRF | Verify current PIN, hash new PIN, revoke all sessions. |
| `GET` | `/api/v1/settings/data` | Session + CSRF | Export farmer's data as JSON. |
| `DELETE` | `/api/v1/settings/data` | Session + CSRF | Verify current PIN and hard-delete farmer account & cascaded farm data. |
