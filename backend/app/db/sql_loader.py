"""Loader for named parameterized raw SQL queries stored in .sql files.

Format inside .sql files:
    -- name: get_farmer_by_phone
    SELECT id, name, phone, pin_hash FROM farmers WHERE phone = %(phone)s;

Using named files keeps SQL readable, reviewable, and free of ORM magic.
"""

from functools import lru_cache
from pathlib import Path

QUERIES_DIR = Path(__file__).parent / "queries"


def _parse_sql_file(path: Path) -> dict[str, str]:
    queries: dict[str, str] = {}
    current_name: str | None = None
    buffer: list[str] = []

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        stripped = raw_line.strip()
        if stripped.startswith("-- name:"):
            if current_name is not None:
                queries[current_name] = "\n".join(buffer).strip()
            current_name = stripped.split(":", 1)[1].strip()
            buffer = []
        elif current_name is not None:
            buffer.append(raw_line)

    if current_name is not None:
        queries[current_name] = "\n".join(buffer).strip()

    return queries


@lru_cache(maxsize=64)
def load_queries(filename: str) -> dict[str, str]:
    """Load and cache all named queries from backend/app/db/queries/<filename>."""
    target = (QUERIES_DIR / filename).resolve()
    if target.parent != QUERIES_DIR.resolve():
        raise ValueError(f"Invalid SQL filename: {filename}")
    if not target.exists():
        raise FileNotFoundError(f"SQL query file not found: {target}")
    return _parse_sql_file(target)


def get_query(filename: str, name: str) -> str:
    """Return a single named SQL query string."""
    queries = load_queries(filename)
    if name not in queries:
        raise KeyError(f"Query '{name}' not found in '{filename}'")
    return queries[name]
