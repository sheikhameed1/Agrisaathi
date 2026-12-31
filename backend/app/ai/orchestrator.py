"""Manual multi-round AI chat orchestrator with SSE streaming, multi-turn memory, & fallback."""

import asyncio
import logging
from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID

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


def _smart_suggestions(*, language: str, crop: str | None, used_tools: set[str]) -> list[str]:
    if language == "hi":
        crop_hi = {"potato": "आलू", "wheat": "गेहूँ", "paddy": "धान"}.get(crop or "", "फसल")
        if "get_market_prices" in used_tools or "compare_markets" in used_tools:
            return [f"{crop_hi} अभी बेचूँ या रखूँ?", "अगर ₹25,000 तुरंत चाहिए तो?", "मौसम कैसा रहेगा?"]
        if "get_weather" in used_tools:
            return ["क्या आज छिड़काव कर सकते हैं?", f"{crop_hi} का मंडी भाव क्या है?", "आज का निर्णय कार्ड दिखाएं"]
        if "calculate_sell_or_store" in used_tools:
            return ["मेरा न्यूनतम भाव बदलकर जांचें", "कौन सी सरकारी योजना मिलेगी?", "कल याद दिला दें"]
        return [f"आज {crop_hi} बेचूँ या रखूँ?", "कानपुर देहात में मंडी भाव क्या हैं?", "मौसम और सिंचाई सलाह दें"]

    crop_en = {"potato": "potato", "wheat": "wheat", "paddy": "paddy"}.get(crop or "", "crop")
    if "get_market_prices" in used_tools or "compare_markets" in used_tools:
        return [f"Should I sell or store {crop_en}?", "What if I need Rs 25,000 now?", "How is the weather?"]
    if "get_weather" in used_tools:
        return ["Is spraying safe today?", f"Check {crop_en} mandi prices", "Show today's advice card"]
    if "calculate_sell_or_store" in used_tools:
        return ["Re-run with a different minimum price", "Which schemes apply to me?", "Remind me tomorrow"]
    return [f"Sell or store my {crop_en}?", "Mandi prices in Kanpur Dehat", "Weather & irrigation check"]


async def _yield_word_chunks(text: str, delay_s: float = 0.015) -> AsyncIterator[str]:
    """Emit smooth word-by-word chunks when streaming pre-computed or fallback text."""
    if not text:
        return
    words = text.split(" ")
    for i, word in enumerate(words):
        chunk = word if i == len(words) - 1 else word + " "
        yield chunk
        if delay_s > 0:
            await asyncio.sleep(delay_s)


class ChatOrchestrator:
    def __init__(
        self,
        *,
        llm: LLMProvider | None,
        settings: Settings,
        plot_repo: PlotRepository,
        chat_repo: ChatRepository,
        decision_svc: DecisionService,
    ) -> None:
        self.llm = llm
        self.settings = settings
        self.plot_repo = plot_repo
        self.chat_repo = chat_repo
        self.decision_svc = decision_svc

    async def _build_context(
        self, *, farmer: dict[str, Any], language: str, message: str, plot_id: UUID | None
    ) -> tuple[str, dict[str, Any] | None, list[Any]]:
        farmer_id = farmer["id"]
        plot = (
            await self.plot_repo.get_plot(farmer_id, plot_id)
            if plot_id
            else await self.plot_repo.get_selected_plot(farmer_id)
        )
        plot_summary = (
            f"{plot['name']} ({plot['crop']}, {plot['district']}, area={plot['area_ha']} ha, harvested={plot['is_harvested']})"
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

        # Include up to 6 recent turns for natural ChatGPT-like follow-ups
        history_contents: list[Any] = []
        if self.llm is not None and hasattr(self.chat_repo, "list_recent") and hasattr(self.llm, "make_model_content"):
            try:
                recent = await self.chat_repo.list_recent(farmer_id, limit=7)
                prior = recent[:-1] if recent else []
                for msg in prior[-6:]:
                    role = msg.get("role")
                    text = (msg.get("content") or "").strip()
                    if not text:
                        continue
                    if role == "user":
                        history_contents.append(self.llm.make_user_content(text))
                    elif role == "assistant":
                        history_contents.append(self.llm.make_model_content(text))
            except Exception:
                history_contents = []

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

        async for event in self.stream_message(
            farmer=farmer,
            message=message,
            language=language,
            plot_id=plot_id,
            dispatcher=dispatcher,
            word_delay_s=0.0,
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

        return {
            "reply": final_text,
            "language": language,
            "safety_flag": meta.get("safety_flag"),
            "card": card,
            "pending_actions": pending_actions,
            "quick_replies": meta.get("quick_replies", []),
            "navigate_to": meta.get("navigate_to"),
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
        word_delay_s: float = 0.015,
    ) -> AsyncIterator[dict[str, Any]]:
        """Yield status, streamed tokens, tool results, metadata, and stream errors."""
        farmer_id = farmer["id"]
        await self.chat_repo.insert_message(
            farmer_id=farmer_id, plot_id=plot_id, role="user", content=message
        )

        # 1. Deterministic server-side safety check BEFORE calling LLM
        safety = check_user_message_safety(message)
        if safety.block_llm:
            reply = safety.reply_hi if language == "hi" else safety.reply_en
            await self.chat_repo.insert_message(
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
                "sources": [],
                "used_fallback": False,
            }
            yield {"type": "done"}
            return

        # 2. If LLM is unavailable, stream deterministic rule-based fallback
        if self.llm is None:
            fb = await self._build_fallback(farmer_id, plot_id, language, "AI service not configured.")
            async for chunk in _yield_word_chunks(fb["reply"], delay_s=word_delay_s):
                yield {"type": "token", "text": chunk}
            if fb["card"]:
                yield {"type": "card", "card": fb["card"]}
            yield {
                "type": "meta",
                "safety_flag": None,
                "quick_replies": fb["quick_replies"],
                "navigate_to": None,
                "sources": fb["sources"],
                "used_fallback": True,
            }
            yield {"type": "done"}
            return

        system_prompt, plot, contents = await self._build_context(
            farmer=farmer, language=language, message=message, plot_id=plot_id
        )
        used_tools: set[str] = set()
        final_text = ""
        streamed_parts: list[str] = []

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
                        yield {"type": "token", "text": stream_event.text}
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
                    "मैंने जानकारी जांच ली है। कृपया नीचे दिया गया कार्ड देखें।"
                    if language == "hi"
                    else "I checked your farm data. Please review the card below."
                )
                async for chunk in _yield_word_chunks(final_text, delay_s=word_delay_s):
                    yield {"type": "token", "text": chunk}

        except Exception as exc:
            logger.warning("Gemini streaming failed: %s", exc)
            if streamed_parts:
                final_text = "".join(streamed_parts).strip()
                if final_text:
                    await self.chat_repo.insert_message(
                        farmer_id=farmer_id,
                        plot_id=plot_id,
                        role="assistant",
                        content=final_text,
                        metadata={"sources": dispatcher.sources, "partial": True},
                    )
                yield {
                    "type": "error",
                    "message": (
                        "जवाब बीच में रुक गया। कृपया फिर कोशिश करें।"
                        if language == "hi"
                        else "The reply was interrupted. Please try again."
                    ),
                }
                yield {"type": "done"}
                return
            fb = await self._build_fallback(farmer_id, plot_id, language, str(exc))
            async for chunk in _yield_word_chunks(fb["reply"], delay_s=word_delay_s):
                yield {"type": "token", "text": chunk}
            if fb["card"]:
                yield {"type": "card", "card": fb["card"]}
            yield {
                "type": "meta",
                "safety_flag": None,
                "quick_replies": fb["quick_replies"],
                "navigate_to": None,
                "sources": fb["sources"],
                "used_fallback": True,
            }
            yield {"type": "done"}
            return

        await self.chat_repo.insert_message(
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
                used_tools=used_tools,
            ),
            "navigate_to": dispatcher.navigate_to,
            "sources": dispatcher.sources,
            "used_fallback": False,
        }
        yield {"type": "done"}

    async def _build_fallback(
        self, farmer_id: UUID, plot_id: UUID | None, language: str, reason: str
    ) -> dict[str, Any]:
        logger.info("Serving deterministic fallback card (%s)", reason)
        card = None
        try:
            card = await self.decision_svc.generate_card(farmer_id, plot_id)
        except Exception:
            card = None

        reply = (
            "AI चैट से अभी जवाब नहीं मिल रहा है। मैंने नियम-आधारित सलाह तैयार की है; कृपया कुछ देर बाद फिर कोशिश करें।"
            if language == "hi"
            else "The AI reply is temporarily unavailable. I prepared rule-based advice; please try again shortly."
        )
        await self.chat_repo.insert_message(
            farmer_id=farmer_id,
            plot_id=plot_id,
            role="assistant",
            content=reply,
            metadata={"fallback": True},
        )
        return {
            "reply": reply,
            "card": card,
            "quick_replies": (
                ["मंडी भाव", "मौसम", "मेरा खेत"] if language == "hi" else ["Markets", "Weather", "My Farm"]
            ),
            "sources": card.get("sources", []) if card else [],
        }
