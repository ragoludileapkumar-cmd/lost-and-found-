import smtplib
from email.message import EmailMessage
from typing import Any

from app.agents.base import AgentContext, BaseAgent
from app.config import get_settings


class NotificationAgent(BaseAgent):
    name = "notification"

    def run(
        self,
        ctx: AgentContext,
        recipient_id: str,
        recipient_email: str,
        title: str,
        body: str,
        link_path: str = "/dashboard",
        is_demo: bool = True,
    ) -> dict[str, Any]:
        settings = get_settings()
        if ctx.db is not None:
            ctx.db.table("notifications").insert(
                {
                    "institution_id": ctx.institution_id,
                    "recipient_id": recipient_id,
                    "title": title,
                    "body": body,
                    "link_path": link_path,
                    "read": False,
                    "is_demo": is_demo,
                }
            ).execute()

        delivery_mode = "smtp" if settings.smtp_host else "demo"
        email_status = "demo_queued"

        if settings.smtp_host and not is_demo:
            try:
                msg = EmailMessage()
                msg["Subject"] = title
                msg["From"] = settings.smtp_from
                msg["To"] = recipient_email
                msg.set_content(f"{body}\n\nOpen in app: {link_path}")
                with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=5) as server:
                    if settings.smtp_user and settings.smtp_password:
                        server.starttls()
                        server.login(settings.smtp_user, settings.smtp_password)
                    server.send_message(msg)
                email_status = "sent"
            except Exception:
                email_status = "demo_queued"

        if ctx.db is not None and recipient_email:
            ctx.db.table("email_outbox").insert(
                {
                    "institution_id": ctx.institution_id,
                    "recipient_email": recipient_email,
                    "subject": title,
                    "body": body,
                    "delivery_mode": delivery_mode,
                    "status": email_status,
                }
            ).execute()

        return {
            "notified_user_id": recipient_id,
            "email_status": email_status,
            "model_or_mode": "realtime+outbox",
            "is_demo": is_demo,
        }
