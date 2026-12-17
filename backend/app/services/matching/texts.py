"""What we tell each AI provider about the candidate and the offers (data minimisation, ADR-0006).

- Voyage (embeddings) only gets job titles, skills and years of experience. By default it may use
  submitted content to train its models, so it never receives names, contact details, employers,
  schools, locations or free text from the CV.
- Claude (scoring) gets the professional profile without name, email, phone or links.
"""

import hashlib
import json
from collections.abc import Iterable

from app.models import Job
from app.schemas.cv import CvProfile, PreferencesData
from app.services.jobs.normalize import fold

_EMBED_DESCRIPTION_CHARS = 1500
_SCORE_DESCRIPTION_CHARS = 12_000
_LEXICAL_DESCRIPTION_CHARS = 3000


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


# ── Candidate ──────────────────────────────────────────────────────────


def search_roles(profile: CvProfile, preferences: PreferencesData) -> list[str]:
    """Job titles to search for: the user's choice or, without one, their latest position."""
    roles = [r.strip() for r in preferences.roles if r.strip()]
    if roles:
        return roles
    if profile.experience:
        return [profile.experience[0].title]
    return []


def candidate_for_embedding(profile: CvProfile, preferences: PreferencesData) -> str:
    """Professional keywords only. The headline is left out because people often write their
    employer in it ("Backend Developer at Acme")."""
    titles = dict.fromkeys(
        [*search_roles(profile, preferences), *(e.title for e in profile.experience)]
    )
    lines = [f"Roles: {', '.join(titles)}", f"Skills: {', '.join(profile.skills)}"]
    if profile.total_years_experience is not None:
        lines.append(f"Years of experience: {profile.total_years_experience:g}")
    return "\n".join(lines)


def candidate_for_scoring(profile: CvProfile, preferences: PreferencesData) -> str:
    data = {
        "profile": profile.model_dump(
            exclude={"full_name", "email", "phone", "links"}, exclude_none=True
        ),
        "search_preferences": preferences.model_dump(
            include={"roles", "locations", "remote", "min_salary", "spoken_languages", "schedule"},
            exclude_none=True,
        ),
    }
    # Deterministic output: it is the cached prefix of every scoring call.
    return json.dumps(data, ensure_ascii=False, sort_keys=True, indent=1)


# ── Offers ─────────────────────────────────────────────────────────────


def job_for_embedding(job: Job) -> str:
    parts = [job.title, ", ".join(job.tags), job.description[:_EMBED_DESCRIPTION_CHARS]]
    return "\n".join(p for p in parts if p)


def job_for_scoring(job: Job) -> str:
    lines = [f"Title: {job.title}", f"Company: {job.company}", f"Location: {job.location}"]
    if job.countries:
        lines.append(f"Countries: {', '.join(job.countries)}")
    lines.append(f"Work mode: {job.remote}")
    if job.employment_type:
        lines.append(f"Type: {job.employment_type}")
    if job.salary_min or job.salary_max:
        low, high = job.salary_min or "?", job.salary_max or "?"
        lines.append(f"Salary: {low}-{high} {job.salary_currency} per {job.salary_period}")
    lines.append(f"Description:\n{job.description[:_SCORE_DESCRIPTION_CHARS]}")
    return "\n".join(lines)


# ── Keyword similarity (no AI) ─────────────────────────────────────────


# Different names for the same job, in the two languages of the offers.
_DEVELOPER_WORDS = (
    "engineer dev programmer ingeniero ingeniera "
    "desarrollador desarrolladora programador programadora"
)
_SAME_ROLE = dict.fromkeys(_DEVELOPER_WORDS.split(), "developer")


def _title_words(title: str) -> set[str]:
    return {_SAME_ROLE.get(word, word) for word in fold(title).split()}


class KeywordRanker:
    """Cheap similarity between 0 and 1. It replaces embeddings when Voyage is not available and
    decides which offers are embedded first when its rate limit is low."""

    def __init__(self, roles: Iterable[str], skills: Iterable[str]) -> None:
        self.roles = [words for r in roles if (words := _title_words(r))]
        self.skills = [s for s in (fold(skill) for skill in skills) if s]

    def score(self, job: Job) -> float:
        title = _title_words(job.title)
        role = max((len(r & title) / len(r) for r in self.roles), default=0.0)
        text = f" {fold(job.title)} {fold(' '.join(job.tags))} "
        text += f"{fold(job.description[:_LEXICAL_DESCRIPTION_CHARS])} "
        hits = sum(f" {skill} " in text for skill in self.skills)
        # Six matching skills are already a strong signal; long CVs must not be penalised.
        skills = hits / min(len(self.skills), 6) if self.skills else 0.0
        return 0.6 * role + 0.4 * min(skills, 1.0)
