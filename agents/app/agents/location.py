import math
from datetime import datetime, timezone
from typing import Any

from app.agents.base import AgentContext, BaseAgent


def compute_spatial_score(
    claim_zone_id: str | None,
    found_zone_id: str | None,
    zones_by_id: dict[str, dict[str, Any]],
) -> tuple[float, str]:
    if not claim_zone_id or not found_zone_id:
        return 0.25, "zone unspecified (baseline 0.25)"
    if str(claim_zone_id) == str(found_zone_id):
        zone_name = zones_by_id.get(str(claim_zone_id), {}).get("name", "same zone")
        return 1.0, f"exact zone match ({zone_name})"
    claim_zone = zones_by_id.get(str(claim_zone_id), {})
    adj = [str(z) for z in (claim_zone.get("adjacent_zone_ids") or [])]
    if str(found_zone_id) in adj:
        return 0.65, "adjacent campus zone (0.65)"
    return 0.25, "different campus zone (0.25)"


def compute_temporal_score(lost_at: datetime | str | None, found_at: datetime | str | None) -> tuple[float, str]:
    if not lost_at or not found_at:
        return 0.5, "timestamp unspecified (0.50)"
    dt_lost = _parse_dt(lost_at)
    dt_found = _parse_dt(found_at)
    delta_hours = abs((dt_found - dt_lost).total_seconds()) / 3600.0
    score = math.exp(-delta_hours / 72.0)
    return round(score, 4), f"{delta_hours:.1f}h apart (exp decay)"


def _parse_dt(val: datetime | str) -> datetime:
    if isinstance(val, datetime):
        return val if val.tzinfo else val.replace(tzinfo=timezone.utc)
    dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


class LocationAgent(BaseAgent):
    name = "location"

    def run(
        self,
        ctx: AgentContext,
        claim_zone_id: str | None,
        found_zone_id: str | None,
        zones_by_id: dict[str, dict[str, Any]],
        lost_at: datetime | str | None = None,
        found_at: datetime | str | None = None,
    ) -> dict[str, Any]:
        loc_score, loc_reason = compute_spatial_score(claim_zone_id, found_zone_id, zones_by_id)
        time_score, time_reason = compute_temporal_score(lost_at, found_at)
        return {
            "loc_score": loc_score,
            "loc_reason": loc_reason,
            "time_score": time_score,
            "time_reason": time_reason,
            "model_or_mode": "deterministic-spatial-temporal",
            "is_demo": False,
        }
