from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.agents.base import AgentContext
from app.agents.description import DescriptionAgent
from app.agents.institution import InstitutionAgent
from app.agents.matching import (
    MatchingAgent,
    compute_suspicious_heuristics,
    detect_duplicate_claim,
)
from app.agents.notification import NotificationAgent
from app.agents.orchestrator import Orchestrator
from app.agents.vision import VisionAgent
from app.models import AuthenticatedUser, LostClaimCreateRequest
from app.security import assert_same_institution, get_db, require_verified_user

router = APIRouter(prefix="/api/v1/claims", tags=["claims"])


@router.post("")
def create_lost_claim(
    body: LostClaimCreateRequest,
    user: AuthenticatedUser = Depends(require_verified_user),
    db=Depends(get_db),
):
    inst_id = str(user.institution_id)
    orch = Orchestrator()
    wf_id = orch.new_workflow_id()
    ctx = AgentContext(institution_id=inst_id, workflow_id=wf_id, user_id=user.id, db=db)

    # 1. Institution routing & policy
    inst_res = orch.run_step(
        ctx,
        "institution",
        InstitutionAgent().run,
        input_refs={"category": body.category},
        category=body.category,
        is_valuable_flag=body.is_valuable,
        estimated_value_inr=body.estimated_value_inr,
    )

    # 2. Vision analysis (if photos attached)
    vision_attrs: dict = {}
    vision_demo = True
    if body.photo_paths:
        image_bytes = None
        try:
            image_bytes = db.storage.from_("item-photos").download(body.photo_paths[0])
        except Exception:
            image_bytes = None
        v_res = orch.run_step(
            ctx,
            "vision",
            VisionAgent().run,
            input_refs={"photo_paths": body.photo_paths},
            photo_paths=body.photo_paths,
            image_bytes=image_bytes,
            title_hint=body.title,
        )
        vision_attrs = v_res.get("attributes", {})
        vision_demo = bool(v_res.get("is_demo", True))

    # 3. Description NLP + Embedding
    d_res = orch.run_step(
        ctx,
        "description",
        DescriptionAgent().run,
        input_refs={"title": body.title},
        title=body.title,
        description=body.description,
    )
    desc_attrs = d_res.get("attributes", {})
    embedding = d_res.get("embedding", [])
    is_demo = bool(d_res.get("is_demo", True)) or vision_demo

    merged_attrs = {**desc_attrs, **{k: v for k, v in vision_attrs.items() if v and v != "unspecified"}}

    # 4. Duplicate & Suspicious-claim heuristics
    existing_claims_resp = (
        db.table("lost_claims")
        .select("id,claimant_id,title,description,category,is_valuable,estimated_value_inr,created_at,embedding")
        .eq("institution_id", inst_id)
        .eq("claimant_id", user.id)
        .order("created_at", desc=True)
        .limit(30)
        .execute()
    )
    existing_claims = existing_claims_resp.data or []
    duplicate_of_id = detect_duplicate_claim(
        {
            "claimant_id": user.id,
            "category": body.category,
            "title": body.title,
            "description": body.description,
            "embedding": embedding,
        },
        existing_claims,
    )

    now = datetime.now(timezone.utc)
    claims_24h = 1
    high_val_count = 1 if inst_res["requires_admin_approval"] else 0
    for c in existing_claims:
        try:
            dt = datetime.fromisoformat(str(c["created_at"]).replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            if (now - dt) <= timedelta(hours=24):
                claims_24h += 1
        except Exception:
            pass
        if c.get("is_valuable"):
            high_val_count += 1

    locked_resp = (
        db.table("ownership_claims")
        .select("id")
        .eq("institution_id", inst_id)
        .eq("claimant_id", user.id)
        .in_("status", ["rejected", "locked"])
        .execute()
    )
    rejected_or_locked = len(locked_resp.data or [])

    susp_score, susp_reasons, is_flagged = compute_suspicious_heuristics(
        claims_last_24h=claims_24h,
        rejected_or_locked_ownerships=rejected_or_locked,
        high_value_claims_count=high_val_count,
    )

    lost_at_iso = (body.lost_at or now).isoformat()
    initial_status = "flagged" if is_flagged else "open"

    claim_insert = (
        db.table("lost_claims")
        .insert(
            {
                "institution_id": inst_id,
                "claimant_id": user.id,
                "title": body.title,
                "description": body.description,
                "category": body.category,
                "attributes": merged_attrs,
                "photo_paths": body.photo_paths,
                "zone_id": body.zone_id,
                "location_detail": body.location_detail,
                "lost_at": lost_at_iso,
                "is_valuable": inst_res["requires_admin_approval"],
                "estimated_value_inr": body.estimated_value_inr,
                "suspicious_score": susp_score,
                "suspicious_reasons": susp_reasons,
                "duplicate_of_id": duplicate_of_id,
                "status": initial_status,
                "is_demo": is_demo,
                "embedding": embedding,
            }
        )
        .execute()
    )
    claim_row = (claim_insert.data or [{}])[0]
    claim_id = str(claim_row.get("id", ""))

    # 5. Candidate search & MatchingAgent
    zones_resp = db.table("campus_zones").select("*").eq("institution_id", inst_id).execute()
    zones_by_id = {str(z["id"]): z for z in (zones_resp.data or [])}

    found_candidates: list[dict] = []
    try:
        rpc_resp = db.rpc(
            "match_found_reports",
            {
                "p_institution_id": inst_id,
                "p_query_embedding": embedding,
                "p_reference_time": lost_at_iso,
                "p_window_days": 30,
                "p_limit": 20,
            },
        ).execute()
        found_candidates = rpc_resp.data or []
    except Exception:
        found_resp = (
            db.table("found_reports_public")
            .select("*")
            .eq("institution_id", inst_id)
            .in_("status", ["available", "matched"])
            .execute()
        )
        found_candidates = found_resp.data or []

    match_res = orch.run_step(
        ctx,
        "matching",
        MatchingAgent().run,
        input_refs={"lost_claim_id": claim_id, "candidate_count": len(found_candidates)},
        lost_claim={**claim_row, "embedding": embedding},
        found_candidates=found_candidates,
        zones_by_id=zones_by_id,
        weights=inst_res["matching_weights"],
        is_demo=is_demo,
    )

    inserted_matches: list[dict] = []
    for m in match_res.get("matches", []):
        if m["total_score"] < 0.25:
            continue
        m_resp = (
            db.table("matches")
            .upsert(
                {
                    "institution_id": inst_id,
                    "lost_claim_id": claim_id,
                    "found_report_id": m["found_report_id"],
                    "total_score": m["total_score"],
                    "score_breakdown": m["score_breakdown"],
                    "explanation": m["explanation"],
                    "status": "proposed",
                    "is_demo": is_demo,
                },
                on_conflict="lost_claim_id,found_report_id",
            )
            .execute()
        )
        if m_resp.data:
            inserted_matches.append(m_resp.data[0])

    if inserted_matches and not is_flagged:
        db.table("lost_claims").update({"status": "matching"}).eq("id", claim_id).execute()
        claim_row["status"] = "matching"
        orch.run_step(
            ctx,
            "notification",
            NotificationAgent().run,
            input_refs={"recipient_id": user.id, "lost_claim_id": claim_id},
            recipient_id=user.id,
            recipient_email=user.email,
            title=f"Potential match found for '{body.title}'",
            body=f"We found {len(inserted_matches)} candidate match(es). Complete ownership verification to claim.",
            link_path=f"/claims/{claim_id}",
            is_demo=is_demo,
        )

    if is_flagged:
        for staff in inst_res.get("staff_recipients", [])[:3]:
            NotificationAgent().run(
                ctx,
                recipient_id=str(staff["id"]),
                recipient_email=staff.get("email", ""),
                title="Flagged Lost Claim Requires Review",
                body=f"Claim '{body.title}' flagged (score {susp_score:.2f}): {'; '.join(susp_reasons)}",
                link_path="/staff",
                is_demo=is_demo,
            )

    return {
        "claim": claim_row,
        "matches": inserted_matches,
        "duplicate_of_id": duplicate_of_id,
        "suspicious_score": susp_score,
        "suspicious_reasons": susp_reasons,
        "workflow_id": wf_id,
    }


@router.get("")
def list_lost_claims(
    status_filter: str | None = Query(default=None, alias="status"),
    category: str | None = None,
    zone_id: str | None = None,
    q: str | None = None,
    user: AuthenticatedUser = Depends(require_verified_user),
    db=Depends(get_db),
):
    query = (
        db.table("lost_claims")
        .select(
            "id,institution_id,claimant_id,title,description,category,attributes,photo_paths,"
            "zone_id,location_detail,lost_at,is_valuable,estimated_value_inr,suspicious_score,"
            "suspicious_reasons,duplicate_of_id,status,is_demo,created_at,updated_at"
        )
        .eq("institution_id", str(user.institution_id))
        .order("created_at", desc=True)
    )
    if status_filter:
        query = query.eq("status", status_filter)
    if category:
        query = query.eq("category", category)
    if zone_id:
        query = query.eq("zone_id", zone_id)

    rows = query.execute().data or []
    if q:
        ql = q.lower()
        rows = [
            r for r in rows
            if ql in (r.get("title") or "").lower() or ql in (r.get("description") or "").lower()
        ]
    return {"items": rows}


@router.get("/{claim_id}")
def get_lost_claim_detail(
    claim_id: str,
    user: AuthenticatedUser = Depends(require_verified_user),
    db=Depends(get_db),
):
    claim_resp = (
        db.table("lost_claims")
        .select(
            "id,institution_id,claimant_id,title,description,category,attributes,photo_paths,"
            "zone_id,location_detail,lost_at,is_valuable,estimated_value_inr,suspicious_score,"
            "suspicious_reasons,duplicate_of_id,status,is_demo,created_at,updated_at"
        )
        .eq("id", claim_id)
        .limit(1)
        .execute()
    )
    rows = claim_resp.data or []
    if not rows:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lost claim not found")
    claim = rows[0]
    assert_same_institution(user, str(claim["institution_id"]))

    matches_resp = (
        db.table("matches")
        .select(
            "*, found_reports_public(id,title,public_description,category,attributes,"
            "zone_id,location_detail,found_at,is_valuable,status,is_demo,photo_paths)"
        )
        .eq("lost_claim_id", claim_id)
        .order("total_score", desc=True)
        .execute()
    )

    runs_resp = (
        db.table("agent_runs")
        .select("*")
        .eq("institution_id", str(claim["institution_id"]))
        .order("created_at", desc=True)
        .limit(30)
        .execute()
    )
    # Filter agent runs relevant to this claim or recent workflow
    all_runs = runs_resp.data or []
    claim_runs = [
        r for r in all_runs
        if (r.get("input_refs") or {}).get("lost_claim_id") == claim_id
        or (r.get("input_refs") or {}).get("title") == claim.get("title")
    ]

    return {
        "claim": claim,
        "matches": matches_resp.data or [],
        "agent_runs": claim_runs[:15],
    }
