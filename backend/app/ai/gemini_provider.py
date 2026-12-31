"""Gemini adapter implementing LLMProvider & EmbeddingProvider using google-genai SDK.

Rules respected:
- API key read strictly from backend Settings (never exposed to browser).
- Preserves raw model Content objects across manual tool rounds (keeps thought signatures).
- Embeds one chunk per API request with output_dimensionality=768 (no task_type for gemini-embedding-2).
- Transcribes audio strictly in memory (never saved to disk or database).
"""

import asyncio
import logging
from collections.abc import AsyncIterator
from typing import Any

from google import genai
from google.genai import types

from app.ai.base import LLMResult, ToolCallRequest
from app.core.config import Settings

logger = logging.getLogger("agrisaathi.ai.gemini")


def _to_gemini_tool(decl: dict[str, Any]) -> types.FunctionDeclaration:
    return types.FunctionDeclaration(
        name=decl["name"],
        description=decl["description"],
        parameters=decl.get("parameters"),
    )


class GeminiProvider:
    def __init__(self, settings: Settings) -> None:
        if not settings.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured")
        self.settings = settings
        self.client = genai.Client(api_key=settings.gemini_api_key)

    def make_user_content(self, text: str) -> types.Content:
        return types.Content(role="user", parts=[types.Part.from_text(text=text)])

    def make_model_content(self, text: str) -> types.Content:
        return types.Content(role="model", parts=[types.Part.from_text(text=text)])

    def make_tool_response_content(self, responses: list[tuple[str, dict[str, Any]]]) -> types.Content:
        parts = [
            types.Part.from_function_response(name=name, response={"result": payload})
            for name, payload in responses
        ]
        return types.Content(role="user", parts=parts)

    async def generate_with_tools(
        self,
        *,
        system_prompt: str,
        contents: list[Any],
        tool_declarations: list[dict[str, Any]],
    ) -> LLMResult:
        fn_decls = [_to_gemini_tool(d) for d in tool_declarations]
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            tools=[types.Tool(function_declarations=fn_decls)] if fn_decls else None,
            temperature=0.2,
        )

        def _call() -> Any:
            return self.client.models.generate_content(
                model=self.settings.gemini_model,
                contents=contents,
                config=config,
            )

        resp = await asyncio.wait_for(
            asyncio.to_thread(_call),
            timeout=self.settings.gemini_timeout_seconds,
        )

        raw_content = None
        tool_calls: list[ToolCallRequest] = []
        text_parts: list[str] = []

        if getattr(resp, "candidates", None):
            candidate = resp.candidates[0]
            raw_content = candidate.content
            if raw_content and getattr(raw_content, "parts", None):
                for part in raw_content.parts:
                    if getattr(part, "function_call", None):
                        fc = part.function_call
                        args = dict(fc.args) if fc.args else {}
                        tool_calls.append(ToolCallRequest(name=fc.name, args=args))
                    elif getattr(part, "text", None):
                        text_parts.append(part.text)
        elif getattr(resp, "text", None):
            text_parts.append(resp.text)

        return LLMResult(
            text="\n".join(text_parts).strip(),
            tool_calls=tool_calls,
            raw_content=raw_content,
        )

    async def stream_generate(
        self,
        *,
        system_prompt: str,
        contents: list[Any],
    ) -> AsyncIterator[str]:
        """Stream text tokens from Gemini asynchronously using a bounded queue + worker thread."""
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[str | Exception | None] = asyncio.Queue()

        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.3,
        )

        def _worker() -> None:
            try:
                stream = self.client.models.generate_content_stream(
                    model=self.settings.gemini_model,
                    contents=contents,
                    config=config,
                )
                for chunk in stream:
                    text = getattr(chunk, "text", None)
                    if text:
                        loop.call_soon_threadsafe(queue.put_nowait, text)
            except Exception as exc:
                loop.call_soon_threadsafe(queue.put_nowait, exc)
            finally:
                loop.call_soon_threadsafe(queue.put_nowait, None)

        thread_task = asyncio.create_task(asyncio.to_thread(_worker))
        try:
            while True:
                item = await queue.get()
                if item is None:
                    break
                if isinstance(item, Exception):
                    raise item
                yield item
        finally:
            await thread_task

    async def embed_text(self, text: str) -> list[float]:
        """Embed a single text string in its own request (no task_type for gemini-embedding-2)."""

        def _embed() -> list[float]:
            config_kwargs: dict[str, Any] = {
                "output_dimensionality": self.settings.gemini_embed_dim
            }
            resp = self.client.models.embed_content(
                model=self.settings.gemini_embed_model,
                contents=text,
                config=types.EmbedContentConfig(**config_kwargs),
            )
            values = resp.embeddings[0].values
            return [float(v) for v in values]

        return await asyncio.wait_for(
            asyncio.to_thread(_embed),
            timeout=self.settings.gemini_timeout_seconds,
        )

    async def transcribe_audio(self, *, audio_bytes: bytes, mime_type: str, language: str) -> str:
        """Ephemeral Gemini audio transcription fallback; audio is never persisted."""
        lang_hint = "Hindi (Devanagari script)" if language == "hi" else "Indian English or Hindi"
        prompt = (
            f"Transcribe the farmer's spoken question verbatim in {lang_hint}. "
            "Return only the transcript text with no extra commentary."
        )

        def _transcribe() -> str:
            resp = self.client.models.generate_content(
                model=self.settings.gemini_model,
                contents=[
                    types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
                    types.Part.from_text(text=prompt),
                ],
                config=types.GenerateContentConfig(temperature=0.0),
            )
            return (getattr(resp, "text", None) or "").strip()

        return await asyncio.wait_for(
            asyncio.to_thread(_transcribe),
            timeout=self.settings.gemini_timeout_seconds,
        )
