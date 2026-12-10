"""Idempotent seed script for The Lost & Found Detective.

Run from /agents:
    python -m app.seed
"""

from datetime import datetime, timedelta, timezone
from typing import Any

from app.db import get_supabase_admin
from app.gemini_client import deterministic_demo_embedding

INST_DIT = "11111111-1111-1111-1111-111111111111"
INST_VCTP = "22222222-2222-2222-2222-222222222222"

ZONE_LIB = "aaaa1111-1111-1111-1111-111111111111"
ZONE_CAFE = "aaaa2222-2222-2222-2222-222222222222"
ZONE_AUDI = "aaaa3333-3333-3333-3333-333333333333"
ZONE_GATE = "aaaa4444-4444-4444-4444-444444444444"
ZONE_VCTP_LOBBY = "bbbb1111-1111-1111-1111-111111111111"

SEED_USERS = [
    {
        "email": "ananya.student@dit.edu.in",
        "password": "Password123!",
        "full_name": "Ananya Rao",
        "institution_id": INST_DIT,
        "institutional_id_number": "DIT2024CS042",
        "member_type": "student",
        "role": "member",
        "verification_status": "verified",
    },
    {
        "email": "ravi.finder@dit.edu.in",
        "password": "Password123!",
        "full_name": "Ravi Teja",
        "institution_id": INST_DIT,
        "institutional_id_number": "DIT2023EC019",
        "member_type": "student",
        "role": "member",
        "verification_status": "verified",
    },
    {
        "email": "newuser.unverified@dit.edu.in",
        "password": "Password123!",
        "full_name": "Kiran Unverified",
        "institution_id": INST_DIT,
        "institutional_id_number": "DIT2025ME088",
        "member_type": "student",
        "role": "member",
        "verification_status": "unverified",
    },
    {
        "email": "priya.staff@dit.edu.in",
        "password": "Password123!",
        "full_name": "Priya Nair",
        "institution_id": INST_DIT,
        "institutional_id_number": "DIT-STF-104",
        "member_type": "staff",
        "role": "staff",
        "verification_status": "verified",
    },
    {
        "email": "vikram.security@dit.edu.in",
        "password": "Password123!",
        "full_name": "Vikram Singh",
        "institution_id": INST_DIT,
        "institutional_id_number": "DIT-SEC-007",
        "member_type": "staff",
        "role": "security",
        "verification_status": "verified",
    },
    {
        "email": "meera.admin@dit.edu.in",
        "password": "Password123!",
        "full_name": "Dr. Meera Kulkarni",
        "institution_id": INST_DIT,
        "institutional_id_number": "DIT-ADM-001",
        "member_type": "faculty",
        "role": "admin",
        "verification_status": "verified",
    },
    {
        "email": "arjun.vctp@vctp.co.in",
        "password": "Password123!",
        "full_name": "Arjun Menon",
        "institution_id": INST_VCTP,
        "institutional_id_number": "VCTP-EMP-312",
        "member_type": "staff",
        "role": "admin",
        "verification_status": "verified",
    },
]


def _ensure_auth_user(db: Any, user_spec: dict[str, Any]) -> str:
    existing_users = db.auth.admin.list_users()
    for u in existing_users:
        if getattr(u, "email", None) == user_spec["email"]:
            return str(u.id)

    created = db.auth.admin.create_user(
        {
            "email": user_spec["email"],
            "password": user_spec["password"],
            "email_confirm": True,
            "user_metadata": {"full_name": user_spec["full_name"]},
        }
    )
    return str(created.user.id)


def seed_all() -> None:
    db = get_supabase_admin()

    # 1. Institutions
    db.table("institutions").upsert(
        [
            {
                "id": INST_DIT,
                "name": "Deccan Institute of Technology",
                "code": "DIT-HYD",
                "matching_weights": {"vec": 0.35, "attr": 0.25, "cat": 0.15, "loc": 0.15, "time": 0.10},
                "valuable_threshold_inr": 5000,
                "lockout_max_attempts": 3,
            },
            {
                "id": INST_VCTP,
                "name": "Vindhya Corporate Tech Park",
                "code": "VCTP-BLR",
                "matching_weights": {"vec": 0.35, "attr": 0.25, "cat": 0.15, "loc": 0.15, "time": 0.10},
                "valuable_threshold_inr": 8000,
                "lockout_max_attempts": 3,
            },
        ],
        on_conflict="code",
    ).execute()

    # 2. Campus Zones
    db.table("campus_zones").upsert(
        [
            {
                "id": ZONE_LIB,
                "institution_id": INST_DIT,
                "name": "Central Library",
                "code": "LIB",
                "x_norm": 0.30,
                "y_norm": 0.35,
                "adjacent_zone_ids": [ZONE_CAFE, ZONE_AUDI],
            },
            {
                "id": ZONE_CAFE,
                "institution_id": INST_DIT,
                "name": "Student Cafeteria",
                "code": "CAFE",
                "x_norm": 0.62,
                "y_norm": 0.42,
                "adjacent_zone_ids": [ZONE_LIB, ZONE_GATE],
            },
            {
                "id": ZONE_AUDI,
                "institution_id": INST_DIT,
                "name": "Main Auditorium",
                "code": "AUDI",
                "x_norm": 0.35,
                "y_norm": 0.72,
                "adjacent_zone_ids": [ZONE_LIB],
            },
            {
                "id": ZONE_GATE,
                "institution_id": INST_DIT,
                "name": "Main Security Gate",
                "code": "GATE",
                "x_norm": 0.78,
                "y_norm": 0.78,
                "adjacent_zone_ids": [ZONE_CAFE],
            },
            {
                "id": ZONE_VCTP_LOBBY,
                "institution_id": INST_VCTP,
                "name": "Tower A Atrium",
                "code": "T1-ATR",
                "x_norm": 0.45,
                "y_norm": 0.50,
                "adjacent_zone_ids": [],
            },
        ],
        on_conflict="institution_id,code",
    ).execute()

    # 3. Users, Profiles, Memberships
    user_ids: dict[str, str] = {}
    for spec in SEED_USERS:
        uid = _ensure_auth_user(db, spec)
        user_ids[spec["email"]] = uid
        db.table("profiles").upsert(
            {
                "id": uid,
                "full_name": spec["full_name"],
                "email": spec["email"],
                "institution_id": spec["institution_id"],
                "institutional_id_number": spec["institutional_id_number"],
                "member_type": spec["member_type"],
                "role": spec["role"],
                "verification_status": spec["verification_status"],
                "preferred_lang": "en",
            },
            on_conflict="id",
        ).execute()
        db.table("institution_memberships").upsert(
            {
                "institution_id": spec["institution_id"],
                "institutional_id_number": spec["institutional_id_number"],
                "full_name": spec["full_name"],
                "email": spec["email"],
                "member_type": spec["member_type"],
            },
            on_conflict="institution_id,institutional_id_number",
        ).execute()

    # 4. Sample Lost Claims, Found Reports, Match, Conversation, Notification
    now = datetime.now(timezone.utc)
    ananya_id = user_ids["ananya.student@dit.edu.in"]
    ravi_id = user_ids["ravi.finder@dit.edu.in"]
    arjun_id = user_ids["arjun.vctp@vctp.co.in"]

    claim_id = "cccc1111-1111-1111-1111-111111111111"
    found_id = "dddd1111-1111-1111-1111-111111111111"
    match_id = "eeee1111-1111-1111-1111-111111111111"

    claim_text = "Navy Blue Dell XPS 13 Laptop Sleeve with USB-C Charger"
    found_text = "Blue Laptop Sleeve containing charger near Library Reading Room"

    db.table("lost_claims").upsert(
        {
            "id": claim_id,
            "institution_id": INST_DIT,
            "claimant_id": ananya_id,
            "title": "Navy Blue Dell Laptop Sleeve",
            "description": claim_text + " — has a small rocket sticker on the zipper pocket.",
            "category": "electronics",
            "attributes": {"color": "navy", "material": "fabric", "brand_or_model": "dell"},
            "zone_id": ZONE_LIB,
            "location_detail": "2nd Floor Quiet Reading Wing",
            "lost_at": (now - timedelta(hours=6)).isoformat(),
            "is_valuable": True,
            "estimated_value_inr": 6500,
            "status": "matching",
            "is_demo": True,
            "embedding": deterministic_demo_embedding(claim_text),
        },
        on_conflict="id",
    ).execute()

    db.table("found_reports").upsert(
        {
            "id": found_id,
            "institution_id": INST_DIT,
            "finder_id": ravi_id,
            "title": "Blue Laptop Sleeve with Charger",
            "public_description": found_text,
            "private_identifying_details": "White rocket sticker inside front pocket, 65W Dell USB-C adapter serial ending 4921",
            "category": "electronics",
            "attributes": {"color": "blue", "material": "fabric", "brand_or_model": "dell"},
            "zone_id": ZONE_LIB,
            "location_detail": "Library Return Desk",
            "found_at": (now - timedelta(hours=4)).isoformat(),
            "is_valuable": True,
            "estimated_value_inr": 6500,
            "inventory_code": "INV-DIT-101",
            "status": "matched",
            "is_demo": True,
            "embedding": deterministic_demo_embedding(found_text),
        },
        on_conflict="id",
    ).execute()

    # Second institution isolated record
    db.table("lost_claims").upsert(
        {
            "id": "cccc2222-2222-2222-2222-222222222222",
            "institution_id": INST_VCTP,
            "claimant_id": arjun_id,
            "title": "Silver Keycard Lanyard",
            "description": "Corporate access badge on grey lanyard at Tower A.",
            "category": "id_documents",
            "attributes": {"color": "silver", "material": "fabric"},
            "zone_id": ZONE_VCTP_LOBBY,
            "location_detail": "Tower A Reception",
            "lost_at": (now - timedelta(hours=12)).isoformat(),
            "is_valuable": True,
            "status": "open",
            "is_demo": True,
            "embedding": deterministic_demo_embedding("Silver Keycard Lanyard Tower A"),
        },
        on_conflict="id",
    ).execute()

    db.table("matches").upsert(
        {
            "id": match_id,
            "institution_id": INST_DIT,
            "lost_claim_id": claim_id,
            "found_report_id": found_id,
            "total_score": 0.84,
            "score_breakdown": {
                "vec": 0.78,
                "attr": 0.85,
                "cat": 1.0,
                "loc": 1.0,
                "time": 0.97,
                "weights": {"vec": 0.35, "attr": 0.25, "cat": 0.15, "loc": 0.15, "time": 0.10},
            },
            "explanation": (
                "Weighted score 0.84: exact zone match (Central Library), 2.0h apart, matching brand/category. "
                "Note: A match score is a triage aid and is NEVER proof of ownership."
            ),
            "status": "proposed",
            "is_demo": True,
        },
        on_conflict="lost_claim_id,found_report_id",
    ).execute()

    db.table("messages").upsert(
        {
            "id": "ffff1111-1111-1111-1111-111111111111",
            "institution_id": INST_DIT,
            "match_id": match_id,
            "lost_claim_id": claim_id,
            "sender_id": ravi_id,
            "body": "I handed the blue sleeve to the Central Library desk before 5 PM.",
        },
        on_conflict="id",
    ).execute()

    db.table("notifications").upsert(
        {
            "id": "99991111-1111-1111-1111-111111111111",
            "institution_id": INST_DIT,
            "recipient_id": ananya_id,
            "title": "Potential match found for 'Navy Blue Dell Laptop Sleeve'",
            "body": "A found item in Central Library scored 0.84. Complete ownership verification to claim.",
            "link_path": f"/matches/{match_id}",
            "read": False,
            "is_demo": True,
        },
        on_conflict="id",
    ).execute()

    print("Seed completed successfully for DIT-HYD and VCTP-BLR.")


if __name__ == "__main__":
    seed_all()
