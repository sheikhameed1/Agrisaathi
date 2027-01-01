"""Unit tests for the 5-model Gemini fallback chain."""

from types import SimpleNamespace

import pytest
from google.genai import errors

from app.ai.gemini_provider import GeminiProvider
from app.core.config import Settings


def test_model_chain_deduplicates_and_caps_at_five() -> None:
    cfg = Settings(
        gemini_api_key="test-key",
        gemini_model="gemini-3.5-flash-lite",
        gemini_fallback_models="gemini-3.5-flash-lite,m2,m3,m4,m5,m6,m7",
    )
    assert cfg.gemini_model_chain == [
        "gemini-3.5-flash-lite",
        "m2",
        "m3",
        "m4",
        "m5",
    ]
    assert len(cfg.gemini_model_chain) == 5


@pytest.mark.asyncio
async def test_stream_generate_with_tools_falls_back_up_to_fifth_model() -> None:
    cfg = Settings(
        gemini_api_key="test-key",
        gemini_model="m1",
        gemini_fallback_models="m2,m3,m4,m5,m6",
    )
    provider = GeminiProvider(cfg)
    attempted: list[str] = []

    async def fake_stream_content(*, model_name: str, **_kwargs):
        attempted.append(model_name)
        if model_name != "m5":
            raise errors.ServerError(503, SimpleNamespace(body_segments=[{"error": {"message": "overloaded"}}]))
        yield SimpleNamespace(
            candidates=[
                SimpleNamespace(
                    content=SimpleNamespace(parts=[SimpleNamespace(text="नमस्ते", function_call=None)])
                )
            ]
        )

    provider._stream_content = fake_stream_content  # type: ignore[method-assign]

    events = [
        ev
        async for ev in provider.stream_generate_with_tools(
            system_prompt="sys",
            contents=[],
            tool_declarations=[],
        )
    ]
    assert attempted == ["m1", "m2", "m3", "m4", "m5"]
    assert events[0].text == "नमस्ते"
    assert events[-1].result is not None
    assert events[-1].result.text == "नमस्ते"


@pytest.mark.asyncio
async def test_auth_error_does_not_retry_other_models() -> None:
    cfg = Settings(
        gemini_api_key="test-key",
        gemini_model="m1",
        gemini_fallback_models="m2,m3",
    )
    provider = GeminiProvider(cfg)
    attempted: list[str] = []

    async def fake_stream_content(*, model_name: str, **_kwargs):
        attempted.append(model_name)
        raise errors.ClientError(403, SimpleNamespace(body_segments=[{"error": {"message": "forbidden"}}]))
        yield  # pragma: no cover

    provider._stream_content = fake_stream_content  # type: ignore[method-assign]

    with pytest.raises(errors.ClientError):
        async for _ in provider.stream_generate_with_tools(
            system_prompt="sys",
            contents=[],
            tool_declarations=[],
        ):
            pass

    assert attempted == ["m1"]
