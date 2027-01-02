"""data.gov.in (AGMARKNET) mandi price client with strict timeout and graceful failure."""

import logging
from datetime import datetime
from decimal import Decimal
from typing import Any

import httpx

from app.services.up_districts import normalize_up_district

logger = logging.getLogger("agrisaathi.clients.agmarknet")


def _parse_date(raw: str | None) -> str | None:
    if not raw:
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(raw.strip(), fmt).date().isoformat()
        except ValueError:
            continue
    return None


class AgmarknetClient:
    BASE_URL = "https://api.data.gov.in/resource"

    def __init__(self, api_key: str, resource_id: str, timeout_seconds: float = 15.0) -> None:
        self.api_key = api_key.strip()
        self.resource_id = resource_id
        self.timeout_seconds = timeout_seconds

    async def fetch_prices(
        self,
        *,
        state: str = "Uttar Pradesh",
        district: str = "Kanpur Dehat",
        commodity: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Fetch district mandi prices from data.gov.in; returns normalized rows or raises."""
        if not self.api_key:
            raise RuntimeError("DATA_GOV_API_KEY is not configured")

        normalized_district = normalize_up_district(district) or district
        params: dict[str, str | int] = {
            "api-key": self.api_key,
            "format": "json",
            "limit": limit,
            "filters[state]": state,
            "filters[district]": normalized_district,
        }
        if commodity:
            params["filters[commodity]"] = commodity

        url = f"{self.BASE_URL}/{self.resource_id}"
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            payload = resp.json()

        records = payload.get("records", [])
        normalized: list[dict[str, Any]] = []
        for rec in records:
            price_date = _parse_date(rec.get("arrival_date"))
            if not price_date:
                continue
            try:
                normalized.append(
                    {
                        "state": str(rec.get("state") or state).strip(),
                        "district": str(rec.get("district") or district).strip(),
                        "market_name": str(rec.get("market") or "").strip(),
                        "commodity": str(rec.get("commodity") or "").strip(),
                        "variety": str(rec.get("variety") or "Other").strip(),
                        "min_price": Decimal(str(rec.get("min_price") or "0")),
                        "modal_price": Decimal(str(rec.get("modal_price") or "0")),
                        "max_price": Decimal(str(rec.get("max_price") or "0")),
                        "price_date": price_date,
                        "source": "data.gov.in (AGMARKNET)",
                        "source_url": "https://agmarknet.gov.in",
                        "is_demo": False,
                    }
                )
            except Exception as exc:
                logger.debug("Skipping malformed AGMARKNET row: %s", exc)
        return [r for r in normalized if r["market_name"] and r["commodity"]]
