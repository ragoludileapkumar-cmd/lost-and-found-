from datetime import datetime, timedelta, timezone
from typing import Any

from app.agents.base import AgentContext, BaseAgent
from app.agents.location import LocationAgent
from app.gemini_client import cosine_similarity, deterministic_demo_embedding

DEFAULT_WEIGHTS: dict[str, float] = {
    "vec": 0.35,
    "attr": 0.25,
    "cat": 0.15,
    "loc": 0.15,
    "time": 0.10,
}

COMPATIBLE_CATEGORIES: dict[str, set[str]] = {
    "electronics": {"electronics", "accessories"},
    "accessories": {"accessories", "electronics", "bags"},
    "bags": {"bags", "accessories"},
    "id_documents": {"id_documents", "wallets_cards"},
    "wallets_cards": {"wallets_cards", "id_documents", "cash_cards"},
    "cash_cards": {"cash_cards", "wallets_cards"},
    "keys": {"keys", "accessories"},
    "books_stationery": {"books_stationery"},
    "jewelry": {"jewelry", "accessories"},
    "clothing": {"clothing"},
    "other": {"other"},
}


def category_similarity(cat_a: str, cat_b: str) -> float:
    a = (cat_a or "other").lower()
    b = (cat_b or "other").lower()
    if a == b:
        return 1.0
    if b in COMPATIBLE_CATEGORIES.get(a, set()) or a in COMPATIBLE_CATEGORIES.get(b, set()):
        return 0.6
    return 0.0


def attribute_similarity(attrs_a: dict[str, Any], attrs_b: dict[str, Any]) -> float:
    score = 0.0
    checks = 0
    for key in ("color", "material", "brand_or_model"):
        va = str(attrs_a.get(key, "")).lower().strip()
        vb = str(attrs_b.get(key, "")).lower().strip()
        if va and vb and va not in ("unspecified", "unknown", "unbranded") and vb not in ("unspecified", "unknown", "unbranded"):
            checks += 1
            if va == vb:
                score += 1.0
            elif va in vb or vb in va:
                score += 0.6

    kw_a = {str(k).lower() for k in (attrs_a.get("keywords") or [])}
    kw_b = {str(k).lower() for k in (attrs_b.get("keywords") or [])}
    if kw_a and kw_b:
        checks += 1
        overlap = len(kw_a & kw_b) / max(1, len(kw_a | kw_b))
        score += min(1.0, overlap * 2.0)

    if checks == 0:
        return 0.3
    return round(min(1.0, score / checks), 4)


def compute_weighted_match_score(
    vec_sim: float,
    attr_sim: float,
    cat_sim: float,
    loc_sim: float,
    time_sim: float,
    weights: dict[str, float] | None = None,
) -> tuple[float, dict[str, Any]]:
    w = {**DEFAULT_WEIGHTS, **(weights or {})}
    w_sum = sum(w.values()) or 1.0
    norm_w = {k: round(v / w_sum, 4) for k, v in w.items()}

    total = (
        vec_sim * norm_w["vec"]
        + attr_sim * norm_w["attr"]
        + cat_sim * norm_w["cat"]
        + loc_sim * norm_w["loc"]
        + time_sim * norm_w["time"]
    )
    breakdown = {
        "vec": round(vec_sim, 4),
        "attr": round(attr_sim, 4),
        "cat": round(cat_sim, 4),
        "loc": round(loc_sim, 4),
        "time": round(time_sim, 4),
        "weights": norm_w,
    }
    return round(min(1.0, max(0.0, total)), 4), breakdown


def detect_duplicate_claim(
    new_claim: dict[str, Any],
    recent_claims: list[dict[str, Any]],
) -> str | None:
    """
    Flag duplicate if same institution, same submitter, same category within 48h
    and text/embedding similarity >= 0.80.
    """
    new_emb = new_claim.get("embedding") or deterministic_demo_embedding(
        f"{new_claim.get('title', '')} {new_claim.get('description', '')}"
    )
    now = datetime.now(timezone.utc)
    for existing in recent_claims:
        if str(existing.get("id")) == str(new_claim.get("id")):
            continue
        if str(existing.get("claimant_id")) != str(new_claim.get("claimant_id")):
            continue
        if (existing.get("category") or "").lower() != (new_claim.get("category") or "").lower():
            continue
        created_raw = existing.get("created_at")
        if created_raw:
            dt = (
                created_raw
                if isinstance(created_raw, datetime)
                else datetime.fromisoformat(str(created_raw).replace("Z", "+00:00"))
            )
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            if (now - dt) > timedelta(hours=48):
                continue
        ex_emb = existing.get("embedding") or deterministic_demo_embedding(
            f"{existing.get('title', '')} {existing.get('description', '')}"
        )
        if cosine_similarity(new_emb, ex_emb) >= 0.80:
            return str(existing["id"])
    return None


def compute_suspicious_heuristics(
    claims_last_24h: int,
    rejected_or_locked_ownerships: int,
    high_value_claims_count: int,
) -> tuple[float, list[str], bool]:
    score = 0.0
    reasons: list[str] = []
    if claims_last_24h >= 3:
        score += 0.45
        reasons.append(f"Rapid claim burst: {claims_last_24h} claims in 24h")
    if rejected_or_locked_ownerships >= 1:
        add = min(0.5, 0.3 * rejected_or_locked_ownerships)
        score += add
        reasons.append(f"Prior rejected/locked ownership attempts ({rejected_or_locked_ownerships})")
    if high_value_claims_count >= 2:
        score += 0.30
        reasons.append(f"Repeated high-value claims ({high_value_claims_count})")
    score = round(min(1.0, score), 3)
    return score, reasons, score >= 0.70


class MatchingAgent(BaseAgent):
    name = "matching"

    def __init__(self) -> None:
        self.location_agent = LocationAgent()

    def run(
        self,
        ctx: AgentContext,
        lost_claim: dict[str, Any],
        found_candidates: list[dict[str, Any]],
        zones_by_id: dict[str, dict[str, Any]],
        weights: dict[str, float] | None = None,
        is_demo: bool = True,
        top_k: int = 5,
    ) -> dict[str, Any]:
        claim_cat = (lost_claim.get("category") or "other").lower()
        claim_attrs = lost_claim.get("attributes") or {}
        claim_emb = lost_claim.get("embedding") or deterministic_demo_embedding(
            f"{lost_claim.get('title', '')} {lost_claim.get('description', '')}"
        )
        lost_at = lost_claim.get("lost_at") or lost_claim.get("created_at")

        ranked: list[dict[str, Any]] = []
        for cand in found_candidates:
            if str(cand.get("institution_id", ctx.institution_id)) != str(ctx.institution_id):
                continue
            cat_sim = category_similarity(claim_cat, cand.get("category", "other"))
            if cat_sim == 0.0:
                continue

            vec_sim = cand.get("vector_similarity")
            if vec_sim is None:
                cand_emb = cand.get("embedding") or deterministic_demo_embedding(
                    f"{cand.get('title', '')} {cand.get('public_description', '')}"
                )
                vec_sim = cosine_similarity(claim_emb, cand_emb)

            attr_sim = attribute_similarity(claim_attrs, cand.get("attributes") or {})
            loc_res = self.location_agent.run(
                ctx,
                claim_zone_id=lost_claim.get("zone_id"),
                found_zone_id=cand.get("zone_id"),
                zones_by_id=zones_by_id,
                lost_at=lost_at,
                found_at=cand.get("found_at") or cand.get("created_at"),
            )

            total, breakdown = compute_weighted_match_score(
                vec_sim=float(vec_sim),
                attr_sim=attr_sim,
                cat_sim=cat_sim,
                loc_sim=loc_res["loc_score"],
                time_sim=loc_res["time_score"],
                weights=weights,
            )
            explanation = (
                f"Weighted score {total:.2f}: semantic {breakdown['vec']:.2f} (w={breakdown['weights']['vec']}), "
                f"attributes {breakdown['attr']:.2f}, category {breakdown['cat']:.2f}, "
                f"location [{loc_res['loc_reason']}], time [{loc_res['time_reason']}]. "
                "Note: A match score is a triage aid and is NEVER proof of ownership; "
                "secret-detail verification is required."
            )
            ranked.append(
                {
                    "found_report_id": str(cand["id"]),
                    "total_score": total,
                    "score_breakdown": breakdown,
                    "explanation": explanation,
                    "is_demo": is_demo,
                }
            )

        ranked.sort(key=lambda x: x["total_score"], reverse=True)
        top_matches = ranked[:top_k]
        return {
            "matches": top_matches,
            "candidate_count": len(found_candidates),
            "model_or_mode": "demo-hybrid-matcher" if is_demo else "gemini-pgvector-hybrid",
            "is_demo": is_demo,
        }
