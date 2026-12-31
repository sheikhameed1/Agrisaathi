"""Idempotent database seed runner (reference data + optional DEMO farmer account).

Usage:
    python -m app.db.seed
"""

import logging
import os
from datetime import date, timedelta
from pathlib import Path

import psycopg
from argon2 import PasswordHasher

from app.core.config import get_settings

logger = logging.getLogger("agrisaathi.seed")
SEED_SQL_PATH = Path(__file__).parent / "seed.sql"


def run_seed(database_url: str | None = None, include_demo_farmer: bool = True) -> None:
    settings = get_settings()
    dsn = database_url or settings.database_url
    sql = SEED_SQL_PATH.read_text(encoding="utf-8")

    with psycopg.connect(dsn, autocommit=False) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)

            if settings.is_production:
                cur.execute("DELETE FROM market_prices WHERE is_demo = true;")
                cur.execute("DELETE FROM msp_rates WHERE is_demo = true;")
                cur.execute("DELETE FROM schemes WHERE is_demo = true;")
                cur.execute("DELETE FROM weather_snapshots WHERE is_demo = true;")

            if include_demo_farmer and not settings.is_production:
                demo_phone = os.getenv("DEMO_FARMER_PHONE", "9999900001")
                demo_pin = os.getenv("DEMO_FARMER_PIN", "123456")
                cur.execute("SELECT id FROM farmers WHERE phone = %s;", (demo_phone,))
                existing = cur.fetchone()
                if not existing:
                    pin_hash = PasswordHasher().hash(demo_pin)
                    cur.execute(
                        """
                        INSERT INTO farmers (name, phone, pin_hash, language, is_demo)
                        VALUES (%s, %s, %s, 'hi', true)
                        RETURNING id;
                        """,
                        ("रमेश यादव (DEMO)", demo_phone, pin_hash),
                    )
                    farmer_id = cur.fetchone()[0]
                    today = date.today()
                    # Plot 1 (selected): Harvested potato sell-or-store scenario
                    cur.execute(
                        """
                        INSERT INTO plots (
                            farmer_id, name, district, lat, lon, crop, variety,
                            sowing_date, area_ha, local_area_unit, local_area_value, bigha_to_ha,
                            quantity_q, irrigation_type, storage_access, min_acceptable_price_q,
                            is_harvested, is_selected
                        ) VALUES (
                            %s, %s, 'Kanpur Dehat', 26.38000, 79.95000, 'potato', 'Kufri Bahar',
                            %s, 0.5060, 'bigha', 2.0000, 0.253000,
                            120.00, 'tubewell', 'private_cold_storage', 820.00,
                            true, true
                        );
                        """,
                        (farmer_id, "आलू खेत - डेमो (DEMO)", today - timedelta(days=110)),
                    )
                    # Plot 2: Standing wheat crop (CRI / irrigation check)
                    cur.execute(
                        """
                        INSERT INTO plots (
                            farmer_id, name, district, lat, lon, crop, variety,
                            sowing_date, area_ha, local_area_unit, local_area_value, bigha_to_ha,
                            quantity_q, irrigation_type, storage_access, is_harvested, is_selected
                        ) VALUES (
                            %s, %s, 'Kanpur Dehat', 26.39000, 79.96000, 'wheat', 'HD-2967',
                            %s, 0.7590, 'bigha', 3.0000, 0.253000,
                            30.00, 'tubewell', 'home', false, false
                        );
                        """,
                        (farmer_id, "गेहूँ खेत - डेमो (DEMO)", today - timedelta(days=22)),
                    )
                    # Plot 3: Harvested paddy (MSP vs mandi comparison)
                    cur.execute(
                        """
                        INSERT INTO plots (
                            farmer_id, name, district, lat, lon, crop, variety,
                            sowing_date, area_ha, local_area_unit, local_area_value, bigha_to_ha,
                            quantity_q, irrigation_type, storage_access, min_acceptable_price_q,
                            is_harvested, is_selected
                        ) VALUES (
                            %s, %s, 'Kanpur Dehat', 26.37000, 79.94000, 'paddy', 'Common',
                            %s, 0.5060, 'bigha', 2.0000, 0.253000,
                            25.00, 'canal', 'home', 2200.00,
                            true, false
                        );
                        """,
                        (farmer_id, "धान खेत - डेमो (DEMO)", today - timedelta(days=130)),
                    )
                    logger.info("Inserted DEMO farmer (phone=%s) with 3 plots", demo_phone)
        conn.commit()
    logger.info("Database seed completed successfully")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_seed()
