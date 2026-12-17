"""Consent to process the CV with AI (GDPR art. 6.1.a and 7)."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models import Consent, ConsentKind

# Changing who receives the data needs a new version, and so a new consent.
# 2026-12: Voyage AI added; later removed (ADR-0008). Removing a recipient narrows the
# processing, so consents to this version stay valid and the version is kept.
PRIVACY_POLICY_VERSION = "2026-12"


class ConsentRequired(AppError):
    status_code, code = 400, "consent_required"
    message = "Consent to process your CV is required."


async def ensure_cv_consent(session: AsyncSession, user_id: uuid.UUID, consent: bool) -> None:
    """Record the consent given now, or check that there is a previous one still valid."""
    existing = await session.scalar(
        select(Consent.id).where(
            Consent.user_id == user_id,
            Consent.kind == ConsentKind.CV_PROCESSING,
            Consent.policy_version == PRIVACY_POLICY_VERSION,
            Consent.revoked_at.is_(None),
        )
    )
    if existing:
        return
    if not consent:
        raise ConsentRequired()
    session.add(
        Consent(
            user_id=user_id,
            kind=ConsentKind.CV_PROCESSING,
            policy_version=PRIVACY_POLICY_VERSION,
        )
    )
