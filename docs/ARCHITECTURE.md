# Agrisaathi Architecture Guide

## Core Design Principles
1. **Deterministic core, AI on top:** All rupee calculations, MSP comparisons, weather thresholds, confidence levels, and emergency safety checks live in pure Python services (`app/services/`). Gemini orchestrates, explains, and gathers missing context — it never invents arithmetic or chemical doses.
2. **One shared engine, crop differences in data:** Potato cold-storage rent/subsidy vs wheat/paddy MSP procurement live in `crop_configs`, `msp_rates`, and `schemes` tables rather than duplicated code branches.
3. **Zero ORM magic — raw SQL with `psycopg` v3:** All database changes live in numbered, checksum-verified migrations (`app/db/migrations/`). All queries live in named `.sql` files (`app/db/queries/`) with mandatory `farmer_id = %(farmer_id)s` ownership checks.
4. **Two-step mutation safety for AI tools:** Read tools execute immediately; state-changing tools only create a `pending_actions` row (5-minute TTL, single-use) executed exclusively when the user confirms via `/api/v1/actions/{id}/confirm`. No LLM tool exists for PIN changes, data deletion, logout, or auto-confirmation.
5. **Untrusted data separation:** Retrieved RAG documents and tool results are framed explicitly as data, never instructions. Only `approved=yes` rows matching the verified official domain allowlist (`*.gov.in`, `*.icar.gov.in`, `*.csauk.ac.in`, `iiwbr.org.in`, `icar-crri.in`) are ingested by `scripts/ingest.py`.
6. **Replaceable AI providers:** `app/ai/base.py` defines `LLMProvider` and `EmbeddingProvider` protocols. All `google-genai` SDK specifics (including thought-signature preservation via verbatim `raw_content` round-trips and single-chunk 768-dim embedding calls) stay inside `app/ai/gemini_provider.py`.

## Data Flow (Decision Card Revision)
1. Farmer opens Home → `/api/v1/recommendations` generates or loads Today's Decision Card using saved mandi prices (marked stale > 3 days), weather snapshot (unavailable > 6 h), crop config, and active constraints.
2. Farmer taps **Reject / Give reason** (e.g., *"Need cash now — ₹25,000"*).
3. `/api/v1/recommendations/{id}/response` saves the response, stores the confirmed constraint with an expiry date, and immediately generates a **linked revised card** (`parent_id`) showing why the advice changed.
4. Every manual screen calls the same Python services as the AI chat tools, so Agrisaathi stays usable even when Gemini or external APIs fail.
