import base64
import hashlib
import hmac
import json
from typing import Any


def _canonical_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def sign_receipt_payload(payload: dict[str, Any], secret: str) -> str:
    """Create a URL-safe HMAC-SHA256 token for a QR receipt payload."""
    body = _canonical_json(payload).encode("utf-8")
    body_b64 = base64.urlsafe_b64encode(body).decode("ascii").rstrip("=")
    sig = hmac.new(secret.encode("utf-8"), body_b64.encode("ascii"), hashlib.sha256).digest()
    sig_b64 = base64.urlsafe_b64encode(sig).decode("ascii").rstrip("=")
    return f"{body_b64}.{sig_b64}"


def verify_receipt_token(token: str, secret: str) -> tuple[bool, dict[str, Any] | None]:
    """Verify a QR receipt token signature and decode its payload."""
    if not token or "." not in token:
        return False, None
    try:
        body_b64, sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(
            secret.encode("utf-8"), body_b64.encode("ascii"), hashlib.sha256
        ).digest()
        expected_b64 = base64.urlsafe_b64encode(expected_sig).decode("ascii").rstrip("=")
        if not hmac.compare_digest(sig_b64, expected_b64):
            return False, None
        padded = body_b64 + "=" * (-len(body_b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
        return True, payload
    except Exception:
        return False, None
