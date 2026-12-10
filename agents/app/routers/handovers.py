from fastapi import APIRouter, Depends, HTTPException, status

from app.agents.base import AgentContext
from app.agents.notification import NotificationAgent
from app.agents.orchestrator import Orchestrator
from app.agents.recovery import RecoveryAgent
from app.models import AuthenticatedUser, HandoverCompleteRequest
from app.security import (
    assert_same_institution,
    get_db,
    require_admin,
    require_staff_or_above,
    require_verified_user,
)

router = APIRouter(prefix="/api/v1/handovers", tags=["handovers"])


@router.get("")
def list_handovers(
    user: AuthenticatedUser = Depends(require_verified_user),
    db=Depends(get_db),
):
    query = (
        db.table("handovers")
        .select(
            "*, "
            "lost_claims(id,title,category,is_valuable), "
            "found_reports_public(id,title,inventory_code,category,is_valuable), "
            "qr_receipts(id,receipt_code,token_signature,issued_at)"
        )
        .eq("institution_id", str(user.institution_id))
        .order("created_at", desc=True)
    )
    if user.role == "member" and not user.is_super_admin:
        query = query.eq("recipient_id", user.id)
    return {"items": query.execute().data or []}


@router.post("/{handover_id}/approve")
def approve_valuable_handover(
    handover_id: str,
    admin: AuthenticatedUser = Depends(require_admin),
    db=Depends(get_db),
):
    h_resp = db.table("handovers").select("*").eq("id", handover_id).limit(1).execute()
    if not h_resp.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Handover not found")
    handover = h_resp.data[0]
    assert_same_institution(admin, str(handover["institution_id"]))

    if handover["status"] == "completed":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Handover already completed")

    db.table("handovers").update(
        {
            "admin_approved_by": admin.id,
            "status": "ready_for_handover",
        }
    ).eq("id", handover_id).execute()

    db.table("audit_logs").insert(
        {
            "institution_id": str(handover["institution_id"]),
            "actor_id": admin.id,
            "action": "handover_admin_approved",
            "entity_type": "handover",
            "entity_id": handover_id,
            "metadata": {"requires_admin_approval": handover.get("requires_admin_approval")},
        }
    ).execute()

    return {"status": "ready_for_handover", "handover_id": handover_id}


@router.post("/{handover_id}/complete")
def complete_handover(
    handover_id: str,
    body: HandoverCompleteRequest,
    staff: AuthenticatedUser = Depends(require_staff_or_above),
    db=Depends(get_db),
):
    h_resp = db.table("handovers").select("*").eq("id", handover_id).limit(1).execute()
    if not h_resp.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Handover not found")
    handover = h_resp.data[0]
    assert_same_institution(staff, str(handover["institution_id"]))

    orch = Orchestrator()
    ctx = AgentContext(
        institution_id=str(handover["institution_id"]),
        workflow_id=orch.new_workflow_id(),
        user_id=staff.id,
        db=db,
    )
    try:
        res = orch.run_step(
            ctx,
            "recovery",
            RecoveryAgent().complete_handover,
            input_refs={"handover_id": handover_id},
            handover=handover,
            actor_id=staff.id,
            actor_role=staff.role,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    rec_prof = (
        db.table("profiles")
        .select("email")
        .eq("id", str(handover["recipient_id"]))
        .limit(1)
        .execute()
    )
    rec_email = (rec_prof.data or [{}])[0].get("email", "")
    receipt_id = (res.get("receipt") or {}).get("id", "")
    NotificationAgent().run(
        ctx,
        recipient_id=str(handover["recipient_id"]),
        recipient_email=rec_email,
        title=f"Item Handover Completed — Receipt {res['receipt_code']}",
        body="Your recovered item handover is complete. View your signed QR receipt.",
        link_path=f"/receipts/{receipt_id}",
        is_demo=False,
    )

    return res
