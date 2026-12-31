# Agrisaathi (कृषिसाथी) — AI Farm Decision & Market Intelligence Agent

> *"It works out what you'll actually take home, remembers why you said no, and changes its advice."*

Agrisaathi is a production-oriented **Chrome web application** (mobile-first + desktop responsive) designed for farmers in **Kanpur Dehat, Uttar Pradesh**, supporting **wheat, paddy (rice), and potato** in **Hindi (default) and English**.

---

## Architecture Overview

- **Frontend (Chrome Web App):** React 18 + TypeScript + Vite + Tailwind CSS + TanStack Query + Browser Web Speech API (`hi-IN` / `en-IN`) with Gemini audio transcription fallback.
- **Backend:** Python 3.12 + FastAPI + Pydantic v2 + structured JSON logging + uniform error envelope.
- **Database:** PostgreSQL 16 + `pgvector` (768-dim cosine HNSW) via **`psycopg` v3** with parameterized **raw `.sql` query files** and numbered, advisory-locked SQL migrations.
- **Auth & Security:** Phone + 6-digit PIN hashed with **Argon2id**, attempt lockout, 30-day **HttpOnly `SameSite=Strict` session cookie** + **CSRF token** (`X-CSRF-Token`), per-IP/user rate limits, and strict `farmer_id` row ownership.
- **AI Layer:** Modular `LLMProvider` / `EmbeddingProvider` protocols with Gemini (`google-genai`) as default (`gemini-3.8-flash` & `gemini-embedding-2`). Chat uses Gemini tool calls for farmer-specific facts; AGMARKNET prices, Open-Meteo forecasts, and deterministic calculations/rules remain sourced from their respective services rather than being invented by the model. Tool loop (≤ 5 rounds preserving thought signatures), two-step `pending_actions` confirmation (5-min expiry, single-use), and server-side safety guardrails (`108`, `Tele-MANAS 14416`, `KCC 1800-180-1551`).
- **Infra:** Docker Compose (dev + prod), multi-stage non-root backend image, and **Caddy** automatic HTTPS reverse proxy.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/API.md](docs/API.md) for deep details.

---

## Quick Start (Docker Compose — Recommended)

1. Copy environment variables:
   ```bash
   cp backend/.env.example backend/.env
   # Edit backend/.env and add GEMINI_API_KEY and DATA_GOV_API_KEY (optional for rule-based mode)
   ```

2. Start PostgreSQL (`pgvector`), FastAPI backend, and Vite frontend:
   ```bash
   docker compose up --build
   ```

3. Run raw SQL migrations and seed `DEMO DATA`:
   ```bash
   docker compose exec backend python -m app.db.migrate
   docker compose exec backend python -m app.db.seed
   ```

4. Open in Chrome:
   - App: `http://localhost:5173`
   - OpenAPI Docs (dev only): `http://localhost:8000/api/docs`
   - Demo account (non-production only): phone `9999900001`, PIN `123456`

---

## Local Development (Without Docker for Backend)

```powershell
# Using Python 3.12
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env

# Ensure PostgreSQL 16+ with pgvector is running and DATABASE_URL matches
.\.venv\Scripts\python.exe -m app.db.migrate
.\.venv\Scripts\python.exe -m app.db.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

> **Note:** On Windows, if `node` / `npm` is installed locally, run `cd frontend && npm install && npm run dev`. Otherwise run the `frontend` service via `docker compose up frontend`.

---

## Data Ingestion & Sync Scripts

- **Refresh live AGMARKNET mandi prices & Open-Meteo forecast:**
  ```bash
  python -m scripts.sync_external
  ```
- **Fallback: Import manually downloaded AGMARKNET CSV:**
  ```bash
  python -m scripts.import_agmarknet_csv path/to/agmarknet.csv
  ```
- **Ingest approved official advisories into `pgvector`:**
  1. Place verified official advisory `.txt` files in `backend/knowledge/docs/`.
  2. Add rows in `backend/knowledge/manifest.csv` and set `approved=yes` (domain allowlist enforced: `*.gov.in`, `*.icar.gov.in`, `*.csauk.ac.in`, `iiwbr.org.in`, `icar-crri.in`).
  3. Run:
     ```bash
     python -m scripts.ingest
     ```

---

## Running Automated Tests

**Backend (pytest):**
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/unit
```

**Frontend (Vitest + React Testing Library):**
```bash
cd frontend
npm test
```

---

## Production Deployment (HTTPS with Caddy)

1. Generate a strong secret:
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
2. Use a URL-safe `POSTGRES_PASSWORD` (for example, generate one with `python -c "import secrets; print(secrets.token_urlsafe(32))"` because Compose places it in the database URL). Configure `backend/.env` with a strong `SESSION_SECRET`, exact `CORS_ORIGINS=https://your-domain.com`, and the required API keys. Production Compose forces `APP_ENV=production` and secure cookies.
3. Deploy:
   ```bash
   DOMAIN=your-domain.com POSTGRES_USER=agrisaathi POSTGRES_PASSWORD=STRONG_PASSWORD docker compose -f docker-compose.prod.yml up -d --build
   docker compose -f docker-compose.prod.yml exec backend python -m app.db.migrate
   docker compose -f docker-compose.prod.yml exec backend python -m app.db.seed
   ```
Caddy automatically provisions Let's Encrypt HTTPS certificates and adds strict security headers. The backend health check uses `/api/v1/ready` (database + pgvector), and the default single worker keeps the process-local rate limiter consistent. Use a shared limiter before scaling to multiple workers or replicas. The production seed creates required crop reference data but removes demo prices, MSP rates, schemes, and weather snapshots. Load verified official MSP/scheme/advisory data before enabling those recommendations; never treat demo estimates as live data.

---

## Safety & Verification Notes

- Verify `GEMINI_MODEL` and `GEMINI_EMBED_MODEL` availability/quotas in Google AI Studio.
- Verify current UP **MSP rates**, procurement windows, **potato cold-storage subsidy caps**, and helpline numbers (`108`, `Tele-MANAS 14416`, `KCC 1800-180-1551`) on official portals before any real-farmer deployment.
- **PIN recovery** is intentionally not included in v1 (requires SMS gateway + TRAI DLT registration in India).
