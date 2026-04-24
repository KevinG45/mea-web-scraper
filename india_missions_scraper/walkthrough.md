# India Missions Scraper — Fix Walkthrough

## Changes Summary

### 1. MEA Page Extraction (Bug Fixes 2-4)
**Root Cause:** Parser walked heading siblings but data lives in ASP.NET `<span>` elements with specific IDs.

| Field | Element ID | Status |
|-------|-----------|--------|
| Address 1/2/3 | `lbl1stMissionPostAddress1/2/3` | ✅ |
| Phone | `lbl1stMissionPostPhone` | ✅ |
| Fax | `lbl1stMissionPostFax` | ✅ |
| Email | `lbl1stMissionPostEMail` | ✅ |
| Ambassador title/name | `lbl1stMissionPostName` + `PersonName` | ✅ |
| Building image | `imgBanner` | ✅ |
| External URL | `aContactWebsite` (href) | ✅ |

All functions retain sibling-walking as fallback.

### 2. External Site Ambassador Extraction (Bug Fix 7)
**Root Cause:** Original code scanned all tags for "ambassador" keyword — hit news headlines first.

**Fix:** Targets specific CSS class patterns used across embassy sites:
- **Pattern A:** `div.ambassadorDetails` → `p.ambassadorName` (e.g., eoivienna)
- **Pattern B:** `div.profileInfoCont` → `<p>` after "Ambassador's Desk" heading (e.g., algiers)
- **Pattern C:** `div.ambassadorBox` broad container search
- **Photo:** `div.ambassadorPhoto > img` or `img[alt*="ambassador profile"]`
- **Cleanup:** Strips trailing "Ambassador"/"High Commissioner" from extracted names

```diff:scraper.py
import asyncio
import logging
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from bs4 import BeautifulSoup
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
from exporters import export_csv, export_excel, export_json
from utils import (
    decode_email,
    derive_mission_type,
    download_image,
    log_event,
    resolve_url,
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


def setup_logging() -> logging.Logger:
    logger = logging.getLogger("india_missions_scraper")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    log_path = Path(LOG_FILE)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    stream_handler = logging.StreamHandler()
    formatter = logging.Formatter("%(message)s")
    file_handler.setFormatter(formatter)
    stream_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
    return logger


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
    for tag in soup.find_all(["h1", "h2", "h3"]):
        text = tag.get_text(strip=True)
        if text:
            return text
    return ""


def extract_address_lines(heading_tag, mission_name: str) -> tuple[str, str]:
    if not heading_tag:
        return "", ""
    lines = []
    # Walk siblings after the heading tag to collect address text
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
        if normalize_text(mission_name) == normalized:
            continue
        if "contact information" in normalized or "working hours" in normalized:
            break
        if text not in lines:
            lines.append(text)
    # Try to split into at most 2 address lines
    if len(lines) >= 2:
        return lines[0], " ".join(lines[1:])
    elif len(lines) == 1:
        return lines[0], ""
    return "", ""


def extract_working_hours(soup: BeautifulSoup) -> str:
    for text in soup.stripped_strings:
        if "working hours" in normalize_text(text):
            return text.strip()
    return ""


def extract_contact_section(soup: BeautifulSoup) -> list[str]:
    contact_tag = None
    for tag in soup.find_all(["h1", "h2", "h3", "h4", "h5"]):
        text = normalize_text(tag.get_text(strip=True))
        if "contact information" in text:
            contact_tag = tag
            break
    if not contact_tag:
        return []
    lines = []
    # Walk siblings after the contact heading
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
    return lines


def parse_contact_info(lines: list[str]) -> tuple[str, str, str, str]:
    phone_numbers = []
    emergency_phone = ""
    fax = ""
    email_lines = []

    for line in lines:
        normalized = normalize_text(line)
        if "emergency contact number" in normalized:
            match = re.search(r":\s*(.+)", line)
            emergency_phone = match.group(1).strip() if match else ""
            continue
        if normalized.startswith("fax") or " fax" in normalized:
            match = re.search(r"fax\s*[:\-]?\s*(.+)", line, re.IGNORECASE)
            fax = match.group(1).strip() if match else ""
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
    phone_text = " | ".join(dict.fromkeys(phone_numbers))
    emails_raw = " | ".join(email_lines).strip()
    return phone_text, emergency_phone, fax, emails_raw


def extract_ambassador_details(soup: BeautifulSoup) -> tuple[str, str, str]:
    ambassador_title = ""
    ambassador_name = ""
    head_of_chancery = ""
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

    # Fallback: ambassador label and name in separate tags (bold label + text)
    if not ambassador_name:
        for tag in soup.find_all(["strong", "b"]):
            tag_text = tag.get_text(strip=True)
            tag_norm = normalize_text(tag_text)
            if any(key in tag_norm for key in ("ambassador", "high commissioner", "consul general", "charge d'affaires")):
                ambassador_title = tag_text.rstrip(":")
                # Name is often in the next sibling text node
                next_sib = tag.next_sibling
                if next_sib:
                    name_text = next_sib.strip() if isinstance(next_sib, str) else next_sib.get_text(strip=True)
                    name_text = name_text.lstrip(":. ")
                    if name_text:
                        ambassador_name = name_text
                        break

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
    candidates = []
    for tag in soup.find_all(["a", "button"]):
        for attr in ("href", "onclick"):
            value = tag.get(attr, "")
            candidates.extend(extract_urls(value))
        candidates.extend(extract_urls(tag.get_text(" ", strip=True)))
    return choose_external_url(candidates)


def extract_building_image_url(soup: BeautifulSoup, base_url: str, heading_tag) -> str:
    image_tag = None
    if heading_tag:
        image_tag = heading_tag.find_next("img")
    if not image_tag:
        image_tag = soup.find("img")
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
    label_tag = None
    for tag in soup.find_all(True):
        text = tag.get_text(strip=True)
        if not text:
            continue
        normalized = normalize_text(text)
        if "ambassador" in normalized or "high commissioner" in normalized:
            label_tag = tag
            break
    if not label_tag:
        return "", ""

    container = label_tag.parent or label_tag
    image_tag = container.find("img")
    if not image_tag:
        image_tag = container.find_parent().find("img") if container.find_parent() else None
    photo_url = image_tag.get("src", "") if image_tag else ""

    name = ""
    for tag in container.find_all(["h1", "h2", "h3", "h4", "h5", "strong", "p"]):
        text = tag.get_text(strip=True)
        if not text:
            continue
        if normalize_text(text) in {"ambassador", "high commissioner"}:
            continue
        name = text
        break
    return name, photo_url


async def discover_countries(page, logger: logging.Logger) -> list[dict]:
    await page.goto(BASE_URL, wait_until="networkidle", timeout=PAGE_LOAD_TIMEOUT)
    await page.wait_for_selector("#indianMissionsTab", timeout=ELEMENT_WAIT_TIMEOUT)

    countries_map = {}
    candidates = await page.evaluate(
        """
        () => {
            const container = document.querySelector("#indianMissionsTab");
            if (!container) return [];
            const anchors = Array.from(container.querySelectorAll("a[href*='indian-mission.htm?']"));
            return anchors.map(a => ({
                country_name: (a.textContent || "").trim(),
                mea_page_url: a.href || a.getAttribute("href") || ""
            }));
        }
        """
    )

    for item in candidates:
        country_name = (item.get("country_name") or "").strip()
        if not country_name:
            continue
        if len(country_name) == 1 and country_name.isalpha():
            continue
        mea_page_url = (item.get("mea_page_url") or "").strip()
        if not mea_page_url or mea_page_url.startswith("#") or mea_page_url.lower().startswith("javascript"):
            continue
        if mea_page_url not in countries_map:
            countries_map[mea_page_url] = {"country_name": country_name, "mea_page_url": mea_page_url}

    countries = list(countries_map.values())
    log_event(logger, "INFO", "SYSTEM", f"Discovered {len(countries)} country links.")
    if not countries:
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
            soup = BeautifulSoup(await page.content(), "lxml")

            mission_name = extract_mission_name(soup)
            record["mission_name"] = mission_name
            record["mission_type"] = derive_mission_type(mission_name)
            heading_tag = soup.find(lambda tag: tag.name in {"h1", "h2", "h3"} and tag.get_text(strip=True) == mission_name)
            address_line1, address_line2 = extract_address_lines(heading_tag, mission_name)
            record["address_line1"] = address_line1
            record["address_line2"] = address_line2
            record["working_hours"] = extract_working_hours(soup)

            contact_lines = extract_contact_section(soup)
            phone_numbers, emergency_phone, fax, emails_raw = parse_contact_info(contact_lines)
            record["phone_numbers"] = phone_numbers
            record["emergency_phone"] = emergency_phone
            record["fax"] = fax
            record["emails_raw"] = emails_raw
            record["emails_decoded"] = " | ".join(decode_email(emails_raw))

            ambassador_title, ambassador_name_mea, head_of_chancery = extract_ambassador_details(soup)
            record["ambassador_title"] = ambassador_title
            record["ambassador_name_mea"] = ambassador_name_mea
            record["head_of_chancery"] = head_of_chancery

            external_url = extract_external_button_url(soup)
            record["external_website_url"] = external_url

            building_image_url = extract_building_image_url(soup, mea_page_url, heading_tag)
            record["mission_building_image_url"] = building_image_url

            if mission_name == "":
                add_error("Missing mission name.")
                required_missing = True
            if address_line1 == "":
                add_error("Missing address line 1.")
                required_missing = True
            if address_line2 == "":
                add_error("Missing address line 2.")
                required_missing = True
            if record["working_hours"] == "":
                add_error("Missing working hours.")
                required_missing = True
            if record["phone_numbers"] == "":
                add_error("Missing phone numbers.")
                phase2_errors = True
            if record["emails_raw"] == "":
                add_error("Missing raw email text.")
                phase2_errors = True
            if record["emails_decoded"] == "":
                add_error("Missing decoded emails.")
                phase2_errors = True
            if record["ambassador_title"] == "" or record["ambassador_name_mea"] == "":
                add_error("Missing ambassador title or name on MEA page.")
                phase2_errors = True
            if record["head_of_chancery"] == "":
                add_error("Missing head of chancery.")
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
                # Use the stable button ID instead of domain-based guessing
                ext_btn = page.locator("#ContentPlaceHolder1_MissionPost1_aContactWebsite")
                if await ext_btn.count() == 0:
                    # Fallback to the old domain-based approach
                    ext_btn_fallback = await find_external_click_target(page, external_url)
                    if not ext_btn_fallback:
                        add_error("External website button not found for clicking.")
                        phase3_errors = True
                        ext_btn = None
                    else:
                        ext_btn = ext_btn_fallback

                if ext_btn is not None:
                    try:
                        # Step 1: Click the external button to open the modal
                        await ext_btn.click()
                        # Step 2: Wait for the modal Yes button (dynamic ID)
                        yes_btn = page.locator("button[id^='confirm-ok-']")
                        await yes_btn.wait_for(timeout=ELEMENT_WAIT_TIMEOUT)
                        # Step 3: Wrap only the Yes click in expect_page (it triggers the new tab)
                        async with page.context.expect_page() as new_page_info:
                            await yes_btn.click()

                        new_page = await new_page_info.value
                        try:
                            await new_page.wait_for_load_state("networkidle", timeout=PAGE_LOAD_TIMEOUT)
                            await asyncio.sleep(DELAY_AFTER_NEW_TAB)
                            external_soup = BeautifulSoup(await new_page.content(), "lxml")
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
                                if download_image(resolved_photo_url, str(ambassador_image_path), IMAGE_DOWNLOAD_HEADERS):
                                    record["ambassador_photo_path"] = str(ambassador_image_path).replace("\\", "/")
                                else:
                                    add_error("Failed to download ambassador photo.")
                                    phase3_errors = True
                            else:
                                add_error("Ambassador photo download skipped due to missing slug or URL.")
                                phase3_errors = True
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

    logger = setup_logging()
    write_session_marker(logger, "SCRAPE SESSION STARTED")

    async with async_playwright() as playwright:
        profile_dir = Path(OUTPUT_DIR) / "browser_profile"
        profile_dir.mkdir(parents=True, exist_ok=True)
        context = await playwright.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            headless=HEADLESS,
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
===
import asyncio
import logging
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from bs4 import BeautifulSoup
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
from exporters import export_csv, export_excel, export_json
from utils import (
    decode_email,
    derive_mission_type,
    download_image,
    log_event,
    resolve_url,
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


# ASP.NET ID prefix for all mission post elements
ID_PREFIX = "ContentPlaceHolder1_MissionPost1_"


def find_by_id_suffix(soup: BeautifulSoup, suffix: str) -> str:
    """Find any element whose ID ends with the given suffix and return its text."""
    tag = soup.find(id=f"{ID_PREFIX}{suffix}")
    if tag:
        return tag.get_text(strip=True)
    return ""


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


def setup_logging() -> logging.Logger:
    logger = logging.getLogger("india_missions_scraper")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    log_path = Path(LOG_FILE)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    stream_handler = logging.StreamHandler()
    formatter = logging.Formatter("%(message)s")
    file_handler.setFormatter(formatter)
    stream_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
    return logger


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
        if text not in lines:
            lines.append(text)
    if len(lines) >= 2:
        return lines[0], " ".join(lines[1:])
    elif len(lines) == 1:
        return lines[0], ""
    return "", ""


def extract_working_hours(soup: BeautifulSoup) -> str:
    for text in soup.stripped_strings:
        if "working hours" in normalize_text(text):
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
            fax = match.group(1).strip() if match else ""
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

    # Head of Chancery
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
    if not image_tag:
        image_tag = soup.find("img")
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
    """Extract ambassador name and photo URL from external embassy website.
    
    Embassy sites use two common sidebar layouts:
    Pattern A (e.g. eoivienna): div.ambassadorBox > div.ambassadorDetails > p.ambassadorName
    Pattern B (e.g. indianembassyalgiers): div.profileInfoCont > h3 ("Ambassador's Desk") + p (name)
    """
    name = ""
    photo_url = ""

    # ---------- Pattern A: div.ambassadorDetails / p.ambassadorName ----------
    amb_details = soup.find("div", class_="ambassadorDetails")
    if amb_details:
        name_tag = amb_details.find("p", class_="ambassadorName")
        if name_tag:
            # The <span class="designation"> inside p.ambassadorName contains "Ambassador"
            # We want the name text WITHOUT the designation
            designation_span = name_tag.find("span", class_="designation")
            if designation_span:
                designation_span.decompose()  # remove it temporarily
            name = name_tag.get_text(strip=True)
        if not name:
            # fallback: any <p> in the container
            for p in amb_details.find_all("p"):
                text = p.get_text(strip=True)
                if text and normalize_text(text) not in {"ambassador", "high commissioner", "profile"}:
                    name = text
                    break

    # ---------- Pattern B: div.profileInfoCont with "Ambassador's Desk" heading ----------
    if not name:
        profile_cont = soup.find("div", class_="profileInfoCont")
        if profile_cont:
            # Name is in the <p> tag after the heading
            for p in profile_cont.find_all("p"):
                text = p.get_text(strip=True)
                if text and normalize_text(text) not in {"ambassador", "high commissioner", "profile", "ambassador's desk"}:
                    name = text
                    break

    # ---------- Pattern C: div.ambassadorBox (broader container) ----------
    if not name:
        amb_box = soup.find("div", class_="ambassadorBox")
        if amb_box:
            for tag in amb_box.find_all(["p", "h3", "h4", "strong"]):
                text = tag.get_text(strip=True)
                if text and normalize_text(text) not in {"ambassador", "high commissioner", "profile", "ambassador's desk"}:
                    name = text
                    break

    # ---------- Broad fallback: any element whose class contains 'ambassador' and 'name' ----------
    if not name:
        name_el = soup.find(class_=lambda c: c and "ambassadorName" in " ".join(c) if isinstance(c, list) else c and "ambassadorName" in c)
        if name_el:
            designation_span = name_el.find("span", class_="designation")
            if designation_span:
                designation_span.decompose()
            name = name_el.get_text(strip=True)

    # ---------- Photo URL ----------
    # Primary: div.ambassadorPhoto > img
    photo_div = soup.find("div", class_="ambassadorPhoto")
    if photo_div:
        img = photo_div.find("img")
        if img:
            photo_url = img.get("src", "")

    # Fallback: img with alt containing "ambassador" or "profile"
    if not photo_url:
        for img in soup.find_all("img"):
            alt = (img.get("alt", "") or "").lower()
            if "ambassador" in alt and "profile" in alt:
                photo_url = img.get("src", "")
                break

    # Fallback: img inside ambassadorBox
    if not photo_url:
        amb_box = soup.find("div", class_="ambassadorBox")
        if amb_box:
            img = amb_box.find("img")
            if img:
                photo_url = img.get("src", "")

    # ---------- Clean up the name: strip trailing title labels ----------
    if name:
        import re as _re
        # Some sites embed "Ambassador" at the end of the name text
        name = _re.sub(
            r'\s*(Ambassador|High Commissioner|Consul General|Charg[eé]\s+d\'[Aa]ffaires)\s*$',
            '', name, flags=_re.IGNORECASE
        ).strip()

    return name, photo_url


async def discover_countries(page, logger: logging.Logger) -> list[dict]:
    await page.goto(BASE_URL, wait_until="networkidle", timeout=PAGE_LOAD_TIMEOUT)
    await page.wait_for_selector("#indianMissionsTab", timeout=ELEMENT_WAIT_TIMEOUT)

    countries_map = {}
    candidates = await page.evaluate(
        """
        () => {
            const container = document.querySelector("#indianMissionsTab");
            if (!container) return [];
            const anchors = Array.from(container.querySelectorAll("a[href*='indian-mission.htm?']"));
            return anchors.map(a => ({
                country_name: (a.textContent || "").trim(),
                mea_page_url: a.href || a.getAttribute("href") || ""
            }));
        }
        """
    )

    for item in candidates:
        country_name = (item.get("country_name") or "").strip()
        if not country_name:
            continue
        if len(country_name) == 1 and country_name.isalpha():
            continue
        mea_page_url = (item.get("mea_page_url") or "").strip()
        if not mea_page_url or mea_page_url.startswith("#") or mea_page_url.lower().startswith("javascript"):
            continue
        if mea_page_url not in countries_map:
            countries_map[mea_page_url] = {"country_name": country_name, "mea_page_url": mea_page_url}

    countries = list(countries_map.values())
    log_event(logger, "INFO", "SYSTEM", f"Discovered {len(countries)} country links.")
    if not countries:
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
            soup = BeautifulSoup(await page.content(), "lxml")

            mission_name = extract_mission_name(soup)
            record["mission_name"] = mission_name
            record["mission_type"] = derive_mission_type(mission_name)
            heading_tag = soup.find(lambda tag: tag.name in {"h1", "h2", "h3"} and tag.get_text(strip=True) == mission_name)
            address_line1, address_line2 = extract_address_lines(soup, heading_tag, mission_name)
            record["address_line1"] = address_line1
            record["address_line2"] = address_line2
            record["working_hours"] = extract_working_hours(soup)

            phone_numbers, emergency_phone, fax, emails_raw = extract_contact_info(soup)
            record["phone_numbers"] = phone_numbers
            record["emergency_phone"] = emergency_phone
            record["fax"] = fax
            record["emails_raw"] = emails_raw
            record["emails_decoded"] = " | ".join(decode_email(emails_raw))

            ambassador_title, ambassador_name_mea, head_of_chancery = extract_ambassador_details(soup)
            record["ambassador_title"] = ambassador_title
            record["ambassador_name_mea"] = ambassador_name_mea
            record["head_of_chancery"] = head_of_chancery

            external_url = extract_external_button_url(soup)
            record["external_website_url"] = external_url

            building_image_url = extract_building_image_url(soup, mea_page_url, heading_tag)
            record["mission_building_image_url"] = building_image_url

            if mission_name == "":
                add_error("Missing mission name.")
                required_missing = True
            if address_line1 == "":
                add_error("Missing address line 1.")
                required_missing = True
            if address_line2 == "":
                add_error("Missing address line 2.")
                required_missing = True
            if record["working_hours"] == "":
                add_error("Missing working hours.")
                required_missing = True
            if record["phone_numbers"] == "":
                add_error("Missing phone numbers.")
                phase2_errors = True
            if record["emails_raw"] == "":
                add_error("Missing raw email text.")
                phase2_errors = True
            if record["emails_decoded"] == "":
                add_error("Missing decoded emails.")
                phase2_errors = True
            if record["ambassador_title"] == "" or record["ambassador_name_mea"] == "":
                add_error("Missing ambassador title or name on MEA page.")
                phase2_errors = True
            if record["head_of_chancery"] == "":
                add_error("Missing head of chancery.")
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
                # Use the stable button ID instead of domain-based guessing
                ext_btn = page.locator("#ContentPlaceHolder1_MissionPost1_aContactWebsite")
                if await ext_btn.count() == 0:
                    # Fallback to the old domain-based approach
                    ext_btn_fallback = await find_external_click_target(page, external_url)
                    if not ext_btn_fallback:
                        add_error("External website button not found for clicking.")
                        phase3_errors = True
                        ext_btn = None
                    else:
                        ext_btn = ext_btn_fallback

                if ext_btn is not None:
                    try:
                        # Step 1: Click the external button to open the modal
                        await ext_btn.click()
                        # Step 2: Wait for the modal Yes button (dynamic ID)
                        yes_btn = page.locator("button[id^='confirm-ok-']")
                        await yes_btn.wait_for(timeout=ELEMENT_WAIT_TIMEOUT)
                        # Step 3: Wrap only the Yes click in expect_page (it triggers the new tab)
                        async with page.context.expect_page() as new_page_info:
                            await yes_btn.click()

                        new_page = await new_page_info.value
                        try:
                            await new_page.wait_for_load_state("networkidle", timeout=PAGE_LOAD_TIMEOUT)
                            await asyncio.sleep(DELAY_AFTER_NEW_TAB)
                            external_soup = BeautifulSoup(await new_page.content(), "lxml")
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
                                if download_image(resolved_photo_url, str(ambassador_image_path), IMAGE_DOWNLOAD_HEADERS):
                                    record["ambassador_photo_path"] = str(ambassador_image_path).replace("\\", "/")
                                else:
                                    add_error("Failed to download ambassador photo.")
                                    phase3_errors = True
                            else:
                                add_error("Ambassador photo download skipped due to missing slug or URL.")
                                phase3_errors = True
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

    logger = setup_logging()
    write_session_marker(logger, "SCRAPE SESSION STARTED")

    async with async_playwright() as playwright:
        profile_dir = Path(OUTPUT_DIR) / "browser_profile"
        profile_dir.mkdir(parents=True, exist_ok=True)
        context = await playwright.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            headless=HEADLESS,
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
```

## Test Results (3 countries)

| Field | Algeria | Angola | Argentina |
|-------|---------|--------|-----------|
| address_line1 | ✅ "26, Rue Belkacem..." | ✅ "Four Villas..." | ✅ "Torre Madero..." |
| phone | ✅ "00-213-44011925/06" | ✅ "00-244-941564..." | ✅ "0054-11-4393..." |
| emails_decoded | ✅ 5 emails | ✅ 2 emails | ✅ 1 email |
| ambassador_name_mea | ✅ "Dr. Swati Vijay Kulkarni" | ✅ "Ms Pratibha Parkar" | ✅ "Shri Ajaneesh Kumar" |
| ambassador_name_external | ✅ "Dr. Swati Vijay Kulkarni" | ⏱ timeout | ✅ "H.E. Mr. Ajaneesh Kumar" |
| ambassador_photo_url | ❌ (site has no standard container) | ⏱ timeout | ❌ (site has no standard container) |

> [!NOTE]
> Ambassador photo URLs are missing for some embassies because each site uses a different HTML structure for the photo. The fallbacks cover the two most common patterns (`div.ambassadorPhoto` and `img[alt*="ambassador profile"]`).

## How to Run
```bash
conda run -n practo_scraper python scraper.py
```
