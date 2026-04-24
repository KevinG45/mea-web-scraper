import asyncio
import logging
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

from bs4 import BeautifulSoup
import requests
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from playwright.async_api import async_playwright

from config import (
    BASE_URL,
    DELAY_AFTER_NEW_TAB,
    DELAY_AFTER_POPUP,
    DELAY_BETWEEN_COUNTRIES,
    ELEMENT_WAIT_TIMEOUT,
    HEADLESS,
    IMAGE_DOWNLOAD_HEADERS,
    IMAGES_DIR_AMBASSADORS,
    IMAGES_DIR_MISSIONS,
    LOG_FILE,
    MAX_RETRIES,
    OUTPUT_DIR,
    PAGE_LOAD_TIMEOUT,
    RETRY_DELAY,
)
from exporters import export_csv, export_excel, export_json, get_versioned_log_path
from utils import (
    clean_fax_field,
    decode_email,
    derive_mission_type,
    download_image,
    ensure_mission_city,
    log_event,
    looks_like_person_name,
    looks_like_role,
    looks_like_schedule,
    normalize_honorific,
    normalize_title,
    resolve_url,
    sanitize_text,
    slugify,
)


SCHEMA_FIELDS = [
    "country_name",
    "mea_page_url",
    "mission_name",
    "mission_type",
    "address_line1",
    "address_line2",
    "working_hours",
    "phone_numbers",
    "emergency_phone",
    "fax",
    "emails_raw",
    "emails_decoded",
    "ambassador_title",
    "ambassador_name_mea",
    "head_of_chancery",
    "external_website_url",
    "mission_building_image_url",
    "mission_building_image_path",
    "ambassador_name_external",
    "ambassador_photo_url",
    "ambassador_photo_path",
    "scrape_status",
    "error_notes",
    "scrape_timestamp",
]


# ASP.NET ID prefix for all mission post elements (legacy — site was redesigned)
ID_PREFIX = "ContentPlaceHolder1_MissionPost1_"


def find_by_id_suffix(soup: BeautifulSoup, suffix: str) -> str:
    """Find any element whose ID ends with the given suffix and return its text."""
    tag = soup.find(id=f"{ID_PREFIX}{suffix}")
    if tag:
        return tag.get_text(strip=True)
    return ""


def extract_all_from_text(full_text: str) -> dict:
    """Full-text extraction fallback: parse rendered page text with regex.

    This handles the redesigned MEA site where contact data is AJAX-loaded
    and no longer has ASP.NET element IDs.
    """
    result = {
        "working_hours": "",
        "phone_numbers": "",
        "emergency_phone": "",
        "fax": "",
        "emails_raw": "",
        "ambassador_title": "",
        "ambassador_name": "",
        "head_of_chancery": "",
    }
    lines = full_text.splitlines()

    for i, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        low = stripped.lower()

        # Working hours
        if "working hours" in low and not result["working_hours"]:
            # Take this line and possibly the next non-empty line
            parts = [stripped]
            for j in range(i + 1, min(i + 4, len(lines))):
                nxt = lines[j].strip()
                if nxt and "contact" not in nxt.lower() and len(nxt) < 200:
                    parts.append(nxt)
                    break
            result["working_hours"] = " ".join(parts)

        # Phone numbers — lines starting with country code patterns
        if not result["phone_numbers"]:
            phone_match = re.match(r'^[+\d(][\d\s\-/().,]+$', stripped)
            if phone_match and len(stripped) > 5:
                # Check context: previous non-empty line should mention phone/tel
                for k in range(i - 1, max(i - 4, -1), -1):
                    prev = lines[k].strip().lower()
                    if prev:
                        if any(w in prev for w in ('phone', 'tel', 'contact')):
                            result["phone_numbers"] = stripped
                        break

        # Fax
        if not result["fax"]:
            fax_match = re.match(r'(?:fax\s*[:\-]?\s*)(.+)', stripped, re.IGNORECASE)
            if fax_match:
                result["fax"] = fax_match.group(1).strip()

        # Email
        if not result["emails_raw"] and ("[dot]" in stripped or "[at]" in stripped or "@" in stripped):
            email_parts = [stripped]
            for j in range(i + 1, min(i + 8, len(lines))):
                nxt = lines[j].strip()
                if nxt and ("[dot]" in nxt or "[at]" in nxt or "@" in nxt):
                    email_parts.append(nxt)
                elif nxt:
                    break
            result["emails_raw"] = ", ".join(email_parts)

        # Ambassador / High Commissioner
        if not result["ambassador_name"]:
            for prefix in ("Ambassador:", "High Commissioner:", "Consul General:",
                           "Charge d'Affaires:", "Chargé d'Affaires:"):
                if stripped.startswith(prefix) or low.startswith(prefix.lower()):
                    name = stripped.split(":", 1)[1].strip()
                    if name:
                        result["ambassador_title"] = prefix.rstrip(":")
                        result["ambassador_name"] = name
                    break

        # Head of Chancery
        if not result["head_of_chancery"]:
            hoc_match = re.match(r'Head of Chancery\s*[:\-]\s*(.+)', stripped, re.IGNORECASE)
            if hoc_match:
                result["head_of_chancery"] = hoc_match.group(1).strip()

        # Emergency phone
        if not result["emergency_phone"]:
            emerg_match = re.match(r'(?:Emergency\s+(?:Contact\s+)?(?:Number|Phone|Ph)\s*[:\-]?\s*)(.+)',
                                   stripped, re.IGNORECASE)
            if emerg_match:
                result["emergency_phone"] = emerg_match.group(1).strip()

    return result


def normalize_text(value: str) -> str:
    if not value:
        return ""
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch)).lower()


def init_record(country_name: str, mea_page_url: str) -> dict:
    record = {field: "" for field in SCHEMA_FIELDS}
    record["country_name"] = country_name
    record["mea_page_url"] = mea_page_url
    return record


def setup_logging(run_id: str | None = None) -> tuple[logging.Logger, Path]:
    """Initialise a logger whose file is versioned per run.

    When `run_id` is provided, the log file is named
    `scrape_log_<run_id>.txt`.  Otherwise a fresh unused numeric suffix is
    picked (`scrape_log.txt`, `scrape_log_2.txt`, ...).  This guarantees
    no prior run's log is overwritten.

    Returns (logger, log_path).
    """
    logger = logging.getLogger("india_missions_scraper")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    if run_id:
        log_path = Path(OUTPUT_DIR) / f"scrape_log_{run_id}.txt"
    else:
        log_path = get_versioned_log_path(OUTPUT_DIR)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    stream_handler = logging.StreamHandler()
    formatter = logging.Formatter("%(message)s")
    file_handler.setFormatter(formatter)
    stream_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
    return logger, log_path


def write_session_marker(logger: logging.Logger, label: str):
    timestamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    logger.info("=== %s: %s ===", label, timestamp)


def extract_urls(text: str) -> list[str]:
    if not text:
        return []
    matches = re.findall(r"(https?://[^\s'\"<>]+|www\.[^\s'\"<>]+)", text)
    return matches


def choose_external_url(candidates: list[str]) -> str:
    for url in candidates:
        if "mea.gov.in" not in url:
            if url.startswith("www."):
                return f"http://{url}"
            return url
    return ""


def extract_mission_name(soup: BeautifulSoup) -> str:
    # Try the specific ID first
    name = find_by_id_suffix(soup, "contacth3")
    if name:
        return name
    # Fallback: first prominent heading
    for tag in soup.find_all(["h1", "h2", "h3"]):
        text = tag.get_text(strip=True)
        if text:
            return text
    return ""


def extract_address_lines(soup: BeautifulSoup, heading_tag=None, mission_name: str = "") -> tuple[str, str]:
    # Primary: use ASP.NET span IDs
    addr1 = find_by_id_suffix(soup, "lbl1stMissionPostAddress1")
    addr2 = find_by_id_suffix(soup, "lbl1stMissionPostAddress2")
    addr3 = find_by_id_suffix(soup, "lbl1stMissionPostAddress3")
    # Drop any of the 3 address pieces that look like a schedule / working-hours
    # text instead of an address (observed on ~40 records).
    if addr2 and looks_like_schedule(addr2):
        addr2 = ""
    if addr3 and looks_like_schedule(addr3):
        addr3 = ""
    if addr1:
        line1 = addr1
        line2_parts = [p for p in [addr2, addr3] if p]
        line2 = ", ".join(line2_parts) if line2_parts else ""
        return line1, line2

    # Fallback: walk siblings of the heading tag
    if not heading_tag:
        return "", ""
    lines = []
    for sibling in heading_tag.next_siblings:
        if hasattr(sibling, "name") and sibling.name in {"h1", "h2", "h3", "h4", "h5"}:
            break
        text = ""
        if isinstance(sibling, str):
            text = sibling.strip()
        elif getattr(sibling, "get_text", None):
            text = sibling.get_text(strip=True)
        if not text:
            continue
        normalized = normalize_text(text)
        if mission_name and normalize_text(mission_name) == normalized:
            continue
        if "contact information" in normalized or "working hours" in normalized:
            break
        # Skip any sibling that is actually schedule / working-hours text
        if looks_like_schedule(text):
            continue
        if text not in lines:
            lines.append(text)
    if len(lines) >= 2:
        return lines[0], " ".join(lines[1:])
    elif len(lines) == 1:
        return lines[0], ""
    return "", ""


def extract_working_hours(soup: BeautifulSoup) -> str:
    # Primary: use ASP.NET span ID — avoids grabbing nav/footer text
    hours = find_by_id_suffix(soup, "lbl1stMissionPostWorkingHours")
    if hours:
        return hours
    # Fallback: text scan limited to short strings to avoid false nav matches
    for text in soup.stripped_strings:
        if "working hours" in normalize_text(text) and len(text) < 200:
            return text.strip()
    return ""


def extract_contact_info(soup: BeautifulSoup) -> tuple[str, str, str, str]:
    """Extract phone, emergency phone, fax, and raw email from the page.
    Returns (phone_numbers, emergency_phone, fax, emails_raw).
    Uses ASP.NET span IDs first, then falls back to heading sibling traversal."""
    # Primary: direct ID lookup
    phone = find_by_id_suffix(soup, "lbl1stMissionPostPhone")
    fax = find_by_id_suffix(soup, "lbl1stMissionPostFax")
    emails_raw = find_by_id_suffix(soup, "lbl1stMissionPostEMail")
    emergency_phone = ""

    if phone or fax or emails_raw:
        # Always try to split embedded emergency phone before returning
        if phone:
            phone, emergency_phone = _split_emergency_phone(phone)
        return phone, emergency_phone, fax, emails_raw

    # Fallback: walk siblings of the "Contact Information" heading
    contact_tag = None
    for tag in soup.find_all(["h1", "h2", "h3", "h4", "h5"]):
        text = normalize_text(tag.get_text(strip=True))
        if "contact information" in text:
            contact_tag = tag
            break
    if not contact_tag:
        return "", "", "", ""

    lines = []
    for sibling in contact_tag.next_siblings:
        if hasattr(sibling, "name") and sibling.name in {"h1", "h2", "h3", "h4", "h5"}:
            break
        if isinstance(sibling, str):
            text = sibling.strip()
            if text:
                lines.append(text)
        elif getattr(sibling, "get_text", None):
            text = sibling.get_text(separator=" ", strip=True)
            if text:
                lines.append(text)

    phone_numbers = []
    email_lines = []
    for line in lines:
        normalized = normalize_text(line)
        if "emergency contact number" in normalized:
            match = re.search(r":\s*(.+)", line)
            emergency_phone = match.group(1).strip() if match else ""
            continue
        if normalized.startswith("fax") or " fax" in normalized:
            match = re.search(r"fax\s*[:\-]?\s*(.+)", line, re.IGNORECASE)
            raw_fax = match.group(1).strip() if match else ""
            fax = re.split(r"Working\s*Hours?", raw_fax, flags=re.IGNORECASE)[0].strip().rstrip(",")
            continue
        if "[at]" in line or "[dot]" in line or "@" in line:
            email_lines.append(line)
            continue
        numbers = re.findall(r"[+\d][\d\s\-/()]+", line)
        for num in numbers:
            cleaned = num.strip()
            if cleaned:
                phone_numbers.append(cleaned)

    phone_numbers = [p for p in phone_numbers if p and p != emergency_phone]
    phone = " | ".join(dict.fromkeys(phone_numbers))
    emails_raw = " | ".join(email_lines).strip()
    return phone, emergency_phone, fax, emails_raw


def _split_emergency_phone(phone_text: str) -> tuple[str, str]:
    """Extract emergency contact number embedded in phone_numbers text."""
    pat = r",?\s*(?:Emergency\s+(?:Ph|Phone|Contact)(?:\s+Number)?\s*[:\-]?\s*)([+\d][\d\s\-/()]+)"
    m = re.search(pat, phone_text, re.IGNORECASE)
    if m:
        emergency = m.group(1).strip().rstrip(",")
        phone_text = re.sub(pat, "", phone_text, flags=re.IGNORECASE).strip().strip(",").strip()
        return phone_text, emergency
    return phone_text, ""


def extract_ambassador_details(soup: BeautifulSoup) -> tuple[str, str, str]:
    ambassador_title = ""
    ambassador_name = ""
    head_of_chancery = ""

    # Primary: use ASP.NET span IDs
    title_by_id = find_by_id_suffix(soup, "lbl1stMissionPostName")
    name_by_id = find_by_id_suffix(soup, "lbl1stMissionPostPersonName")
    if title_by_id and name_by_id:
        ambassador_title = title_by_id
        ambassador_name = name_by_id
    elif title_by_id:
        ambassador_title = title_by_id

    # Fallback 1: full text scan for "Ambassador: Name" pattern
    if not ambassador_name:
        full_text = soup.get_text("\n")
        for line in full_text.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            normalized = normalize_text(stripped)
            if any(
                key in normalized
                for key in (
                    "ambassador:",
                    "high commissioner:",
                    "consul general:",
                    "consul:",
                    "charge d'affaires:",
                )
            ):
                parts = stripped.split(":", 1)
                if len(parts) == 2:
                    ambassador_title = parts[0].strip()
                    ambassador_name = parts[1].strip()
                    break

    # Fallback 2: bold label + sibling text node
    if not ambassador_name:
        for tag in soup.find_all(["strong", "b"]):
            tag_text = tag.get_text(strip=True)
            tag_norm = normalize_text(tag_text)
            if any(key in tag_norm for key in ("ambassador", "high commissioner", "consul general", "charge d'affaires")):
                ambassador_title = tag_text.rstrip(":")
                next_sib = tag.next_sibling
                if next_sib:
                    name_text = next_sib.strip() if isinstance(next_sib, str) else next_sib.get_text(strip=True)
                    name_text = name_text.lstrip(":. ")
                    if name_text:
                        ambassador_name = name_text
                        break

    # Head of Chancery — ID-first, then text scan
    for _hoc_sfx in ("lbl1stMissionPostHOCName", "lbl1stMissionPostHeadChancery", "lbl1stMissionPostHOC"):
        _v = find_by_id_suffix(soup, _hoc_sfx)
        if _v:
            head_of_chancery = _v
            break
    if not head_of_chancery:
        full_text = soup.get_text("\n")
        for line in full_text.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            match = re.match(r"Head of Chancery\s*[:\-]\s*(.+)", stripped, re.IGNORECASE)
            if match:
                head_of_chancery = match.group(1).strip()
                break
    return ambassador_title, ambassador_name, head_of_chancery


def extract_external_button_url(soup: BeautifulSoup) -> str:
    # Primary: use the ASP.NET link ID
    link = soup.find(id=f"{ID_PREFIX}aContactWebsite")
    if link:
        href = link.get("href", "").strip()
        if href and href != "#":
            return href
    # Fallback: scan all links/buttons for external URLs
    candidates = []
    for tag in soup.find_all(["a", "button"]):
        for attr in ("href", "onclick"):
            value = tag.get(attr, "")
            candidates.extend(extract_urls(value))
        candidates.extend(extract_urls(tag.get_text(" ", strip=True)))
    return choose_external_url(candidates)


def extract_building_image_url(soup: BeautifulSoup, base_url: str, heading_tag=None) -> str:
    # Primary: use the ASP.NET banner image ID
    image_tag = soup.find(id=f"{ID_PREFIX}imgBanner")
    if not image_tag and heading_tag:
        image_tag = heading_tag.find_next("img")
    # Removed bare soup.find("img") fallback — it returns the MEA logo/header
    # instead of the mission building photo, polluting the data.
    if not image_tag:
        return ""
    return resolve_url(base_url, image_tag.get("src", ""))


async def find_external_click_target(page, external_url: str):
    if not external_url:
        return None
    parsed = urlparse(external_url)
    domain = parsed.netloc or external_url.replace("http://", "").replace("https://", "")
    selectors = [
        f"a[href*=\"{domain}\"]",
        f"a:has-text(\"{domain}\")",
        f"button:has-text(\"{domain}\")",
        f"a[href*=\"{external_url}\"]",
    ]
    for selector in selectors:
        locator = page.locator(selector)
        if await locator.count() > 0:
            return locator.first
    return None


def extract_external_ambassador(soup: BeautifulSoup) -> tuple[str, str]:
    """Extract ambassador name and photo from external embassy website."""
    name = ""
    photo_url = ""

    def _src(img):
        return img.get("src") or img.get("data-src") or img.get("data-lazy-src") or ""

    skip = {"ambassador", "high commissioner", "profile", "view profile", "ambassador's desk"}

    # Pattern A: div.ambassadorDetails > p.ambassadorName
    amb_det = soup.find("div", class_="ambassadorDetails")
    if amb_det:
        ntag = amb_det.find("p", class_="ambassadorName")
        if ntag:
            ds = ntag.find("span", class_="designation")
            if ds:
                ds.decompose()
            name = ntag.get_text(strip=True)
        if not name:
            for p in amb_det.find_all("p"):
                t = p.get_text(strip=True)
                if t and normalize_text(t) not in skip:
                    name = t
                    break

    # Pattern B: div.profileInfoCont > p after heading
    if not name:
        pc = soup.find("div", class_="profileInfoCont")
        if pc:
            found_head = False
            for child in pc.children:
                t = child.get_text(strip=True) if hasattr(child, "get_text") else str(child).strip()
                if not t:
                    continue
                n = normalize_text(t)
                if any(k in n for k in ("ambassador", "high commissioner", "desk")):
                    found_head = True
                    continue
                if found_head and len(t) > 3:
                    name = t
                    break

    # Pattern C: div.ambassadorBox
    if not name:
        ab = soup.find("div", class_="ambassadorBox")
        if ab:
            for tag in ab.find_all(["p", "h2", "h3", "h4", "strong"]):
                t = tag.get_text(strip=True)
                if t and normalize_text(t) not in skip and len(t) > 5:
                    name = t
                    break

    # Pattern D: rightpart1 / rightPartShadow sidebar
    if not name:
        for cls in ("rightpart1", "rightPartShadow"):
            cnt = soup.find("div", class_=cls)
            if cnt:
                for tag in cnt.find_all(["h2", "h3", "h4", "p", "strong"]):
                    t = tag.get_text(strip=True)
                    n = normalize_text(t)
                    if t and n not in skip | {"stay connected with us"} and 5 < len(t) < 70 and " " in t:
                        name = t
                        break
            if name:
                break

    # Pattern E: class containing ambassadorName
    if not name:
        nel = soup.find(class_=lambda c: c and "ambassadorName" in (c if isinstance(c, str) else " ".join(c)))
        if nel:
            ds = nel.find("span", class_="designation")
            if ds:
                ds.decompose()
            name = nel.get_text(strip=True)

    # Photo — multiple sources with data-src fallback
    for div_cls in ("ambassadorPhoto", "profileif", "profileInfoCover"):
        div = soup.find("div", class_=div_cls)
        if div:
            img = div.find("img")
            if img:
                photo_url = _src(img)
                if photo_url:
                    break

    if not photo_url:
        for img in soup.find_all("img"):
            alt = (img.get("alt") or "").lower()
            if "ambassador" in alt and "profile" in alt:
                photo_url = _src(img)
                if photo_url:
                    break

    if not photo_url:
        ab = soup.find("div", class_="ambassadorBox")
        if ab:
            img = ab.find("img")
            if img:
                photo_url = _src(img)

    # Name cleanup
    if name:
        # Normalize ALL-CAPS names (e.g. "RAJESH KUMAR") to Title Case
        # so the name-extraction regex can match them.
        if name == name.upper() and len(name) > 3:
            name = name.title()
        name = re.sub(r'\s*(Ambassador|High Commissioner|Consul General|Charg[eé]\s+d\'[Aa]ffaires)\s*$', '', name, flags=re.IGNORECASE).strip()
        name = re.sub(r'\s*(?:View\s+)?Profile.*$', '', name, flags=re.IGNORECASE).strip()
        name = re.sub(r'\s*(?:Ambassador|High Commissioner)\s+designate.*$', '', name, flags=re.IGNORECASE).strip()
        m = re.match(r'^((?:H\.E\.\s+|Shri\s+|Dr\.\s+|Ms\.\s+|Mr\.\s+)?[A-Z][a-z]+(?:[\s\-][A-Z][a-z.]+){1,5})', name)
        if m:
            name = m.group(1).strip()

    return name, photo_url


def find_ambassador_profile_url(soup: BeautifulSoup, base_url: str) -> str:
    """Find ambassador profile sub-page URL from nav links."""
    for a in soup.find_all("a", href=True):
        href = a.get("href", "").strip()
        text = a.get_text(strip=True).lower()
        if ("ambassador" in text or "high commissioner" in text) and "profile" in text:
            if href and href != "#" and not href.lower().startswith("javascript"):
                return resolve_url(base_url, href)
    for cls in ("ambassadorDetails", "profileInfoCont", "ambassadorBox", "rightpart1"):
        cnt = soup.find("div", class_=cls)
        if cnt:
            for a in cnt.find_all("a", href=True):
                href = a.get("href", "").strip()
                if "profile" in a.get_text(strip=True).lower() and href and href != "#":
                    return resolve_url(base_url, href)
    return ""


def extract_name_from_profile_page(soup: BeautifulSoup) -> str:
    """Extract ambassador name from a dedicated profile sub-page."""
    skip = {"ambassador", "high commissioner", "ambassador profile", "profile", "about the ambassador"}
    for tag in soup.find_all(["h1", "h2", "h3"]):
        text = tag.get_text(strip=True)
        if normalize_text(text) in skip:
            continue
        if text and 5 < len(text) < 80:
            text = re.sub(r'\s*(Ambassador|High Commissioner|Consul General).*$', '', text, flags=re.IGNORECASE).strip()
            if text:
                return text
    return ""


async def discover_countries(page, logger: logging.Logger) -> list[dict]:
    await page.goto(BASE_URL, wait_until="networkidle", timeout=PAGE_LOAD_TIMEOUT)
    try:
        await page.wait_for_selector("#indianMissionsTab", state="attached", timeout=ELEMENT_WAIT_TIMEOUT)
    except PlaywrightTimeoutError:
        log_event(logger, "WARNING", "SYSTEM", "indianMissionsTab not found; attempting fallback discovery.")

    tab_link = page.locator("a[href='#indianMissionsTab']")
    if await tab_link.count() > 0 and await tab_link.first.is_visible():
        await tab_link.first.click()
        await asyncio.sleep(1)

    try:
        await page.wait_for_selector("a[href*='indian-mission.htm?']", state="attached", timeout=ELEMENT_WAIT_TIMEOUT)
    except PlaywrightTimeoutError:
        pass

    countries_map = {}

    def _add_country(name: str, url: str):
        if not name or (len(name) == 1 and name.isalpha()):
            return
        if not url:
            return
        abs_url = resolve_url(BASE_URL, url)
        dedup_key = abs_url.rstrip("/").lower()
        if dedup_key not in countries_map:
            countries_map[dedup_key] = {"country_name": name, "mea_page_url": abs_url}

    def _extract_link(value: str) -> str:
        if not value:
            return ""
        for url in extract_urls(value):
            if "indian-mission.htm?" in url:
                return url
        match = re.search(r"indian-mission\.htm\?[^\"'\s<>()]+", value, re.IGNORECASE)
        return match.group(0) if match else ""

    requests_html = None
    candidates = await page.evaluate(
        """
        () => {
            const container = document.querySelector("#indianMissionsTab") || document;
            return Array.from(container.querySelectorAll("a")).map(a => ({
                text: (a.textContent || "").trim(),
                href: a.getAttribute("href") || "",
                onclick: a.getAttribute("onclick") || "",
                data_url: a.getAttribute("data-url") || a.getAttribute("data-href") || ""
            }));
        }
        """
    )

    for item in candidates:
        country_name = (item.get("text") or "").strip()
        if not country_name:
            continue
        for field in ("href", "onclick", "data_url"):
            candidate = _extract_link((item.get(field) or "").strip())
            if candidate:
                _add_country(country_name, candidate)
                break

    if not countries_map:
        log_event(logger, "WARNING", "SYSTEM", "No mission links in DOM; scanning HTML for URLs.")
        html = await page.content()
        for match in re.findall(r"indian-mission\.htm\?[^\"'\s<>()]+", html, re.IGNORECASE):
            abs_url = resolve_url(BASE_URL, match)
            country_segment = abs_url.split("?", 1)[-1]
            country_name = country_segment.split("/", 1)[-1].replace("-", " ").strip()
            _add_country(country_name, abs_url)

    if not countries_map:
        log_event(logger, "WARNING", "SYSTEM", "No mission links found; trying requests fallback.")
        try:
            response = requests.get(BASE_URL, headers=IMAGE_DOWNLOAD_HEADERS, timeout=20)
            response.raise_for_status()
            html = response.text
            requests_html = html
            soup = BeautifulSoup(html, "lxml")
            for a in soup.find_all("a"):
                country_name = a.get_text(strip=True)
                if not country_name:
                    continue
                for attr in ("href", "onclick", "data-url", "data-href"):
                    candidate = _extract_link((a.get(attr) or "").strip())
                    if candidate:
                        _add_country(country_name, candidate)
                        break
            if not countries_map:
                for match in re.findall(r"indian-mission\.htm\?[^\"'\s<>()]+", html, re.IGNORECASE):
                    abs_url = resolve_url(BASE_URL, match)
                    country_segment = abs_url.split("?", 1)[-1].split("#", 1)[0]
                    country_name = country_segment.split("/", 1)[-1].replace("-", " ").strip()
                    _add_country(unquote(country_name), abs_url)
        except requests.RequestException as exc:
            log_event(logger, "WARNING", "SYSTEM", f"Requests fallback failed: {exc}")

    if not countries_map:
        log_event(logger, "WARNING", "SYSTEM", "No mission links found; trying country dropdown options.")
        options = await page.evaluate(
            """
            () => {
                const select = document.querySelector("select[id$='drpCountry']");
                if (!select) return [];
                return Array.from(select.options || []).map(opt => ({
                    text: (opt.textContent || "").trim(),
                    value: (opt.value || "").trim()
                }));
            }
            """
        )
        for opt in options:
            country_name = (opt.get("text") or "").strip()
            if not country_name or country_name.startswith("--"):
                continue
            value = (opt.get("value") or "").strip()
            if not value:
                continue
            if "indian-mission.htm?" in value:
                _add_country(country_name, value)
                continue
            if "/" in value:
                _add_country(country_name, f"indian-mission.htm?{value}")
                continue
            if value.isdigit():
                slug = quote(country_name)
                _add_country(country_name, f"indian-mission.htm?{value}/{slug}")

    countries = list(countries_map.values())
    log_event(logger, "INFO", "SYSTEM", f"Discovered {len(countries)} country links.")
    if not countries:
        html_snapshot = None
        try:
            html_snapshot = await page.content()
        except PlaywrightTimeoutError as exc:
            log_event(logger, "WARNING", "SYSTEM", f"Failed to capture page HTML: {exc}")
        if html_snapshot:
            try:
                debug_path = Path(OUTPUT_DIR) / "debug_missions_page.html"
                debug_path.write_text(html_snapshot, encoding="utf-8")
                log_event(logger, "WARNING", "SYSTEM", f"Saved page HTML to {debug_path}.")
            except OSError as exc:
                log_event(logger, "WARNING", "SYSTEM", f"Failed to write page HTML: {exc}")
        if requests_html:
            try:
                debug_path = Path(OUTPUT_DIR) / "debug_missions_page_requests.html"
                debug_path.write_text(requests_html, encoding="utf-8")
                log_event(logger, "WARNING", "SYSTEM", f"Saved requests HTML to {debug_path}.")
            except OSError as exc:
                log_event(logger, "WARNING", "SYSTEM", f"Failed to write requests HTML: {exc}")
        raise RuntimeError("No country links discovered.")
    return countries


async def scrape_country(page, logger: logging.Logger, country: dict) -> dict:
    country_name = country["country_name"]
    mea_page_url = country["mea_page_url"]
    record = init_record(country_name, mea_page_url)
    errors = []
    phase2_complete = False
    phase3_complete = False
    phase2_errors = False
    phase3_errors = False
    required_missing = False
    attempts = 0

    def add_error(message: str, level: str = "ERROR"):
        errors.append(message)
        log_event(logger, level, country_name, message)

    while attempts < MAX_RETRIES:
        errors.clear()
        phase2_complete = False
        phase3_complete = False
        phase2_errors = False
        phase3_errors = False
        required_missing = False
        try:
            await page.goto(mea_page_url, wait_until="networkidle", timeout=PAGE_LOAD_TIMEOUT)
            await page.wait_for_selector("h1, h2, h3", timeout=ELEMENT_WAIT_TIMEOUT)

            # Wait for AJAX-loaded contact details (new site design)
            try:
                await page.wait_for_function(
                    """() => {
                        const t = document.body.innerText;
                        return /\\d{2,}-\\d{2,}/.test(t) || /\\[dot\\]/.test(t) || /Ambassador\\s*:/i.test(t);
                    }""",
                    timeout=15000,
                )
            except PlaywrightTimeoutError:
                log_event(logger, "WARNING", country_name, "AJAX content may not have loaded fully.")
            await asyncio.sleep(2)

            def extract_mea_fields(mea_soup: BeautifulSoup):
                mission_name_local = extract_mission_name(mea_soup)
                heading = mea_soup.find(
                    lambda tag: tag.name in {"h1", "h2", "h3"} and tag.get_text(strip=True) == mission_name_local
                )
                addr1, addr2 = extract_address_lines(mea_soup, heading, mission_name_local)
                hours = extract_working_hours(mea_soup)
                phones, emergency, fax_local, emails = extract_contact_info(mea_soup)
                amb_title, amb_name, hoc_name = extract_ambassador_details(mea_soup)
                ext_url = extract_external_button_url(mea_soup)
                building_url = extract_building_image_url(mea_soup, mea_page_url, heading)
                return (
                    mission_name_local,
                    heading,
                    addr1,
                    addr2,
                    hours,
                    phones,
                    emergency,
                    fax_local,
                    emails,
                    amb_title,
                    amb_name,
                    hoc_name,
                    ext_url,
                    building_url,
                )

            page_html = sanitize_text(await page.content())
            soup = BeautifulSoup(page_html, "lxml")
            (
                mission_name,
                heading_tag,
                address_line1,
                address_line2,
                working_hours,
                phone_numbers,
                emergency_phone,
                fax,
                emails_raw,
                ambassador_title,
                ambassador_name_mea,
                head_of_chancery,
                external_url,
                building_image_url,
            ) = extract_mea_fields(soup)

            # Full-text fallback for AJAX-loaded content
            rendered_text = sanitize_text(await page.evaluate("() => document.body.innerText"))
            text_data = extract_all_from_text(rendered_text)
            if not working_hours and text_data["working_hours"]:
                working_hours = text_data["working_hours"]
            if not phone_numbers and text_data["phone_numbers"]:
                phone_numbers = text_data["phone_numbers"]
            if not emergency_phone and text_data["emergency_phone"]:
                emergency_phone = text_data["emergency_phone"]
            if not fax and text_data["fax"]:
                fax = text_data["fax"]
            if not emails_raw and text_data["emails_raw"]:
                emails_raw = text_data["emails_raw"]
            if not ambassador_title and text_data["ambassador_title"]:
                ambassador_title = text_data["ambassador_title"]
            if not ambassador_name_mea and text_data["ambassador_name"]:
                ambassador_name_mea = text_data["ambassador_name"]
            if not head_of_chancery and text_data["head_of_chancery"]:
                head_of_chancery = text_data["head_of_chancery"]

            # External URL fallback: scan rendered text for non-mea URLs
            if not external_url:
                for url_candidate in extract_urls(rendered_text):
                    ext = choose_external_url([url_candidate])
                    if ext:
                        external_url = ext
                        break
            # Also try: any <a> inside the content whose href is non-mea
            if not external_url:
                for a_tag in soup.find_all("a", href=True):
                    href = a_tag.get("href", "").strip()
                    text_lc = a_tag.get_text(strip=True).lower()
                    if href and "gov.in" in href and "mea.gov.in" not in href:
                        external_url = href
                        break

            # Building image fallback: find any content image that isn't a logo/icon
            if not building_image_url:
                for img in soup.find_all("img"):
                    src = img.get("src") or img.get("data-src") or ""
                    alt = (img.get("alt") or "").lower()
                    if not src:
                        continue
                    # Skip tiny icons, logos, social media icons
                    width = img.get("width", "")
                    if width and width.isdigit() and int(width) < 50:
                        continue
                    if any(skip in src.lower() for skip in ("logo", "icon", "flag", "social", "footer", "header", "arrow", "btn", "search")):
                        continue
                    if any(skip in alt for skip in ("logo", "icon", "flag", "social")):
                        continue
                    # Prefer images near the mission content
                    if "mission" in src.lower() or "embassy" in src.lower() or "banner" in src.lower() or "building" in src.lower():
                        building_image_url = resolve_url(mea_page_url, src)
                        break
                # If still not found, take the first large content image
                if not building_image_url:
                    for img in soup.find_all("img"):
                        src = img.get("src") or img.get("data-src") or ""
                        if not src:
                            continue
                        width = img.get("width", "")
                        if width and width.isdigit() and int(width) < 50:
                            continue
                        if any(skip in src.lower() for skip in ("logo", "icon", "flag", "social", "footer", "header", "arrow", "btn", "search", "spinner", "loader")):
                            continue
                        parent = img.parent
                        # Check if it's in the content area (not nav/footer)
                        in_nav = False
                        p = parent
                        while p:
                            tag_name = getattr(p, "name", "")
                            if tag_name in ("nav", "footer", "header"):
                                in_nav = True
                                break
                            p = getattr(p, "parent", None)
                        if not in_nav:
                            building_image_url = resolve_url(mea_page_url, src)
                            break

            if not any(
                [
                    address_line1,
                    working_hours,
                    phone_numbers,
                    emails_raw,
                    ambassador_title,
                    external_url,
                    building_image_url,
                ]
            ):
                log_event(
                    logger,
                    "WARNING",
                    country_name,
                    "MEA page missing fields in Playwright; retrying with requests.",
                )
                try:
                    response = requests.get(mea_page_url, headers=IMAGE_DOWNLOAD_HEADERS, timeout=20)
                    response.raise_for_status()
                    requests_soup = BeautifulSoup(response.text, "lxml")
                    (
                        mission_name,
                        heading_tag,
                        address_line1,
                        address_line2,
                        working_hours,
                        phone_numbers,
                        emergency_phone,
                        fax,
                        emails_raw,
                        ambassador_title,
                        ambassador_name_mea,
                        head_of_chancery,
                        external_url,
                        building_image_url,
                    ) = extract_mea_fields(requests_soup)
                except requests.RequestException as exc:
                    add_error(f"MEA requests fallback failed: {exc}")

            # --- Post-extraction normalization -------------------------------

            # (F) Mission name: append city from the MEA URL when generic.
            mission_name = ensure_mission_city(mission_name, mea_page_url)

            # (C) Fax contamination: strip emails / schedule text leaking into fax.
            fax, fax_leaked_emails = clean_fax_field(fax)
            if fax_leaked_emails:
                # Merge any recovered emails back into emails_raw so decoding
                # picks them up.
                merged = (emails_raw + ", " if emails_raw else "") + ", ".join(fax_leaked_emails)
                emails_raw = merged

            # (D) Title normalization + (E) title/name swap detection.
            #   If the extracted "title" looks like a person name and the "name"
            #   looks like a role, swap them before normalizing.
            if ambassador_title and ambassador_name_mea and (
                looks_like_person_name(ambassador_title) and looks_like_role(ambassador_name_mea)
            ):
                ambassador_title, ambassador_name_mea = ambassador_name_mea, ambassador_title
            ambassador_title = normalize_title(ambassador_title)

            # (G) Ambassador name honorific normalization.
            ambassador_name_mea = normalize_honorific(ambassador_name_mea)
            head_of_chancery = normalize_honorific(head_of_chancery)

            record["mission_name"] = mission_name
            record["mission_type"] = derive_mission_type(mission_name)
            record["address_line1"] = address_line1
            record["address_line2"] = address_line2
            record["working_hours"] = working_hours

            if not emergency_phone and phone_numbers:
                phone_numbers, emergency_phone = _split_emergency_phone(phone_numbers)
            record["phone_numbers"] = phone_numbers
            record["emergency_phone"] = emergency_phone
            record["fax"] = fax
            record["emails_raw"] = emails_raw
            record["emails_decoded"] = " | ".join(decode_email(emails_raw))

            record["ambassador_title"] = ambassador_title
            record["ambassador_name_mea"] = ambassador_name_mea
            record["head_of_chancery"] = head_of_chancery

            record["external_website_url"] = external_url

            record["mission_building_image_url"] = building_image_url

            if mission_name == "":
                add_error("Missing mission name.")
                required_missing = True
            if address_line1 == "":
                add_error("Missing address line 1.")
                required_missing = True
            if address_line2 == "":
                add_error("Missing address line 2.", "WARNING")
            if record["working_hours"] == "":
                add_error("Missing working hours.")
                required_missing = True
            if record["phone_numbers"] == "":
                add_error("Missing phone numbers.")
                phase2_errors = True
            if record["emails_raw"] == "":
                add_error("Missing raw email text.", "WARNING")
            if record["emails_decoded"] == "":
                add_error("Missing decoded emails.", "WARNING")
            if record["ambassador_title"] == "" or record["ambassador_name_mea"] == "":
                add_error("Missing ambassador title or name on MEA page.")
                phase2_errors = True
            if record["external_website_url"] == "":
                add_error("Missing external website URL.")
                phase2_errors = True
            if record["mission_building_image_url"] == "":
                add_error("Missing mission building image URL.")
                required_missing = True

            image_slug = slugify(country_name)
            if image_slug and building_image_url:
                image_path = Path(IMAGES_DIR_MISSIONS) / f"{image_slug}.jpg"
                if download_image(building_image_url, str(image_path), IMAGE_DOWNLOAD_HEADERS):
                    record["mission_building_image_path"] = str(image_path).replace("\\", "/")
                else:
                    add_error("Failed to download mission building image.")
                    phase2_errors = True
            else:
                add_error("Mission building image download skipped due to missing slug or URL.")
                phase2_errors = True

            phase2_complete = True

            if external_url:
                async def scrape_external_page(new_page):
                    await new_page.wait_for_load_state("networkidle", timeout=PAGE_LOAD_TIMEOUT)
                    await asyncio.sleep(DELAY_AFTER_NEW_TAB)
                    external_soup = BeautifulSoup(sanitize_text(await new_page.content()), "lxml")
                    ambassador_name_external, photo_url = extract_external_ambassador(external_soup)
                    record["ambassador_name_external"] = ambassador_name_external
                    if ambassador_name_external == "":
                        add_error("Missing ambassador name on external site.")
                        phase3_errors = True

                    resolved_photo_url = resolve_url(new_page.url, photo_url)
                    record["ambassador_photo_url"] = resolved_photo_url
                    if resolved_photo_url == "":
                        add_error("Missing ambassador photo URL.")
                        phase3_errors = True

                    if image_slug and resolved_photo_url:
                        ambassador_image_path = Path(IMAGES_DIR_AMBASSADORS) / f"{image_slug}.jpg"
                        # Retry once to recover from transient failures that
                        # otherwise leave `ambassador_photo_path` blank while
                        # `ambassador_photo_url` is populated.
                        ok = download_image(resolved_photo_url, str(ambassador_image_path), IMAGE_DOWNLOAD_HEADERS)
                        if not ok:
                            await asyncio.sleep(2)
                            ok = download_image(resolved_photo_url, str(ambassador_image_path), IMAGE_DOWNLOAD_HEADERS)
                        if ok:
                            record["ambassador_photo_path"] = str(ambassador_image_path).replace("\\", "/")
                        else:
                            add_error("Photo URL found but download failed — path not written")
                            phase3_errors = True
                    else:
                        add_error("Ambassador photo download skipped due to missing slug or URL.")
                        phase3_errors = True

                # Use the stable button ID instead of domain-based guessing
                ext_btn = page.locator("#ContentPlaceHolder1_MissionPost1_aContactWebsite")
                if await ext_btn.count() == 0:
                    # Fallback to the old domain-based approach
                    ext_btn_fallback = await find_external_click_target(page, external_url)
                    if not ext_btn_fallback:
                        log_event(logger, "WARNING", country_name, "External website button not found; opening URL directly.")
                        ext_btn = None
                    else:
                        ext_btn = ext_btn_fallback

                if ext_btn is not None:
                    try:
                        # Step 1: Click the external button to open the modal
                        await ext_btn.click()
                        # Allow the modal animation to complete before querying
                        await asyncio.sleep(DELAY_AFTER_POPUP)
                        # Step 2: Wait for the modal Yes button (dynamic ID)
                        yes_btn = page.locator("button[id^='confirm-ok-']")
                        await yes_btn.wait_for(timeout=ELEMENT_WAIT_TIMEOUT)
                        # Step 3: Wrap only the Yes click in expect_page (it triggers the new tab)
                        async with page.context.expect_page() as new_page_info:
                            await yes_btn.click()

                        new_page = await new_page_info.value
                        try:
                            await scrape_external_page(new_page)
                        finally:
                            await new_page.close()

                        if page.url != mea_page_url:
                            await page.goto(mea_page_url, wait_until="networkidle", timeout=PAGE_LOAD_TIMEOUT)
                        phase3_complete = True
                    except PlaywrightTimeoutError:
                        add_error("Timeout during Phase 3 external site navigation.")
                        phase3_errors = True
                        # Close any accidental new tabs
                        for p in page.context.pages:
                            if p != page:
                                await p.close()
                else:
                    try:
                        new_page = await page.context.new_page()
                        try:
                            await new_page.goto(external_url, wait_until="networkidle", timeout=PAGE_LOAD_TIMEOUT)
                            await scrape_external_page(new_page)
                            phase3_complete = True
                        finally:
                            await new_page.close()
                    except PlaywrightTimeoutError:
                        add_error("Timeout during Phase 3 external site navigation.")
                        phase3_errors = True

            else:
                add_error("External website URL missing; skipping Phase 3.")
                phase3_errors = True
            break
        except PlaywrightTimeoutError as exc:
            attempts += 1
            add_error(f"Timeout on attempt {attempts} for {country_name}: {exc}")
            if attempts < MAX_RETRIES:
                await asyncio.sleep(RETRY_DELAY)
            else:
                if phase2_complete:
                    record["scrape_status"] = "partial"
                else:
                    record["scrape_status"] = "failed"
        except Exception as exc:
            add_error(f"Error on attempt {attempts + 1} for {country_name}: {type(exc).__name__}: {exc}")
            attempts = MAX_RETRIES
            if phase2_complete:
                record["scrape_status"] = "partial"
            else:
                record["scrape_status"] = "failed"

    if not record["scrape_status"]:
        if phase2_complete and phase3_complete and not phase2_errors and not phase3_errors and not required_missing:
            record["scrape_status"] = "success"
        elif phase2_complete:
            record["scrape_status"] = "partial"
        else:
            record["scrape_status"] = "failed"

    record["error_notes"] = " | ".join(errors)
    record["scrape_timestamp"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    return record


async def main():
    Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
    Path(IMAGES_DIR_MISSIONS).mkdir(parents=True, exist_ok=True)
    Path(IMAGES_DIR_AMBASSADORS).mkdir(parents=True, exist_ok=True)

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    logger, log_path = setup_logging(run_id=run_id)
    write_session_marker(logger, f"SCRAPE SESSION STARTED (run_id={run_id})")
    log_event(logger, "INFO", "SYSTEM", f"Log file: {log_path}")

    async with async_playwright() as playwright:
        profile_dir = Path(OUTPUT_DIR) / "browser_profile"
        profile_dir.mkdir(parents=True, exist_ok=True)
        context = await playwright.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            headless=HEADLESS,
            args=["--disable-blink-features=AutomationControlled"],
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
        )
        page = await context.new_page()
        page.set_default_timeout(ELEMENT_WAIT_TIMEOUT)
        page.set_default_navigation_timeout(PAGE_LOAD_TIMEOUT)

        log_event(logger, "INFO", "SYSTEM", "Initialisation complete. Browser launched.")

        countries = await discover_countries(page, logger)
        records = []

        for country in countries:
            record = await scrape_country(page, logger, country)
            records.append(record)
            await asyncio.sleep(DELAY_BETWEEN_COUNTRIES)

        export_csv(records, OUTPUT_DIR)
        export_json(records, OUTPUT_DIR)
        export_excel(records, OUTPUT_DIR)

        success_count = sum(1 for r in records if r["scrape_status"] == "success")
        partial_count = sum(1 for r in records if r["scrape_status"] == "partial")
        failed_count = sum(1 for r in records if r["scrape_status"] == "failed")
        log_event(
            logger,
            "INFO",
            "SYSTEM",
            f"Scrape complete. Total={len(records)} Success={success_count} Partial={partial_count} Failed={failed_count}",
        )

        await context.close()

    write_session_marker(logger, "SCRAPE SESSION ENDED")


if __name__ == "__main__":
    asyncio.run(main())
