import os
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx
import pytest
import pytest_asyncio

# Force Demo Mode in tests
os.environ["GEMINI_API_KEY"] = ""
os.environ["QR_SIGNING_SECRET"] = "test-secret-key-for-hmac-qr"

from app.main import app  # noqa: E402
from app.security import get_db  # noqa: E402


class FakeResponse:
    def __init__(self, data: list[dict[str, Any]] | None = None) -> None:
        self.data = data or []


class FakeQuery:
    def __init__(self, store: dict[str, list[dict[str, Any]]], table: str) -> None:
        self.store = store
        self.table_name = table
        self.op = "select"
        self.cols = "*"
        self.filters: list[tuple[str, str, Any]] = []
        self.payload: Any = None
        self.order_col: str | None = None
        self.order_desc = False
        self.limit_n: int | None = None

    def select(self, cols: str = "*"):
        self.op = "select"
        self.cols = cols
        return self

    def insert(self, payload: dict[str, Any] | list[dict[str, Any]]):
        self.op = "insert"
        self.payload = payload
        return self

    def update(self, payload: dict[str, Any]):
        self.op = "update"
        self.payload = payload
        return self

    def upsert(self, payload: dict[str, Any] | list[dict[str, Any]], on_conflict: str = "id"):
        self.op = "upsert"
        self.payload = payload
        return self

    def eq(self, col: str, val: Any):
        self.filters.append(("eq", col, str(val) if val is not None else None))
        return self

    def in_(self, col: str, vals: list[Any]):
        self.filters.append(("in", col, [str(v) for v in vals]))
        return self

    def order(self, col: str, desc: bool = False):
        self.order_col = col
        self.order_desc = desc
        return self

    def limit(self, n: int):
        self.limit_n = n
        return self

    def _matches(self, row: dict[str, Any]) -> bool:
        for ftype, col, val in self.filters:
            rv = row.get(col)
            rv_str = str(rv) if rv is not None else None
            if ftype == "eq" and rv_str != val:
                return False
            if ftype == "in" and rv_str not in val:
                return False
        return True

    def execute(self) -> FakeResponse:
        rows = self.store.setdefault(self.table_name, [])
        if self.table_name == "found_reports_public":
            rows = self.store.setdefault("found_reports", [])

        if self.op == "select":
            matched = [dict(r) for r in rows if self._matches(r)]
            if self.order_col:
                matched.sort(key=lambda r: str(r.get(self.order_col, "")), reverse=self.order_desc)
            if self.limit_n is not None:
                matched = matched[: self.limit_n]
            # Simulate join fields when requested
            if self.table_name == "matches":
                lc_map = {str(c["id"]): c for c in self.store.get("lost_claims", [])}
                fr_map = {str(f["id"]): f for f in self.store.get("found_reports", [])}
                for m in matched:
                    lc = lc_map.get(str(m.get("lost_claim_id")))
                    fr = fr_map.get(str(m.get("found_report_id")))
                    if lc:
                        m["lost_claims"] = dict(lc)
                    if fr:
                        m["found_reports_public"] = {
                            k: v for k, v in fr.items() if k != "private_identifying_details"
                        }
            return FakeResponse(matched)

        if self.op == "insert":
            items = self.payload if isinstance(self.payload, list) else [self.payload]
            inserted = []
            for item in items:
                row = dict(item)
                row.setdefault("id", str(uuid.uuid4()))
                row.setdefault("created_at", datetime.now(timezone.utc).isoformat())
                rows.append(row)
                inserted.append(dict(row))
            return FakeResponse(inserted)

        if self.op == "upsert":
            items = self.payload if isinstance(self.payload, list) else [self.payload]
            out = []
            for item in items:
                row = dict(item)
                row.setdefault("id", str(uuid.uuid4()))
                row.setdefault("created_at", datetime.now(timezone.utc).isoformat())
                rows.append(row)
                out.append(dict(row))
            return FakeResponse(out)

        if self.op == "update":
            updated = []
            for r in rows:
                if self._matches(r):
                    r.update(self.payload)
                    updated.append(dict(r))
            return FakeResponse(updated)

        return FakeResponse([])


class FakeAuth:
    def __init__(self, users_by_token: dict[str, dict[str, Any]]) -> None:
        self.users_by_token = users_by_token

    def get_user(self, token: str):
        u = self.users_by_token.get(token)
        if not u:
            raise ValueError("Invalid token")

        class _UserObj:
            def __init__(self, uid: str) -> None:
                self.id = uid

        class _Resp:
            def __init__(self, uid: str) -> None:
                self.user = _UserObj(uid)

        return _Resp(u["id"])


class FakeSupabase:
    def __init__(self) -> None:
        self.inst_a = "11111111-1111-1111-1111-111111111111"
        self.inst_b = "22222222-2222-2222-2222-222222222222"
        self.zone_lib = "aaaa1111-1111-1111-1111-111111111111"
        self.zone_cafe = "aaaa2222-2222-2222-2222-222222222222"

        self.users_by_token = {
            "token-ananya": {"id": "u-ananya"},
            "token-ravi": {"id": "u-ravi"},
            "token-unverified": {"id": "u-unverified"},
            "token-staff": {"id": "u-staff"},
            "token-admin": {"id": "u-admin"},
            "token-inst-b": {"id": "u-inst-b"},
        }
        self.auth = FakeAuth(self.users_by_token)

        self.store: dict[str, list[dict[str, Any]]] = {
            "institutions": [
                {
                    "id": self.inst_a,
                    "name": "Deccan Institute of Technology",
                    "code": "DIT-HYD",
                    "matching_weights": {"vec": 0.35, "attr": 0.25, "cat": 0.15, "loc": 0.15, "time": 0.10},
                    "valuable_threshold_inr": 5000,
                    "lockout_max_attempts": 3,
                },
                {
                    "id": self.inst_b,
                    "name": "Vindhya Tech Park",
                    "code": "VCTP-BLR",
                    "matching_weights": {"vec": 0.35, "attr": 0.25, "cat": 0.15, "loc": 0.15, "time": 0.10},
                    "valuable_threshold_inr": 8000,
                    "lockout_max_attempts": 3,
                },
            ],
            "profiles": [
                {
                    "id": "u-ananya",
                    "full_name": "Ananya Rao",
                    "email": "ananya@dit.edu.in",
                    "institution_id": self.inst_a,
                    "institutional_id_number": "DIT2024CS042",
                    "member_type": "student",
                    "role": "member",
                    "is_super_admin": False,
                    "verification_status": "verified",
                },
                {
                    "id": "u-ravi",
                    "full_name": "Ravi Teja",
                    "email": "ravi@dit.edu.in",
                    "institution_id": self.inst_a,
                    "institutional_id_number": "DIT2023EC019",
                    "member_type": "student",
                    "role": "member",
                    "is_super_admin": False,
                    "verification_status": "verified",
                },
                {
                    "id": "u-unverified",
                    "full_name": "Kiran Unverified",
                    "email": "kiran@dit.edu.in",
                    "institution_id": self.inst_a,
                    "institutional_id_number": "DIT2025ME088",
                    "member_type": "student",
                    "role": "member",
                    "is_super_admin": False,
                    "verification_status": "unverified",
                },
                {
                    "id": "u-staff",
                    "full_name": "Priya Staff",
                    "email": "priya@dit.edu.in",
                    "institution_id": self.inst_a,
                    "institutional_id_number": "DIT-STF-104",
                    "member_type": "staff",
                    "role": "staff",
                    "is_super_admin": False,
                    "verification_status": "verified",
                },
                {
                    "id": "u-admin",
                    "full_name": "Meera Admin",
                    "email": "meera@dit.edu.in",
                    "institution_id": self.inst_a,
                    "institutional_id_number": "DIT-ADM-001",
                    "member_type": "faculty",
                    "role": "admin",
                    "is_super_admin": False,
                    "verification_status": "verified",
                },
                {
                    "id": "u-inst-b",
                    "full_name": "Arjun VCTP",
                    "email": "arjun@vctp.co.in",
                    "institution_id": self.inst_b,
                    "institutional_id_number": "VCTP-EMP-312",
                    "member_type": "staff",
                    "role": "admin",
                    "is_super_admin": False,
                    "verification_status": "verified",
                },
            ],
            "institution_memberships": [
                {
                    "id": "mem-1",
                    "institution_id": self.inst_a,
                    "institutional_id_number": "DIT2025ME088",
                    "full_name": "Kiran Unverified",
                    "email": "kiran@dit.edu.in",
                    "member_type": "student",
                }
            ],
            "campus_zones": [
                {
                    "id": self.zone_lib,
                    "institution_id": self.inst_a,
                    "name": "Central Library",
                    "code": "LIB",
                    "x_norm": 0.3,
                    "y_norm": 0.35,
                    "adjacent_zone_ids": [self.zone_cafe],
                },
                {
                    "id": self.zone_cafe,
                    "institution_id": self.inst_a,
                    "name": "Student Cafeteria",
                    "code": "CAFE",
                    "x_norm": 0.62,
                    "y_norm": 0.42,
                    "adjacent_zone_ids": [self.zone_lib],
                },
            ],
            "lost_claims": [],
            "found_reports": [],
            "matches": [],
            "ownership_claims": [],
            "handovers": [],
            "qr_receipts": [],
            "messages": [],
            "notifications": [],
            "email_outbox": [],
            "agent_runs": [],
            "audit_logs": [],
            "id_verifications": [],
        }

    def table(self, name: str) -> FakeQuery:
        return FakeQuery(self.store, name)

    def rpc(self, fn_name: str, params: dict[str, Any]):
        raise RuntimeError("Force fallback to found_reports_public in fake DB")


@pytest.fixture
def fake_db() -> FakeSupabase:
    return FakeSupabase()


@pytest_asyncio.fixture
async def client(fake_db: FakeSupabase):
    app.dependency_overrides[get_db] = lambda: fake_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c
    app.dependency_overrides.clear()
