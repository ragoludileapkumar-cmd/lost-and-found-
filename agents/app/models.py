from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class VisionAttributes(BaseModel):
    color: str = "unknown"
    material: str = "unknown"
    brand_or_model: str = "unknown"
    distinctive_marks: list[str] = Field(default_factory=list)
    summary: str = ""


class DescriptionAttributes(BaseModel):
    normalized_title: str
    keywords: list[str] = Field(default_factory=list)
    color: str = "unknown"
    material: str = "unknown"
    identifiers: list[str] = Field(default_factory=list)


class IdCardOcrResult(BaseModel):
    full_name: str = ""
    institutional_id_number: str = ""
    member_type: str = "student"
    institution_name: str = ""
    confidence: float = 0.0


class ScoreBreakdown(BaseModel):
    vec: float = 0.0
    attr: float = 0.0
    cat: float = 0.0
    loc: float = 0.0
    time: float = 0.0
    weights: dict[str, float] = Field(default_factory=dict)


class VerificationQuestion(BaseModel):
    id: str
    prompt: str
    expected_keywords: list[str] = Field(default_factory=list)


class AuthenticatedUser(BaseModel):
    id: str
    email: str
    full_name: str
    institution_id: str | None = None
    institutional_id_number: str | None = None
    member_type: str = "student"
    role: Literal["member", "staff", "security", "admin"] = "member"
    is_super_admin: bool = False
    verification_status: Literal["unverified", "pending_admin", "verified", "rejected"] = "unverified"
    preferred_lang: str = "en"


class IdVerificationRequest(BaseModel):
    storage_path: str
    filename_hint: str = ""


class IdReviewRequest(BaseModel):
    decision: Literal["verified", "rejected"]
    review_notes: str = ""


class LostClaimCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    description: str = Field(..., min_length=5, max_length=2000)
    category: str
    photo_paths: list[str] = Field(default_factory=list)
    zone_id: str | None = None
    location_detail: str = ""
    lost_at: datetime | None = None
    is_valuable: bool = False
    estimated_value_inr: float | None = None


class FoundReportCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    public_description: str = Field(..., min_length=5, max_length=2000)
    private_identifying_details: str = Field(..., min_length=3, max_length=2000)
    category: str
    photo_paths: list[str] = Field(default_factory=list)
    zone_id: str | None = None
    location_detail: str = ""
    found_at: datetime | None = None
    is_valuable: bool = False
    estimated_value_inr: float | None = None


class StartOwnershipVerificationRequest(BaseModel):
    match_id: str


class SubmitOwnershipAnswersRequest(BaseModel):
    answers: list[str] = Field(..., min_length=1)


class OwnershipReviewRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    reviewer_notes: str = ""


class MessageCreateRequest(BaseModel):
    match_id: str | None = None
    lost_claim_id: str | None = None
    body: str = Field(..., min_length=1, max_length=2000)


class HandoverCompleteRequest(BaseModel):
    notes: str = ""


class InstitutionSettingsUpdateRequest(BaseModel):
    matching_weights: dict[str, float]
    valuable_threshold_inr: float = Field(..., ge=0)
    lockout_max_attempts: int = Field(..., ge=1, le=10)


class AgentStepResult(BaseModel):
    agent_name: str
    output_summary: dict[str, Any]
    model_or_mode: str
    is_demo: bool
    duration_ms: int
    status: str = "completed"
    error_message: str | None = None
