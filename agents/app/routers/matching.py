from fastapi import APIRouter, Depends, HTTPException, status

from app.models import AuthenticatedUser
from app.security import assert_same_institution, get_db, require_verified_user

router = APIRouter(prefix="/api/v1/matches", tags=["matches"])


@router.get("/{match_id}")
def get_match_detail(
    match_id: str,
    user: AuthenticatedUser = Depends(require_verified_user),
    db=Depends(get_db),
):
    m_resp = (
        db.table("matches")
        .select(
            "*, "
            "lost_claims(id,title,description,category,attributes,zone_id,location_detail,"
            "lost_at,is_valuable,status,is_demo,claimant_id,photo_paths), "
            "found_reports_public(id,title,public_description,category,attributes,zone_id,"
            "location_detail,found_at,is_valuable,status,is_demo,finder_id,photo_paths)"
        )
        .eq("id", match_id)
        .limit(1)
        .execute()
    )
    rows = m_resp.data or []
    if not rows:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")
    match = rows[0]
    assert_same_institution(user, str(match["institution_id"]))

    oc_resp = (
        db.table("ownership_claims")
        .select("*")
        .eq("match_id", match_id)
        .eq("claimant_id", user.id)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    ownership = (oc_resp.data or [None])[0]
    return {"match": match, "ownership_claim": ownership}
