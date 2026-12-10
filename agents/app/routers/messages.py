from fastapi import APIRouter, Depends, HTTPException, status

from app.agents.base import AgentContext
from app.agents.communication import CommunicationAgent
from app.agents.orchestrator import Orchestrator
from app.models import AuthenticatedUser, MessageCreateRequest
from app.security import get_db, require_verified_user

router = APIRouter(prefix="/api/v1/messages", tags=["messages"])


@router.get("")
def list_messages(
    match_id: str | None = None,
    lost_claim_id: str | None = None,
    user: AuthenticatedUser = Depends(require_verified_user),
    db=Depends(get_db),
):
    query = (
        db.table("messages")
        .select("*, profiles!messages_sender_id_fkey(full_name,role)")
        .eq("institution_id", str(user.institution_id))
        .order("created_at", desc=False)
    )
    if match_id:
        query = query.eq("match_id", match_id)
    if lost_claim_id:
        query = query.eq("lost_claim_id", lost_claim_id)
    return {"items": query.execute().data or []}


@router.post("")
def send_message(
    body: MessageCreateRequest,
    user: AuthenticatedUser = Depends(require_verified_user),
    db=Depends(get_db),
):
    orch = Orchestrator()
    ctx = AgentContext(
        institution_id=str(user.institution_id),
        workflow_id=orch.new_workflow_id(),
        user_id=user.id,
        db=db,
    )
    try:
        comm_res = orch.run_step(
            ctx,
            "communication",
            CommunicationAgent().run,
            input_refs={"match_id": body.match_id, "lost_claim_id": body.lost_claim_id},
            body=body.body,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    msg_insert = (
        db.table("messages")
        .insert(
            {
                "institution_id": str(user.institution_id),
                "match_id": body.match_id,
                "lost_claim_id": body.lost_claim_id,
                "sender_id": user.id,
                "body": comm_res["sanitized_body"],
            }
        )
        .execute()
    )
    return {"message": (msg_insert.data or [{}])[0]}
