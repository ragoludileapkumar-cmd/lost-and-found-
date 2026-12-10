import uuid
from datetime import datetime, timezone
from typing import Any

from app.agents.base import AgentContext, BaseAgent
from app.config import get_settings
from app.qr import sign_receipt_payload


class RecoveryAgent(BaseAgent):
    name = "recovery"

    def complete_handover(
        self,
        ctx: AgentContext,
        handover: dict[str, Any],
        actor_id: str,
        actor_role: str,
    ) -> dict[str, Any]:
        requires_approval = bool(handover.get("requires_admin_approval", False))
        status = handover.get("status")
        admin_approved_by = handover.get("admin_approved_by")

        if requires_approval and (status == "pending_admin_approval" or not admin_approved_by):
            raise PermissionError(
                "Valuable-item handover requires institution admin approval before completion."
            )

        if status not in ("ready_for_handover",):
            raise ValueError(f"Handover cannot be completed from status '{status}'")

        now_iso = datetime.now(timezone.utc).isoformat()
        receipt_code = f"LFD-{str(uuid.uuid4())[:8].upper()}"
        payload = {
            "handover_id": str(handover["id"]),
            "institution_id": str(handover["institution_id"]),
            "lost_claim_id": str(handover["lost_claim_id"]),
            "found_report_id": str(handover["found_report_id"]),
            "recipient_id": str(handover["recipient_id"]),
            "receipt_code": receipt_code,
            "issued_at": now_iso,
        }
        settings = get_settings()
        token_signature = sign_receipt_payload(payload, settings.qr_signing_secret)

        if ctx.db is not None:
            ctx.db.table("handovers").update(
                {
                    "status": "completed",
                    "handed_over_by": actor_id,
                    "handed_over_at": now_iso,
                }
            ).eq("id", str(handover["id"])).execute()

            ctx.db.table("lost_claims").update({"status": "recovered"}).eq(
                "id", str(handover["lost_claim_id"])
            ).execute()
            ctx.db.table("found_reports").update({"status": "returned"}).eq(
                "id", str(handover["found_report_id"])
            ).execute()

            receipt_resp = (
                ctx.db.table("qr_receipts")
                .insert(
                    {
                        "handover_id": str(handover["id"]),
                        "institution_id": str(handover["institution_id"]),
                        "receipt_code": receipt_code,
                        "token_signature": token_signature,
                        "payload": payload,
                        "issued_at": now_iso,
                        "verified_count": 0,
                    }
                )
                .execute()
            )
            receipt_row = (receipt_resp.data or [{}])[0]

            ctx.db.table("audit_logs").insert(
                {
                    "institution_id": str(handover["institution_id"]),
                    "actor_id": actor_id,
                    "action": "handover_completed",
                    "entity_type": "handover",
                    "entity_id": str(handover["id"]),
                    "metadata": {"receipt_code": receipt_code, "actor_role": actor_role},
                }
            ).execute()
        else:
            receipt_row = {
                "id": str(uuid.uuid4()),
                "handover_id": str(handover["id"]),
                "institution_id": str(handover["institution_id"]),
                "receipt_code": receipt_code,
                "token_signature": token_signature,
                "payload": payload,
                "issued_at": now_iso,
                "verified_count": 0,
            }

        return {
            "handover_status": "completed",
            "receipt": receipt_row,
            "receipt_code": receipt_code,
            "token_signature": token_signature,
            "model_or_mode": "recovery-gate-hmac",
            "is_demo": False,
        }
