import re
from typing import Any

from app.agents.base import AgentContext, BaseAgent
from app.agents.vision import KNOWN_BRANDS, KNOWN_COLORS, KNOWN_MATERIALS
from app.gemini_client import GeminiService
from app.models import DescriptionAttributes

STOPWORDS = {
    "the", "a", "an", "in", "on", "at", "near", "with", "and", "or", "my", "i",
    "lost", "found", "is", "was", "it", "this", "that", "of", "for", "to", "from",
}


def _demo_parse_description(title: str, description: str) -> DescriptionAttributes:
    combined = f"{title} {description}".strip()
    lower = combined.lower()
    tokens = re.findall(r"[a-z0-9-]+", lower)
    keywords = []
    for tok in tokens:
        if len(tok) >= 3 and tok not in STOPWORDS and tok not in keywords:
            keywords.append(tok)

    color = next((c for c in KNOWN_COLORS if c in lower), "unspecified")
    material = next((m for m in KNOWN_MATERIALS if m in lower), "unspecified")
    identifiers = re.findall(r"\b[A-Z0-9]{4,12}\b", combined)
    for b in KNOWN_BRANDS:
        if b in lower and b not in identifiers:
            identifiers.append(b)

    normalized = " ".join(title.strip().split()).title()
    return DescriptionAttributes(
        normalized_title=normalized,
        keywords=keywords[:15],
        color=color,
        material=material,
        identifiers=identifiers[:8],
    )


class DescriptionAgent(BaseAgent):
    name = "description"

    def __init__(self, gemini: GeminiService | None = None) -> None:
        self.gemini = gemini or GeminiService()

    def run(self, ctx: AgentContext, title: str, description: str) -> dict[str, Any]:
        if not self.gemini.is_demo:
            prompt = (
                "Extract structured attributes from this lost/found item report. "
                f"Title: {title}\nDescription: {description}\n"
                "Return normalized_title, keywords, color, material, and identifiers (brands/serials/stickers)."
            )
            parsed, model_name, is_demo = self.gemini.generate_structured_text(
                prompt=prompt,
                schema=DescriptionAttributes,
            )
            embed_text = f"{parsed.normalized_title} {' '.join(parsed.keywords)} {description}"
            embedding, _, _ = self.gemini.embed_text(embed_text)
            return {
                "attributes": parsed.model_dump(),
                "embedding": embedding,
                "model_or_mode": model_name,
                "is_demo": is_demo,
            }

        parsed = _demo_parse_description(title, description)
        embed_text = f"{parsed.normalized_title} {' '.join(parsed.keywords)} {description}"
        embedding, _, _ = self.gemini.embed_text(embed_text)
        return {
            "attributes": parsed.model_dump(),
            "embedding": embedding,
            "model_or_mode": "demo-nlp-deterministic",
            "is_demo": True,
        }
