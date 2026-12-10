from pathlib import Path
from typing import Any

from app.agents.base import AgentContext, BaseAgent
from app.gemini_client import GeminiService
from app.models import VisionAttributes

KNOWN_COLORS = [
    "black", "blue", "navy", "red", "silver", "grey", "gray", "white",
    "green", "brown", "gold", "yellow", "orange", "purple", "pink",
]
KNOWN_MATERIALS = [
    "leather", "metal", "aluminum", "plastic", "fabric", "canvas", "glass",
    "silicone", "steel", "denim", "nylon", "wood",
]
KNOWN_BRANDS = [
    "apple", "samsung", "dell", "hp", "lenovo", "asus", "sony", "jbl",
    "bose", "boat", "oneplus", "xiaomi", "casio", "titan", "wildcraft",
    "americantourister", "skybags", "nike", "adidas", "logitech", "hydroflask",
]


def _demo_extract_from_hints(photo_paths: list[str], title_hint: str = "") -> VisionAttributes:
    text = " ".join([Path(p).stem.replace("-", " ").replace("_", " ") for p in photo_paths] + [title_hint]).lower()
    color = next((c for c in KNOWN_COLORS if c in text), "unspecified")
    material = next((m for m in KNOWN_MATERIALS if m in text), "unspecified")
    brand = next((b for b in KNOWN_BRANDS if b in text), "unbranded")
    marks: list[str] = []
    for marker in ["scratch", "sticker", "crack", "dent", "keychain", "tag", "engraving", "cover", "case"]:
        if marker in text:
            marks.append(marker)
    summary = f"Demo visual scan ({len(photo_paths)} photo(s)): {color} {material} item"
    if brand != "unbranded":
        summary += f", apparent brand {brand}"
    if marks:
        summary += f", marks: {', '.join(marks)}"
    return VisionAttributes(
        color=color,
        material=material,
        brand_or_model=brand,
        distinctive_marks=marks,
        summary=summary,
    )


class VisionAgent(BaseAgent):
    name = "vision"

    def __init__(self, gemini: GeminiService | None = None) -> None:
        self.gemini = gemini or GeminiService()

    def run(
        self,
        ctx: AgentContext,
        photo_paths: list[str] | None = None,
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
        title_hint: str = "",
    ) -> dict[str, Any]:
        paths = photo_paths or []
        if not self.gemini.is_demo and image_bytes:
            prompt = (
                "Analyze this lost/found item photo. Extract structured visual attributes: "
                "color, material, brand_or_model, distinctive_marks (list), and a concise summary. "
                "Return JSON only."
            )
            parsed, model_name, is_demo = self.gemini.generate_structured_vision(
                prompt=prompt,
                image_bytes=image_bytes,
                mime_type=mime_type,
                schema=VisionAttributes,
            )
            return {
                "attributes": parsed.model_dump(),
                "model_or_mode": model_name,
                "is_demo": is_demo,
            }

        attrs = _demo_extract_from_hints(paths, title_hint=title_hint)
        return {
            "attributes": attrs.model_dump(),
            "model_or_mode": "demo-vision-deterministic",
            "is_demo": True,
        }
