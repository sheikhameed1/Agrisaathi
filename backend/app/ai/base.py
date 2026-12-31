"""Abstract AI provider protocols so LLM/embedding vendors stay modular and replaceable."""

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class ToolCallRequest:
    name: str
    args: dict[str, Any]
    call_id: str | None = None


@dataclass
class LLMResult:
    text: str
    tool_calls: list[ToolCallRequest] = field(default_factory=list)
    # Opaque provider-specific turn payload passed back verbatim (preserves Gemini thought signatures)
    raw_content: Any = None


@dataclass
class LLMStreamEvent:
    text: str | None = None
    result: LLMResult | None = None


class LLMProvider(Protocol):
    async def generate_with_tools(
        self,
        *,
        system_prompt: str,
        contents: list[Any],
        tool_declarations: list[dict[str, Any]],
    ) -> LLMResult:
        ...

    def stream_generate_with_tools(
        self,
        *,
        system_prompt: str,
        contents: list[Any],
        tool_declarations: list[dict[str, Any]],
    ) -> AsyncIterator[LLMStreamEvent]:
        ...

    def stream_generate(
        self,
        *,
        system_prompt: str,
        contents: list[Any],
    ) -> AsyncIterator[str]:
        ...

    def make_user_content(self, text: str) -> Any:
        ...

    def make_model_content(self, text: str) -> Any:
        ...

    def make_tool_response_content(self, responses: list[tuple[str, dict[str, Any]]]) -> Any:
        ...

    async def transcribe_audio(self, *, audio_bytes: bytes, mime_type: str, language: str) -> str:
        ...


class EmbeddingProvider(Protocol):
    async def embed_text(self, text: str) -> list[float]:
        """Embed a single text string into a fixed-dimension float vector (one request per chunk)."""
        ...
