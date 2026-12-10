import pytest

from app.agents.base import AgentContext
from app.agents.recovery import RecoveryAgent
from app.agents.verification import VerificationAgent
from app.qr import sign_receipt_payload, verify_receipt_token


def test_verification_questions_do_not_leak_secrets():
    agent = VerificationAgent()
    ctx = AgentContext(institution_id="inst-1", workflow_id="wf-1")
    secret = "Silver sticker 9942 inside inner zip"
    res = agent.generate_questions(ctx, "Black Backpack", "bags", secret)
    for q in res["questions"]:
        assert "9942" not in q["prompt"]
        assert "silver" not in q["prompt"].lower()


def test_verification_lockout_after_max_attempts():
    agent = VerificationAgent()
    ctx = AgentContext(institution_id="inst-1", workflow_id="wf-1")
    secret = "Red keychain with room 304 tag"
    qs = [{"id": "q1", "prompt": "Describe keychain", "expected_keywords": ["red", "keychain", "304"]}]

    r1 = agent.evaluate_answers(ctx, ["wrong guess"], secret, qs, current_attempts=0, max_attempts=3)
    assert r1["locked"] is False
    assert r1["attempt_count"] == 1

    r3 = agent.evaluate_answers(ctx, ["still wrong"], secret, qs, current_attempts=2, max_attempts=3)
    assert r3["locked"] is True
    assert r3["status"] == "locked"


def test_valuable_handover_requires_admin_approval(fake_db):
    ctx = AgentContext(institution_id=fake_db.inst_a, workflow_id="wf-1", db=fake_db)
    handover = {
        "id": "h-val-1",
        "institution_id": fake_db.inst_a,
        "lost_claim_id": "lc-1",
        "found_report_id": "fr-1",
        "recipient_id": "u-ananya",
        "requires_admin_approval": True,
        "admin_approved_by": None,
        "status": "pending_admin_approval",
    }
    with pytest.raises(PermissionError):
        RecoveryAgent().complete_handover(ctx, handover, actor_id="u-staff", actor_role="staff")


def test_qr_signing_and_tamper_detection():
    secret = "unit-test-secret"
    payload = {"receipt_code": "LFD-12345678", "handover_id": "h-1"}
    token = sign_receipt_payload(payload, secret)
    valid, decoded = verify_receipt_token(token, secret)
    assert valid is True
    assert decoded["receipt_code"] == "LFD-12345678"

    tampered = token[:-4] + "XXXX"
    valid_bad, _ = verify_receipt_token(tampered, secret)
    assert valid_bad is False
