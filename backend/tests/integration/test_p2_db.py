"""Integration tests for P2 backend items: C1, C4, C6, A2, A5, A6, A7/A8, R2-R5."""

import asyncio
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import uuid

import pytest
from httpx import AsyncClient
from starlette.requests import Request

from app.ai.gemini_provider import GeminiProvider
from app.ai.tools import TOOL_DECLARATIONS, ToolDispatcher
from app.api.deps import _real_client_ip
from app.core.config import Settings, get_settings
from app.db.pool import get_pool
from app.repositories.domain_repos import (
    ChatRepository,
    ConstraintRepository,
    DecisionRepository,
    KnowledgeRepository,
    MarketRepository,
    OutcomeRepository,
    SchemeRepository,
    WeatherRepository,
)
from app.repositories.plot_repo import PlotRepository
from app.services.action_service import PendingActionService
from app.services.decision_service import DecisionService
from app.services.market_weather_service import MarketWeatherService


def _unique_phone() -> str:
    return "9" + str(uuid.uuid4().int % 10**9).zfill(9)


@pytest.mark.asyncio
async def test_c1_real_pg_row_through_gemini_tool_response_builder(app_client: AsyncClient) -> None:
    phone = _unique_phone()
    reg = await app_client.post(
        "/api/v1/auth/register",
        json={
            "name": "C1 Farmer",
            "phone": phone,
            "pin": "123456",
            "language": "hi",
            "crop": "wheat",
            "area_value": 2,
        },
    )
    assert reg.status_code == 201
    farmer_id = uuid.UUID(reg.json()["farmer"]["id"])

    pool = get_pool()
    async with pool.connection() as conn:
        plot = await PlotRepository(conn).get_selected_plot(farmer_id)
        assert plot is not None
        assert isinstance(plot["id"], uuid.UUID)
        assert isinstance(plot["area_ha"], Decimal)
        assert isinstance(plot["created_at"], datetime)

        # Pass real PG row (UUID, Decimal, date, datetime) through GeminiProvider.make_tool_response_content
        provider = GeminiProvider(Settings(gemini_api_key="test-key"))
        content = provider.make_tool_response_content([("get_farm_profile", {"selected_plot": plot})])
        assert content.role == "user"
        assert len(content.parts) == 1


@pytest.mark.asyncio
async def test_c4_standing_vs_harvested_card_type(app_client: AsyncClient) -> None:
    phone = _unique_phone()
    reg = await app_client.post(
        "/api/v1/auth/register",
        json={"name": "C4 Farmer", "phone": phone, "pin": "123456", "language": "hi", "crop": "wheat", "area_value": 2},
    )
    assert reg.status_code == 201
    headers = {"X-CSRF-Token": reg.json()["csrf_token"]}
    plot_id = (await app_client.get("/api/v1/plots")).json()[0]["id"]

    # Standing crop with quantity_q -> irrigation (weather & stage) card
    await app_client.patch(
        f"/api/v1/plots/{plot_id}",
        headers=headers,
        json={"is_harvested": False, "quantity_q": 30, "sowing_date": (date.today() - timedelta(days=30)).isoformat()},
    )
    c_standing = (await app_client.post("/api/v1/recommendations", headers=headers, params={"plot_id": plot_id})).json()
    assert c_standing["card_type"] == "irrigation"

    # Harvested crop -> sell_store card
    await app_client.patch(
        f"/api/v1/plots/{plot_id}",
        headers=headers,
        json={"is_harvested": True},
    )
    c_harvested = (await app_client.post("/api/v1/recommendations", headers=headers, params={"plot_id": plot_id})).json()
    assert c_harvested["card_type"] == "sell_store"


@pytest.mark.asyncio
async def test_c6_pin_lockout_atomic_expiry_reset_and_xff_spoof(app_client: AsyncClient) -> None:
    phone = _unique_phone()
    reg = await app_client.post(
        "/api/v1/auth/register",
        json={"name": "C6 Farmer", "phone": phone, "pin": "123456", "language": "hi"},
    )
    assert reg.status_code == 201

    # Parallel wrong PINs must atomically increment and lock at 5
    results = await asyncio.gather(
        *(app_client.post("/api/v1/auth/login", json={"phone": phone, "pin": "000000"}) for _ in range(7))
    )
    statuses = [r.status_code for r in results]
    assert 401 in statuses
    assert 403 in statuses

    # Correct PIN must fail while locked
    locked_ok = await app_client.post("/api/v1/auth/login", json={"phone": phone, "pin": "123456"})
    assert locked_ok.status_code == 403

    # Expire lock in DB -> correct PIN must succeed and reset counter
    pool = get_pool()
    async with pool.connection() as conn:
        await conn.execute(
            "UPDATE farmers SET locked_until = now() - interval '1 minute' WHERE phone = %s",
            (phone,),
        )
        await conn.commit()

    unlocked_ok = await app_client.post("/api/v1/auth/login", json={"phone": phone, "pin": "123456"})
    assert unlocked_ok.status_code == 200

    async with pool.connection() as conn:
        row = await (await conn.execute("SELECT failed_attempts, locked_until FROM farmers WHERE phone = %s", (phone,))).fetchone()
        assert row["failed_attempts"] == 0
        assert row["locked_until"] is None

    # Test rightmost untrusted X-Forwarded-For with spoofed header
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/auth/login",
        "headers": [(b"x-forwarded-for", b"1.1.1.1, 203.0.113.9, 10.0.0.5")],
        "client": ("127.0.0.1", 12345),
    }
    req = Request(scope)
    assert _real_client_ip(req, get_settings()) == "203.0.113.9"


@pytest.mark.asyncio
async def test_a2_failing_tool_rolls_back_only_tool_and_chat_saves(app_client: AsyncClient) -> None:
    phone = _unique_phone()
    reg = await app_client.post(
        "/api/v1/auth/register",
        json={"name": "A2 Farmer", "phone": phone, "pin": "123456", "language": "hi"},
    )
    assert reg.status_code == 201
    farmer_id = uuid.UUID(reg.json()["farmer"]["id"])

    pool = get_pool()
    async with pool.connection() as conn:
        chat_repo = ChatRepository(conn)
        plot_repo = PlotRepository(conn)
        market_repo = MarketRepository(conn)
        weather_repo = WeatherRepository(conn)
        decision_repo = DecisionRepository(conn)
        constraint_repo = ConstraintRepository(conn)
        decision_svc = DecisionService(
            plot_repo=plot_repo,
            market_repo=market_repo,
            weather_repo=weather_repo,
            decision_repo=decision_repo,
            constraint_repo=constraint_repo,
            outcome_repo=OutcomeRepository(conn),
            scheme_repo=SchemeRepository(conn),
            settings=get_settings(),
        )
        action_svc = PendingActionService(
            chat_repo=chat_repo,
            plot_repo=plot_repo,
            constraint_repo=constraint_repo,
            decision_repo=decision_repo,
            decision_service=decision_svc,
            settings=get_settings(),
        )
        dispatcher = ToolDispatcher(
            farmer_id=farmer_id,
            request_id="req-a2",
            plot_repo=plot_repo,
            market_repo=market_repo,
            decision_repo=decision_repo,
            constraint_repo=constraint_repo,
            chat_repo=chat_repo,
            market_weather_svc=MarketWeatherService(market_repo, weather_repo, get_settings()),
            decision_svc=decision_svc,
            action_svc=action_svc,
            rag_svc=None,  # type: ignore[arg-type]
            settings=get_settings(),
        )

        # Force _dispatch to raise inside savepoint
        async def _boom(_name, _args):
            await conn.execute("SELECT 1")
            raise RuntimeError("boom")

        dispatcher._dispatch = _boom  # type: ignore[method-assign]
        res = await dispatcher.execute("get_weather", {})
        assert "error" in res

        # Outer transaction is still alive and chat message saves cleanly
        await chat_repo.insert_message(farmer_id=farmer_id, plot_id=None, role="user", content="hello")
        await conn.commit()
        hist = await chat_repo.list_recent(farmer_id, limit=5)
        assert any(m["content"] == "hello" for m in hist)


@pytest.mark.asyncio
async def test_a6_update_plot_declares_sowing_date_and_returns_old_new(app_client: AsyncClient) -> None:
    upd_decl = next(t for t in TOOL_DECLARATIONS if t["name"] == "update_plot")
    assert "sowing_date" in upd_decl["parameters"]["properties"]

    phone = _unique_phone()
    reg = await app_client.post(
        "/api/v1/auth/register",
        json={"name": "A6 Farmer", "phone": phone, "pin": "123456", "language": "hi", "crop": "wheat", "area_value": 2},
    )
    assert reg.status_code == 201
    farmer_id = uuid.UUID(reg.json()["farmer"]["id"])
    plot = (await app_client.get("/api/v1/plots")).json()[0]

    pool = get_pool()
    async with pool.connection() as conn:
        chat_repo = ChatRepository(conn)
        plot_repo = PlotRepository(conn)
        decision_repo = DecisionRepository(conn)
        constraint_repo = ConstraintRepository(conn)
        decision_svc = DecisionService(
            plot_repo=plot_repo,
            market_repo=MarketRepository(conn),
            weather_repo=WeatherRepository(conn),
            decision_repo=decision_repo,
            constraint_repo=constraint_repo,
            outcome_repo=OutcomeRepository(conn),
            scheme_repo=SchemeRepository(conn),
            settings=get_settings(),
        )
        dispatcher = ToolDispatcher(
            farmer_id=farmer_id,
            request_id="req-a6",
            plot_repo=plot_repo,
            market_repo=MarketRepository(conn),
            decision_repo=decision_repo,
            constraint_repo=constraint_repo,
            chat_repo=chat_repo,
            market_weather_svc=MarketWeatherService(MarketRepository(conn), WeatherRepository(conn), get_settings()),
            decision_svc=decision_svc,
            action_svc=PendingActionService(
                chat_repo=chat_repo,
                plot_repo=plot_repo,
                constraint_repo=constraint_repo,
                decision_repo=decision_repo,
                decision_service=decision_svc,
                settings=get_settings(),
            ),
            rag_svc=None,  # type: ignore[arg-type]
            settings=get_settings(),
        )
        res = await dispatcher.execute("update_plot", {"plot_id": plot["id"], "quantity_q": 45})
        await conn.commit()
        assert res["status"] == "pending_confirmation"
        pa = dispatcher.pending_actions[0]
        assert pa["payload_json"]["changes"]["quantity_q"] == {"old": None, "new": 45}


@pytest.mark.asyncio
async def test_a8_export_includes_all_chat_history_over_500(app_client: AsyncClient) -> None:
    phone = _unique_phone()
    reg = await app_client.post(
        "/api/v1/auth/register",
        json={"name": "Export Farmer", "phone": phone, "pin": "123456", "language": "hi"},
    )
    assert reg.status_code == 201
    farmer_id = uuid.UUID(reg.json()["farmer"]["id"])

    pool = get_pool()
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            for i in range(510):
                await cur.execute(
                    "INSERT INTO chat_messages (farmer_id, role, content) VALUES (%s, 'user', %s)",
                    (farmer_id, f"msg-{i}"),
                )
        await conn.commit()

    exp = await app_client.get("/api/v1/settings/data")
    assert exp.status_code == 200
    assert len(exp.json()["chat_history"]) == 510


@pytest.mark.asyncio
async def test_r5_end_to_end_lifecycle_and_delete_leaves_no_rows(app_client: AsyncClient) -> None:
    phone = _unique_phone()
    reg = await app_client.post(
        "/api/v1/auth/register",
        json={"name": "E2E Farmer", "phone": phone, "pin": "123456", "language": "hi"},
    )
    assert reg.status_code == 201
    headers = {"X-CSRF-Token": reg.json()["csrf_token"]}
    farmer_id = uuid.UUID(reg.json()["farmer"]["id"])

    # Add plot
    p_res = await app_client.post(
        "/api/v1/plots",
        headers=headers,
        json={"name": "E2E Plot", "crop": "potato", "area_value": 2, "quantity_q": 50, "is_harvested": True},
    )
    assert p_res.status_code == 201
    plot_id = p_res.json()["id"]

    # Get card
    c_res = await app_client.post("/api/v1/recommendations", headers=headers, params={"plot_id": plot_id})
    assert c_res.status_code == 201
    rec_id = c_res.json()["id"]

    # Chat (safety/deterministic without external Gemini)
    chat_res = await app_client.post("/api/v1/chat", headers=headers, json={"message": "मेरा आधार 1234 5678 9012 है"})
    assert chat_res.status_code == 200

    # Record outcome
    out_res = await app_client.post(
        "/api/v1/outcomes",
        headers=headers,
        json={
            "plot_id": plot_id,
            "recommendation_id": rec_id,
            "sale_date": date.today().isoformat(),
            "sold_qty_q": 50,
            "actual_price_q": 950,
            "total_costs": 2000,
        },
    )
    assert out_res.status_code == 201

    # Export
    exp_res = await app_client.get("/api/v1/settings/data")
    assert exp_res.status_code == 200
    assert len(exp_res.json()["plots"]) == 1

    # Delete account
    del_res = await app_client.request(
        "DELETE",
        "/api/v1/settings/data",
        headers=headers,
        json={"current_pin": "123456"},
    )
    assert del_res.status_code == 200

    # Verify zero rows left behind
    pool = get_pool()
    async with pool.connection() as conn:
        for tbl in ("farmers", "plots", "recommendations", "chat_messages", "outcomes", "sessions"):
            col = "id" if tbl == "farmers" else "farmer_id"
            row = await (await conn.execute(f"SELECT count(*)::int AS c FROM {tbl} WHERE {col} = %s", (farmer_id,))).fetchone()
            assert row["c"] == 0, f"Table {tbl} still has rows after account deletion!"
