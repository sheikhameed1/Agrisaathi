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
from fastapi.encoders import jsonable_encoder

from google import genai
from google.genai import errors, types

from app.ai.base import LLMResult, LLMStreamEvent, ToolCallRequest
from app.core.config import Settings
from app.core.exceptions import ExternalServiceError

logger = logging.getLogger("agrisaathi.ai.gemini")


def _to_gemini_tool(decl: dict[str, Any]) -> types.FunctionDeclaration:
    return types.FunctionDeclaration(
        name=decl["name"],
        description=decl["description"],
        parameters=decl.get("parameters"),
    )


def _is_non_retryable_auth_error(exc: Exception) -> bool:
    code = getattr(exc, "code", None)
    if not isinstance(code, int):
        code = getattr(exc, "status_code", None)
    return code in (401, 403)


class GeminiProvider:
    def __init__(self, settings: Settings) -> None:
        if not settings.gemini_api_key.strip():
            raise RuntimeError("GEMINI_API_KEY is not configured")
        self.settings = settings
        self.client = genai.Client(
            api_key=settings.gemini_api_key.strip(),
            http_options=types.HttpOptions(
                timeout=int(settings.gemini_timeout_seconds * 1000)
            ),
        )

    def make_user_content(self, text: str) -> types.Content:
        return types.Content(role="user", parts=[types.Part.from_text(text=text)])

    def make_model_content(self, text: str) -> types.Content:
        return types.Content(role="model", parts=[types.Part.from_text(text=text)])

    def make_tool_response_content(self, responses: list[tuple[str, dict[str, Any]]]) -> types.Content:
        parts = [
            types.Part.from_function_response(
                name=name,
                response={"result": jsonable_encoder(payload)},
            )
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

        last_exc: Exception | None = None
        for idx, model_name in enumerate(self.settings.gemini_model_chain):
            def _call(m: str = model_name) -> Any:
                return self.client.models.generate_content(
                    model=m,
                    contents=contents,
                    config=config,
                )

            try:
                resp = await asyncio.wait_for(
                    asyncio.to_thread(_call),
                    timeout=self.settings.gemini_timeout_seconds,
                )
                break
            except (errors.APIError, TimeoutError, RuntimeError) as exc:
                last_exc = exc
                if _is_non_retryable_auth_error(exc) or idx == len(self.settings.gemini_model_chain) - 1:
                    raise
                logger.warning(
                    "Gemini model %s failed (%s); falling back to next model",
                    model_name,
                    type(exc).__name__,
                )
        else:
            assert last_exc is not None
            raise last_exc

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

    async def _stream_content(
        self,
        *,
        model_name: str,
        contents: list[Any],
        config: types.GenerateContentConfig,
    ) -> AsyncIterator[Any]:
        stream = await self.client.aio.models.generate_content_stream(
            model=model_name,
            contents=contents,
            config=config,
        )
        async for chunk in stream:
            yield chunk

    async def stream_generate_with_tools(
        self,
        *,
        system_prompt: str,
        contents: list[Any],
        tool_declarations: list[dict[str, Any]],
    ) -> AsyncIterator[LLMStreamEvent]:
        """Stream Gemini text while retaining complete tool-call turns, with up to 5-model fallback."""
        fn_decls = [_to_gemini_tool(decl) for decl in tool_declarations]
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            tools=[types.Tool(function_declarations=fn_decls)] if fn_decls else None,
            temperature=0.3,
        )
        models = self.settings.gemini_model_chain
        for idx, model_name in enumerate(models):
            text_parts: list[str] = []
            tool_calls: dict[str, ToolCallRequest] = {}
            model_parts: list[types.Part] = []
            emitted_any = False

            try:
                async for chunk in self._stream_content(
                    model_name=model_name, contents=contents, config=config
                ):
                    candidates = getattr(chunk, "candidates", None)
                    if not candidates:
                        continue
                    content = getattr(candidates[0], "content", None)
                    for part in getattr(content, "parts", None) or []:
                        model_parts.append(part)
                        function_call = getattr(part, "function_call", None)
                        if function_call:
                            name = getattr(function_call, "name", None)
                            if not name:
                                raise RuntimeError("Gemini streamed a tool call without a name.")
                            emitted_any = True
                            call_id = getattr(function_call, "id", None)
                            key = call_id or name
                            args = dict(function_call.args) if function_call.args else {}
                            if key in tool_calls:
                                tool_calls[key].args.update(args)
                            else:
                                tool_calls[key] = ToolCallRequest(
                                    name=name,
                                    args=args,
                                    call_id=call_id,
                                )
                            continue

                        text = getattr(part, "text", None)
                        if text:
                            emitted_any = True
                            text_parts.append(text)
                            yield LLMStreamEvent(text=text)

                calls = list(tool_calls.values())
                yield LLMStreamEvent(
                    result=LLMResult(
                        text="".join(text_parts).strip(),
                        tool_calls=calls,
                        raw_content=(
                            types.Content(role="model", parts=model_parts)
                            if calls and model_parts
                            else None
                        ),
                    )
                )
                return
            except (errors.APIError, TimeoutError, RuntimeError) as exc:
                if (
                    emitted_any
                    or _is_non_retryable_auth_error(exc)
                    or idx == len(models) - 1
                ):
                    raise
                logger.warning(
                    "Gemini stream model %s failed (%s); falling back to next model",
                    model_name,
                    type(exc).__name__,
                )

    async def stream_generate(
        self,
        *,
        system_prompt: str,
        contents: list[Any],
    ) -> AsyncIterator[str]:
        """Stream text tokens from Gemini asynchronously, with up to 5-model fallback."""
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.3,
        )
        models = self.settings.gemini_model_chain
        for idx, model_name in enumerate(models):
            emitted_any = False
            try:
                async for chunk in self._stream_content(
                    model_name=model_name, contents=contents, config=config
                ):
                    candidates = getattr(chunk, "candidates", None)
                    if not candidates:
                        continue
                    content = getattr(candidates[0], "content", None)
                    for part in getattr(content, "parts", None) or []:
                        text = getattr(part, "text", None)
                        if text:
                            emitted_any = True
                            yield text
                return
            except (errors.APIError, TimeoutError, RuntimeError) as exc:
                if (
                    emitted_any
                    or _is_non_retryable_auth_error(exc)
                    or idx == len(models) - 1
                ):
                    raise
                logger.warning(
                    "Gemini stream model %s failed (%s); falling back to next model",
                    model_name,
                    type(exc).__name__,
                )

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

        try:
            models = self.settings.gemini_model_chain
            for idx, model_name in enumerate(models):
                def _transcribe_with_model(m: str = model_name) -> str:
                    resp = self.client.models.generate_content(
                        model=m,
                        contents=[
                            types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
                            types.Part.from_text(text=prompt),
                        ],
                        config=types.GenerateContentConfig(temperature=0.0),
                    )
                    return (getattr(resp, "text", None) or "").strip()

                try:
                    return await asyncio.wait_for(
                        asyncio.to_thread(_transcribe_with_model),
                        timeout=self.settings.gemini_timeout_seconds,
                    )
                except (errors.APIError, TimeoutError, RuntimeError) as exc:
                    if _is_non_retryable_auth_error(exc) or idx == len(models) - 1:
                        raise
                    logger.warning(
                        "Gemini transcription model %s failed (%s); falling back to next model",
                        model_name,
                        type(exc).__name__,
                    )
            raise ExternalServiceError("Voice transcription is temporarily unavailable. Please try again.")
        except TimeoutError as exc:
            logger.warning(
                "Gemini audio transcription timed out after %.1f seconds",
                self.settings.gemini_timeout_seconds,
            )
            raise ExternalServiceError(
                "Voice transcription is temporarily unavailable. Please try again."
            ) from exc
        except errors.APIError as exc:
            logger.warning(
                "Gemini audio transcription failed (%s)",
                type(exc).__name__,
            )
            raise ExternalServiceError(
                "Voice transcription is temporarily unavailable. Please try again."
            ) from exc

    async def search_web(self, *, query: str, region: str = "Uttar Pradesh, India") -> dict[str, Any]:
        """Search the web for latest news using Gemini's built-in Google Search grounding."""
        prompt = (
            f"Search the web for the latest news and verified updates for: {query}\n"
            f"Focus region: {region}.\n"
            "Summarize only recent, factual information with dates when available. "
            "Keep the summary concise and neutral."
        )
        config = types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())],
            temperature=0.2,
        )

        last_exc: Exception | None = None
        resp: Any = None
        for idx, model_name in enumerate(self.settings.gemini_model_chain):
            def _call(m: str = model_name) -> Any:
                return self.client.models.generate_content(
                    model=m,
                    contents=prompt,
                    config=config,
                )

            try:
                resp = await asyncio.wait_for(
                    asyncio.to_thread(_call),
                    timeout=self.settings.gemini_timeout_seconds,
                )
                break
            except (errors.APIError, TimeoutError, RuntimeError) as exc:
                last_exc = exc
                if _is_non_retryable_auth_error(exc) or idx == len(self.settings.gemini_model_chain) - 1:
                    raise ExternalServiceError("Web search is temporarily unavailable.") from exc
                logger.warning(
                    "Gemini web search model %s failed (%s); falling back to next model",
                    model_name,
                    type(exc).__name__,
                )
        if resp is None:
            raise ExternalServiceError("Web search is temporarily unavailable.") from last_exc

        summary = (getattr(resp, "text", None) or "").strip()
        sources: list[dict[str, str]] = []
        seen_urls: set[str] = set()
        candidates = getattr(resp, "candidates", None) or []
        if candidates:
            gm = getattr(candidates[0], "grounding_metadata", None)
            chunks = getattr(gm, "grounding_chunks", None) or []
            for chunk in chunks:
                web = getattr(chunk, "web", None)
                if not web:
                    continue
                uri = str(getattr(web, "uri", "") or "").strip()
                title = str(getattr(web, "title", "") or uri).strip()
                if uri and uri not in seen_urls:
                    seen_urls.add(uri)
                    sources.append({"name": title, "url": uri})
                    if len(sources) >= 5:
                        break

        return {"summary": summary, "sources": sources}
