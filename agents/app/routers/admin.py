from fastapi import APIRouter, Depends, HTTPException, status

from app.models import AuthenticatedUser, InstitutionSettingsUpdateRequest
from app.security import get_db, require_admin, require_staff_or_above

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@router.patch("/settings")
def update_institution_settings(
    body: InstitutionSettingsUpdateRequest,
    admin: AuthenticatedUser = Depends(require_admin),
    db=Depends(get_db),
):
    required_keys = {"vec", "attr", "cat", "loc", "time"}
    if not required_keys.issubset(body.matching_weights.keys()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="matching_weights must include vec, attr, cat, loc, time",
        )
    if sum(body.matching_weights.values()) <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="matching_weights sum must be positive",
        )

    inst_id = str(admin.institution_id)
    db.table("institutions").update(
        {
            "matching_weights": body.matching_weights,
            "valuable_threshold_inr": body.valuable_threshold_inr,
            "lockout_max_attempts": body.lockout_max_attempts,
        }
    ).eq("id", inst_id).execute()

    db.table("audit_logs").insert(
        {
            "institution_id": inst_id,
            "actor_id": admin.id,
            "action": "institution_settings_updated",
            "entity_type": "institution",
            "entity_id": inst_id,
            "metadata": body.model_dump(),
        }
    ).execute()

    return {"status": "updated", "settings": body.model_dump()}


@router.get("/audit-logs")
def list_audit_logs(
    staff: AuthenticatedUser = Depends(require_staff_or_above),
    db=Depends(get_db),
):
    resp = (
        db.table("audit_logs")
        .select("*, profiles!audit_logs_actor_id_fkey(full_name,email,role)")
        .eq("institution_id", str(staff.institution_id))
        .order("created_at", desc=True)
        .limit(100)
        .execute()
    )
    return {"items": resp.data or []}
