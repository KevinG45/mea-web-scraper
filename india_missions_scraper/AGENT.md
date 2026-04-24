# AGENT.md — India Missions Scraper Build Journal

## Project Summary
This project builds a one-time Python scraper that collects Indian diplomatic mission data from the MEA Indian Missions list, each MEA mission detail page, and each mission’s external embassy website. It produces structured CSV, JSON, and Excel outputs, downloads mission building photos and ambassador headshots, and logs all events and errors to a session log file for traceability.

## Architecture Decisions
- Decision: Use Playwright (async) with a single persistent browser context and one main page for all MEA navigation.
  Why: The external site opens in a new tab via a custom HTML modal, which is handled reliably with Playwright’s async `expect_page()` flow while keeping the original tab open.
  Alternatives Rejected: Selenium or direct HTTP-only scraping were rejected due to the required new-tab flow and potential JS rendering.
- Decision: Parse page HTML using BeautifulSoup with the lxml parser after Playwright loads each page.
  Why: BeautifulSoup provides robust text extraction and flexible structural matching without relying on brittle CSS class names.
  Alternatives Rejected: Pure Playwright DOM selectors everywhere were rejected because selectors are not specified and may be brittle.
- Decision: Separate scraping into Phase 2 (MEA data) and Phase 3 (external site data) with partial record preservation.
  Why: MEA data is authoritative and should be retained even if external sites are unavailable.
  Alternatives Rejected: Single-phase scraping that fails the entire record if external scraping fails.
- Decision: Use `requests` for image downloads with a browser-like User-Agent.
  Why: Requests is reliable for binary downloads and avoids tying downloads to the Playwright browser session.
  Alternatives Rejected: Playwright-based downloads were rejected due to unnecessary complexity and higher overhead.
- Decision: Implement retry logic only for Playwright timeouts, not for all exceptions.
  Why: Timeouts are transient; other errors should be logged and surfaced without repeated attempts.
  Alternatives Rejected: Blind retries on all exceptions, which can repeat deterministic failures.

## Technology Choices
- playwright (async): Required for JS rendering, modal handling, and new-tab capture.
- beautifulsoup4: Structured HTML parsing without relying on fragile CSS class names.
- lxml: Fast, robust parser backend for BeautifulSoup.
- requests: Efficient, dependable binary downloads for images.
- pandas: DataFrame construction and easy CSV/Excel export.
- openpyxl: Required for Excel styling (headers, fills, widths, wrap).
- asyncio: Enforces mandatory rate limits and delays.
- logging: Structured logs to file and stdout.
- pathlib: Cross-platform directory and path management.
- re: Email decoding and slugification.
- urllib.parse: Resolving relative URLs to absolute.
- json: JSON export with UTF-8 encoding.
- datetime: ISO 8601 timestamps for records and log headers.

## Phase Breakdown
**Phase 0 — Initialization:** Creates all required directories, initializes the append-mode log, and configures logging to both file and stdout. It launches Chromium via Playwright using the configured headless flag and establishes a single persistent browser context. It opens one main page that stays open for the entire session. It logs a completion marker before moving to discovery.

**Phase 1 — Discover Links:** Navigates to the MEA Indian Missions list page and waits for network idle. It scopes to the Indian Missions section only, then extracts country names and their mission detail URLs. It resolves any relative URLs to absolute and logs the total count. If no links are found, it aborts immediately with a runtime error.

**Phase 2 — Scrape MEA Mission Page:** For each country, it navigates the main page to the MEA mission detail URL and waits for the mission name heading. It extracts mission identity, address, working hours, contact information, ambassador details, external website URL (without clicking), and the mission building image URL. It downloads the building image to disk using a slugified filename. It marks Phase 2 complete so partial records can be saved if Phase 3 fails.

**Phase 3 — Scrape External Website:** It uses `expect_page()` to capture the new tab created after clicking the external website button and confirming the custom modal. It waits for the new tab to fully load, applies the mandatory delay, and scrapes the ambassador name and photo from the homepage only. It downloads the ambassador photo, closes the tab, and returns to the main MEA page. It sets scrape status based on Phase 2 and Phase 3 outcomes and appends the record.

**Phase 4 — Export:** After all countries are processed, it writes CSV, JSON, and formatted Excel outputs. It logs summary counts by scrape status and writes a session end marker. It closes the browser cleanly.

## Data Schema Summary
- country_name — MEA list page; display name of the country link.
- mea_page_url — MEA list page; absolute URL to the mission detail page.
- mission_name — MEA mission page; mission name heading text.
- mission_type — Derived; mission type parsed from mission_name.
- address_line1 — MEA mission page; street address line.
- address_line2 — MEA mission page; city/postal/country line.
- working_hours — MEA mission page; full working hours line.
- phone_numbers — MEA mission page; all phone numbers joined by ` | `.
- emergency_phone — MEA mission page; emergency number if labeled.
- fax — MEA mission page; fax number if present.
- emails_raw — MEA mission page; obfuscated email string as-is.
- emails_decoded — MEA mission page; decoded emails joined by ` | `.
- ambassador_title — MEA mission page; label such as Ambassador/High Commissioner.
- ambassador_name_mea — MEA mission page; name next to the title label.
- head_of_chancery — MEA mission page; name after Head of Chancery label.
- external_website_url — MEA mission page; external site link target URL.
- mission_building_image_url — MEA mission page; absolute building image URL.
- mission_building_image_path — Local disk; relative path to saved building image.
- ambassador_name_external — External site; ambassador name from sidebar.
- ambassador_photo_url — External site; absolute photo URL.
- ambassador_photo_path — Local disk; relative path to saved ambassador photo.
- scrape_status — Scraper; success/partial/failed.
- error_notes — Scraper; pipe-separated error list.
- scrape_timestamp — Scraper; ISO 8601 record completion timestamp.

## Known Constraints and Edge Cases
- Honorary Consuls section must be excluded from discovery.
- Popup is a custom HTML modal, not a native browser dialog.
- External site opens in a new browser tab, not the current tab.
- Ambassador title label varies by mission type and vacancy status.
- Fax and Head of Chancery fields may be absent.
- Emails are obfuscated with [dot] and [at] and may include labels in parentheses.
- Mission building image URLs may be relative.
- Ambassador photo URLs may be relative on external sites.
- External sites may be unreachable, slow, or return errors.

## Assumptions
- ASSUMPTION: The mission name heading can be identified as the first prominent heading within the mission content area after page load.
  REASON: The prompt specifies the presence of a mission name heading but not an exact selector.
  IMPACT: If the heading is not the first prominent heading, mission_name extraction may be incorrect.
- ASSUMPTION: The ambassador sidebar on external sites can be located by searching for labels containing “Ambassador” or “High Commissioner” and extracting nearby name and image elements.
  REASON: The prompt specifies a consistent sidebar label but no fixed DOM structure.
  IMPACT: If the layout differs substantially, external ambassador data may be missing and marked partial.

## Error Handling Strategy
Timeouts during Playwright interactions are retried up to MAX_RETRIES with RETRY_DELAY pauses and are logged per attempt. Non-timeout exceptions are logged once and not retried. Every exception and missing field is recorded in both the log file and the record’s error_notes, and records are always appended with status set to success, partial, or failed based on Phase 2/3 completion.

## File Output Summary
- output/india_missions.csv — CSV export with UTF-8-SIG encoding.
- output/india_missions.json — JSON array of records with UTF-8 encoding.
- output/india_missions.xlsx — Excel export with formatting and status highlighting.
- output/scrape_log.txt — Append-mode session log for all events and errors.

## Image Storage Strategy
Mission building photos and ambassador headshots are saved under images/missions and images/ambassadors, respectively. Filenames use `slugify(country_name)` with a `.jpg` extension. If an image download fails, the file path is left empty and the error is logged.

## Run Instructions
1. Open a Windows terminal in the project directory.
2. Install dependencies: `pip install playwright beautifulsoup4 lxml requests pandas openpyxl`
3. Install Chromium for Playwright: `playwright install chromium`
4. Run the scraper: `python scraper.py`
5. Collect outputs from the output/ and images/ folders.

## Build Log
[2026-04-22 14:41] — Created project folder and AGENT.md with initial architecture decisions.
[2026-04-22 14:42] — Created SKILL.md with reusable scraping patterns.
[2026-04-22 14:52] — Added config.py, utils.py, exporters.py, and scraper.py implementation files.
[2026-04-22 15:07] — Updated country discovery to scroll and match section headers flexibly.
[2026-04-22 15:12] — Refined country discovery to target visible Portal/ForeignRelation links near Indian Missions section.
[2026-04-22 15:16] — Expanded discovery filter to include indian-mission.htm links.
[2026-04-22 15:24] — Scoped discovery to the Indian Missions section container and removed overscrolling.
