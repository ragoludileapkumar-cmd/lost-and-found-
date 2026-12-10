from fastapi import APIRouter, Depends

from app.agents.base import AgentContext
from app.agents.notification import NotificationAgent
from app.agents.orchestrator import Orchestrator
from app.models import AuthenticatedUser
from app.security import get_db, require_staff_or_above, require_verified_user

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


@router.get("/summary")
def get_analytics_summary(
    user: AuthenticatedUser = Depends(require_verified_user),
    db=Depends(get_db),
):
    inst_id = str(user.institution_id)
    claims = (
        db.table("lost_claims")
        .select("id,category,zone_id,status,is_valuable,suspicious_score")
        .eq("institution_id", inst_id)
        .execute()
        .data
        or []
    )
    found = (
        db.table("found_reports_public")
        .select("id,category,zone_id,status,is_valuable")
        .eq("institution_id", inst_id)
        .execute()
        .data
        or []
    )
    zones = (
        db.table("campus_zones")
        .select("*")
        .eq("institution_id", inst_id)
        .execute()
        .data
        or []
    )

    total_claims = len(claims)
    recovered_count = sum(1 for c in claims if c.get("status") == "recovered")
    flagged_count = sum(1 for c in claims if c.get("status") == "flagged")
    recovery_rate = round((recovered_count / total_claims) * 100, 1) if total_claims else 0.0

    by_category: dict[str, int] = {}
    for c in claims:
        cat = c.get("category") or "other"
        by_category[cat] = by_category.get(cat, 0) + 1

    zone_counts: dict[str, dict[str, int]] = {
        str(z["id"]): {"lost": 0, "found": 0} for z in zones
    }
    for c in claims:
        zid = str(c.get("zone_id") or "")
        if zid in zone_counts:
            zone_counts[zid]["lost"] += 1
    for f in found:
        zid = str(f.get("zone_id") or "")
        if zid in zone_counts:
            zone_counts[zid]["found"] += 1

    heatmap = [
        {
            **z,
            "lost_count": zone_counts[str(z["id"])]["lost"],
            "found_count": zone_counts[str(z["id"])]["found"],
            "total_activity": zone_counts[str(z["id"])]["lost"] + zone_counts[str(z["id"])]["found"],
        }
        for z in zones
    ]

    return {
        "total_claims": total_claims,
        "total_found": len(found),
        "recovered_count": recovered_count,
        "flagged_count": flagged_count,
        "recovery_rate_pct": recovery_rate,
        "claims_by_category": by_category,
        "zone_heatmap": heatmap,
    }


@router.post("/unmatched-digest")
def trigger_unmatched_digest(
    staff: AuthenticatedUser = Depends(require_staff_or_above),
    db=Depends(get_db),
):
    inst_id = str(staff.institution_id)
    open_claims = (
        db.table("lost_claims")
        .select("id,title")
        .eq("institution_id", inst_id)
        .eq("status", "open")
        .execute()
        .data
        or []
    )
    orch = Orchestrator()
    ctx = AgentContext(institution_id=inst_id, workflow_id=orch.new_workflow_id(), user_id=staff.id, db=db)
    NotificationAgent().run(
        ctx,
        recipient_id=staff.id,
        recipient_email=staff.email,
        title="Daily Unmatched Claims Digest",
        body=f"There are currently {len(open_claims)} open unmatched lost claim(s) in your institution.",
        link_path="/staff",
        is_demo=True,
    )
    return {"open_unmatched_count": len(open_claims), "digest_sent_to": staff.email}
