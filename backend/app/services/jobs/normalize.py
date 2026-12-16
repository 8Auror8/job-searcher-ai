"""Text, location and fingerprint normalisation shared by all sources (HU-302)."""

import hashlib
import re
import unicodedata
from html import unescape
from html.parser import HTMLParser
from typing import Literal

_BLOCK_TAGS = {"p", "div", "br", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "tr"}
_SKIP_TAGS = {"script", "style"}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _SKIP_TAGS:
            self._skip += 1
        elif tag == "li":
            self.parts.append("\n- ")
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP_TAGS:
            self._skip = max(0, self._skip - 1)
        elif tag == "li" or tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)


def clean_text(value: str) -> str:
    """Single line, no HTML entities, no control characters."""
    value = "".join(c if c.isprintable() else " " for c in unescape(value))
    return re.sub(r"\s+", " ", value).strip()


def html_to_text(value: str | None, *, escaped: bool = False) -> str:
    """Plain text from job HTML. We never store or show third-party HTML (XSS)."""
    if not value:
        return ""
    parser = _TextExtractor()
    parser.feed(unescape(value) if escaped else value)
    parser.close()
    lines = (clean_text(line) for line in "".join(parser.parts).splitlines())
    return "\n".join(line for line in lines if line and line != "-")


def fold(value: str) -> str:
    """Lowercase, accent-free words separated by single spaces."""
    value = unicodedata.normalize("NFKD", value)
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^\w+#]+", " ", value.casefold()).strip()


# ── Location ───────────────────────────────────────────────────────────

_REMOTE = re.compile(r"\b(?:fully remote|remote|remoto|teletrabajo|home based|distributed)\b")
_HYBRID = re.compile(r"\b(?:hybrid|hibrido|hibrida)\b")
_SPAIN = re.compile(
    r"\b(?:spain|espana|madrid|barcelona|valencia|sevilla|seville|malaga|bilbao|zaragoza|"
    r"alicante|murcia|granada|valladolid|palma de mallorca|las palmas|a coruna|vigo|gijon|"
    r"oviedo|santander|pamplona|san sebastian|donostia|tenerife|cataluna|catalonia|andalucia)\b"
)
# Regions that include a person living in Spain.
_OPEN_REGION = re.compile(
    r"\b(?:worldwide|anywhere|global|globally|international|europe|european union|eu|eea|emea)\b"
)


def detect_remote(text: str) -> Literal["remote", "hybrid", "unknown"]:
    folded = fold(text)
    if _HYBRID.search(folded):
        return "hybrid"
    return "remote" if _REMOTE.search(folded) else "unknown"


def open_to_spain(location: str, countries: list[str], remote: str) -> bool:
    """Whether someone living in Spain can take the job: it is in Spain, or it is remote and its
    region includes Spain (or it has no restriction at all)."""
    text = fold(" | ".join([location, *countries]))
    if _SPAIN.search(text):
        return True
    if remote != "remote":
        return False
    return bool(_OPEN_REGION.search(text)) or not _REMOTE.sub("", text).strip()


# ── Deduplication ──────────────────────────────────────────────────────

# Only markers that say nothing about the role: "(m/w/d)", "(H/F)", "(remote)"...
_TITLE_NOISE = re.compile(
    r"\((?:[a-z*](?:\s*/\s*[a-z*])+|all genders|remote|remoto|hybrid)\)", re.IGNORECASE
)
_COMPANY_SUFFIX = re.compile(r"\b(?:s l u|s l|s a|slu|sl|sau|sa|inc|ltd|llc|gmbh|ag|bv|plc)$")


def fingerprint(title: str, company: str) -> str | None:
    """Same role at the same company → same value across sources. None if we can't tell."""
    role = fold(_TITLE_NOISE.sub(" ", title))
    firm = _COMPANY_SUFFIX.sub("", fold(company)).strip()
    if not role or not firm:
        return None
    return hashlib.sha256(f"{role}|{firm}".encode()).hexdigest()
