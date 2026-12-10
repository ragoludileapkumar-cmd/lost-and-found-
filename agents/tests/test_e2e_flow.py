async def test_end_to_end_lost_to_qr_receipt(client, fake_db):
    ananya = {"Authorization": "Bearer token-ananya"}
    ravi = {"Authorization": "Bearer token-ravi"}
    staff = {"Authorization": "Bearer token-staff"}
    admin = {"Authorization": "Bearer token-admin"}

    # 1. Ravi submits a found valuable item (electronics) with secret details
    r_found = await client.post(
        "/api/v1/found",
        headers=ravi,
        json={
            "title": "Blue Dell Laptop Sleeve",
            "public_description": "Blue laptop sleeve with charger found in Central Library",
            "private_identifying_details": "White rocket sticker inside pocket serial 4921",
            "category": "electronics",
            "zone_id": fake_db.zone_lib,
            "is_valuable": True,
            "estimated_value_inr": 6500,
        },
    )
    assert r_found.status_code == 200

    # 2. Ananya submits a matching lost claim
    r_claim = await client.post(
        "/api/v1/claims",
        headers=ananya,
        json={
            "title": "Navy Blue Dell Laptop Sleeve",
            "description": "Blue Dell laptop sleeve with charger lost in Central Library",
            "category": "electronics",
            "zone_id": fake_db.zone_lib,
            "is_valuable": True,
            "estimated_value_inr": 6500,
        },
    )
    assert r_claim.status_code == 200
    claim_body = r_claim.json()
    assert claim_body["claim"]["is_demo"] is True
    assert len(claim_body["matches"]) >= 1
    match_id = claim_body["matches"][0]["id"]

    # 3. Ananya starts ownership verification
    r_start = await client.post(
        "/api/v1/ownership/start",
        headers=ananya,
        json={"match_id": match_id},
    )
    assert r_start.status_code == 200
    ownership_id = r_start.json()["ownership_claim"]["id"]
    # Secret must not leak in questions
    q_text = " ".join(q["prompt"] for q in r_start.json()["ownership_claim"]["questions"])
    assert "4921" not in q_text

    # 4. Ananya answers ownership questions accurately
    r_ans = await client.post(
        f"/api/v1/ownership/{ownership_id}/answer",
        headers=ananya,
        json={"answers": ["White rocket sticker inside the front pocket", "Dell charger serial 4921"]},
    )
    assert r_ans.status_code == 200
    assert r_ans.json()["status"] == "under_review"
    assert r_ans.json()["similarity_score"] >= 0.6

    # 5. Staff approves ownership -> creates handover in pending_admin_approval (since valuable)
    r_rev = await client.post(
        f"/api/v1/ownership/{ownership_id}/review",
        headers=staff,
        json={"decision": "approved", "reviewer_notes": "Verified secret details"},
    )
    assert r_rev.status_code == 200
    handover = r_rev.json()["handover"]
    assert handover["requires_admin_approval"] is True
    assert handover["status"] == "pending_admin_approval"
    handover_id = handover["id"]

    # 6. Staff tries to complete handover BEFORE admin approval -> blocked 403
    r_premature = await client.post(
        f"/api/v1/handovers/{handover_id}/complete",
        headers=staff,
        json={"notes": "Trying early handover"},
    )
    assert r_premature.status_code == 403

    # 7. Admin approves valuable handover -> ready_for_handover
    r_adm = await client.post(f"/api/v1/handovers/{handover_id}/approve", headers=admin)
    assert r_adm.status_code == 200
    assert r_adm.json()["status"] == "ready_for_handover"

    # 8. Staff completes handover -> issues signed QR receipt + audit log
    r_comp = await client.post(
        f"/api/v1/handovers/{handover_id}/complete",
        headers=staff,
        json={"notes": "Handed over to Ananya"},
    )
    assert r_comp.status_code == 200
    token_sig = r_comp.json()["token_signature"]
    receipt_code = r_comp.json()["receipt_code"]

    # 9. Verify QR receipt via verification endpoint
    r_ver = await client.get(f"/api/v1/receipts/verify/{token_sig}")
    assert r_ver.status_code == 200
    assert r_ver.json()["valid"] is True
    assert r_ver.json()["receipt"]["receipt_code"] == receipt_code

    # 10. Confirm audit_logs recorded sensitive actions
    actions = [a["action"] for a in fake_db.store["audit_logs"]]
    assert "ownership_approved" in actions
    assert "handover_admin_approved" in actions
    assert "handover_completed" in actions
