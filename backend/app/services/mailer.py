"""Outgoing email. Resend in production; logs in development; captured in tests.

Sending never raises: a failed send is logged and reported as False, so a
provider outage or quota limit cannot break sign-up, password reset or invites.
"""

from dataclasses import dataclass
from html import escape
from typing import Protocol

import httpx
import structlog

log = structlog.get_logger()


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    text: str
    html: str


class Mailer(Protocol):
    async def send(self, email: Email) -> bool:
        """Return True when the provider accepted the email."""
        ...


class ConsoleMailer:
    """Development only: prints the email (including links) to the API logs."""

    async def send(self, email: Email) -> bool:
        log.info("email_dev_output", to=email.to, subject=email.subject, text=email.text)
        return True


class ResendMailer:
    def __init__(self, api_key: str, sender: str) -> None:
        self.api_key = api_key
        self.sender = sender

    async def send(self, email: Email) -> bool:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={
                        "from": self.sender,
                        "to": [email.to],
                        "subject": email.subject,
                        "text": email.text,
                        "html": email.html,
                    },
                )
        except httpx.HTTPError as exc:
            # No address or content in the log: only what helps diagnose the outage.
            log.error("email_send_failed", error=type(exc).__name__, subject=email.subject)
            return False
        if resp.status_code >= 400:
            log.error("email_send_failed", status=resp.status_code, subject=email.subject)
            return False
        return True


def _build(to: str, subject: str, intro: str, link: str, cta: str, outro: str) -> Email:
    text = f"{intro}\n\n{cta}: {link}\n\n{outro}\n\n— OneJobHub"
    html = (
        f"<p>{escape(intro)}</p>"
        f'<p><a href="{escape(link)}">{escape(cta)}</a></p>'
        f"<p style='color:#666'>{escape(outro)}</p><p>— OneJobHub</p>"
    )
    return Email(to=to, subject=subject, text=text, html=html)


def verify_email_message(to: str, link: str, hours: int) -> Email:
    return _build(
        to,
        "Confirma tu email en OneJobHub",
        "Gracias por registrarte en OneJobHub. Confirma tu dirección de email para empezar.",
        link,
        "Confirmar email",
        f"El enlace caduca en {hours} horas. Si no creaste esta cuenta, ignora este mensaje.",
    )


def account_exists_message(to: str, login_link: str, reset_link: str) -> Email:
    return _build(
        to,
        "Intento de registro en OneJobHub",
        "Alguien ha intentado crear una cuenta con tu email, pero ya tienes una. "
        f"Si has olvidado tu contraseña, puedes restablecerla aquí: {reset_link}",
        login_link,
        "Iniciar sesión",
        "Si no fuiste tú, puedes ignorar este mensaje.",
    )


def invitation_message(to: str, link: str, hours: int) -> Email:
    return _build(
        to,
        "Te han invitado a OneJobHub",
        "Se ha creado una cuenta de OneJobHub con este email. Para empezar, elige tu contraseña.",
        link,
        "Elegir contraseña",
        f"El enlace caduca en {hours} horas. Si no esperabas esta invitación, ignora este mensaje.",
    )


def reset_password_message(to: str, link: str, minutes: int) -> Email:
    return _build(
        to,
        "Restablece tu contraseña de OneJobHub",
        "Hemos recibido una solicitud para restablecer tu contraseña.",
        link,
        "Restablecer contraseña",
        f"El enlace caduca en {minutes} minutos. Si no lo pediste, ignora este mensaje.",
    )
