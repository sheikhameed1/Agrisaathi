"""Idempotent raw SQL migration runner using PostgreSQL advisory locks.

Usage:
    python -m app.db.migrate
"""

import hashlib
import logging
from pathlib import Path

import psycopg

from app.core.config import get_settings

logger = logging.getLogger("agrisaathi.migrate")
MIGRATIONS_DIR = Path(__file__).parent / "migrations"
MIGRATION_LOCK_KEY = 420091234  # Arbitrary stable advisory lock key for Agrisaathi


def _ensure_migrations_table(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version     text PRIMARY KEY,
                checksum    text NOT NULL,
                applied_at  timestamptz NOT NULL DEFAULT now()
            );
            """
        )
    conn.commit()


def run_migrations(database_url: str | None = None) -> list[str]:
    """Apply all unapplied numbered SQL migration files in order."""
    dsn = database_url or get_settings().database_url
    applied_now: list[str] = []

    migration_files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    if not migration_files:
        return applied_now

    with psycopg.connect(dsn, autocommit=False) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_lock(%s);", (MIGRATION_LOCK_KEY,))
        try:
            _ensure_migrations_table(conn)
            with conn.cursor() as cur:
                cur.execute("SELECT version, checksum FROM schema_migrations;")
                existing = {row[0]: row[1] for row in cur.fetchall()}

            for sql_file in migration_files:
                version = sql_file.name
                content = sql_file.read_text(encoding="utf-8")
                checksum = hashlib.sha256(content.encode("utf-8")).hexdigest()

                if version in existing:
                    if existing[version] != checksum:
                        raise RuntimeError(
                            f"Migration checksum mismatch for {version}! "
                            "Do not edit already-applied migrations; add a new numbered file."
                        )
                    continue

                logger.info("Applying migration %s", version)
                with conn.cursor() as cur:
                    cur.execute(content)
                    cur.execute(
                        "INSERT INTO schema_migrations (version, checksum) VALUES (%s, %s);",
                        (version, checksum),
                    )
                conn.commit()
                applied_now.append(version)
        finally:
            with conn.cursor() as cur:
                cur.execute("SELECT pg_advisory_unlock(%s);", (MIGRATION_LOCK_KEY,))
            conn.commit()

    return applied_now


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    ran = run_migrations()
    print(f"Applied migrations: {ran if ran else 'none (already up to date)'}")
