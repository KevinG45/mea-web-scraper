import logging
import re
import unicodedata
from urllib.parse import urljoin

import requests


def sanitize_text(s: str) -> str:
    """Remove lone surrogate characters that cause UnicodeEncodeError.

    Lone surrogates (e.g. \\ud83c from emoji in source HTML) are invalid in
    UTF-8 / UTF-16 proper and crash json.dumps / file writes with
    UnicodeEncodeError.  This encodes through 'surrogatepass' and back to
    strip them cleanly without data loss.
    """
    if not s:
        return ""
    try:
        return s.encode("utf-16", "surrogatepass").decode("utf-16")
    except Exception:
        # Ultra-safe fallback: drop any character that isn't a valid unicode scalar
        return "".join(ch for ch in s if unicodedata.category(ch) != "Cs")


def decode_email(raw_text: str) -> list[str]:
    """Decode obfuscated email strings from MEA pages.

    Handles:
    - [dot] / [at] obfuscation
    - Comma, pipe (|), and conjunction ("and") separators between addresses
    - Stray bracket artifacts: [ ] from raw HTML format
    - Newline characters embedded in tokens
    - Working-hours or other non-email text that leaked into the field
    - Emails wrapped in parentheses (preserved rather than stripped)
    """
    if not raw_text:
        return []

    # Replace obfuscation markers
    decoded = raw_text.replace("[dot]", ".").replace("[at]", "@")

    # Split on comma, pipe, and the word 'and' used as a separator.
    # Tab/newline also delimit tokens safely.
    tokens = re.split(r"[,|\t\n]|\s+and\s+", decoded)

    # Also use regex-extraction as a secondary pass to catch any
    # emails that slipped through (e.g. missing separator between two addresses).
    EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")

    cleaned: list[str] = []
    seen: set[str] = set()

    def _add(candidate: str):
        if candidate and candidate not in seen:
            seen.add(candidate)
            cleaned.append(candidate)

    for token in tokens:
        # Strip stray brackets, newlines, and surrounding whitespace
        token = token.replace("[", "").replace("]", "").replace("\n", " ").strip()

        # Remove parenthetical labels like "(Ambassador)" or "(HOC)" but ONLY
        # when the parenthetical does NOT itself contain an '@' (which would
        # mean the email is wrapped in parens — we want to keep that).
        token = re.sub(r"\(\s*[^@()]*?\s*\)", "", token).strip()
        # Strip any remaining bare parens
        token = token.replace("(", " ").replace(")", " ").strip()

        if "@" not in token:
            continue

        # Pull every valid email shape from the token (handles tokens that
        # still contain two addresses glued together or trailing punctuation).
        for match in EMAIL_RE.findall(token):
            _add(match)

    return cleaned


# --- Schedule / working-hours text recognizer --------------------------------
# Matches day names, "Working Hours", and common time-of-day patterns — used to
# discard stray schedule text that bleeds into address_line2 or fax fields.
SCHEDULE_PAT = re.compile(
    r"\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b"
    r"|Working\s+Hours?"
    r"|\d{1,2}[:.]\d{2}\s*(?:AM|PM|am|pm|hrs)"
    r"|\b\d{3,4}\s*hrs?\b",
    re.IGNORECASE,
)


def looks_like_schedule(text: str) -> bool:
    """Return True if the text contains day names, 'Working Hours', or a time pattern."""
    if not text:
        return False
    return bool(SCHEDULE_PAT.search(text))


# --- Ambassador title normalization ------------------------------------------
_TITLE_ALIASES = {
    "ambassador of india": "Ambassador",
    "ambassador": "Ambassador",
    "high commissioner of india": "High Commissioner",
    "high commissioner": "High Commissioner",
    "acting high commissioner": "Acting High Commissioner",
    "consul general of india": "Consul General",
    "consul general": "Consul General",
    "charge d' affaires": "Chargé d'Affaires a.i.",
    "charge d'affaires": "Chargé d'Affaires a.i.",
    "charg\u00e9 d'affaires": "Chargé d'Affaires a.i.",
    "charg\u00e9 d' affaires": "Chargé d'Affaires a.i.",
    "charge d'affaires a.i.": "Chargé d'Affaires a.i.",
    "charg\u00e9 d'affaires a.i.": "Chargé d'Affaires a.i.",
}


def normalize_title(title: str) -> str:
    """Canonicalize common ambassador/head-of-mission titles.

    - Strips trailing ':' and '*'
    - Preserves any trailing parenthetical (e.g. "(Concurrently accredited to Uruguay)")
    - Maps common variants to a canonical form
    """
    if not title:
        return ""
    t = title.strip().rstrip(":*").strip()

    # Separate a trailing parenthetical note so we can normalize just the core title.
    note = ""
    m = re.match(r"^(.*?)(\s*\(.+\))\s*$", t)
    if m:
        t, note = m.group(1).strip(), m.group(2).strip()

    # Collapse multiple spaces
    t = re.sub(r"\s+", " ", t)
    # Fix ALL-CAPS variants
    if t.isupper():
        t = t.title()

    key = t.lower()
    canonical = _TITLE_ALIASES.get(key, t)

    if note:
        return f"{canonical} {note}".strip()
    return canonical


# --- Ambassador name honorific normalization ---------------------------------
_HONORIFIC_FIXES = [
    (re.compile(r"^\s*H\.?\s*E\.?\s*[:,.]?\s*", re.IGNORECASE), ""),      # drop leading H.E.
    (re.compile(r"(^|\s)Sh\.\s*", re.IGNORECASE), r"\1Shri "),              # Sh. -> Shri
]


def normalize_honorific(name: str) -> str:
    """Normalize honorifics in a person's name.

    - Drop leading 'H.E.' (it's an address form, not part of the name).
    - Expand 'Sh.' to 'Shri'.
    - Collapse repeated whitespace.
    """
    if not name:
        return ""
    cleaned = name
    for pat, repl in _HONORIFIC_FIXES:
        cleaned = pat.sub(repl, cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


# --- Role / person disambiguation (title vs name swap) -----------------------
_ROLE_WORDS = {
    "ambassador",
    "high commissioner",
    "consul general",
    "consul",
    "charg\u00e9 d'affaires",
    "charge d'affaires",
    "acting high commissioner",
}
_NAME_HONORIFICS = {"shri", "smt", "mr", "mr.", "ms", "ms.", "dr", "dr.", "h.e.", "he", "sh.", "sh"}


def looks_like_role(text: str) -> bool:
    if not text:
        return False
    low = text.strip().lower().rstrip(":").rstrip(".")
    return any(role in low for role in _ROLE_WORDS)


def looks_like_person_name(text: str) -> bool:
    if not text:
        return False
    low = text.strip().lower()
    first_token = low.split()[0] if low else ""
    if first_token in _NAME_HONORIFICS:
        return True
    # Heuristic: 2+ capitalized words and no role keyword.
    words = text.strip().split()
    caps = sum(1 for w in words if w[:1].isupper())
    return caps >= 2 and not looks_like_role(text)


# --- Fax field post-processing -----------------------------------------------
def clean_fax_field(fax: str) -> tuple[str, list[str]]:
    """Scrub the fax field of non-fax contamination.

    Returns (cleaned_fax, leaked_emails). Leaked emails should be merged back
    into emails_raw by the caller.

    Behaviour:
    - If the fax text contains '@', extract those emails into the second
      return value and remove them from the fax string.
    - Drop anything after the first newline, 'Working Hours', or a schedule-like
      pattern (day/time), keeping only the leading phone/fax number(s).
    """
    if not fax:
        return "", []

    leaked = re.findall(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", fax)
    cleaned = re.sub(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", "", fax)

    # Cut at the first newline
    cleaned = cleaned.split("\n", 1)[0]
    # Cut at the first schedule-like marker
    m = SCHEDULE_PAT.search(cleaned)
    if m:
        cleaned = cleaned[: m.start()]

    # Tidy stray punctuation left from removed segments
    cleaned = re.sub(r"[\s,;|]+$", "", cleaned).strip()
    cleaned = re.sub(r"^[\s,;|]+", "", cleaned).strip()

    # If the remaining string contains no digits, treat the field as empty.
    if not re.search(r"\d", cleaned):
        cleaned = ""

    return cleaned, leaked


# --- Mission-name helpers ----------------------------------------------------
def extract_city_from_mea_url(mea_page_url: str) -> str:
    """Pull the country slug from a MEA mission URL like
    'https://www.mea.gov.in/indian-mission.htm?64/Egypt' -> 'Egypt'."""
    if not mea_page_url:
        return ""
    from urllib.parse import urlparse

    query = urlparse(mea_page_url).query or ""
    # Query format is '64/Egypt' or similar.
    parts = query.split("/", 1)
    if len(parts) == 2:
        slug = parts[1].replace("_", " ").strip()
        return slug
    return ""


def ensure_mission_city(mission_name: str, mea_page_url: str) -> str:
    """Append the city/country to a generic mission name if missing.

    Examples:
      'Embassy of India' + URL ending '?30/Brazil' -> 'Embassy of India, Brazil'
      'High Commission of India' -> 'High Commission of India, <country>'
    Non-generic names are returned unchanged.
    """
    if not mission_name:
        return mission_name
    core = mission_name.strip().rstrip(",").strip()
    generic = {
        "embassy of india",
        "high commission of india",
        "consulate general of india",
        "consulate of india",
        "indian mission",
    }
    if core.lower() in generic:
        city = extract_city_from_mea_url(mea_page_url)
        if city:
            return f"{core}, {city}"
    return mission_name


def slugify(name: str) -> str:
    if not name:
        return ""
    lowered = name.lower().replace(" ", "_")
    return re.sub(r"[^a-z0-9_]", "", lowered)


def derive_mission_type(mission_name: str) -> str:
    if not mission_name:
        return "Mission"
    name = mission_name.lower()
    if "high commission" in name:
        return "High Commission"
    if "consulate general" in name:
        return "Consulate General"
    if "consulate" in name:
        return "Consulate"
    if "embassy" in name:
        return "Embassy"
    return "Mission"


def download_image(url: str, save_path: str, headers: dict) -> bool:
    try:
        if not url:
            return False
        response = requests.get(url, headers=headers, timeout=15, stream=True)
        if response.status_code == 200:
            with open(save_path, "wb") as file_handle:
                for chunk in response.iter_content(chunk_size=8192):
                    file_handle.write(chunk)
            return True
        logging.error("Image download failed (%s): %s", response.status_code, url)
        return False
    except Exception as exc:
        logging.error("Image download exception: %s", exc)
        return False


def resolve_url(base_url: str, path: str) -> str:
    if not path:
        return ""
    if path.startswith("http"):
        return path
    return urljoin(base_url, path)


def log_event(logger, level: str, country: str, message: str):
    line = f"[{level}] [{country}] {message}"
    level_upper = (level or "INFO").upper()
    if level_upper == "ERROR":
        logger.error(line)
    elif level_upper == "WARNING":
        logger.warning(line)
    else:
        logger.info(line)
    # NOTE: No print() here — the logger's StreamHandler already writes to stdout.
