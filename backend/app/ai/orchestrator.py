"""Manual multi-round AI chat orchestrator with SSE streaming, multi-turn memory, & fallback."""

import asyncio
import logging
import re
import time
from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID

from psycopg_pool import AsyncConnectionPool

from app.ai.base import LLMProvider
from app.ai.prompts import build_system_prompt
from app.ai.tools import TOOL_DECLARATIONS, ToolDispatcher
from app.core.config import Settings
from app.repositories.domain_repos import ChatRepository
from app.repositories.plot_repo import PlotRepository
from app.services.decision_service import DecisionService
from app.services.safety_service import check_user_message_safety, looks_like_diagnosis_or_dose

logger = logging.getLogger("agrisaathi.ai.orchestrator")

TOOL_STATUS_LABELS: dict[str, tuple[str, str]] = {
    "get_farm_profile": ("खेत की जानकारी देख रहे हैं...", "Checking your plot details..."),
    "get_current_device_location": ("फ़ोन की लाइव लोकेशन ले रहे हैं...", "Requesting live phone GPS..."),
    "get_distance_from_farm": ("खेत/स्थान से सड़क की दूरी निकाल रहे हैं...", "Calculating road distance..."),
    "open_google_maps": ("Google Maps रास्ता तैयार कर रहे हैं...", "Preparing Google Maps directions..."),
    "search_latest_news": ("ताज़ा खबरें खोज रहे हैं...", "Searching latest news..."),
    "list_plots": ("आपके सभी खेत देख रहे हैं...", "Loading your plots..."),
    "get_market_prices": ("मंडी भाव देख रहे हैं...", "Checking mandi prices..."),
    "compare_markets": ("मंडियों की तुलना कर रहे हैं...", "Comparing markets..."),
    "get_weather": ("मौसम की जांच कर रहे हैं...", "Checking weather forecast..."),
    "calculate_sell_or_store": ("कमाई का हिसाब लगा रहे हैं...", "Calculating net take-home..."),
    "get_advice_card": ("निर्णय कार्ड तैयार कर रहे हैं...", "Preparing decision card..."),
    "get_past_decisions": ("पिछले फैसले देख रहे हैं...", "Checking past decisions..."),
    "list_constraints": ("सक्रिय परिस्थितियां देख रहे हैं...", "Checking your active constraints..."),
    "list_reminders": ("रिमाइंडर देख रहे हैं...", "Checking reminders..."),
    "get_procurement_info": ("MSP खरीद जानकारी देख रहे हैं...", "Checking MSP procurement window..."),
    "match_schemes": ("सरकारी योजनाएं देख रहे हैं...", "Checking eligible schemes..."),
    "search_knowledge": ("सरकारी सलाह खोज रहे हैं...", "Searching official advisories..."),
    "record_constraint": ("पुष्टि कार्ड तैयार कर रहे हैं...", "Preparing confirmation card..."),
    "set_reminder": ("रिमाइंडर पुष्टि तैयार कर रहे हैं...", "Preparing reminder confirmation..."),
    "update_plot": ("अपडेट पुष्टि तैयार कर रहे हैं...", "Preparing update confirmation..."),
}


def _smart_suggestions(*, language: str, crop: str | None, district: str | None, used_tools: set[str]) -> list[str]:
    place_hi = district or "उत्तर प्रदेश"
    place_en = district or "Uttar Pradesh"
    if language == "hi":
        crop_hi = {"potato": "आलू", "wheat": "गेहूँ", "paddy": "धान"}.get(crop or "", "फसल")
        if "get_market_prices" in used_tools or "compare_markets" in used_tools:
            return [f"{crop_hi} अभी बेचूँ या रखूँ?", "अगर ₹25,000 तुरंत चाहिए तो?", "मौसम कैसा रहेगा?"]
        if "get_weather" in used_tools:
            return ["क्या आज छिड़काव कर सकते हैं?", f"{crop_hi} का मंडी भाव क्या है?", "आज का निर्णय कार्ड दिखाएं"]
        if "calculate_sell_or_store" in used_tools:
            return ["मेरा न्यूनतम भाव बदलकर जांचें", "कौन सी सरकारी योजना मिलेगी?", "कल याद दिला दें"]
        return [f"आज {crop_hi} बेचूँ या रखूँ?", f"{place_hi} में मंडी भाव क्या हैं?", "मौसम और सिंचाई सलाह दें"]

    crop_en = {"potato": "potato", "wheat": "wheat", "paddy": "paddy"}.get(crop or "", "crop")
    if "get_market_prices" in used_tools or "compare_markets" in used_tools:
        return [f"Should I sell or store {crop_en}?", "What if I need Rs 25,000 now?", "How is the weather?"]
    if "get_weather" in used_tools:
        return ["Is spraying safe today?", f"Check {crop_en} mandi prices", "Show today's advice card"]
    if "calculate_sell_or_store" in used_tools:
        return ["Re-run with a different minimum price", "Which schemes apply to me?", "Remind me tomorrow"]
    return [f"Sell or store my {crop_en}?", f"Mandi prices in {place_en}", "Weather & irrigation check"]


async def _yield_word_chunks(text: str, delay_s: float = 0.015) -> AsyncIterator[str]:
    """Emit a precomputed short reply one word at a time."""
    if not text:
        return
    words = text.split(" ")
    for i, word in enumerate(words):
        chunk = word if i == len(words) - 1 else word + " "
        yield chunk


def _take_complete_words(buffer: str, *, flush: bool = False) -> tuple[list[str], str]:
    matches = list(re.finditer(r"\S+\s*", buffer))
    if not matches:
        return ([buffer] if flush and buffer else []), ""

    complete_count = len(matches) if flush or buffer[-1].isspace() else len(matches) - 1
    chunks: list[str] = []
    consumed = 0
    for match in matches[:complete_count]:
        chunks.append(buffer[consumed : match.end()])
        consumed = match.end()
    return chunks, buffer[consumed:]


def _provider_error_message(exc: Exception | None, language: str) -> str:
    code = getattr(exc, "code", None) if exc is not None else None
    if not isinstance(code, int):
        code = getattr(exc, "status_code", None) if exc is not None else None
    if not isinstance(code, int):
        code = None

    if language == "hi":
        if exc is None:
            return "Gemini चालू नहीं है। backend/.env में GEMINI_API_KEY सेट करके backend को रीस्टार्ट करें।"
        if code == 429:
            return "Gemini API quota/rate limit पूरी हो गई है। Google AI Studio में quota/billing देखें या सीमा रीसेट होने के बाद फिर कोशिश करें।"
        if code in (401, 403):
            return "Gemini ने API access अस्वीकार किया। Google AI Studio में key, project और billing की जांच करें।"
        if code in (400, 404):
            return "Gemini model या request उपलब्ध नहीं है। backend/.env में GEMINI_MODEL और Google AI Studio की model access जांचें।"
        return "Gemini से जवाब नहीं मिल सका। backend logs में provider status देखें और फिर कोशिश करें।"

    if exc is None:
        return "Gemini is not enabled. Set GEMINI_API_KEY in backend/.env and restart the backend."
    if code == 429:
        return "Gemini's API quota/rate limit is reached. Check quota/billing in Google AI Studio or retry after it resets."
    if code in (401, 403):
        return "Gemini rejected API access. Check the key, project, and billing in Google AI Studio."
    if code in (400, 404):
        return "The Gemini model or request is unavailable. Check GEMINI_MODEL and model access in Google AI Studio."
    return "Gemini could not complete the reply. Check the provider status in backend logs and try again."


class ChatOrchestrator:
    def __init__(
        self,
        *,
        llm: LLMProvider | None,
        settings: Settings,
        plot_repo: PlotRepository | None = None,
        chat_repo: ChatRepository | None = None,
        decision_svc: DecisionService | None = None,
        pool: AsyncConnectionPool | None = None,
    ) -> None:
        self.llm = llm
        self.settings = settings
        self.plot_repo = plot_repo
        self.chat_repo = chat_repo
        self.decision_svc = decision_svc
        self.pool = pool

    async def _save_chat_message(
        self,
        *,
        farmer_id: UUID,
        plot_id: UUID | None,
        role: str,
        content: str,
        safety_flag: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        if self.pool is not None:
            async with self.pool.connection() as conn:
                repo = ChatRepository(conn)
                await repo.insert_message(
                    farmer_id=farmer_id,
                    plot_id=plot_id,
                    role=role,
                    content=content,
                    safety_flag=safety_flag,
                    metadata=metadata,
                )
                await conn.commit()
            return
        if self.chat_repo is not None:
            await self.chat_repo.insert_message(
                farmer_id=farmer_id,
                plot_id=plot_id,
                role=role,
                content=content,
                safety_flag=safety_flag,
                metadata=metadata,
            )

    async def _build_context(
        self, *, farmer: dict[str, Any], language: str, message: str, plot_id: UUID | None
    ) -> tuple[str, dict[str, Any] | None, list[Any]]:
        if self.pool is not None:
            async with self.pool.connection() as conn:
                return await self._build_context_with_repos(
                    farmer=farmer,
                    language=language,
                    message=message,
                    plot_id=plot_id,
                    plot_repo=PlotRepository(conn),
                    chat_repo=ChatRepository(conn),
                )
        assert self.plot_repo is not None and self.chat_repo is not None
        return await self._build_context_with_repos(
            farmer=farmer,
            language=language,
            message=message,
            plot_id=plot_id,
            plot_repo=self.plot_repo,
            chat_repo=self.chat_repo,
        )

    async def _build_context_with_repos(
        self,
        *,
        farmer: dict[str, Any],
        language: str,
        message: str,
        plot_id: UUID | None,
        plot_repo: PlotRepository,
        chat_repo: ChatRepository,
    ) -> tuple[str, dict[str, Any] | None, list[Any]]:
        farmer_id = farmer["id"]
        plot = (
            await plot_repo.get_plot(farmer_id, plot_id)
            if plot_id
            else await plot_repo.get_selected_plot(farmer_id)
        )
        area_str = f"area={plot['area_ha']} ha" if plot and plot.get("area_ha") is not None else "area unknown"
        location_str = (
            f"lat={plot['lat']}, lon={plot['lon']} "
            f"(location_accuracy={plot.get('location_accuracy', 'approximate')})"
            if plot
            else "location unknown"
        )
        plot_summary = (
            f"{plot['name']} ({plot['crop']}, {plot['district']}, {area_str}, {location_str}, "
            f"harvested={plot['is_harvested']})"
            if plot
            else "No plot selected yet"
        )
        system_prompt = build_system_prompt(
            language=language,
            farmer_name=farmer["name"],
            selected_plot_summary=plot_summary,
        )
        if looks_like_diagnosis_or_dose(message):
            system_prompt += (
                "\nNote: The user may be asking for a diagnosis or chemical dose. "
                "Do NOT invent any diagnosis or dose. Call `search_knowledge` first; "
                "if no exact official dose passage exists, refer to KVK or KCC 1800-180-1551."
            )

        # Include up to 6 prior turns plus the current message.
        history_contents: list[Any] = []
        if self.llm is not None and hasattr(chat_repo, "list_recent") and hasattr(self.llm, "make_model_content"):
            recent = await chat_repo.list_recent(farmer_id, limit=13)
            prior = recent[:-1] if recent else []
            turns: list[tuple[dict[str, Any], dict[str, Any]]] = []
            pending_user: dict[str, Any] | None = None
            for msg in prior:
                if msg.get("role") == "user":
                    pending_user = msg
                elif msg.get("role") == "assistant" and pending_user is not None:
                    turns.append((pending_user, msg))
                    pending_user = None
            for user_msg, assistant_msg in turns[-6:]:
                user_text = (user_msg.get("content") or "").strip()
                assistant_text = (assistant_msg.get("content") or "").strip()
                if user_text and assistant_text:
                    history_contents.append(self.llm.make_user_content(user_text))
                    history_contents.append(self.llm.make_model_content(assistant_text))

        if self.llm is not None:
            history_contents.append(self.llm.make_user_content(message))

        return system_prompt, plot, history_contents

    async def handle_message(
        self,
        *,
        farmer: dict[str, Any],
        message: str,
        language: str,
        plot_id: UUID | None,
        dispatcher: ToolDispatcher,
    ) -> dict[str, Any]:
        """Non-streaming wrapper returning the complete final response dict."""
        final_text = ""
        meta: dict[str, Any] = {}
        card: dict[str, Any] | None = None
        pending_actions: list[dict[str, Any]] = []
        error_message: str | None = None

        async for event in self.stream_message(
            farmer=farmer,
            message=message,
            language=language,
            plot_id=plot_id,
            dispatcher=dispatcher,
            word_delay_s=0.0,
            persist_user_message=False,
        ):
            etype = event["type"]
            if etype == "token":
                final_text += event["text"]
            elif etype == "card":
                card = event["card"]
            elif etype == "pending_action":
                pending_actions = event["actions"]
            elif etype == "meta":
                meta = event
            elif etype == "error":
                error_message = event["message"]

        return {
            "reply": final_text,
            "error": error_message,
            "language": language,
            "safety_flag": meta.get("safety_flag"),
            "card": card,
            "pending_actions": pending_actions,
            "quick_replies": meta.get("quick_replies", []),
            "navigate_to": meta.get("navigate_to"),
            "external_action": meta.get("external_action"),
            "request_location": bool(meta.get("request_location", False)),
            "sources": meta.get("sources", []),
            "used_fallback": bool(meta.get("used_fallback", False)),
        }

    async def stream_message(
        self,
        *,
        farmer: dict[str, Any],
        message: str,
        language: str,
        plot_id: UUID | None,
        dispatcher: ToolDispatcher,
        word_delay_s: float = 0.0,
        persist_user_message: bool = True,
    ) -> AsyncIterator[dict[str, Any]]:
        """Yield status, streamed tokens, tool results, metadata, and stream errors."""
        farmer_id = farmer["id"]
        stream_start = time.perf_counter()
        first_word_logged = False
        if persist_user_message:
            await self._save_chat_message(
                farmer_id=farmer_id, plot_id=plot_id, role="user", content=message
            )

        # 1. Deterministic server-side safety check BEFORE calling LLM
        safety = check_user_message_safety(message)
        if safety.block_llm:
            reply = safety.reply_hi if language == "hi" else safety.reply_en
            await self._save_chat_message(
                farmer_id=farmer_id,
                plot_id=plot_id,
                role="assistant",
                content=reply,
                safety_flag=safety.flag,
            )
            async for chunk in _yield_word_chunks(reply, delay_s=word_delay_s):
                yield {"type": "token", "text": chunk}
            yield {
                "type": "meta",
                "safety_flag": safety.flag,
                "quick_replies": [],
                "navigate_to": None,
                "external_action": None,
                "request_location": False,
                "sources": [],
                "used_fallback": False,
            }
            yield {"type": "done"}
            return

        # 2. Do not disguise provider outages as a fresh decision card.
        if self.llm is None:
            yield {"type": "error", "message": _provider_error_message(None, language)}
            yield {"type": "done"}
            return

        system_prompt, plot, contents = await self._build_context(
            farmer=farmer, language=language, message=message, plot_id=plot_id
        )
        used_tools: set[str] = set()
        final_text = ""
        streamed_parts: list[str] = []
        stream_buffer = ""

        try:
            # 3. Stream each model turn so final replies are generated directly into the chat.
            for _ in range(self.settings.ai_max_tool_rounds):
                llm_res = None
                async for stream_event in self.llm.stream_generate_with_tools(
                    system_prompt=system_prompt,
                    contents=contents,
                    tool_declarations=TOOL_DECLARATIONS,
                ):
                    if stream_event.text:
                        streamed_parts.append(stream_event.text)
                        stream_buffer += stream_event.text
                        chunks, stream_buffer = _take_complete_words(stream_buffer)
                        for chunk in chunks:
                            if not first_word_logged:
                                first_word_logged = True
                                logger.info(
                                    "chat_first_word ttfw_ms=%d",
                                    int((time.perf_counter() - stream_start) * 1000),
                                )
                            yield {"type": "token", "text": chunk}
                    if stream_event.result is not None:
                        llm_res = stream_event.result

                if llm_res is None:
                    raise RuntimeError("Gemini stream ended without a model result.")
                if llm_res.raw_content is not None:
                    contents.append(llm_res.raw_content)

                if not llm_res.tool_calls:
                    final_text = "".join(streamed_parts).strip() or llm_res.text
                    break

                tool_responses: list[tuple[str, dict[str, Any]]] = []
                for tc in llm_res.tool_calls:
                    used_tools.add(tc.name)
                    hi_lbl, en_lbl = TOOL_STATUS_LABELS.get(
                        tc.name, ("जानकारी देख रहे हैं...", "Checking farm data...")
                    )
                    yield {"type": "status", "text": hi_lbl if language == "hi" else en_lbl}
                    res = await dispatcher.execute(tc.name, tc.args)
                    tool_responses.append((tc.name, res))
                contents.append(self.llm.make_tool_response_content(tool_responses))

            if not final_text and streamed_parts:
                final_text = "".join(streamed_parts).strip()
            if not final_text:
                final_text = (
                    "माफ़ कीजिए, मुझे इस बार जवाब नहीं मिला। कृपया सवाल दोबारा पूछें।"
                    if language == "hi"
                    else "Sorry, I couldn't generate a reply this time. Please ask again."
                )
                async for chunk in _yield_word_chunks(final_text, delay_s=word_delay_s):
                    yield {"type": "token", "text": chunk}

        except asyncio.CancelledError:
            if streamed_parts:
                partial_text = "".join(streamed_parts).strip()
                if partial_text:
                    await asyncio.shield(
                        self._save_chat_message(
                            farmer_id=farmer_id,
                            plot_id=plot_id,
                            role="assistant",
                            content=partial_text,
                            metadata={"sources": dispatcher.sources, "partial": True},
                        )
                    )
            raise

        except Exception as exc:
            status_code = getattr(exc, "code", None)
            if not isinstance(status_code, int):
                status_code = getattr(exc, "status_code", None)
            if not isinstance(status_code, int):
                status_code = None
            logger.warning(
                "Gemini streaming failed (%s, status=%s)",
                type(exc).__name__,
                status_code,
            )
            if streamed_parts:
                final_text = "".join(streamed_parts).strip()
                if final_text:
                    await self._save_chat_message(
                        farmer_id=farmer_id,
                        plot_id=plot_id,
                        role="assistant",
                        content=final_text,
                        metadata={"sources": dispatcher.sources, "partial": True},
                    )
                yield {
                    "type": "error",
                    "message": _provider_error_message(exc, language),
                }
                yield {"type": "done"}
                return
            yield {"type": "error", "message": _provider_error_message(exc, language)}
            yield {"type": "done"}
            return

        chunks, _ = _take_complete_words(stream_buffer, flush=True)
        for chunk in chunks:
            yield {"type": "token", "text": chunk}

        await self._save_chat_message(
            farmer_id=farmer_id,
            plot_id=plot_id,
            role="assistant",
            content=final_text,
            metadata={"sources": dispatcher.sources},
        )

        if dispatcher.generated_card:
            yield {"type": "card", "card": dispatcher.generated_card}
        if dispatcher.pending_actions:
            yield {"type": "pending_action", "actions": dispatcher.pending_actions}

        yield {
            "type": "meta",
            "safety_flag": None,
            "quick_replies": _smart_suggestions(
                language=language,
                crop=plot.get("crop") if plot else None,
                district=plot.get("district") if plot else None,
                used_tools=used_tools,
            ),
            "navigate_to": dispatcher.navigate_to,
            "external_action": getattr(dispatcher, "external_action", None),
            "request_location": bool(getattr(dispatcher, "request_location", False)),
            "sources": dispatcher.sources,
            "used_fallback": False,
        }
        yield {"type": "done"}
