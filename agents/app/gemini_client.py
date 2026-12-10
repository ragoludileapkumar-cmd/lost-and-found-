import hashlib
import json
import math
import re
from typing import TypeVar

from pydantic import BaseModel

from app.config import get_settings

T = TypeVar("T", bound=BaseModel)

EMBEDDING_DIM = 768


def deterministic_demo_embedding(text: str, dim: int = EMBEDDING_DIM) -> list[float]:
    """
    Generate a deterministic, normalized 768-d vector from text tokens and character trigrams.
    No heavy local ML weights required; overlapping words produce high cosine similarity.
    """
    vec = [0.0] * dim
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    tokens = [t for t in cleaned.split() if len(t) >= 2]
    if not tokens:
        tokens = ["empty"]

    features: list[tuple[str, float]] = []
    for tok in tokens:
        features.append((f"w:{tok}", 2.0))
        if len(tok) >= 3:
            for i in range(len(tok) - 2):
                features.append((f"g:{tok[i:i+3]}", 0.5))

    for feat, weight in features:
        digest = hashlib.sha256(feat.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign * weight

    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        vec[0] = 1.0
        return vec
    return [round(v / norm, 6) for v in vec]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return max(0.0, min(1.0, (dot / (na * nb) + 1.0) / 2.0 if dot < 0 else dot / (na * nb)))


class GeminiService:
    """Wrapper around google-genai SDK with automatic Demo Mode fallback."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._client = None

    @property
    def is_demo(self) -> bool:
        return self.settings.is_demo_mode

    def _get_client(self):
        if self._client is None:
            from google import genai

            self._client = genai.Client(api_key=self.settings.gemini_api_key)
        return self._client

    def generate_structured_text(self, prompt: str, schema: type[T]) -> tuple[T, str, bool]:
        """Generate structured JSON validated against a Pydantic schema."""
        if self.is_demo:
            raise RuntimeError("generate_structured_text called in Demo Mode")
        client = self._get_client()
        response = client.models.generate_content(
            model=self.settings.gemini_model,
            contents=prompt,
            config={
                "response_mime_type": "application/json",
                "response_schema": schema,
            },
        )
        raw = response.text or "{}"
        parsed = schema.model_validate_json(raw)
        return parsed, self.settings.gemini_model, False

    def generate_structured_vision(
        self, prompt: str, image_bytes: bytes, mime_type: str, schema: type[T]
    ) -> tuple[T, str, bool]:
        """Run Gemini multimodal vision/OCR returning validated Pydantic JSON."""
        if self.is_demo:
            raise RuntimeError("generate_structured_vision called in Demo Mode")
        from google.genai import types

        client = self._get_client()
        part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
        response = client.models.generate_content(
            model=self.settings.gemini_model,
            contents=[prompt, part],
            config={
                "response_mime_type": "application/json",
                "response_schema": schema,
            },
        )
        raw = response.text or "{}"
        parsed = schema.model_validate(json.loads(raw))
        return parsed, self.settings.gemini_model, False

    def embed_text(self, text: str) -> tuple[list[float], str, bool]:
        """Compute 768-d embedding via Gemini or deterministic Demo Mode."""
        if self.is_demo:
            return deterministic_demo_embedding(text), "demo-hash-768", True
        client = self._get_client()
        result = client.models.embed_content(
            model=self.settings.gemini_embedding_model,
            contents=text,
            config={"output_dimensionality": EMBEDDING_DIM},
        )
        values = list(result.embeddings[0].values)
        if len(values) != EMBEDDING_DIM:
            values = (values + [0.0] * EMBEDDING_DIM)[:EMBEDDING_DIM]
        return values, self.settings.gemini_embedding_model, False
