"""Fallback importer for manually downloaded AGMARKNET CSV files.

Usage:
    python -m scripts.import_agmarknet_csv path/to/agmarknet.csv
"""

import asyncio
import csv
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import psycopg

from app.core.config import get_settings
from app.db.sql_loader import get_query


def _parse_date(raw: str) -> str:
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d %b %Y"):
        try:
            return datetime.strptime(raw.strip(), fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError(f"Unrecognized date format: {raw}")


async def import_csv(csv_path: Path) -> int:
    settings = get_settings()
    rows = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for rec in reader:
            norm = {k.strip().lower(): (v or "").strip() for k, v in rec.items() if k}
            market = norm.get("market") or norm.get("market name")
            commodity = norm.get("commodity")
            raw_date = norm.get("arrival_date") or norm.get("price date") or norm.get("reported date")
            if not (market and commodity and raw_date):
                continue
            rows.append(
                {
                    "state": norm.get("state") or settings.default_state,
                    "district": norm.get("district") or settings.default_district,
                    "market_name": market,
                    "commodity": commodity,
                    "variety": norm.get("variety") or "Other",
                    "min_price": Decimal(norm.get("min_price") or norm.get("min price (rs./quintal)") or "0"),
                    "modal_price": Decimal(norm.get("modal_price") or norm.get("modal price (rs./quintal)") or "0"),
                    "max_price": Decimal(norm.get("max_price") or norm.get("max price (rs./quintal)") or "0"),
                    "price_date": _parse_date(raw_date),
                    "source": f"AGMARKNET CSV ({csv_path.name})",
                    "source_url": "https://agmarknet.gov.in",
                    "is_demo": False,
                }
            )

    sql = get_query("market.sql", "upsert_market_price")
    async with await psycopg.AsyncConnection.connect(settings.database_url) as conn:
        async with conn.cursor() as cur:
            for row in rows:
                await cur.execute(sql, row)
        await conn.commit()
    return len(rows)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python -m scripts.import_agmarknet_csv <csv_file>")
        raise SystemExit(1)
    count = asyncio.run(import_csv(Path(sys.argv[1])))
    print(f"Imported {count} AGMARKNET price rows.")
