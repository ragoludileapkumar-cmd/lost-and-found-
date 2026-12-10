from pathlib import Path


async def test_unverified_user_blocked_from_claims_found_and_ownership(client):
    headers = {"Authorization": "Bearer token-unverified"}

    r1 = await client.post(
        "/api/v1/claims",
        headers=headers,
        json={"title": "Lost Keys", "description": "Silver keys", "category": "keys"},
    )
    assert r1.status_code == 403

    r2 = await client.post(
        "/api/v1/found",
        headers=headers,
        json={
            "title": "Found Keys",
            "public_description": "Silver keys",
            "private_identifying_details": "Blue tag 12",
            "category": "keys",
        },
    )
    assert r2.status_code == 403

    r3 = await client.post(
        "/api/v1/ownership/start",
        headers=headers,
        json={"match_id": "m-1"},
    )
    assert r3.status_code == 403


async def test_cross_institution_isolation_enforced(client, fake_db):
    # Ananya (inst_a) creates a lost claim
    r_create = await client.post(
        "/api/v1/claims",
        headers={"Authorization": "Bearer token-ananya"},
        json={"title": "TI-84 Calculator", "description": "Black graphing calculator", "category": "electronics"},
    )
    assert r_create.status_code == 200
    claim_id = r_create.json()["claim"]["id"]

    # Admin from inst_b tries to read inst_a's claim -> 403 Forbidden
    r_cross = await client.get(
        f"/api/v1/claims/{claim_id}",
        headers={"Authorization": "Bearer token-inst-b"},
    )
    assert r_cross.status_code == 403


async def test_private_identifying_details_never_leak_to_members(client):
    # Ravi (verified member) submits found report with secret details
    secret_phrase = "SECRET-STICKER-9918-XYZ"
    r_found = await client.post(
        "/api/v1/found",
        headers={"Authorization": "Bearer token-ravi"},
        json={
            "title": "Black Headphones",
            "public_description": "Over-ear wireless headphones",
            "private_identifying_details": secret_phrase,
            "category": "electronics",
        },
    )
    assert r_found.status_code == 200
    assert secret_phrase not in r_found.text

    # Ananya (regular member) lists found reports -> secret_phrase MUST NOT appear
    r_list = await client.get(
        "/api/v1/found",
        headers={"Authorization": "Bearer token-ananya"},
    )
    assert r_list.status_code == 200
    assert secret_phrase not in r_list.text


def test_rls_migration_enforces_table_rls_and_column_revocation():
    sql_path = Path(__file__).resolve().parents[2] / "supabase" / "migrations" / "0003_rls_and_views.sql"
    sql = sql_path.read_text(encoding="utf-8")

    for table in [
        "institutions", "profiles", "institution_memberships", "id_verifications",
        "campus_zones", "lost_claims", "found_reports", "matches", "ownership_claims",
        "handovers", "qr_receipts", "messages", "notifications", "email_outbox",
        "agent_runs", "audit_logs",
    ]:
        assert f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY;" in sql

    assert "REVOKE SELECT ON public.found_reports FROM anon, authenticated;" in sql
    assert "CREATE OR REPLACE VIEW public.found_reports_public" in sql
    assert "public.is_current_user_verified()" in sql
