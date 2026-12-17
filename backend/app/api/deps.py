"""FastAPI dependencies. Tests override get_session, get_mailer and get_google_client."""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.db import SessionLocal, get_session
from app.core.errors import FeatureDisabled, Forbidden, NotAuthenticated
from app.core.middleware import ACCESS_COOKIE
from app.core.security import decode_access_token
from app.models import EMBEDDING_DIMENSIONS, User, UserRole
from app.services.auth_service import AuthService
from app.services.cv_extraction import ClaudeCvExtractor, CvExtractor
from app.services.google_oauth import GoogleClient, GoogleOAuth
from app.services.jobs.http import JobHttp, build_client
from app.services.jobs.registry import build_sources
from app.services.mailer import ConsoleMailer, Mailer, ResendMailer
from app.services.matching.embeddings import VoyageEmbedder
from app.services.matching.scoring import ClaudeJobScorer
from app.services.matching.service import MatchRunner

SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionDep = Annotated[AsyncSession, Depends(get_session)]


@lru_cache
def _build_mailer(api_key: str, sender: str) -> Mailer:
    return ResendMailer(api_key, sender) if api_key else ConsoleMailer()


def get_mailer(settings: SettingsDep) -> Mailer:
    return _build_mailer(settings.resend_api_key, settings.email_from)


def get_google_client(settings: SettingsDep) -> GoogleClient:
    if not settings.google_enabled:
        raise FeatureDisabled("Google sign-in is not configured.")
    return GoogleOAuth(settings)


def get_auth_service(
    session: SessionDep, settings: SettingsDep, mailer: Annotated[Mailer, Depends(get_mailer)]
) -> AuthService:
    return AuthService(session, settings, mailer)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


async def get_current_user(
    request: Request, settings: SettingsDep, service: AuthServiceDep
) -> User:
    token = request.cookies.get(ACCESS_COOKIE)
    user_id = decode_access_token(token, settings) if token else None
    if user_id is None:
        raise NotAuthenticated()
    return await service.get_active_user(user_id)


CurrentUser = Annotated[User, Depends(get_current_user)]


async def get_admin_user(user: CurrentUser, settings: SettingsDep) -> User:
    # Both checks: the stored role, and the setting, so removing an email takes effect at once.
    if user.role != UserRole.ADMIN or user.email not in settings.admin_email_set:
        raise Forbidden()
    return user


AdminUser = Annotated[User, Depends(get_admin_user)]


@lru_cache
def _build_extractor(api_key: str, model: str) -> CvExtractor:
    # One shared client (connection pool) per key/model, not one per request.
    return ClaudeCvExtractor(Settings(anthropic_api_key=api_key, ai_model_extraction=model))


def get_cv_extractor(settings: SettingsDep) -> CvExtractor | None:
    if not settings.ai_enabled:
        return None
    return _build_extractor(settings.anthropic_api_key, settings.ai_model_extraction)


_match_runner: MatchRunner | None = None


def get_match_runner(settings: SettingsDep) -> MatchRunner | None:
    """One runner (and its connection pools) for the whole process, built on first use."""
    global _match_runner
    if not settings.ai_enabled:
        return None
    if _match_runner is None:
        embedder = (
            VoyageEmbedder(settings.voyage_api_key, settings.voyage_model, EMBEDDING_DIMENSIONS)
            if settings.voyage_api_key
            else None
        )
        sources = build_sources(settings, JobHttp(build_client()))
        _match_runner = MatchRunner(
            SessionLocal, sources, ClaudeJobScorer(settings), embedder, settings
        )
    return _match_runner
