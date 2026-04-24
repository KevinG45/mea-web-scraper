# Fix Phase 3 External Site Ambassador Extraction

The latest scrape run (2026-04-23T15:41:22) shows **Phase 2 (MEA data) working well** — mission names, addresses, phones, emails, and external URLs are all being extracted successfully for most countries. The remaining errors are concentrated in **Phase 3 (external embassy site scraping)** where ambassador names and photos fail to extract from ~70% of external sites.

## Error Analysis

From the latest run log, the errors fall into three categories:

| Error Type | Count (est.) | Root Cause |
|---|---|---|
| Missing ambassador name on external site | ~60 countries | `extract_external_ambassador()` patterns don't match site layouts |
| Missing ambassador photo URL | ~60 countries | Photo `<img>` not found in known containers |
| Timeout during Phase 3 | ~12 countries | External site unreachable or very slow |
| Failed photo download | ~3 countries | DNS resolution failure / 404 |

## Root Causes Identified

### 1. Name Extraction Regex Too Restrictive (Primary)
The name cleanup regex on line 596 of `scraper.py`:
```python
m = re.match(r'^((?:H\.E\.\s+|Shri\s+|Dr\.\s+|Ms\.\s+|Mr\.\s+)?[A-Z][a-z]+(?:[\s\-][A-Z][a-z.]+){1,5})', name)
```
This **discards names that don't match title-case patterns** — names with initials (e.g., "S. Kumaran"), names with particles ("de", "al-"), ALL-CAPS names that don't convert cleanly, or names with commas/extra text.

### 2. Missing Pattern for `profileInfo` List Layout
The Algiers debug shows a layout pattern not covered by any existing rule:
```html
<ul class="profileInfo">
  <li>
    <div class="profileInfoCover">...</div>
    <div class="profileInfoCont">
      <h3 class="title4">Ambassador's Desk</h3>
      <p>Dr. Swati Vijay Kulkarni</p>
      <a class="viewProfileLink">View Profile</a>
    </div>
  </li>
</ul>
```
Pattern B *should* handle this since it targets `profileInfoCont`, but the `found_head` check uses `any(k in n for k in ("ambassador", "high commissioner", "desk"))` — the word "desk" matches "Ambassador's Desk" ✓. However, the next child text is the name, and it **should work**. The issue may be that the `<a>View Profile</a>` tag gets grabbed as the "name" on some sites if the `<p>` name tag is missing or empty.

### 3. Photo Container Class Mismatch
The code checks `ambassadorPhoto`, `profileif`, `profileInfoCover` for photo images. But from the debug data, the `profileInfoCover` div doesn't contain an `<img>` — the photo is in a separate `ambassadorPhoto` div **outside** the `profileInfoCover` on some sites. The photo `alt` text uses "Ambassador Profile" not "ambassador profile" matching, and the image extension may be `.svg` which `img` alt-text match won't find.

## Proposed Changes

### [MODIFY] [scraper.py](file:///c:/Users/kmgs4/Documents/Web%20scrapper/india_missions_scraper/scraper.py)

#### Fix 1: Relax the Name Cleanup Regex (Line ~596)
- Remove the aggressive regex that discards non-matching names
- Instead: strip known noise phrases ("View Profile", "Speeches & Interviews") and trim, but **keep the original name** if no regex match
- Add more honorific prefixes: `Smt\.`, `Mrs\.`, `Amb\.`, `H\.E\.`

#### Fix 2: Add Pattern F for `profileInfo` List Container
- Search for `<ul class="profileInfo">` or `<div class="mb-3">` which wraps the ambassador desk section in the new template
- Extract `<p>` text after `<h3>` heading, filtering out "View Profile" / "Speeches" link text

#### Fix 3: Improve Photo URL Extraction
- Add fallback to search for `<img>` inside `ambassadorBox` (already exists) AND also inside `div.mb-3` container
- Check `<img>` tags with `alt` containing "Ambassador" (case-insensitive) anywhere on the page
- Handle `.svg` photo URLs

#### Fix 4: Add Direct Navigation Fallback for External Sites
- When the modal click → new tab flow times out, fall back to opening the external URL directly in a new tab (already exists at line 1129-1140, but improve it)
- Add a shorter timeout specifically for the modal confirmation step, with a faster fallback to direct navigation

#### Fix 5: Navigate to Ambassador Profile Sub-Page When Homepage Fails
- After failing to find ambassador name/photo on the homepage, use the `find_ambassador_profile_url()` function (already defined at line 603) to get the profile sub-page URL
- Navigate to that URL in the same new tab and retry extraction

## Verification Plan

### Automated Tests
- Run the scraper against 5 representative countries: Algeria (success baseline), Australia (currently failing), France (currently failing), China (currently failing), Kenya (partially succeeding)
- Compare error counts before/after

### Manual Verification
- Check that the output JSON contains `ambassador_name_external` and `ambassador_photo_url` for the test countries
- Verify downloaded ambassador photos are valid images

## Open Questions

> [!IMPORTANT]
> The scraper was started by the user and ran partway through 154 countries (got through Kyrgyzstan in the log output provided). Is the scraper still running, or has it been stopped? Should I make the fixes and you re-run, or should I wait for the current run to complete first?

> [!NOTE]
> ~12 countries time out during Phase 3 due to embassy sites being genuinely unreachable (DNS failures, slow servers). These are infrastructure issues that can't be fixed in code — they can only be logged as `partial` status.
