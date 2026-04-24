import logging
import re
from urllib.parse import urljoin

import requests


def decode_email(raw_text: str) -> list[str]:
    if not raw_text:
        return []
    decoded = raw_text.replace("[dot]", ".").replace("[at]", "@")
    emails = [e.strip() for e in decoded.split(",")]
    cleaned = []
    for email in emails:
        without_labels = re.sub(r"\(.*?\)", "", email).strip()
        if without_labels and "@" in without_labels:
            cleaned.append(without_labels)
    return cleaned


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
