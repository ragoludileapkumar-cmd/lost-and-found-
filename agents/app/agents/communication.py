import html
import re
from typing import Any

from app.agents.base import AgentContext, BaseAgent


def sanitize_message_body(body: str) -> tuple[str, bool, str | None]:
    trimmed = body.strip()
    if not trimmed:
        return "", False, "Message body cannot be empty"
    if len(trimmed) > 2000:
        return "", False, "Message exceeds 2000 character limit"

    # Strip HTML tags and escape
    no_tags = re.sub(r"<[^>]+>", "", trimmed)
    sanitized = html.unescape(no_tags).strip()
    if not sanitized:
        return "", False, "Message contained only unsupported markup"
    return sanitized, True, None


class CommunicationAgent(BaseAgent):
    name = "communication"

    def run(self, ctx: AgentContext, body: str) -> dict[str, Any]:
        sanitized, ok, reason = sanitize_message_body(body)
        if not ok:
            raise ValueError(reason or "Invalid message")
        return {
            "sanitized_body": sanitized,
            "model_or_mode": "message-sanitizer",
            "is_demo": False,
        }
