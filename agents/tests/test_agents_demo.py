from app.agents.base import AgentContext
from app.agents.communication import CommunicationAgent
from app.agents.description import DescriptionAgent
from app.agents.identity import IdentityAgent
from app.agents.institution import InstitutionAgent
from app.agents.location import LocationAgent
from app.agents.matching import MatchingAgent
from app.agents.notification import NotificationAgent
from app.agents.orchestrator import Orchestrator
from app.agents.recovery import RecoveryAgent
from app.agents.verification import VerificationAgent
from app.agents.vision import VisionAgent


def test_all_11_agents_in_demo_mode(fake_db):
    orch = Orchestrator()
    wf_id = orch.new_workflow_id()
    ctx = AgentContext(institution_id=fake_db.inst_a, workflow_id=wf_id, user_id="u-ananya", db=fake_db)

    # 1. Vision
    v_res = orch.run_step(
        ctx,
        "vision",
        VisionAgent().run,
        input_refs={"photo_paths": ["inst/black-leather-wallet-scratch.jpg"]},
        photo_paths=["inst/black-leather-wallet-scratch.jpg"],
        title_hint="Black Leather Wallet",
    )
    assert v_res["is_demo"] is True
    assert v_res["attributes"]["color"] == "black"
    assert v_res["attributes"]["material"] == "leather"

    # 2. Description
    d_res = orch.run_step(
        ctx,
        "description",
        DescriptionAgent().run,
        input_refs={"title": "Black Leather Wallet"},
        title="Black Leather Wallet",
        description="Lost near Central Library with university ID inside",
    )
    assert d_res["is_demo"] is True
    assert len(d_res["embedding"]) == 768

    # 3. Location
    zones_by_id = {z["id"]: z for z in fake_db.store["campus_zones"]}
    l_res = orch.run_step(
        ctx,
        "location",
        LocationAgent().run,
        input_refs={},
        claim_zone_id=fake_db.zone_lib,
        found_zone_id=fake_db.zone_cafe,
        zones_by_id=zones_by_id,
    )
    assert l_res["loc_score"] == 0.65

    # 4. Institution
    i_res = orch.run_step(
        ctx,
        "institution",
        InstitutionAgent().run,
        input_refs={},
        category="electronics",
        is_valuable_flag=False,
        estimated_value_inr=1200,
    )
    assert i_res["requires_admin_approval"] is True

    # 5. Identity
    id_res = orch.run_step(
        ctx,
        "identity",
        IdentityAgent().run,
        input_refs={},
        storage_path="u-unverified/id.png",
        profile=fake_db.store["profiles"][2],
        memberships=fake_db.store["institution_memberships"],
    )
    assert id_res["is_demo"] is True
    assert id_res["match_score"] >= 0.9

    # 6. Matching
    m_res = orch.run_step(
        ctx,
        "matching",
        MatchingAgent().run,
        input_refs={},
        lost_claim={
            "id": "lc-1",
            "title": "Black Leather Wallet",
            "description": "Black wallet",
            "category": "wallets_cards",
            "zone_id": fake_db.zone_lib,
        },
        found_candidates=[
            {
                "id": "fr-1",
                "institution_id": fake_db.inst_a,
                "title": "Black Wallet",
                "public_description": "Found black leather wallet",
                "category": "wallets_cards",
                "zone_id": fake_db.zone_lib,
            }
        ],
        zones_by_id=zones_by_id,
        is_demo=True,
    )
    assert len(m_res["matches"]) == 1
    assert "NEVER proof of ownership" in m_res["matches"][0]["explanation"]

    # 7. Verification
    ver_agent = VerificationAgent()
    q_res = ver_agent.generate_questions(
        ctx, "Black Wallet", "wallets_cards", "Contains metro card ending 8821 and blue sticker"
    )
    assert len(q_res["questions"]) >= 2

    # 8. Notification
    n_res = NotificationAgent().run(
        ctx,
        recipient_id="u-ananya",
        recipient_email="ananya@dit.edu.in",
        title="Test Alert",
        body="Body",
        is_demo=True,
    )
    assert n_res["email_status"] == "demo_queued"
    assert len(fake_db.store["email_outbox"]) == 1

    # 9. Communication
    c_res = CommunicationAgent().run(ctx, body="  <b>Hello</b> desk!  ")
    assert c_res["sanitized_body"] == "Hello desk!"

    # 10. Recovery
    r_res = RecoveryAgent().complete_handover(
        ctx,
        handover={
            "id": "h-1",
            "institution_id": fake_db.inst_a,
            "lost_claim_id": "lc-1",
            "found_report_id": "fr-1",
            "recipient_id": "u-ananya",
            "requires_admin_approval": False,
            "status": "ready_for_handover",
        },
        actor_id="u-staff",
        actor_role="staff",
    )
    assert r_res["handover_status"] == "completed"
    assert r_res["receipt_code"].startswith("LFD-")

    # Orchestrator logged steps to agent_runs
    assert len(fake_db.store["agent_runs"]) >= 6
    assert all(r["workflow_id"] == wf_id for r in fake_db.store["agent_runs"])
