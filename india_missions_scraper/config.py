BASE_URL = "https://www.mea.gov.in/indian-mission-abroad.htm"
DELAY_BETWEEN_COUNTRIES = 2
DELAY_AFTER_POPUP = 2
DELAY_AFTER_NEW_TAB = 3
MAX_RETRIES = 3
RETRY_DELAY = 5
PAGE_LOAD_TIMEOUT = 60000       # 60s — external sites can be slow
ELEMENT_WAIT_TIMEOUT = 15000    # 15s
HEADLESS = False                # Non-headless required: redesigned MEA site AJAX fails in headless
OUTPUT_DIR = "output"
IMAGES_DIR_MISSIONS = "images/missions"
IMAGES_DIR_AMBASSADORS = "images/ambassadors"
IMAGE_DOWNLOAD_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}
LOG_FILE = "output/scrape_log.txt"
