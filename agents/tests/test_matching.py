from datetime import datetime, timezone

from app.agents.base import AgentContext
from app.agents.matching import (
    MatchingAgent,
    compute_suspicious_heuristics,
    compute_weighted_match_score,
    detect_duplicate_claim,
)


def test_weighted_matching_uses_custom_weights():
    score_default, bd1 = compute_weighted_match_score(0.9, 0.8, 1.0, 0.25, 0.2)
    score_loc_heavy, bd2 = compute_weighted_match_score(
        0.9, 0.8, 1.0, 0.25, 0.2, weights={"vec": 0.1, "attr": 0.1, "cat": 0.1, "loc": 0.6, "time": 0.1}
    )
    assert score_default > score_loc_heavy
    assert bd2["weights"]["loc"] == 0.6


def test_duplicate_claim_detection():
    now_iso = datetime.now(timezone.utc).isoformat()
    existing = [
        {
            "id": "c-old",
            "claimant_id": "u-ananya",
            "category": "electronics",
            "title": "Navy Blue Dell Laptop Sleeve",
            "description": "Navy blue Dell XPS 13 laptop sleeve with rocket sticker",
            "created_at": now_iso,
        }
    ]
    dup_id = detect_duplicate_claim(
        {
            "claimant_id": "u-ananya",
            "category": "electronics",
            "title": "Navy Blue Dell Laptop Sleeve",
            "description": "Navy blue Dell XPS 13 laptop sleeve with rocket sticker",
        },
        existing,
    )
    assert dup_id == "c-old"


def test_suspicious_heuristics_flags_abuse():
    score, reasons, flagged = compute_suspicious_heuristics(
        claims_last_24h=4,
        rejected_or_locked_ownerships=1,
        high_value_claims_count=2,
    )
    assert score >= 0.70
    assert flagged is True
    assert len(reasons) == 3


def test_matching_agent_respects_tenant_isolation(fake_db):
    ctx = AgentContext(institution_id=fake_db.inst_a, workflow_id="wf-1", db=fake_db)
    zones = {z["id"]: z for z in fake_db.store["campus_zones"]}
    res = MatchingAgent().run(
        ctx,
        lost_claim={"id": "lc-1", "title": "Laptop", "description": "Dell laptop", "category": "electronics"},
        found_candidates=[
            {
                "id": "fr-other-inst",
                "institution_id": fake_db.inst_b,
                "title": "Dell Laptop",
                "public_description": "Dell laptop",
                "category": "electronics",
            }
        ],
        zones_by_id=zones,
    )
    assert res["matches"] == []
