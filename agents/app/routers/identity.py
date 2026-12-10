from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.agents.base import AgentContext
from app.agents.identity import IdentityAgent
from app.agents.notification import NotificationAgent
from app.agents.orchestrator import Orchestrator
from app.models import AuthenticatedUser, IdReviewRequest, IdVerificationRequest
from app.security import assert_same_institution, get_current_user, get_db, require_admin

router = APIRouter(prefix="/api/v1/identity", tags=["identity"])


@router.post("/verify")
def submit_id_verification(
    body: IdVerificationRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    db=Depends(get_db),
):
    if not user.institution_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User profile has no institution_id assigned",
        )

    orch = Orchestrator()
    wf_id = orch.new_workflow_id()
    ctx = AgentContext(institution_id=user.institution_id, workflow_id=wf_id, user_id=user.id, db=db)

    memberships_resp = (
        db.table("institution_memberships")
        .select("*")
        .eq("institution_id", user.institution_id)
        .execute()
    )
    memberships = memberships_resp.data or []

    # Try downloading image bytes from private bucket if available
    image_bytes = None
    try:
        image_bytes = db.storage.from_("id-cards").download(body.storage_path)
    except Exception:
        image_bytes = None

    identity_agent = IdentityAgent()
    res = orch.run_step(
        ctx,
        "identity",
        identity_agent.run,
        input_refs={"storage_path": body.storage_path, "user_id": user.id},
        storage_path=body.storage_path,
        profile=user.model_dump(),
        memberships=memberships,
        image_bytes=image_bytes,
        filename_hint=body.filename_hint,
    )

    verif_insert = (
        db.table("id_verifications")
        .insert(
            {
                "user_id": user.id,
                "institution_id": user.institution_id,
                "storage_path": body.storage_path,
                "ocr_extracted": res["ocr_extracted"],
                "match_score": res["match_score"],
                "is_demo": res["is_demo"],
                "status": "pending_admin",
            }
        )
        .execute()
    )
    verif_row = (verif_insert.data or [{}])[0]

    db.table("profiles").update({"verification_status": "pending_admin"}).eq("id", user.id).execute()

    # Notify institution admins
    admins_resp = (
        db.table("profiles")
        .select("id,email")
        .eq("institution_id", user.institution_id)
        .eq("role", "admin")
        .execute()
    )
    notif_agent = NotificationAgent()
    for adm in admins_resp.data or []:
        orch.run_step(
            ctx,
            "notification",
            notif_agent.run,
            input_refs={"recipient_id": str(adm["id"]), "verification_id": str(verif_row.get("id", ""))},
            recipient_id=str(adm["id"]),
            recipient_email=adm.get("email", ""),
            title="New ID Verification Pending",
            body=f"{user.full_name} submitted an institutional ID card for review (score {res['match_score']:.2f}).",
            link_path="/admin/verifications",
            is_demo=res["is_demo"],
        )

    return {"verification": verif_row, "ocr_result": res, "workflow_id": wf_id}


@router.get("/pending")
def list_pending_verifications(
    admin: AuthenticatedUser = Depends(require_admin),
    db=Depends(get_db),
):
    resp = (
        db.table("id_verifications")
        .select("*, profiles!id_verifications_user_id_fkey(full_name,email,institutional_id_number,member_type)")
        .eq("institution_id", admin.institution_id)
        .order("created_at", desc=True)
        .execute()
    )
    return {"items": resp.data or []}


@router.post("/{verification_id}/review")
def review_id_verification(
    verification_id: str,
    body: IdReviewRequest,
    admin: AuthenticatedUser = Depends(require_admin),
    db=Depends(get_db),
):
    existing_resp = (
        db.table("id_verifications")
        .select("*")
        .eq("id", verification_id)
        .limit(1)
        .execute()
    )
    rows = existing_resp.data or []
    if not rows:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Verification not found")
    verif = rows[0]
    assert_same_institution(admin, str(verif["institution_id"]))

    now_iso = datetime.now(timezone.utc).isoformat()
    db.table("id_verifications").update(
        {
            "status": body.decision,
            "reviewer_id": admin.id,
            "review_notes": body.review_notes,
            "updated_at": now_iso,
        }
    ).eq("id", verification_id).execute()

    db.table("profiles").update({"verification_status": body.decision}).eq(
        "id", str(verif["user_id"])
    ).execute()

    db.table("audit_logs").insert(
        {
            "institution_id": str(verif["institution_id"]),
            "actor_id": admin.id,
            "action": f"id_verification_{body.decision}",
            "entity_type": "id_verification",
            "entity_id": verification_id,
            "metadata": {"notes": body.review_notes, "target_user_id": str(verif["user_id"])},
        }
    ).execute()

    target_prof = (
        db.table("profiles").select("email").eq("id", str(verif["user_id"])).limit(1).execute()
    )
    target_email = (target_prof.data or [{}])[0].get("email", "")

    orch = Orchestrator()
    ctx = AgentContext(
        institution_id=str(verif["institution_id"]),
        workflow_id=orch.new_workflow_id(),
        user_id=admin.id,
        db=db,
    )
    NotificationAgent().run(
        ctx,
        recipient_id=str(verif["user_id"]),
        recipient_email=target_email,
        title=f"ID Verification {body.decision.title()}",
        body=f"Your institutional ID verification was {body.decision}. {body.review_notes}".strip(),
        link_path="/verify-id",
        is_demo=bool(verif.get("is_demo", False)),
    )

    return {"status": body.decision, "verification_id": verification_id}
