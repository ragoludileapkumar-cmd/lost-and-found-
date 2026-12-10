from pathlib import Path
from typing import Any

from app.agents.base import AgentContext, BaseAgent
from app.gemini_client import GeminiService
from app.models import IdCardOcrResult


def _token_overlap(a: str, b: str) -> float:
    sa = {t for t in a.lower().split() if t}
    sb = {t for t in b.lower().split() if t}
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / max(len(sa), len(sb))


def _demo_ocr_from_hint(
    storage_path: str,
    profile: dict[str, Any],
    filename_hint: str = "",
) -> IdCardOcrResult:
    hint = f"{Path(storage_path).stem} {filename_hint}".lower()
    expected_id = str(profile.get("institutional_id_number") or "")
    expected_name = str(profile.get("full_name") or "")
    # Deterministic demo OCR: if hint contains 'mismatch', simulate low-confidence mismatch;
    # otherwise extract profile-aligned fields with demo confidence.
    if "mismatch" in hint:
        return IdCardOcrResult(
            full_name="Unmatched Card Holder",
            institutional_id_number="INVALID-000",
            member_type=str(profile.get("member_type", "student")),
            institution_name="Unknown",
            confidence=0.35,
        )
    return IdCardOcrResult(
        full_name=expected_name,
        institutional_id_number=expected_id,
        member_type=str(profile.get("member_type", "student")),
        institution_name="Verified Institution Card (Demo OCR)",
        confidence=0.92,
    )


class IdentityAgent(BaseAgent):
    name = "identity"

    def __init__(self, gemini: GeminiService | None = None) -> None:
        self.gemini = gemini or GeminiService()

    def run(
        self,
        ctx: AgentContext,
        storage_path: str,
        profile: dict[str, Any],
        memberships: list[dict[str, Any]],
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
        filename_hint: str = "",
    ) -> dict[str, Any]:
        if not self.gemini.is_demo and image_bytes:
            prompt = (
                "Extract institutional ID card fields: full_name, institutional_id_number, "
                "member_type (student/faculty/staff), institution_name, and confidence (0..1). Return JSON."
            )
            ocr, model_name, is_demo = self.gemini.generate_structured_vision(
                prompt=prompt,
                image_bytes=image_bytes,
                mime_type=mime_type,
                schema=IdCardOcrResult,
            )
        else:
            ocr = _demo_ocr_from_hint(storage_path, profile, filename_hint=filename_hint)
            model_name = "demo-id-ocr"
            is_demo = True

        best_score = 0.0
        matched_membership_id: str | None = None
        for m in memberships:
            id_match = (
                1.0
                if (m.get("institutional_id_number") or "").strip().lower()
                == (ocr.institutional_id_number or "").strip().lower()
                and ocr.institutional_id_number
                else 0.0
            )
            name_sim = _token_overlap(m.get("full_name", ""), ocr.full_name)
            type_match = 1.0 if m.get("member_type") == ocr.member_type else 0.5
            score = round(0.55 * id_match + 0.35 * name_sim + 0.10 * type_match, 3)
            if score > best_score:
                best_score = score
                matched_membership_id = str(m["id"])

        return {
            "ocr_extracted": ocr.model_dump(),
            "match_score": best_score,
            "matched_membership_id": matched_membership_id,
            "model_or_mode": model_name,
            "is_demo": is_demo,
        }
