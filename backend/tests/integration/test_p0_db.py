"""Integration tests for P0.2 (later prices + updated_at) and P0.3 (unknown bigha signup)."""

import asyncio
from decimal import Decimal
import uuid

import pytest
from httpx import AsyncClient


def _unique_phone() -> str:
    return "9" + str(uuid.uuid4().int % 10**9).zfill(9)


@pytest.mark.asyncio
async def test_p0_2_later_prices_saved_updated_reloaded_and_in_card(app_client: AsyncClient) -> None:
    phone = _unique_phone()
    reg = await app_client.post(
        "/api/v1/auth/register",
        json={
            "name": "P02 Farmer",
            "phone": phone,
            "pin": "123456",
            "language": "hi",
            "crop": "potato",
            "area_value": 2,
            "area_unit": "bigha",
            "bigha_to_ha": 0.253,
        },
    )
    assert reg.status_code == 201, reg.text
    csrf = reg.json()["csrf_token"]
    headers = {"X-CSRF-Token": csrf}

    # Create a plot with all three later prices
    create_res = await app_client.post(
        "/api/v1/plots",
        headers=headers,
        json={
            "name": "Potato South",
            "district": "Kanpur Dehat",
            "crop": "potato",
            "area_value": 3,
            "area_unit": "bigha",
            "bigha_to_ha": 0.253,
            "quantity_q": 80,
            "storage_access": "private_cold_storage",
            "is_harvested": True,
            "price_later_low_q": 1100,
            "price_later_expected_q": 1350,
            "price_later_high_q": 1600,
        },
    )
    assert create_res.status_code == 201, create_res.text
    created = create_res.json()
    plot_id = created["id"]
    assert Decimal(str(created["price_later_low_q"])) == Decimal("1100.00")
    assert Decimal(str(created["price_later_expected_q"])) == Decimal("1350.00")
    assert Decimal(str(created["price_later_high_q"])) == Decimal("1600.00")
    assert created["updated_at"]

    await asyncio.sleep(0.05)

    # Update later prices and verify returned plot + updated_at changed
    upd_res = await app_client.patch(
        f"/api/v1/plots/{plot_id}",
        headers=headers,
        json={
            "price_later_low_q": 1200,
            "price_later_expected_q": 1450,
            "price_later_high_q": 1750,
        },
    )
    assert upd_res.status_code == 200, upd_res.text
    updated = upd_res.json()
    assert Decimal(str(updated["price_later_low_q"])) == Decimal("1200.00")
    assert Decimal(str(updated["price_later_expected_q"])) == Decimal("1450.00")
    assert Decimal(str(updated["price_later_high_q"])) == Decimal("1750.00")
    assert updated["updated_at"] != created["updated_at"]

    # Reload via GET /plots/{id} and GET /plots
    got = await app_client.get(f"/api/v1/plots/{plot_id}")
    assert got.status_code == 200
    assert Decimal(str(got.json()["price_later_expected_q"])) == Decimal("1450.00")

    # Select and generate decision card -> verify same 3 values appear in card calculation
    sel = await app_client.post(f"/api/v1/plots/{plot_id}/select", headers=headers)
    assert sel.status_code == 200
    card_res = await app_client.post(
        "/api/v1/recommendations",
        headers=headers,
        params={"plot_id": plot_id},
    )
    assert card_res.status_code in (200, 201), card_res.text
    card = card_res.json()
    scenarios = card["inputs_snapshot"]["calculator"]["scenarios"]
    later_prices = sorted(Decimal(str(s["price_later_q"])) for s in scenarios)
    assert later_prices == [Decimal("1200.00"), Decimal("1450.00"), Decimal("1750.00")]


@pytest.mark.asyncio
async def test_p0_3_unknown_bigha_signup_keeps_crop_and_nullable_area(app_client: AsyncClient) -> None:
    phone = _unique_phone()
    reg = await app_client.post(
        "/api/v1/auth/register",
        json={
            "name": "Unknown Bigha Farmer",
            "phone": phone,
            "pin": "123456",
            "language": "hi",
            "crop": "wheat",
            "district": "Kanpur Dehat",
        },
    )
    assert reg.status_code == 201, reg.text
    plots_res = await app_client.get("/api/v1/plots")
    assert plots_res.status_code == 200
    plots = plots_res.json()
    assert len(plots) == 1
    assert plots[0]["crop"] == "wheat"
    assert plots[0]["district"] == "Kanpur Dehat"
    assert plots[0]["area_ha"] is None
    assert plots[0]["local_area_value"] is None
