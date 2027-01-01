"""Integration tests for P1.4 (cancelled/stopped stream saves partial), P1.5 (15 concurrent streams), P1.6 (stale card invalidation), 1.5, 1.10."""

import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import uuid

import pytest
from httpx import AsyncClient

from app.ai.base import LLMResult, LLMStreamEvent
from app.api.deps import get_gemini_provider
from app.db.pool import get_pool


def _unique_phone() -> str:
    return "9" + str(uuid.uuid4().int % 10**9).zfill(9)


class _SlowFakeLLM:
    def __init__(self, chunks: list[str], delay_s: float = 0.05) -> None:
        self.chunks = chunks
        self.delay_s = delay_s

    async def stream_generate_with_tools(self, **_kwargs):
        for ch in self.chunks:
            await asyncio.sleep(self.delay_s)
            yield LLMStreamEvent(text=ch)
        yield LLMStreamEvent(result=LLMResult(text="".join(self.chunks), tool_calls=[], raw_content=None))

    def make_user_content(self, text: str):
        return {"role": "user", "text": text}

    def make_model_content(self, text: str):
        return {"role": "model", "text": text}

    def make_tool_response_content(self, _tool_results):
        return {}


@pytest.mark.asyncio
async def test_p1_5_fifteen_concurrent_slow_streams_do_not_exhaust_pool(app_client: AsyncClient) -> None:
    phone = _unique_phone()
    reg = await app_client.post(
        "/api/v1/auth/register",
        json={"name": "Pool Farmer", "phone": phone, "pin": "123456", "language": "hi", "crop": "wheat", "area_value": 2},
    )
    assert reg.status_code == 201
    headers = {"X-CSRF-Token": reg.json()["csrf_token"]}

    app = app_client._transport.app  # type: ignore[attr-defined]
    app.dependency_overrides[get_gemini_provider] = lambda: _SlowFakeLLM(["गेहूँ ", "का ", "भाव ", "ठीक है।"], delay_s=0.25)
    try:
        async def one_stream(i: int) -> int:
            res = await app_client.post(
                "/api/v1/chat/stream",
                headers=headers,
                json={"message": f"सवाल {i}", "language": "hi"},
            )
            return res.status_code

        # Run 15 concurrent streams (pool max_size is 10); if each held a DB conn for 1.0s, 15 would take >2.0s or exhaust
        statuses = await asyncio.wait_for(
            asyncio.gather(*(one_stream(i) for i in range(15))),
            timeout=3.0,
        )
        assert all(s == 200 for s in statuses)
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_p1_4_cancelled_stream_saves_partial_reply(app_client: AsyncClient) -> None:
    from app.ai.orchestrator import ChatOrchestrator
    from app.core.config import get_settings

    phone = _unique_phone()
    reg = await app_client.post(
        "/api/v1/auth/register",
        json={"name": "Cancel Farmer", "phone": phone, "pin": "123456", "language": "hi", "crop": "wheat", "area_value": 2},
    )
    assert reg.status_code == 201
    farmer = (await app_client.get("/api/v1/auth/me")).json()["farmer"]
    farmer["id"] = uuid.UUID(farmer["id"])

    pool = get_pool()
    orch = ChatOrchestrator(llm=_SlowFakeLLM(["पहला ", "दूसरा ", "तीसरा "], delay_s=0.2), settings=get_settings(), pool=pool)

    class _DummyDispatcher:
        sources: list = []
        generated_card = None
        pending_actions: list = []
        navigate_to = None

    async def _run_and_cancel():
        gen = orch.stream_message(
            farmer=farmer,
            message="भाव बताओ",
            language="hi",
            plot_id=None,
            dispatcher=_DummyDispatcher(),  # type: ignore[arg-type]
        )
        # Read first token then cancel task
        ev = await anext(gen)
        assert ev["type"] == "token"
        raise asyncio.CancelledError()

    task = asyncio.create_task(_run_and_cancel())
    with pytest.raises(asyncio.CancelledError):
        await task

    # Test stream_message directly catching CancelledError inside anext
    gen2 = orch.stream_message(
        farmer=farmer,
        message="भाव बताओ 2",
        language="hi",
        plot_id=None,
        dispatcher=_DummyDispatcher(),  # type: ignore[arg-type]
    )
    ev2 = await anext(gen2)
    assert ev2["type"] == "token"
    with pytest.raises(asyncio.CancelledError):
        await gen2.athrow(asyncio.CancelledError())

    hist = (await app_client.get("/api/v1/chat/history")).json()
    partials = [m for m in hist if m["role"] == "assistant" and (m.get("metadata") or {}).get("partial") is True]
    assert len(partials) >= 1
    assert "पहला" in partials[-1]["content"]


@pytest.mark.asyncio
async def test_cancelled_chat_stream_removes_its_user_message(app_client: AsyncClient) -> None:
    from app.api.deps import CurrentSession
    from app.api.v1.chat_actions import chat_stream
    from app.core.config import get_settings
    from app.schemas.decision import ChatRequest

    phone = _unique_phone()
    reg = await app_client.post(
        "/api/v1/auth/register",
        json={"name": "Cancel Farmer", "phone": phone, "pin": "123456", "language": "en"},
    )
    assert reg.status_code == 201
    farmer = (await app_client.get("/api/v1/auth/me")).json()["farmer"]
    farmer_id = uuid.UUID(farmer["id"])
    farmer["id"] = farmer_id

    session = CurrentSession(
        session_id=uuid.uuid4(),
        farmer_id=farmer_id,
        csrf_token=reg.json()["csrf_token"],
        farmer=farmer,
        raw_token="test",
    )

    response = await chat_stream(
        req=ChatRequest(message="Cancel this question", language="en"),
        session=session,
        _rl=None,
        settings=get_settings(),
        gemini=_SlowFakeLLM(["First ", "second"], delay_s=0.01),  # type: ignore[arg-type]
    )
    stream = response.body_iterator
    first_event = await anext(stream)
    assert '"type": "token"' in first_event

    with pytest.raises(asyncio.CancelledError):
        await stream.athrow(asyncio.CancelledError())

    history = (await app_client.get("/api/v1/chat/history")).json()
    assert not any(message["content"] == "Cancel this question" for message in history)


@pytest.mark.asyncio
async def test_p1_6_stale_card_invalidated_on_newer_price_and_constraint(app_client: AsyncClient) -> None:
    phone = _unique_phone()
    reg = await app_client.post(
        "/api/v1/auth/register",
        json={"name": "Card Farmer", "phone": phone, "pin": "123456", "language": "hi", "crop": "potato", "area_value": 2},
    )
    assert reg.status_code == 201
    headers = {"X-CSRF-Token": reg.json()["csrf_token"]}
    plots = (await app_client.get("/api/v1/plots")).json()
    plot_id = plots[0]["id"]
    await app_client.patch(
        f"/api/v1/plots/{plot_id}",
        headers=headers,
        json={"is_harvested": True, "quantity_q": 50},
    )

    c1 = (await app_client.get("/api/v1/recommendations", params={"plot_id": plot_id})).json()
    # Add a constraint -> next GET /recommendations must NOT return the old card id
    await asyncio.sleep(0.05)
    c_res = await app_client.post(
        "/api/v1/constraints",
        headers=headers,
        json={
            "plot_id": plot_id,
            "type": "cash_needed",
            "detail": {"amount": 20000},
            "expires_on": (datetime.now(timezone.utc).date() + timedelta(days=7)).isoformat(),
        },
    )
    assert c_res.status_code == 201
    c2 = (await app_client.get("/api/v1/recommendations", params={"plot_id": plot_id})).json()
    assert c2["id"] != c1["id"], "Card was not invalidated when constraint changed"

    # Insert a newer mandi price -> next GET /recommendations must regenerate
    await asyncio.sleep(0.05)
    pool = get_pool()
    async with pool.connection() as conn:
        await conn.execute(
            """
            INSERT INTO market_prices (state, district, market_name, commodity, variety, min_price, modal_price, max_price, price_date, source, is_demo, fetched_at)
            VALUES ('Uttar Pradesh', 'Kanpur Dehat', 'Pukhrayan Test', 'Potato', 'Local', 900, 1050, 1150, CURRENT_DATE, 'test', false, now())
            ON CONFLICT (market_name, commodity, variety, price_date, source)
            DO UPDATE SET fetched_at = now(), modal_price = EXCLUDED.modal_price
            """
        )
        await conn.commit()

    c3 = (await app_client.get("/api/v1/recommendations", params={"plot_id": plot_id})).json()
    assert c3["id"] != c2["id"], "Card was not invalidated when newer mandi price arrived"


@pytest.mark.asyncio
async def test_1_10_expired_action_persists_expired_status(app_client: AsyncClient) -> None:
    phone = _unique_phone()
    reg = await app_client.post(
        "/api/v1/auth/register",
        json={"name": "Expire Farmer", "phone": phone, "pin": "123456", "language": "hi"},
    )
    assert reg.status_code == 201
    headers = {"X-CSRF-Token": reg.json()["csrf_token"]}
    me = (await app_client.get("/api/v1/auth/me")).json()
    farmer_id = me["farmer"]["id"]

    pool = get_pool()
    action_id = uuid.uuid4()
    async with pool.connection() as conn:
        await conn.execute(
            """
            INSERT INTO pending_actions (id, farmer_id, action_type, payload_json, summary_hi, summary_en, status, created_at, expires_at)
            VALUES (%s, %s, 'set_reminder', '{"title":"Test","due_on":"2027-02-01"}'::jsonb, 'test', 'test', 'pending', now() - interval '10 minutes', now() - interval '1 minute')
            """,
            (action_id, farmer_id),
        )
        await conn.commit()

    res = await app_client.post(f"/api/v1/actions/{action_id}/confirm", headers=headers)
    assert res.status_code == 410

    async with pool.connection() as conn:
        row = await (await conn.execute("SELECT status FROM pending_actions WHERE id = %s", (action_id,))).fetchone()
        assert row is not None
        assert row["status"] == "expired"
