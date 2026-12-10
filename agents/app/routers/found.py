import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query

from app.agents.base import AgentContext
from app.agents.description import DescriptionAgent
from app.agents.institution import InstitutionAgent
from app.agents.matching import MatchingAgent
from app.agents.notification import NotificationAgent
from app.agents.orchestrator import Orchestrator
from app.agents.vision import VisionAgent
from app.models import AuthenticatedUser, FoundReportCreateRequest
from app.security import get_db, require_verified_user

router = APIRouter(prefix="/api/v1/found", tags=["found"])


@router.post("")
def create_found_report(
    body: FoundReportCreateRequest,
    user: AuthenticatedUser = Depends(require_verified_user),
    db=Depends(get_db),
):
    inst_id = str(user.institution_id)
    orch = Orchestrator()
    wf_id = orch.new_workflow_id()
    ctx = AgentContext(institution_id=inst_id, workflow_id=wf_id, user_id=user.id, db=db)

    inst_res = orch.run_step(
        ctx,
        "institution",
        InstitutionAgent().run,
        input_refs={"category": body.category},
        category=body.category,
        is_valuable_flag=body.is_valuable,
        estimated_value_inr=body.estimated_value_inr,
    )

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

    d_res = orch.run_step(
        ctx,
        "description",
        DescriptionAgent().run,
        input_refs={"title": body.title},
        title=body.title,
        description=body.public_description,
    )
    desc_attrs = d_res.get("attributes", {})
    embedding = d_res.get("embedding", [])
    is_demo = bool(d_res.get("is_demo", True)) or vision_demo
    merged_attrs = {**desc_attrs, **{k: v for k, v in vision_attrs.items() if v and v != "unspecified"}}

    now = datetime.now(timezone.utc)
    found_at_iso = (body.found_at or now).isoformat()
    inv_code = f"INV-{str(uuid.uuid4())[:6].upper()}"

    found_insert = (
        db.table("found_reports")
        .insert(
            {
                "institution_id": inst_id,
                "finder_id": user.id,
                "title": body.title,
                "public_description": body.public_description,
                "private_identifying_details": body.private_identifying_details,
                "category": body.category,
                "attributes": merged_attrs,
                "photo_paths": body.photo_paths,
                "zone_id": body.zone_id,
                "location_detail": body.location_detail,
                "found_at": found_at_iso,
                "is_valuable": inst_res["requires_admin_approval"],
                "estimated_value_inr": body.estimated_value_inr,
                "inventory_code": inv_code,
                "status": "available",
                "is_demo": is_demo,
                "embedding": embedding,
            }
        )
        .execute()
    )
    found_row = (found_insert.data or [{}])[0]
    found_id = str(found_row.get("id", ""))

    # Reverse match against open/matching lost claims in same institution
    zones_resp = db.table("campus_zones").select("*").eq("institution_id", inst_id).execute()
    zones_by_id = {str(z["id"]): z for z in (zones_resp.data or [])}

    open_claims = (
        db.table("lost_claims")
        .select("*")
        .eq("institution_id", inst_id)
        .in_("status", ["open", "matching"])
        .execute()
        .data
        or []
    )

    matcher = MatchingAgent()
    created_matches: list[dict] = []
    for lc in open_claims:
        m_res = matcher.run(
            ctx,
            lost_claim=lc,
            found_candidates=[{**found_row, "embedding": embedding}],
            zones_by_id=zones_by_id,
            weights=inst_res["matching_weights"],
            is_demo=is_demo,
        )
        for m in m_res.get("matches", []):
            if m["total_score"] < 0.30:
                continue
            m_resp = (
                db.table("matches")
                .upsert(
                    {
                        "institution_id": inst_id,
                        "lost_claim_id": str(lc["id"]),
                        "found_report_id": found_id,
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
                created_matches.append(m_resp.data[0])
                db.table("lost_claims").update({"status": "matching"}).eq("id", str(lc["id"])).execute()
                prof = (
                    db.table("profiles")
                    .select("email")
                    .eq("id", str(lc["claimant_id"]))
                    .limit(1)
                    .execute()
                )
                c_email = (prof.data or [{}])[0].get("email", "")
                NotificationAgent().run(
                    ctx,
                    recipient_id=str(lc["claimant_id"]),
                    recipient_email=c_email,
                    title=f"New Found Item May Match '{lc['title']}'",
                    body=f"Found item '{body.title}' scored {m['total_score']:.2f}. Verify ownership to claim.",
                    link_path=f"/claims/{lc['id']}",
                    is_demo=is_demo,
                )

    # Strip private_identifying_details before returning to caller
    safe_found = {k: v for k, v in found_row.items() if k not in ("private_identifying_details", "embedding")}
    return {
        "found_report": safe_found,
        "matches_created": len(created_matches),
        "workflow_id": wf_id,
    }


@router.get("")
def list_found_reports(
    status_filter: str | None = Query(default=None, alias="status"),
    category: str | None = None,
    zone_id: str | None = None,
    q: str | None = None,
    user: AuthenticatedUser = Depends(require_verified_user),
    db=Depends(get_db),
):
    is_privileged = user.role in ("staff", "security", "admin") or user.is_super_admin
    cols = (
        "id,institution_id,finder_id,title,public_description,category,attributes,photo_paths,"
        "zone_id,location_detail,found_at,is_valuable,estimated_value_inr,inventory_code,status,is_demo,created_at,updated_at"
    )
    if is_privileged:
        cols += ",private_identifying_details"

    query = (
        db.table("found_reports")
        .select(cols)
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
    if not is_privileged:
        rows = [{k: v for k, v in r.items() if k != "private_identifying_details"} for r in rows]
    if q:
        ql = q.lower()
        rows = [
            r for r in rows
            if ql in (r.get("title") or "").lower()
            or ql in (r.get("public_description") or "").lower()
            or ql in (r.get("inventory_code") or "").lower()
        ]
    return {"items": rows}
