from typing import Any

from app.agents.base import AgentContext, BaseAgent

VALUABLE_CATEGORIES = {"electronics", "jewelry", "cash_cards", "id_documents"}


def is_valuable_item(
    category: str,
    is_valuable_flag: bool,
    estimated_value_inr: float | None,
    valuable_threshold_inr: float = 5000.0,
) -> bool:
    if is_valuable_flag:
        return True
    if (category or "").lower() in VALUABLE_CATEGORIES:
        return True
    if estimated_value_inr is not None and float(estimated_value_inr) >= float(valuable_threshold_inr):
        return True
    return False


class InstitutionAgent(BaseAgent):
    name = "institution"

    def run(
        self,
        ctx: AgentContext,
        category: str,
        is_valuable_flag: bool = False,
        estimated_value_inr: float | None = None,
    ) -> dict[str, Any]:
        threshold = 5000.0
        weights = {"vec": 0.35, "attr": 0.25, "cat": 0.15, "loc": 0.15, "time": 0.10}
        lockout_max = 3
        staff_recipients: list[dict[str, Any]] = []

        if ctx.db is not None:
            inst_resp = (
                ctx.db.table("institutions")
                .select("*")
                .eq("id", ctx.institution_id)
                .limit(1)
                .execute()
            )
            if inst_resp.data:
                inst = inst_resp.data[0]
                threshold = float(inst.get("valuable_threshold_inr") or 5000.0)
                weights = inst.get("matching_weights") or weights
                lockout_max = int(inst.get("lockout_max_attempts") or 3)

            prof_resp = (
                ctx.db.table("profiles")
                .select("id,email,full_name,role")
                .eq("institution_id", ctx.institution_id)
                .in_("role", ["staff", "security", "admin"])
                .execute()
            )
            staff_recipients = prof_resp.data or []

        requires_admin = is_valuable_item(
            category=category,
            is_valuable_flag=is_valuable_flag,
            estimated_value_inr=estimated_value_inr,
            valuable_threshold_inr=threshold,
        )

        return {
            "requires_admin_approval": requires_admin,
            "valuable_threshold_inr": threshold,
            "matching_weights": weights,
            "lockout_max_attempts": lockout_max,
            "staff_recipients": staff_recipients,
            "model_or_mode": "institution-policy-router",
            "is_demo": False,
        }
