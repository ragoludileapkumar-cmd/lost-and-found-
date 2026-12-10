import re
from typing import Any

from app.agents.base import AgentContext, BaseAgent
from app.gemini_client import GeminiService
from app.models import VerificationQuestion


def _extract_secret_tokens(private_details: str) -> list[str]:
    tokens = re.findall(r"[a-zA-Z0-9]{3,}", private_details.lower())
    stop = {"the", "and", "with", "has", "have", "inside", "there", "this", "that", "from", "near"}
    seen: list[str] = []
    for t in tokens:
        if t not in stop and t not in seen:
            seen.append(t)
    return seen


def generate_questions_without_leaking(
    found_title: str,
    category: str,
    private_details: str,
    attributes: dict[str, Any] | None = None,
) -> list[VerificationQuestion]:
    """
    Generate ownership verification questions from private finder details & attributes
    WITHOUT revealing the secret answer in the question prompt.
    """
    attrs = attributes or {}
    secret_tokens = _extract_secret_tokens(private_details)

    questions = [
        VerificationQuestion(
            id="q1",
            prompt=(
                f"Describe any unique internal contents, engraving, sticker, wallpaper, "
                f"or hidden mark on your {category.replace('_', ' ')} ({found_title}) that only the owner would know."
            ),
            expected_keywords=secret_tokens[:6],
        ),
        VerificationQuestion(
            id="q2",
            prompt=(
                "What specific accessory, case, tag, or serial/last-4 identifier is associated with this item?"
            ),
            expected_keywords=secret_tokens[2:8] or secret_tokens[:4],
        ),
    ]
    if attrs.get("color") and attrs.get("color") not in ("unspecified", "unknown"):
        questions.append(
            VerificationQuestion(
                id="q3",
                prompt="Confirm the exact primary color/material and any wear or damage marks on the item.",
                expected_keywords=[str(attrs.get("color", "")).lower(), str(attrs.get("material", "")).lower()],
            )
        )
    return questions


def evaluate_ownership_answers(
    answers: list[str],
    private_details: str,
    questions: list[dict[str, Any]],
) -> float:
    """Compare claimant answers against private finder details & expected keywords."""
    answer_text = " ".join(answers).lower()
    answer_tokens = set(re.findall(r"[a-z0-9]{3,}", answer_text))
    secret_tokens = set(_extract_secret_tokens(private_details))
    for q in questions:
        for kw in q.get("expected_keywords") or []:
            if kw and kw not in ("unspecified", "unknown"):
                secret_tokens.add(kw.lower())

    if not secret_tokens:
        return 0.5 if len(answer_tokens) >= 3 else 0.0

    matched = secret_tokens & answer_tokens
    # Partial credit: matching >= 40% of key secret tokens yields high score
    raw_ratio = len(matched) / len(secret_tokens)
    score = min(1.0, raw_ratio * 1.8)
    return round(score, 3)


class VerificationAgent(BaseAgent):
    name = "verification"

    def __init__(self, gemini: GeminiService | None = None) -> None:
        self.gemini = gemini or GeminiService()

    def generate_questions(
        self,
        ctx: AgentContext,
        found_title: str,
        category: str,
        private_details: str,
        attributes: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        qs = generate_questions_without_leaking(
            found_title=found_title,
            category=category,
            private_details=private_details,
            attributes=attributes,
        )
        return {
            "questions": [q.model_dump() for q in qs],
            "model_or_mode": "demo-verification-qg" if self.gemini.is_demo else self.gemini.settings.gemini_model,
            "is_demo": self.gemini.is_demo,
        }

    def evaluate_answers(
        self,
        ctx: AgentContext,
        answers: list[str],
        private_details: str,
        questions: list[dict[str, Any]],
        current_attempts: int,
        max_attempts: int,
    ) -> dict[str, Any]:
        sim = evaluate_ownership_answers(answers, private_details, questions)
        next_attempts = current_attempts + 1
        if sim >= 0.60:
            new_status = "under_review"
        elif next_attempts >= max_attempts:
            new_status = "locked"
        else:
            new_status = "submitted"

        return {
            "similarity_score": sim,
            "attempt_count": next_attempts,
            "status": new_status,
            "locked": new_status == "locked",
            "model_or_mode": "demo-verification-eval" if self.gemini.is_demo else self.gemini.settings.gemini_model,
            "is_demo": self.gemini.is_demo,
        }
