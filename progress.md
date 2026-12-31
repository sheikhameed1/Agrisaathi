# Agrisaathi — Progress & Technical Decision Log

**Pitch:** "It works out what you'll actually take home, remembers why you said no, and changes its advice."  
**Target Platform:** Chrome Web App (mobile-first + desktop responsive)  
**Launch Scope:** Kanpur Dehat district, Uttar Pradesh · Crops: wheat, paddy (rice), potato · Hindi (default) + English  
**Stack:** React + TypeScript + Vite + Tailwind CSS · FastAPI + Python 3.12 · PostgreSQL 16 + `pgvector` (`psycopg` v3 raw SQL) · Gemini API (`google-genai`) · Docker + Caddy HTTPS

---

## Milestone Status

| # | Milestone | Status | Notes |
|---|---|---|---|
| M0 | Foundations & Environment | Done | Repo scaffold, config, logging, error envelope, DB pool, Docker/Caddy, health probes |
| M1 | DB Schema, Migrations & Seed Data | Done | Numbered raw SQL migrations (`001`–`003`), idempotent advisory-locked runner, `seed.sql` (DEMO DATA), 10 named SQL query files |
| M2 | Auth, Security, Plots & Settings APIs | Done | Argon2id PIN, HttpOnly `SameSite=Strict` cookie + CSRF, lockout, cookie-first auth check (401 before DB hit), plot CRUD, constraints, undo |
| M3 | Market, Weather, Calculator & Decision Engine | Done | AGMARKNET + CSV fallback, Open-Meteo, exact Decimal sell/store/MSP calculator, field rules, cards, alerts, outcomes, schemes |
| M4 | Official Knowledge RAG Pipeline | Done | Allowlist validation (`manifest.csv`), 500-word overlap chunking, single-request 768-dim `pgvector` ingestion, freshness filter |
| M5 | Modular Gemini AI Agent & Guardrails | Done | `LLMProvider` / `EmbeddingProvider`, manual tool loop (≤5 rounds keeping thought signatures), `pending_actions`, 108/14416 safety, voice fallback |
| M6 | React Chrome Web App Foundation & Auth | Done | Vite SPA, Tailwind, `hi`/`en` strings, CSRF-aware API client, Start/Login/Setup wizard, large masked PIN keypad |
| M7 | React Core Decision UX & Screens | Done | Chat-first Home, Today Card, follow-up alerts, pending-action confirm UI, Web Speech STT/TTS + fallback, Menu tiles, Market/Calc, Farm, Weather, History/Outcomes, Schemes, Settings |
| M8 | Production Hardening, Docs & Final Checks | Done | `README.md`, `docs/API.md`, `docs/ARCHITECTURE.md`, SQL integrity tests, full backend pytest suite passing |

---

## Decision Log

| Date | Decision | Rationale |
|---|---|---|
| 2026-12-31 | Chrome Web App only (dropped Flutter/Android) | Explicit user directive; aligns directly with the original spec (HttpOnly `SameSite=Strict` cookie + CSRF, browser Web Speech API, responsive Chrome UI). |
| 2026-12-31 | React + TypeScript + Vite + Tailwind + TanStack Query | Fast SPA with minimal dependencies; FastAPI owns the backend API so SSR (Next.js) is unnecessary overhead. |
| 2026-12-31 | `psycopg` v3 + raw `.sql` files + numbered migrations | Matches explicit requirement; gives full control over `pgvector`, `ON CONFLICT` upserts, advisory locks, and explicit `farmer_id` ownership checks. |
| 2026-12-31 | Deterministic Python engine for all math & field rules | LLM never computes prices, doses, or thresholds; app continues working reliably even if Gemini API is unreachable. |
| 2026-12-31 | HttpOnly `SameSite=Strict` cookie + Double-Submit CSRF token | Standard browser-safe session auth backed by server-side `sessions` table for 30-day persistence, PIN-change revocation, and attempt lockout. |
| 2026-12-31 | Modular AI layer (`LLMProvider` / `EmbeddingProvider` protocols) | Isolates `google-genai` SDK so models or vendors can be swapped without touching services or routers. |
| 2026-12-31 | Verified official ICAR domains in allowlist | ICAR-IIWBR uses `iiwbr.org.in` and ICAR-NRRI/CRRI uses `icar-crri.in` (in addition to `*.gov.in`, `*.icar.gov.in`, `*.csauk.ac.in`). Re-verified after HTTP redirects. |
| 2026-12-31 | Promote S1 (Follow-ups) & S3 (Outcome log) to core v1; keep S2 (Schemes) | Directly strengthens the pitch ("remembers why you said no, proves real take-home value"). S4 (Pesticide QR) stays hidden until core v1 passes; ESP32 stays Phase 2. |
| 2026-12-31 | Use Python 3.12 (`AppData\Local\Programs\Python\Python312`) for backend venv | Matches Docker `python:3.12-slim`; plain `python` on this host resolves to MSYS2 Python 3.14 without `pip`. |
| 2026-12-31 | Node.js not found on local PATH | Recorded environment finding: frontend build/tests can run inside Docker (`node:22-alpine`) unless Node.js 22 LTS is installed locally. |
| 2026-12-31 | Split `MarketWeatherService` into dedicated module | Keeps `decision_service.py` cohesive and resolves clean separation between external data fetching and decision logic. |
| 2026-12-31 | Check session cookie before acquiring DB pool connection | Caught by test suite: prevents unauthenticated requests from consuming pooled DB connections and returns clean `401` immediately. |
| 2026-12-31 | Use `Decimal` for all calculator arithmetic | Avoids binary floating-point rounding bugs in rupee/quintal calculations and cash-need shortfall splits. |
| 2026-12-31 | Use HNSW cosine index for `pgvector` | Works cleanly on small/empty tables right after migration without requiring IVFFlat training rows. |
