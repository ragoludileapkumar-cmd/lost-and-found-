from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.agents.base import AgentContext
from app.agents.institution import InstitutionAgent
from app.agents.matching import compute_suspicious_heuristics
from app.agents.notification import NotificationAgent
from app.agents.orchestrator import Orchestrator
from app.agents.verification import VerificationAgent
from app.models import (
    AuthenticatedUser,
    OwnershipReviewRequest,
    StartOwnershipVerificationRequest,
    SubmitOwnershipAnswersRequest,
)
from app.security import (
    assert_same_institution,
    get_db,
    require_staff_or_above,
    require_verified_user,
)

router = APIRouter(prefix="/api/v1/ownership", tags=["ownership"])


@router.post("/start")
def start_ownership_verification(
    body: StartOwnershipVerificationRequest,
    user: AuthenticatedUser = Depends(require_verified_user),
    db=Depends(get_db),
):
    m_resp = db.table("matches").select("*").eq("id", body.match_id).limit(1).execute()
    if not m_resp.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")
    match = m_resp.data[0]
    assert_same_institution(user, str(match["institution_id"]))

    lc_resp = (
        db.table("lost_claims").select("*").eq("id", str(match["lost_claim_id"])).limit(1).execute()
    )
    fr_resp = (
        db.table("found_reports").select("*").eq("id", str(match["found_report_id"])).limit(1).execute()
    )
    if not lc_resp.data or not fr_resp.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked claim or found report missing")

    lost_claim = lc_resp.data[0]
    found_report = fr_resp.data[0]
    if str(lost_claim["claimant_id"]) != user.id and user.role == "member":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the claim owner can start ownership verification",
        )

    existing_resp = (
        db.table("ownership_claims")
        .select("*")
        .eq("match_id", body.match_id)
        .eq("claimant_id", user.id)
        .limit(1)
        .execute()
    )
    if existing_resp.data:
        existing = existing_resp.data[0]
        # Strip expected_keywords before returning questions to claimant
        safe_qs = [{"id": q["id"], "prompt": q["prompt"]} for q in (existing.get("questions") or [])]
        return {"ownership_claim": {**existing, "questions": safe_qs}}

    orch = Orchestrator()
    wf_id = orch.new_workflow_id()
    ctx = AgentContext(
        institution_id=str(match["institution_id"]),
        workflow_id=wf_id,
        user_id=user.id,
        db=db,
    )

    v_agent = VerificationAgent()
    q_res = orch.run_step(
        ctx,
        "verification",
        v_agent.generate_questions,
        input_refs={"match_id": body.match_id},
        found_title=found_report["title"],
        category=found_report["category"],
        private_details=found_report["private_identifying_details"],
        attributes=found_report.get("attributes") or {},
    )

    oc_insert = (
        db.table("ownership_claims")
        .insert(
            {
                "institution_id": str(match["institution_id"]),
                "match_id": body.match_id,
                "lost_claim_id": str(match["lost_claim_id"]),
                "found_report_id": str(match["found_report_id"]),
                "claimant_id": user.id,
                "questions": q_res["questions"],
                "answers": [],
                "similarity_score": 0.0,
                "attempt_count": 0,
                "status": "submitted",
            }
        )
        .execute()
    )
    oc_row = (oc_insert.data or [{}])[0]

    db.table("matches").update({"status": "verification_started"}).eq("id", body.match_id).execute()
    db.table("lost_claims").update({"status": "verification_pending"}).eq(
        "id", str(match["lost_claim_id"])
    ).execute()

    safe_qs = [{"id": q["id"], "prompt": q["prompt"]} for q in q_res["questions"]]
    return {"ownership_claim": {**oc_row, "questions": safe_qs}, "workflow_id": wf_id}


@router.post("/{ownership_id}/answer")
def submit_ownership_answers(
    ownership_id: str,
    body: SubmitOwnershipAnswersRequest,
    user: AuthenticatedUser = Depends(require_verified_user),
    db=Depends(get_db),
):
    oc_resp = db.table("ownership_claims").select("*").eq("id", ownership_id).limit(1).execute()
    if not oc_resp.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ownership claim not found")
    oc = oc_resp.data[0]
    assert_same_institution(user, str(oc["institution_id"]))

    if str(oc["claimant_id"]) != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your ownership claim")

    if oc["status"] == "locked":
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Ownership verification is locked due to too many failed attempts. Staff review required.",
        )
    if oc["status"] == "approved":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Already approved")

    fr_resp = (
        db.table("found_reports")
        .select("private_identifying_details,title")
        .eq("id", str(oc["found_report_id"]))
        .limit(1)
        .execute()
    )
    private_details = (fr_resp.data or [{}])[0].get("private_identifying_details", "")

    inst_resp = (
        db.table("institutions")
        .select("lockout_max_attempts")
        .eq("id", str(oc["institution_id"]))
        .limit(1)
        .execute()
    )
    max_attempts = int((inst_resp.data or [{}])[0].get("lockout_max_attempts") or 3)

    orch = Orchestrator()
    wf_id = orch.new_workflow_id()
    ctx = AgentContext(
        institution_id=str(oc["institution_id"]),
        workflow_id=wf_id,
        user_id=user.id,
        db=db,
    )

    eval_res = orch.run_step(
        ctx,
        "verification",
        VerificationAgent().evaluate_answers,
        input_refs={"ownership_claim_id": ownership_id},
        answers=body.answers,
        private_details=private_details,
        questions=oc.get("questions") or [],
        current_attempts=int(oc.get("attempt_count") or 0),
        max_attempts=max_attempts,
    )

    db.table("ownership_claims").update(
        {
            "answers": body.answers,
            "similarity_score": eval_res["similarity_score"],
            "attempt_count": eval_res["attempt_count"],
            "status": eval_res["status"],
        }
    ).eq("id", ownership_id).execute()

    if eval_res["locked"]:
        # Recompute suspicious score for claimant
        locked_cnt = len(
            db.table("ownership_claims")
            .select("id")
            .eq("claimant_id", user.id)
            .in_("status", ["rejected", "locked"])
            .execute()
            .data
            or []
        )
        s_score, s_reasons, is_flagged = compute_suspicious_heuristics(1, locked_cnt, 0)
        if is_flagged:
            db.table("lost_claims").update(
                {"suspicious_score": s_score, "suspicious_reasons": s_reasons, "status": "flagged"}
            ).eq("id", str(oc["lost_claim_id"])).execute()

    # Notify staff when under_review or locked
    if eval_res["status"] in ("under_review", "locked"):
        staff_rows = (
            db.table("profiles")
            .select("id,email")
            .eq("institution_id", str(oc["institution_id"]))
            .in_("role", ["staff", "security", "admin"])
            .execute()
            .data
            or []
        )
        for st in staff_rows[:3]:
            NotificationAgent().run(
                ctx,
                recipient_id=str(st["id"]),
                recipient_email=st.get("email", ""),
                title=f"Ownership Claim {eval_res['status'].replace('_', ' ').title()}",
                body=(
                    f"Claimant answered verification (score {eval_res['similarity_score']:.2f}, "
                    f"attempts {eval_res['attempt_count']})."
                ),
                link_path="/staff",
                is_demo=eval_res["is_demo"],
            )

    return {
        "status": eval_res["status"],
        "similarity_score": eval_res["similarity_score"],
        "attempt_count": eval_res["attempt_count"],
        "max_attempts": max_attempts,
        "locked": eval_res["locked"],
    }


@router.post("/{ownership_id}/review")
def review_ownership_claim(
    ownership_id: str,
    body: OwnershipReviewRequest,
    staff: AuthenticatedUser = Depends(require_staff_or_above),
    db=Depends(get_db),
):
    oc_resp = db.table("ownership_claims").select("*").eq("id", ownership_id).limit(1).execute()
    if not oc_resp.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ownership claim not found")
    oc = oc_resp.data[0]
    assert_same_institution(staff, str(oc["institution_id"]))

    now_iso = datetime.now(timezone.utc).isoformat()
    db.table("ownership_claims").update(
        {
            "status": body.decision,
            "reviewer_notes": body.reviewer_notes,
            "admin_approved_by": staff.id if staff.role == "admin" else oc.get("admin_approved_by"),
            "admin_approved_at": now_iso if staff.role == "admin" else oc.get("admin_approved_at"),
        }
    ).eq("id", ownership_id).execute()

    handover_row = None
    if body.decision == "approved":
        fr_resp = (
            db.table("found_reports")
            .select("category,is_valuable,estimated_value_inr")
            .eq("id", str(oc["found_report_id"]))
            .limit(1)
            .execute()
        )
        fr = (fr_resp.data or [{}])[0]
        ctx = AgentContext(
            institution_id=str(oc["institution_id"]),
            workflow_id=Orchestrator().new_workflow_id(),
            user_id=staff.id,
            db=db,
        )
        inst_res = InstitutionAgent().run(
            ctx,
            category=fr.get("category", "other"),
            is_valuable_flag=bool(fr.get("is_valuable", False)),
            estimated_value_inr=fr.get("estimated_value_inr"),
        )
        requires_admin = bool(inst_res["requires_admin_approval"])
        h_status = "pending_admin_approval" if requires_admin else "ready_for_handover"

        h_insert = (
            db.table("handovers")
            .insert(
                {
                    "institution_id": str(oc["institution_id"]),
                    "ownership_claim_id": ownership_id,
                    "lost_claim_id": str(oc["lost_claim_id"]),
                    "found_report_id": str(oc["found_report_id"]),
                    "recipient_id": str(oc["claimant_id"]),
                    "requires_admin_approval": requires_admin,
                    "status": h_status,
                }
            )
            .execute()
        )
        handover_row = (h_insert.data or [{}])[0]

        db.table("matches").update({"status": "approved"}).eq("id", str(oc["match_id"])).execute()
        db.table("lost_claims").update({"status": "handover_pending"}).eq(
            "id", str(oc["lost_claim_id"])
        ).execute()
        db.table("found_reports").update({"status": "handover_pending"}).eq(
            "id", str(oc["found_report_id"])
        ).execute()
    else:
        db.table("matches").update({"status": "rejected"}).eq("id", str(oc["match_id"])).execute()

    db.table("audit_logs").insert(
        {
            "institution_id": str(oc["institution_id"]),
            "actor_id": staff.id,
            "action": f"ownership_{body.decision}",
            "entity_type": "ownership_claim",
            "entity_id": ownership_id,
            "metadata": {"notes": body.reviewer_notes},
        }
    ).execute()

    return {"status": body.decision, "handover": handover_row}
