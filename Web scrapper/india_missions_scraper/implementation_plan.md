# Fix India Missions Scraper — Implementation Plan

The scraper has 6 critical bugs causing it to discover wrong links, miss data fields, and crash during external site navigation. All findings are based on live browser inspection of the MEA website.

## Bug Summary

| # | Bug | Evidence from logs | Root Cause |
|---|-----|--------------------|------------|
| 1 | Discovery collects **nav links** ("Home", "About Us") | `317 links` in run 2; scraped "Home", "About MEA" | JS regex matches too broadly; no scoping to `#indianMissionsTab` |
| 2 | Address extraction returns empty | `Missing address line 1/2` for Algeria & Angola | [extract_address_lines](file:///c:/Users/kmgs4/Documents/Web%20scrapper/india_missions_scraper/scraper.py#129-156) DOM traversal doesn't match actual page structure |
| 3 | Contact info (phone/email) missing | `Missing phone numbers`, `Missing raw email text` | [extract_contact_section](file:///c:/Users/kmgs4/Documents/Web%20scrapper/india_missions_scraper/scraper.py#165-187) can't find the section in real DOM |
| 4 | Ambassador details missing | `Missing ambassador title or name` everywhere | Parser expects `"Ambassador: Name"` colon format but real page uses bold label + separate text |
| 5 | Phase 3 timeouts on external site | `Timeout on attempt 1/2/3` for every country | Race condition in `expect_page()` + modal click sequence; dynamic modal button IDs |
| 6 | Errors **accumulate** across retries | Same errors logged 3× per country in log | Error list not cleared between retry attempts |

---

## Proposed Changes

### Discovery Fix

#### [MODIFY] [scraper.py](file:///c:/Users/kmgs4/Documents/Web%20scrapper/india_missions_scraper/scraper.py)

**[discover_countries()](file:///c:/Users/kmgs4/Documents/Web%20scrapper/india_missions_scraper/scraper.py#327-386) (lines 327-385)** — Replace the JavaScript evaluation with a targeted approach:

```diff
- const hrefPattern = /Portal\/ForeignRelation|indian-mission\.htm/i;
- const headings = Array.from(document.querySelectorAll("h1,h2,h3,h4,div,span"))
-     .filter(el => /indian missions/i.test((el.textContent || "").trim()));
- // ... complex parent traversal + fallback to document.body
+ // Scope directly to #indianMissionsTab and match only actual mission links
+ const container = document.querySelector("#indianMissionsTab");
+ if (!container) return [];
+ const anchors = Array.from(container.querySelectorAll("a[href*='indian-mission.htm?']"));
+ return anchors
+     .map(a => ({ country_name: (a.textContent || "").trim(), mea_page_url: a.href }))
+     .filter(item => item.country_name && item.country_name.length > 1);
```

This uses `#indianMissionsTab` to exclude Honorary Consuls and nav links, and requires the `?` query parameter in the href to exclude self-referencing links.

---

### Address Extraction Fix

#### [MODIFY] [scraper.py](file:///c:/Users/kmgs4/Documents/Web%20scrapper/india_missions_scraper/scraper.py)

**[extract_address_lines()](file:///c:/Users/kmgs4/Documents/Web%20scrapper/india_missions_scraper/scraper.py#129-156) (lines 129-155)** — The real page structure is:
```
<h3>Embassy of India, Algiers</h3>
26, Rue Belkacem Amani, Paradou  ← plain text / <br> separated
Hydra
Algiers, Algeria
<h3>Contact Information</h3>
```

The current code iterates `heading_tag.next_elements` which includes **all descendants**, causing duplicate/wrong text. Fix: collect only **direct sibling text nodes** between the mission heading and the "Contact Information" heading.

---

### Contact Info Fix

#### [MODIFY] [scraper.py](file:///c:/Users/kmgs4/Documents/Web%20scrapper/india_missions_scraper/scraper.py)

**[extract_contact_section()](file:///c:/Users/kmgs4/Documents/Web%20scrapper/india_missions_scraper/scraper.py#165-187) (lines 165-186)** — The real DOM has:
- Phone icon (📞) + number in separate elements
- Fax icon (🖨) + number
- Email icon (✉) + obfuscated text
- `"Ambassador:"` bold label + name

The current code looks for a tag whose text starts with `"contact information"` then iterates `next_elements`. Fix: find the "Contact Information" heading tag, then collect **all sibling text** until the next major section heading.

---

### Ambassador Details Fix

#### [MODIFY] [scraper.py](file:///c:/Users/kmgs4/Documents/Web%20scrapper/india_missions_scraper/scraper.py)

**[extract_ambassador_details()](file:///c:/Users/kmgs4/Documents/Web%20scrapper/india_missions_scraper/scraper.py#221-255) (lines 221-254)** — Real format is:
```
Ambassador: Dr. Swati Vijay Kulkarni
```
The bold `"Ambassador:"` label is followed by plain text name. The current code normalizes to lowercase and checks for `"ambassador:"` which should work, but it splits on `:` which may fail if the label rendering produces `"Ambassador"` and name as separate elements. Fix: also handle the case where the label and name are in separate tags.

---

### Phase 3 Modal + Tab Fix

#### [MODIFY] [scraper.py](file:///c:/Users/kmgs4/Documents/Web%20scrapper/india_missions_scraper/scraper.py)

**[scrape_country()](file:///c:/Users/kmgs4/Documents/Web%20scrapper/india_missions_scraper/scraper.py#388-565) Phase 3 block (lines 486-534)** — Three issues:

1. **External website button selector**: The code uses [find_external_click_target()](file:///c:/Users/kmgs4/Documents/Web%20scrapper/india_missions_scraper/scraper.py#278-294) which tries domain-based selectors. The actual button has a stable ID: `#ContentPlaceHolder1_MissionPost1_aContactWebsite`. Use this directly.

2. **Modal button ID is dynamic**: The "Yes" button has ID like `confirm-ok-1776872360425`, so `button:has-text('Yes')` may fail. Fix: use `button[id^='confirm-ok-']` selector.

3. **Race condition in `expect_page()` sequence**: The [click()](file:///c:/Users/kmgs4/Documents/Web%20scrapper/india_missions_scraper/scraper.py#278-294) + `wait_for_selector("Yes")` + [click("Yes")](file:///c:/Users/kmgs4/Documents/Web%20scrapper/india_missions_scraper/scraper.py#278-294) all happen inside `expect_page()` context, but the modal appears BEFORE the new tab opens. The `expect_page()` context should only wrap the "Yes" click (which triggers the new tab), not the initial button click (which triggers the modal).

```diff
- async with page.context.expect_page() as new_page_info:
-     await click_target.click()
-     await page.wait_for_selector("button:has-text('Yes')", timeout=ELEMENT_WAIT_TIMEOUT)
-     await page.click("button:has-text('Yes')")
-     await asyncio.sleep(DELAY_AFTER_POPUP)
+ # Step 1: Click external button to open modal
+ ext_btn = page.locator("#ContentPlaceHolder1_MissionPost1_aContactWebsite")
+ if await ext_btn.count() > 0:
+     await ext_btn.click()
+     # Step 2: Wait for modal and click Yes (which opens new tab)
+     yes_btn = page.locator("button[id^='confirm-ok-']")
+     await yes_btn.wait_for(timeout=ELEMENT_WAIT_TIMEOUT)
+     async with page.context.expect_page() as new_page_info:
+         await yes_btn.click()
```

---

### Error Accumulation Fix

#### [MODIFY] [scraper.py](file:///c:/Users/kmgs4/Documents/Web%20scrapper/india_missions_scraper/scraper.py)

**[scrape_country()](file:///c:/Users/kmgs4/Documents/Web%20scrapper/india_missions_scraper/scraper.py#388-565) retry loop (lines 398-553)** — The `errors` list is declared ONCE before the retry loop but never cleared between attempts. Every retry re-extracts data and appends new "Missing..." errors on top of old ones.

```diff
  while attempts < MAX_RETRIES:
+     errors.clear()  # Reset errors for this attempt
      try:
```

---

## Verification Plan

### Automated Test

Run the scraper in headed mode on a small subset (first 3 countries) and verify:
```bash
cd c:\Users\kmgs4\Documents\Web scrapper\india_missions_scraper
python scraper.py
```

Check the log output for:
1. Discovery count should be ~150 (not 317 or 0)
2. No "Home" / "About Us" / "About MEA" entries
3. Algeria should have address, phone, email, ambassador fields populated
4. Phase 3 should not timeout immediately — the modal should be handled

### Manual Verification

After the scraper completes (or after a few countries), open `output/india_missions.csv` and verify:
- `country_name` column has real country names only
- `address_line1` and `address_line2` are populated
- `phone_numbers` and `emails_decoded` are populated
- `ambassador_name_mea` is populated
- `scrape_status` shows "success" or "partial" (not "failed" for all)
