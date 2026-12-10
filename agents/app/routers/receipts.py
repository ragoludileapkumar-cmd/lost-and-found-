from fastapi import APIRouter, Depends, HTTPException, status

from app.config import get_settings
from app.models import AuthenticatedUser
from app.qr import verify_receipt_token
from app.security import assert_same_institution, get_db, require_verified_user

router = APIRouter(prefix="/api/v1/receipts", tags=["receipts"])


@router.get("/verify/{token}")
def verify_qr_receipt(token: str, db=Depends(get_db)):
    settings = get_settings()
    valid, payload = verify_receipt_token(token, settings.qr_signing_secret)
    if not valid or not payload:
        return {"valid": False, "reason": "Invalid or tampered receipt signature", "receipt": None}

    rec_resp = (
        db.table("qr_receipts")
        .select("*")
        .eq("receipt_code", payload.get("receipt_code", ""))
        .limit(1)
        .execute()
    )
    rows = rec_resp.data or []
    if not rows:
        return {"valid": False, "reason": "Receipt record not found in ledger", "receipt": None}

    receipt = rows[0]
    new_count = int(receipt.get("verified_count") or 0) + 1
    db.table("qr_receipts").update({"verified_count": new_count}).eq("id", str(receipt["id"])).execute()
    receipt["verified_count"] = new_count

    inst_resp = (
        db.table("institutions")
        .select("name,code")
        .eq("id", str(receipt["institution_id"]))
        .limit(1)
        .execute()
    )
    inst = (inst_resp.data or [{}])[0]

    return {
        "valid": True,
        "receipt": receipt,
        "institution": inst,
    }


@router.get("/{receipt_id}")
def get_receipt(
    receipt_id: str,
    user: AuthenticatedUser = Depends(require_verified_user),
    db=Depends(get_db),
):
    rec_resp = db.table("qr_receipts").select("*").eq("id", receipt_id).limit(1).execute()
    if not rec_resp.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Receipt not found")
    receipt = rec_resp.data[0]
    assert_same_institution(user, str(receipt["institution_id"]))

    h_resp = (
        db.table("handovers")
        .select("recipient_id,handed_over_at,status")
        .eq("id", str(receipt["handover_id"]))
        .limit(1)
        .execute()
    )
    handover = (h_resp.data or [{}])[0]
    if (
        user.role == "member"
        and not user.is_super_admin
        and str(handover.get("recipient_id")) != user.id
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this receipt")

    return {"receipt": receipt, "handover": handover}
