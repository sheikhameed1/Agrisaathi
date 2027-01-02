"""Tests for AI orchestrator, RAG chunking, tool safety invariants, CSRF, and route map."""

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from google.genai import errors
from requests import Response

from app.ai.base import LLMResult, LLMStreamEvent, ToolCallRequest
from app.ai.gemini_provider import GeminiProvider
from app.ai.orchestrator import ChatOrchestrator
from app.ai.rag import chunk_text_by_words
from app.ai.tools import TOOL_DECLARATIONS, ToolDispatcher
from app.core.config import Settings, get_settings
from app.core.exceptions import ExternalServiceError
from app.main import create_app


def test_tool_declarations_exclude_sensitive_and_confirm_tools() -> None:
    tool_names = {t["name"] for t in TOOL_DECLARATIONS}
    forbidden = {"change_pin", "delete_data", "delete_account", "logout", "confirm_action", "cancel_action"}
    assert tool_names.isdisjoint(forbidden)
    # Farmer ID must never be an LLM tool argument
    for decl in TOOL_DECLARATIONS:
        props = (decl.get("parameters") or {}).get("properties") or {}
        assert "farmer_id" not in props, f"{decl['name']} must not accept farmer_id from model"
    location_tool = next(t for t in TOOL_DECLARATIONS if t["name"] == "get_distance_from_farm")
    assert location_tool["parameters"]["required"] == ["place_name"]


def test_rag_chunking_with_overlap() -> None:
    words = [f"word{i}" for i in range(1100)]
    chunks = chunk_text_by_words(" ".join(words), chunk_words=500, overlap_words=75)
    assert len(chunks) == 3
    assert len(chunks[0].split()) == 500
    # Overlap check: word425 should appear in both chunk 0 and chunk 1
    assert "word425" in chunks[0]
    assert "word425" in chunks[1]


async def test_orchestrator_preserves_raw_content_and_loops_tools() -> None:
    farmer = {"id": uuid4(), "name": "Test Farmer", "language": "hi"}
    raw_turn_1 = SimpleNamespace(role="model", parts=["thought-sig-token"])
    stream_calls = []

    async def _fake_stream_with_tools(**kwargs):
        assert kwargs["tool_declarations"]
        stream_calls.append(kwargs)
        if len(stream_calls) == 1:
            yield LLMStreamEvent(
                result=LLMResult(
                    text="",
                    tool_calls=[ToolCallRequest(name="get_market_prices", args={"commodity": "potato"})],
                    raw_content=raw_turn_1,
                )
            )
            return
        answer = "आलू का ताज़ा भाव ₹890 प्रति क्विंटल है।"
        for text in ("आलू का ", "ताज़ा भाव ", "₹890 प्रति क्विंटल है।"):
            yield LLMStreamEvent(text=text)
        yield LLMStreamEvent(result=LLMResult(text=answer))

    mock_llm = SimpleNamespace(
        make_user_content=lambda text: {"role": "user", "text": text},
        make_model_content=lambda text: {"role": "model", "text": text},
        make_tool_response_content=lambda resps: {"role": "tool", "responses": resps},
        stream_generate_with_tools=_fake_stream_with_tools,
    )

    chat_repo = SimpleNamespace(insert_message=AsyncMock())
    plot_repo = SimpleNamespace(get_selected_plot=AsyncMock(return_value=None), get_plot=AsyncMock(return_value=None))
    decision_svc = SimpleNamespace(generate_card=AsyncMock())
    dispatcher = SimpleNamespace(
        execute=AsyncMock(return_value={"prices": [{"modal_price": 890}]}),
        generated_card=None,
        pending_actions=[],
        navigate_to=None,
        sources=[{"name": "Jhinjhak", "date": "2026-12-30"}],
    )

    orch = ChatOrchestrator(
        llm=mock_llm,
        settings=Settings(ai_max_tool_rounds=5),
        plot_repo=plot_repo,
        chat_repo=chat_repo,
        decision_svc=decision_svc,
    )
    out = await orch.handle_message(
        farmer=farmer, message="आलू का भाव क्या है?", language="hi", plot_id=None, dispatcher=dispatcher
    )
    assert "₹890" in out["reply"]
    assert out["used_fallback"] is False
    assert len(stream_calls) == 2
    # Confirm raw_content from turn 1 was passed back verbatim on turn 2
    second_call_contents = stream_calls[1]["contents"]
    assert raw_turn_1 in second_call_contents


async def test_orchestrator_emergency_blocks_llm() -> None:
    mock_llm = SimpleNamespace(generate_with_tools=AsyncMock())
    chat_repo = SimpleNamespace(insert_message=AsyncMock())
    orch = ChatOrchestrator(
        llm=mock_llm,
        settings=Settings(),
        plot_repo=SimpleNamespace(),
        chat_repo=chat_repo,
        decision_svc=SimpleNamespace(),
    )
    out = await orch.handle_message(
        farmer={"id": uuid4(), "name": "Test", "language": "hi"},
        message="कीटनाशक पी लिया है",
        language="hi",
        plot_id=None,
        dispatcher=SimpleNamespace(),
    )
    assert out["safety_flag"] == "emergency_poisoning"
    assert "108" in out["reply"]
    mock_llm.generate_with_tools.assert_not_awaited()


async def test_orchestrator_reports_quota_error_without_generating_a_decision_card() -> None:
    class _QuotaError(Exception):
        code = 429

    class _FailedStream:
        def __aiter__(self):
            return self

        async def __anext__(self) -> LLMStreamEvent:
            raise _QuotaError("quota exceeded")

    def _stream_failure(**kwargs):
        assert kwargs["tool_declarations"]
        return _FailedStream()

    mock_llm = SimpleNamespace(
        make_user_content=lambda text: text,
        stream_generate_with_tools=_stream_failure,
    )
    decision_svc = SimpleNamespace(generate_card=AsyncMock())
    orch = ChatOrchestrator(
        llm=mock_llm,
        settings=Settings(),
        plot_repo=SimpleNamespace(get_selected_plot=AsyncMock(return_value=None)),
        chat_repo=SimpleNamespace(insert_message=AsyncMock()),
        decision_svc=decision_svc,
    )
    out = await orch.handle_message(
        farmer={"id": uuid4(), "name": "Test", "language": "en"},
        message="Should I sell my potato?",
        language="en",
        plot_id=None,
        dispatcher=SimpleNamespace(),
    )
    assert out["reply"] == ""
    assert out["error"] and "quota" in out["error"].lower()
    assert out["card"] is None
    decision_svc.generate_card.assert_not_awaited()


async def test_orchestrator_stream_emits_status_tokens_meta_done() -> None:
    farmer = {"id": uuid4(), "name": "Test Farmer", "language": "hi"}
    raw_turn_1 = SimpleNamespace(role="model", parts=["sig"])

    stream_round = 0

    async def _fake_stream_with_tools(**kwargs):
        assert kwargs["tool_declarations"]
        nonlocal stream_round
        stream_round += 1
        if stream_round == 1:
            yield LLMStreamEvent(
                result=LLMResult(
                    text="",
                    tool_calls=[ToolCallRequest(name="get_market_prices", args={"commodity": "potato"})],
                    raw_content=raw_turn_1,
                )
            )
            return
        answer = "आलू ₹890 प्रति क्विंटल है।"
        yield LLMStreamEvent(text="आलू ₹890 प्रति ")
        yield LLMStreamEvent(text="क्विंटल है।")
        yield LLMStreamEvent(result=LLMResult(text=answer))

    mock_llm = SimpleNamespace(
        make_user_content=lambda text: {"role": "user", "text": text},
        make_model_content=lambda text: {"role": "model", "text": text},
        make_tool_response_content=lambda resps: {"role": "tool", "responses": resps},
        stream_generate_with_tools=_fake_stream_with_tools,
    )

    orch = ChatOrchestrator(
        llm=mock_llm,
        settings=Settings(ai_max_tool_rounds=5),
        plot_repo=SimpleNamespace(get_selected_plot=AsyncMock(return_value={"crop": "potato", "name": "Plot", "district": "Kanpur Dehat", "area_ha": 1, "is_harvested": True}), get_plot=AsyncMock(return_value=None)),
        chat_repo=SimpleNamespace(insert_message=AsyncMock(), list_recent=AsyncMock(return_value=[])),
        decision_svc=SimpleNamespace(generate_card=AsyncMock()),
    )
    dispatcher = SimpleNamespace(
        execute=AsyncMock(return_value={"prices": [{"modal_price": 890}]}),
        generated_card=None,
        pending_actions=[],
        navigate_to=None,
        sources=[{"name": "Jhinjhak", "date": "2026-12-30"}],
    )

    events = [
        ev
        async for ev in orch.stream_message(
            farmer=farmer,
            message="आलू भाव?",
            language="hi",
            plot_id=None,
            dispatcher=dispatcher,
            word_delay_s=0.0,
        )
    ]
    types = [e["type"] for e in events]
    assert "status" in types
    assert types.count("token") == 5
    assert "meta" in types
    assert types[-1] == "done"
    combined = "".join(e["text"] for e in events if e["type"] == "token")
    assert combined == "आलू ₹890 प्रति क्विंटल है।"


async def test_orchestrator_builds_followup_history_in_turn_order() -> None:
    farmer_id = uuid4()
    history = [
        {"role": "user", "content": "पिछला unanswered सवाल"},
        {"role": "user", "content": "मेरी फसल कौन सी है?"},
        {"role": "assistant", "content": "आपकी फसल आलू है।"},
        {"role": "user", "content": "अब मुझे क्या करना चाहिए?"},
    ]
    chat_repo = SimpleNamespace(list_recent=AsyncMock(return_value=history))
    llm = SimpleNamespace(
        make_user_content=lambda text: ("user", text),
        make_model_content=lambda text: ("assistant", text),
    )
    orch = ChatOrchestrator(
        llm=llm,
        settings=Settings(),
        plot_repo=SimpleNamespace(get_selected_plot=AsyncMock(return_value=None)),
        chat_repo=chat_repo,
        decision_svc=SimpleNamespace(),
    )

    _, _, contents = await orch._build_context(
        farmer={"id": farmer_id, "name": "Test Farmer"},
        language="hi",
        message="अब मुझे क्या करना चाहिए?",
        plot_id=None,
    )

    assert contents == [
        ("user", "मेरी फसल कौन सी है?"),
        ("assistant", "आपकी फसल आलू है।"),
        ("user", "अब मुझे क्या करना चाहिए?"),
    ]
    chat_repo.list_recent.assert_awaited_once_with(farmer_id, limit=13)


async def test_market_chat_tool_requests_live_refresh() -> None:
    dispatcher = object.__new__(ToolDispatcher)
    dispatcher.settings = Settings(default_district="Kanpur Dehat")
    dispatcher.market_weather_svc = SimpleNamespace(get_prices=AsyncMock(return_value=[]))
    dispatcher.sources = []

    result = await dispatcher._dispatch("get_market_prices", {"commodity": "potato"})

    assert result["prices"] == []
    dispatcher.market_weather_svc.get_prices.assert_awaited_once_with(
        district="Kanpur Dehat",
        commodity="potato",
        refresh=True,
    )


@pytest.mark.parametrize(
    "failure_kind",
    ["timeout", "gateway_timeout"],
)
async def test_gemini_transcription_failures_return_external_service_error(
    failure_kind: str,
) -> None:
    if failure_kind == "timeout":
        upstream_error: Exception = TimeoutError("request timed out")
    else:
        response = Response()
        response.status_code = 504
        response._content = b'{"error":{"message":"deadline exceeded"}}'
        upstream_error = errors.ServerError(504, response)

    def fail_generate_content(**_kwargs: object) -> None:
        raise upstream_error

    provider = object.__new__(GeminiProvider)
    provider.settings = Settings(gemini_timeout_seconds=1)
    provider.client = SimpleNamespace(
        models=SimpleNamespace(generate_content=fail_generate_content)
    )

    with pytest.raises(ExternalServiceError, match="temporarily unavailable"):
        await provider.transcribe_audio(
            audio_bytes=b"audio",
            mime_type="audio/webm",
            language="en",
        )


async def test_api_routes_registered_and_unauth_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    get_settings.cache_clear()
    app = create_app()
    paths = {route.path for route in app.routes}
    for expected in (
        "/api/v1/health",
        "/api/v1/ready",
        "/api/v1/auth/register",
        "/api/v1/auth/login",
        "/api/v1/auth/logout",
        "/api/v1/plots",
        "/api/v1/prices",
        "/api/v1/calculator/sell-store",
        "/api/v1/weather",
        "/api/v1/recommendations",
        "/api/v1/history",
        "/api/v1/chat",
        "/api/v1/chat/stream",
        "/api/v1/voice/transcribe",
        "/api/v1/actions/{action_id}/confirm",
        "/api/v1/actions/{action_id}/cancel",
        "/api/v1/outcomes",
        "/api/v1/schemes/match",
        "/api/v1/advisories",
        "/api/v1/settings/pin",
        "/api/v1/settings/data",
    ):
        assert expected in paths, f"Missing route: {expected}"

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/plots")
        # Protected route must reject unauthenticated requests immediately with 401 (without hitting DB)
        assert resp.status_code == 401
        assert resp.json()["code"] == "UNAUTHORIZED"
    get_settings.cache_clear()


async def test_unhandled_api_error_preserves_request_id(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    get_settings.cache_clear()
    app = create_app()

    @app.get("/test-unhandled-error")
    async def raise_unhandled_error() -> None:
        raise RuntimeError("test exception")

    transport = ASGITransport(app=app, raise_app_exceptions=False)
    request_id = "signup-diagnostic-test"
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/test-unhandled-error",
            headers={"X-Request-ID": request_id},
        )

    assert response.status_code == 500
    assert response.json()["request_id"] == request_id
    assert response.headers["X-Request-ID"] == request_id
    get_settings.cache_clear()
