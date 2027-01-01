"""RAG chunking and retrieval service over approved pgvector knowledge chunks."""

from app.core.time import today_ist
from typing import Any

from app.ai.base import EmbeddingProvider
from app.core.config import Settings
from app.repositories.domain_repos import KnowledgeRepository
from app.services.field_rules_service import is_bulletin_stale


def chunk_text_by_words(text: str, chunk_words: int = 500, overlap_words: int = 75) -> list[str]:
    """Split text into overlapping ~500-word chunks while preserving readable word boundaries."""
    words = text.split()
    if not words:
        return []
    if len(words) <= chunk_words:
        return [" ".join(words)]

    chunks: list[str] = []
    step = max(1, chunk_words - overlap_words)
    for start in range(0, len(words), step):
        slice_words = words[start : start + chunk_words]
        if not slice_words:
            break
        chunks.append(" ".join(slice_words))
        if start + chunk_words >= len(words):
            break
    return chunks


class RagService:
    def __init__(
        self,
        knowledge_repo: KnowledgeRepository,
        embedder: EmbeddingProvider | None,
        settings: Settings,
    ) -> None:
        self.knowledge_repo = knowledge_repo
        self.embedder = embedder
        self.settings = settings

    async def search(
        self,
        *,
        query: str,
        district: str | None = None,
        crop: str | None = None,
    ) -> dict[str, Any]:
        """Return top-k approved passages above similarity threshold with freshness flags."""
        if self.embedder is None:
            return {
                "found": False,
                "reason": "Semantic search is temporarily unavailable (embedding provider not configured).",
                "passages": [],
            }

        vec = await self.embedder.embed_text(query)
        rows = await self.knowledge_repo.search_similar(
            query_embedding=vec,
            district=district or self.settings.default_district,
            crop=crop,
            top_k=self.settings.ai_rag_top_k,
        )

        today = today_ist()
        passages: list[dict[str, Any]] = []
        for row in rows:
            sim = float(row.get("similarity") or 0.0)
            if sim < self.settings.ai_rag_min_similarity:
                continue
            issue_date = row.get("issue_date")
            is_weather_bulletin = (row.get("stage") or "").lower() in {"weather", "agromet"}
            stale = (
                is_bulletin_stale(issue_date, self.settings.bulletin_stale_days, today)
                if is_weather_bulletin
                else False
            )
            passages.append(
                {
                    "title": row["title"],
                    "publisher": row["publisher"],
                    "source_url": row["source_url"],
                    "district": row.get("district"),
                    "crop": row.get("crop"),
                    "issue_date": str(issue_date) if issue_date else None,
                    "is_out_of_date": stale,
                    "similarity": round(sim, 3),
                    "excerpt": row["content"],
                }
            )

        if not passages:
            return {
                "found": False,
                "reason": "No approved official passage matched above the similarity threshold.",
                "passages": [],
            }
        return {"found": True, "passages": passages}
