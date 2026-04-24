# Scraper Fixes & Versioned Output

Fix all data quality issues identified in the analysis, and ensure every new scrape run writes to a new versioned file (never overwrites).

---

## Proposed Changes

### `exporters.py` — Versioned file naming
#### [MODIFY] exporters.py

All three export functions (`export_csv`, `export_json`, `export_excel`) currently hardcode `india_missions.*`.  
**Fix:** Introduce a `get_versioned_path(output_dir, stem, suffix)` helper that returns `india_missions.csv`, and if it exists, tries `india_missions_2.csv`, `india_missions_3.csv`, etc. All three exporters use this helper. The function will also accept a `run_label` (timestamp) so the log file is also versioned.

---

### `utils.py` — Email decoder + surrogate-safe text

#### [MODIFY] utils.py

| Bug | Fix |
|---|---|
| `decode_email` splits on `,` only — misses `\|` separator | Split on both `,` and `\|` |
| `decode_email` doesn't strip `[` and `\n` artifacts | Strip `[`, `]`, `\n` from each email token |
| `decode_email` doesn't handle working-hours text leaking in | Validate each token with `@` and basic email regex before keeping |
| No surrogate-safe string sanitiser | Add `sanitize_text(s)` that calls `s.encode('utf-16','surrogatepass').decode('utf-16')` to strip lone surrogates (fixes Uzbekistan `UnicodeEncodeError`) |

---

### `scraper.py` — All parsing & normalization fixes

#### [MODIFY] scraper.py

**A. Surrogate-safe HTML capture (Uzbekistan fix)**  
Replace every `await page.content()` and `await page.evaluate("() => document.body.innerText")` with a call through `sanitize_text()` so lone surrogates (emoji artifacts) never reach the parser.

**B. Address / working-hours bleed (~40 records)**  
In `extract_address_lines`, after collecting raw siblings, strip any text that contains "Working Hours" or looks like a schedule (day-time pattern). The `working_hours` field already captures this text independently — address_line2 should not duplicate it.

```python
SCHEDULE_PAT = re.compile(
    r'\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b'
    r'|Working\s+Hours?'
    r'|\d{1,2}[:.]\d{2}\s*(?:AM|PM|am|pm)',
    re.IGNORECASE
)
```
Any collected address sibling that matches `SCHEDULE_PAT` is discarded.

**C. FAX contamination (Angola + 9 overloaded records)**  
After extracting `fax`, apply a post-process:
- If the fax value contains `@` → it's an email, move it to `emails_raw` and clear fax.
- Strip everything after the first `\n`, "Working Hours", or a 2nd phone number separated by a common delimiter — keep only the first clean number.

**D. Ambassador title normalization**  
After extracting `ambassador_title`, run `normalize_title(t)`:
```
- Strip trailing `:` and `*`
- Title-case "AMBASSADOR" → "Ambassador"
- Collapse "Ambassador of India" → "Ambassador"
- Normalize "Charge D' Affaires" / "Charge d' Affaires" → "Chargé d'Affaires a.i."
- "Consul General" stays as-is
```

**E. Fiji title/name swap detection**  
After extracting title+name, check: if the title looks like a person name (contains spaces, honorific like Shri/Mr/Dr) and the name looks like a role title (Ambassador/High Commissioner), swap them.

```python
ROLE_WORDS = {"ambassador", "high commissioner", "consul general", "chargé d'affaires", "charge d'affaires"}
NAME_HONORIFICS = {"shri", "mr", "ms", "dr", "h.e.", "sh."}
```

**F. Mission name with city (21 generic names)**  
After scraping `mission_name`, if it matches exactly `"Embassy of India"` or `"High Commission of India"` (no city), extract the city from `mea_page_url` query string and append it: e.g. `"Embassy of India, Accra"`.

**G. Ambassador name honorific normalization**  
After extracting `ambassador_name_mea`, apply `normalize_honorific(name)`:
- `"Sh."` → `"Shri"`  
- `"H.E."` prefix removed (it's an address form, not a name prefix)  
- Strip leading/trailing whitespace and double spaces

**H. `emails_decoded` bracket/newline cleanup**  
Already partly fixed in `utils.py`. Additionally, after building `emails_decoded`, strip any token containing no `@` sign (working hours text that leaked through).

**I. Photo path fix (6 records with URL but no path)**  
In `scrape_external_page`, when `ambassador_photo_path` is not set but `ambassador_photo_url` is non-empty, log a specific warning `"Photo URL found but download failed — path not written"`. This is an existing race condition; the fix ensures the download is retried once before giving up.

**J. Versioned log file**  
`setup_logging()` accepts an optional `run_id` string and names the log `scrape_log_<run_id>.txt`.

---

### `config.py` — Minor cleanup

Remove `emergency_phone` from the schema fields entirely is **not** done in the scraper (it might be populated for Russia); instead, just don't raise a `required_missing` error for it. This is already the case — no change needed in config.

---

## Verification Plan

### Automated (post-run checks)
- Run `python scraper.py` once against the live MEA site.
- Confirm `india_missions_2.*` files are created (not overwriting `india_missions.*`).
- Spot-check Fiji: title = "High Commissioner", name = a person name.
- Spot-check Angola: `fax` should NOT contain `@`.
- Spot-check Zimbabwe: `address_line2` should NOT contain schedule text.
- Spot-check Uzbekistan: no `UnicodeEncodeError` in log.

### Manual
- Open the new Excel file and verify the color-coded status rows look correct.
- Confirm versioned files appear in `output/` folder.
