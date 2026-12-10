from fastapi import Depends, Header, HTTPException, status

from app.db import get_supabase_admin
from app.models import AuthenticatedUser


def get_db():
    return get_supabase_admin()


def _extract_bearer_token(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization Bearer token",
        )
    return authorization.split(" ", 1)[1].strip()


def get_current_user(
    authorization: str | None = Header(default=None),
    db=Depends(get_db),
) -> AuthenticatedUser:
    token = _extract_bearer_token(authorization)
    try:
        user_resp = db.auth.get_user(token)
        auth_user = getattr(user_resp, "user", None)
        if not auth_user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Authentication failed: {exc}",
        ) from exc

    profile_resp = (
        db.table("profiles")
        .select("*")
        .eq("id", str(auth_user.id))
        .limit(1)
        .execute()
    )
    rows = profile_resp.data or []
    if not rows:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User profile not initialized",
        )
    p = rows[0]
    return AuthenticatedUser(
        id=str(p["id"]),
        email=p["email"],
        full_name=p["full_name"],
        institution_id=str(p["institution_id"]) if p.get("institution_id") else None,
        institutional_id_number=p.get("institutional_id_number"),
        member_type=p.get("member_type", "student"),
        role=p.get("role", "member"),
        is_super_admin=bool(p.get("is_super_admin", False)),
        verification_status=p.get("verification_status", "unverified"),
        preferred_lang=p.get("preferred_lang", "en"),
    )


def require_verified_user(
    user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    if user.verification_status != "verified":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Identity verification required before performing this action",
        )
    if not user.institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User must belong to an institution",
        )
    return user


def require_staff_or_above(
    user: AuthenticatedUser = Depends(require_verified_user),
) -> AuthenticatedUser:
    if user.role not in ("staff", "security", "admin") and not user.is_super_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Staff, security, or admin role required",
        )
    return user


def require_admin(
    user: AuthenticatedUser = Depends(require_verified_user),
) -> AuthenticatedUser:
    if user.role != "admin" and not user.is_super_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Institution admin role required",
        )
    return user


def assert_same_institution(user: AuthenticatedUser, target_institution_id: str) -> None:
    if user.is_super_admin:
        return
    if not user.institution_id or str(user.institution_id) != str(target_institution_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-institution access denied",
        )
