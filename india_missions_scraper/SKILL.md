# SKILL.md — Web Scraping Skills: Government Portals with Playwright

## Skill Identity
- Skill Name: playwright-government-portal-scraper
- Domain: Web Scraping, Browser Automation
- Primary Tool: Playwright (Python, async)
- Applicable Sites: Government portals with JS-rendered content, custom modals, and multi-domain navigation

---

## Skill 1: Handling Custom HTML Modal Popups

### Problem
Government websites often show warning dialogs before redirecting to external sites. These are NOT native browser `window.confirm()` dialogs — they are custom HTML elements rendered in the DOM. Native dialog handling (`on_dialog`) will not work.

### Detection Method
Open browser DevTools Console. Type `window.confirm` and press Enter. If the result is "not available" or "function confirm()", the dialog is native. If the console shows nothing and the popup has styled buttons, it is a custom HTML modal.

### Solution Pattern
```python
# Wait for the Yes button to appear in the DOM
await page.wait_for_selector("button:has-text('Yes')", timeout=ELEMENT_WAIT_TIMEOUT)
# Click it like a regular button
await page.click("button:has-text('Yes')")
```

### Anti-Pattern
```python
# WRONG — This handles native browser dialogs, not custom HTML modals
page.on("dialog", lambda dialog: dialog.accept())
```

---

## Skill 2: Capturing a New Tab Opened by a Button Click

### Problem
When a button click opens an external site in a new browser tab, Playwright's default `page` object still points to the original tab. Attempting to scrape the new tab using the same `page` object scrapes the wrong page.

### Solution Pattern
```python
async with page.context.expect_page() as new_page_info:
    await page.click("selector_for_button_that_opens_new_tab")
    await page.click("button:has-text('Yes')")  # If modal confirmation needed first

new_page = await new_page_info.value
await new_page.wait_for_load_state("networkidle")
await asyncio.sleep(DELAY_AFTER_NEW_TAB)

# Now scrape new_page
ambassador_name = await new_page.inner_text("selector")

# Clean up
await new_page.close()
# Original page is still open and unchanged
```

### Key Points
- `expect_page()` must be entered BEFORE the click that triggers the new tab.
- The new tab must be explicitly closed after scraping.
- The original page remains open and usable after closing the new tab.

---

## Skill 3: Decoding Obfuscated Email Addresses

### Problem
Government websites obfuscate email addresses to prevent bot harvesting by replacing `.` with `[dot]` and `@` with `[at]`.

### Example
Input: `amb[dot]madrid[at]mea[dot]gov[dot]in`  
Output: `amb.madrid@mea.gov.in`

### Solution Pattern
```python
def decode_email(raw_text: str) -> list[str]:
    decoded = raw_text.replace("[dot]", ".").replace("[at]", "@")
    emails = [e.strip() for e in decoded.split(",")]
    emails = [re.sub(r'\(.*?\)', '', e).strip() for e in emails]
    return [e for e in emails if "@" in e]
```

### Key Points
- Always preserve the raw obfuscated string separately.
- Strip parenthetical labels so decoded emails are clean.
- Return an empty list for empty input.

---

## Skill 4: Resolving Relative Image URLs on Government Sites

### Problem
Image `src` attributes on government pages are often relative paths like `/images/photo.jpg` rather than full URLs.

### Solution Pattern
```python
from urllib.parse import urljoin

def resolve_url(base_url: str, path: str) -> str:
    if path.startswith("http"):
        return path
    return urljoin(base_url, path)
```

### Key Points
- Always resolve against the page’s current URL.
- Do not rewrite http to https unless explicitly required.

---

## Skill 5: Downloading Images with Browser-Like Headers

### Problem
Government servers often reject requests from scripts that don't send a proper User-Agent header, returning 403 Forbidden.

### Solution Pattern
```python
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}
response = requests.get(url, headers=headers, timeout=15, stream=True)
if response.status_code == 200:
    with open(save_path, "wb") as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)
```

### Key Points
- Use `stream=True` for efficient downloads.
- Return False on any non-200 status and log it.

---

## Skill 6: Excel Export with Conditional Row Formatting

### Problem
Pandas `to_excel()` produces a plain spreadsheet. For operational data, rows with errors need to be visually distinguished.

### Solution Pattern
```python
from openpyxl.styles import PatternFill, Font
wb = load_workbook(excel_path)
ws = wb.active
for row in ws.iter_rows(min_row=2):
    status_cell = row[status_col_index]
    if status_cell.value == "failed":
        fill = PatternFill(fill_type="solid", fgColor="FFD0D0")
    elif status_cell.value == "partial":
        fill = PatternFill(fill_type="solid", fgColor="FFFACD")
    else:
        continue
    for cell in row:
        cell.fill = fill
wb.save(excel_path)
```

### Key Points
- Apply header styles separately before row highlighting.
- Freeze row 1 and set column widths for readability.

---

## Skill 7: Structuring a Multi-Phase Scraper for Government Portals

### Problem
Scrapers that mix primary and secondary sources in a single pass can lose reliable data when external sites fail, leading to empty or missing records.

### Solution Pattern
1. Phase 0 — Initialise: create directories, configure logging, launch browser.
2. Phase 1 — Discover: collect all target URLs from the index page.
3. Phase 2 — Extract primary source: scrape the main government page per item.
4. Phase 3 — Extract secondary source: follow external links and scrape additional data.
5. Phase 4 — Export: write CSV, JSON, Excel with appropriate formatting.

### Key Points
- Phase 2 data should be saved even if Phase 3 fails.
- Status values should distinguish success, partial, and failed records.

---

## Common Pitfalls on This Specific Domain (MEA Gov.in)
1. The Honorary Consuls section is adjacent to Indian Missions — always scope selectors to the correct section.
2. The ambassador title varies: Ambassador / High Commissioner / Consul General / Chargé d'Affaires.
3. Fax numbers and Head of Chancery entries are absent on many pages — always use safe access.
4. External embassy sites vary in their exact DOM structure but consistently have an ambassador sidebar.
5. External embassy sites may use HTTP (not HTTPS) — do not upgrade to HTTPS automatically.
6. Some external URLs in the button text may have minor formatting issues — always use the href/onclick attribute, not the visible text.
