"""Ingest ONLY approved rows from backend/knowledge/manifest.csv into pgvector.

Enforces:
- Domain allowlist check on every source URL.
- Only rows with approved=yes are ingested.
- ~500-word overlapping chunks.
- One Gemini embedding request per chunk (768 dims, no task_type).

Usage:
    python -m scripts.ingest
"""

import asyncio
import csv
import hashlib
import json
import logging
from datetime import date
from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector_async

from app.ai.gemini_provider import GeminiProvider
from app.ai.rag import chunk_text_by_words
from app.core.config import get_settings
from app.db.sql_loader import get_query
from app.services.domain_allowlist import is_allowed_advisory_url

logger = logging.getLogger("agrisaathi.ingest")
MANIFEST_PATH = Path(__file__).resolve().parent.parent / "knowledge" / "manifest.csv"
DOCS_DIR = Path(__file__).resolve().parent.parent / "knowledge" / "docs"


def _parse_date(val: str | None) -> date | None:
    raw = (val or "").strip()
    if not raw:
        return None
    return date.fromisoformat(raw)


async def ingest_manifest() -> dict[str, int]:
    settings = get_settings()
    if not MANIFEST_PATH.exists():
        raise FileNotFoundError(f"Manifest not found: {MANIFEST_PATH}")

    embedder = GeminiProvider(settings)
    docs_ingested = 0
    chunks_inserted = 0
    skipped = 0

    with MANIFEST_PATH.open("r", encoding="utf-8", newline="") as fh:
        lines = [line for line in fh if line.strip() and not line.lstrip().startswith("#")]
    reader = csv.DictReader(lines)

    async with await psycopg.AsyncConnection.connect(settings.database_url) as conn:
        await register_vector_async(conn)
        for row in reader:
            approved = (row.get("approved") or "").strip().lower()
            if approved not in {"yes", "true", "1"}:
                skipped += 1
                continue

            url = (row.get("source_url") or "").strip()
            if not is_allowed_advisory_url(url):
                logger.warning("REJECTED non-allowlisted domain: %s (%s)", row.get("file"), url)
                skipped += 1
                continue

            file_name = (row.get("file") or "").strip()
            doc_path = (DOCS_DIR / file_name).resolve()
            if doc_path.parent != DOCS_DIR.resolve() or not doc_path.exists():
                logger.warning("File missing or invalid path: %s", file_name)
                skipped += 1
                continue

            text = doc_path.read_text(encoding="utf-8", errors="ignore").strip()
            if not text:
                skipped += 1
                continue

            content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
            chunks = chunk_text_by_words(text, chunk_words=500, overlap_words=75)

            async with conn.cursor() as cur:
                await cur.execute(
                    get_query("knowledge.sql", "upsert_document"),
                    {
                        "file_name": file_name,
                        "title": (row.get("title") or file_name).strip(),
                        "source_url": url,
                        "publisher": (row.get("publisher") or "Official Source").strip(),
                        "district": (row.get("district") or "").strip() or None,
                        "crop": (row.get("crop") or "").strip().lower() or None,
                        "stage": (row.get("stage") or "").strip().lower() or None,
                        "language": (row.get("language") or "en").strip().lower(),
                        "issue_date": _parse_date(row.get("issue_date")),
                        "valid_until": _parse_date(row.get("valid_until")),
                        "downloaded_on": _parse_date(row.get("downloaded_on")) or date.today(),
                        "approved": True,
                        "content_hash": content_hash,
                    },
                )
                doc_id = (await cur.fetchone())[0]
                await cur.execute(
                    get_query("knowledge.sql", "delete_chunks_for_document"),
                    {"document_id": doc_id},
                )

                for idx, chunk in enumerate(chunks):
                    # Embed each chunk in its OWN individual request (never batch together)
                    vec = await embedder.embed_text(chunk)
                    vec_literal = "[" + ",".join(f"{x:.7f}" for x in vec) + "]"
                    await cur.execute(
                        get_query("knowledge.sql", "insert_chunk"),
                        {
                            "document_id": doc_id,
                            "chunk_index": idx,
                            "content": chunk,
                            "word_count": len(chunk.split()),
                            "embedding": vec_literal,
                            "metadata": json.dumps(
                                {
                                    "source_url": url,
                                    "title": row.get("title"),
                                    "publisher": row.get("publisher"),
                                }
                            ),
                        },
                    )
                    chunks_inserted += 1
            await conn.commit()
            docs_ingested += 1
            logger.info("Ingested %s (%d chunks)", file_name, len(chunks))

    return {"docs_ingested": docs_ingested, "chunks_inserted": chunks_inserted, "skipped": skipped}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    result = asyncio.run(ingest_manifest())
    print(result)
