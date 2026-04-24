"""
Validation run: scrape 15 diverse countries and generate a quality report.

Selection strategy — pick countries that cover:
  • Different mission types (Embassy, High Commission, Consulate General)
  • Different continents (Asia, Europe, Africa, Americas, Oceania)
  • Different page layouts and external-site patterns

After scraping, a Markdown quality report is written to output/validation_report.md
showing per-field population rates and per-country detail.
"""

import asyncio
import sys
import json
import textwrap
from datetime import datetime, timezone
from pathlib import Path

import scraper as s
from exporters import export_csv, export_json, export_excel

# ── Target country names (case-insensitive matching against discovered list) ──
# We pick 15 countries spanning diverse regions, mission types, and site layouts.
TARGET_COUNTRIES = [
    "Afghanistan",
    "Australia",
    "Brazil",
    "Canada",
    "China",
    "Egypt",
    "France",
    "Germany",
    "Japan",
    "Kenya",
    "Nigeria",
    "Russia",
    "Saudi Arabia",
    "South Africa",
    "United Kingdom",
]

# Fields grouped by phase for the quality report
PHASE2_REQUIRED = [
    "mission_name",
    "address_line1",
    "address_line2",
    "working_hours",
    "mission_building_image_url",
    "mission_building_image_path",
]

PHASE2_OPTIONAL = [
    "phone_numbers",
    "emergency_phone",
    "fax",
    "emails_raw",
    "emails_decoded",
    "ambassador_title",
    "ambassador_name_mea",
    "head_of_chancery",
    "external_website_url",
]

PHASE3_FIELDS = [
    "ambassador_name_external",
    "ambassador_photo_url",
    "ambassador_photo_path",
]

ALL_DATA_FIELDS = PHASE2_REQUIRED + PHASE2_OPTIONAL + PHASE3_FIELDS


def match_targets(discovered: list[dict]) -> list[dict]:
    """Return subset of discovered countries that match TARGET_COUNTRIES (order preserved)."""
    lookup = {}
    for c in discovered:
        lookup[c["country_name"].strip().lower()] = c
    matched = []
    missing = []
    for name in TARGET_COUNTRIES:
        key = name.strip().lower()
        if key in lookup:
            matched.append(lookup[key])
        else:
            missing.append(name)
    return matched, missing


def build_report(records: list[dict], missing_countries: list[str], elapsed_seconds: float) -> str:
    """Generate a Markdown quality report."""
    lines = []
    lines.append("# Validation Report — 15-Country Sample")
    lines.append("")
    lines.append(f"**Run date:** {datetime.now(timezone.utc).replace(microsecond=0).isoformat()}")
    lines.append(f"**Elapsed time:** {elapsed_seconds:.0f}s ({elapsed_seconds/60:.1f} min)")
    lines.append(f"**Countries scraped:** {len(records)}")
    lines.append("")

    if missing_countries:
        lines.append("## ⚠️ Countries Not Found in Discovery")
        for c in missing_countries:
            lines.append(f"- {c}")
        lines.append("")

    # ── Overall status breakdown ──
    success = sum(1 for r in records if r["scrape_status"] == "success")
    partial = sum(1 for r in records if r["scrape_status"] == "partial")
    failed  = sum(1 for r in records if r["scrape_status"] == "failed")
    lines.append("## Status Summary")
    lines.append("")
    lines.append("| Status | Count |")
    lines.append("|--------|-------|")
    lines.append(f"| ✅ Success | {success} |")
    lines.append(f"| ⚠️ Partial | {partial} |")
    lines.append(f"| ❌ Failed | {failed} |")
    lines.append("")

    # ── Per-field population rate ──
    lines.append("## Field Population Rates")
    lines.append("")
    lines.append("| Field | Populated | Missing | Rate |")
    lines.append("|-------|-----------|---------|------|")
    for field in ALL_DATA_FIELDS:
        populated = sum(1 for r in records if r.get(field, ""))
        miss = len(records) - populated
        rate = (populated / len(records) * 100) if records else 0
        icon = "✅" if rate == 100 else ("⚠️" if rate >= 50 else "❌")
        lines.append(f"| {field} | {populated} | {miss} | {icon} {rate:.0f}% |")
    lines.append("")

    # ── Phase breakdown ──
    lines.append("## Phase-Level Summary")
    lines.append("")
    # Phase 2 required
    p2r_rates = []
    for field in PHASE2_REQUIRED:
        populated = sum(1 for r in records if r.get(field, ""))
        p2r_rates.append(populated / len(records) * 100 if records else 0)
    avg_p2r = sum(p2r_rates) / len(p2r_rates) if p2r_rates else 0

    # Phase 2 optional
    p2o_rates = []
    for field in PHASE2_OPTIONAL:
        populated = sum(1 for r in records if r.get(field, ""))
        p2o_rates.append(populated / len(records) * 100 if records else 0)
    avg_p2o = sum(p2o_rates) / len(p2o_rates) if p2o_rates else 0

    # Phase 3
    p3_rates = []
    for field in PHASE3_FIELDS:
        populated = sum(1 for r in records if r.get(field, ""))
        p3_rates.append(populated / len(records) * 100 if records else 0)
    avg_p3 = sum(p3_rates) / len(p3_rates) if p3_rates else 0

    lines.append("| Phase | Avg Population Rate |")
    lines.append("|-------|---------------------|")
    lines.append(f"| Phase 2 — Required fields | {avg_p2r:.0f}% |")
    lines.append(f"| Phase 2 — Optional fields | {avg_p2o:.0f}% |")
    lines.append(f"| Phase 3 — External site   | {avg_p3:.0f}% |")
    lines.append("")

    # ── Per-country detail ──
    lines.append("## Per-Country Detail")
    lines.append("")
    for r in records:
        status_icon = {"success": "✅", "partial": "⚠️", "failed": "❌"}.get(r["scrape_status"], "❓")
        lines.append(f"### {status_icon} {r['country_name']}")
        lines.append("")
        lines.append(f"- **Status:** {r['scrape_status']}")
        lines.append(f"- **Mission:** {r['mission_name'] or '❌ MISSING'}")
        lines.append(f"- **Type:** {r['mission_type'] or '—'}")
        lines.append(f"- **MEA URL:** {r['mea_page_url']}")
        lines.append("")

        # Show populated vs missing fields
        populated_fields = [f for f in ALL_DATA_FIELDS if r.get(f, "")]
        missing_fields = [f for f in ALL_DATA_FIELDS if not r.get(f, "")]

        if missing_fields:
            lines.append("**Missing fields:**")
            for f in missing_fields:
                lines.append(f"- ❌ `{f}`")
            lines.append("")

        if r["error_notes"]:
            lines.append("**Errors:**")
            for err in r["error_notes"].split(" | "):
                lines.append(f"- {err}")
            lines.append("")

        # Key data preview
        lines.append("<details><summary>Data preview</summary>")
        lines.append("")
        lines.append("| Field | Value |")
        lines.append("|-------|-------|")
        for f in ALL_DATA_FIELDS:
            val = r.get(f, "")
            # Truncate long values for readability
            display = str(val)[:120].replace("|", "\\|").replace("\n", " ") if val else "—"
            lines.append(f"| `{f}` | {display} |")
        lines.append("")
        lines.append("</details>")
        lines.append("")

    # ── Recommendations ──
    lines.append("## Recommendations")
    lines.append("")

    # Identify consistently failing fields
    problematic = []
    for field in ALL_DATA_FIELDS:
        populated = sum(1 for r in records if r.get(field, ""))
        rate = (populated / len(records) * 100) if records else 0
        if rate < 80:
            problematic.append((field, rate))
    
    if problematic:
        lines.append("**Fields below 80% population (need attention before production):**")
        for field, rate in sorted(problematic, key=lambda x: x[1]):
            lines.append(f"- `{field}` — {rate:.0f}%")
        lines.append("")
    else:
        lines.append("✅ All fields are above 80% population. Ready for production run.")
        lines.append("")

    if failed > 0:
        lines.append(f"⚠️ {failed} country/countries completely failed. Review error notes above.")
        lines.append("")

    return "\n".join(lines)


async def run_validation():
    """Main validation entrypoint."""
    Path(s.OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
    Path(s.IMAGES_DIR_MISSIONS).mkdir(parents=True, exist_ok=True)
    Path(s.IMAGES_DIR_AMBASSADORS).mkdir(parents=True, exist_ok=True)

    logger, _log_path = s.setup_logging()
    s.write_session_marker(logger, "VALIDATION SESSION STARTED (15 countries)")

    from playwright.async_api import async_playwright

    async with async_playwright() as playwright:
        profile_dir = Path(s.OUTPUT_DIR) / "browser_profile"
        profile_dir.mkdir(parents=True, exist_ok=True)
        context = await playwright.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            headless=False,
        )
        page = await context.new_page()
        page.set_default_timeout(s.ELEMENT_WAIT_TIMEOUT)
        page.set_default_navigation_timeout(s.PAGE_LOAD_TIMEOUT)

        # Phase 1: Discover all countries
        all_countries = await s.discover_countries(page, logger)
        print(f"\n=== Discovered {len(all_countries)} total countries ===\n")

        # Match our target 15
        targets, missing = match_targets(all_countries)
        print(f"Matched {len(targets)} of {len(TARGET_COUNTRIES)} target countries")
        if missing:
            print(f"⚠️  Could not find: {', '.join(missing)}")
            # Try fuzzy matching for missing ones
            for m in missing:
                m_lower = m.lower()
                for c in all_countries:
                    if m_lower in c["country_name"].lower() or c["country_name"].lower() in m_lower:
                        print(f"   → Fuzzy match: '{m}' ≈ '{c['country_name']}'")
                        targets.append(c)
                        break

        print(f"\nWill scrape {len(targets)} countries:\n")
        for i, t in enumerate(targets, 1):
            print(f"  {i:2d}. {t['country_name']}")
        print()

        # Phase 2+3: Scrape each country
        records = []
        start_time = asyncio.get_event_loop().time()

        for i, country in enumerate(targets, 1):
            print(f"\n{'='*60}")
            print(f"[{i}/{len(targets)}] Scraping: {country['country_name']}")
            print(f"{'='*60}")
            record = await s.scrape_country(page, logger, country)
            records.append(record)

            # Quick status print
            status_icon = {"success": "✅", "partial": "⚠️", "failed": "❌"}.get(record["scrape_status"], "❓")
            print(f"\n  {status_icon} Status: {record['scrape_status']}")
            populated = sum(1 for f in ALL_DATA_FIELDS if record.get(f, ""))
            print(f"  Fields populated: {populated}/{len(ALL_DATA_FIELDS)}")
            if record["error_notes"]:
                print(f"  Errors: {record['error_notes'][:200]}")

            await asyncio.sleep(s.DELAY_BETWEEN_COUNTRIES)

        elapsed = asyncio.get_event_loop().time() - start_time

        # Export data
        export_csv(records, s.OUTPUT_DIR)
        export_json(records, s.OUTPUT_DIR)
        export_excel(records, s.OUTPUT_DIR)

        # Generate quality report
        report = build_report(records, missing, elapsed)
        report_path = Path(s.OUTPUT_DIR) / "validation_report.md"
        report_path.write_text(report, encoding="utf-8")
        print(f"\n📊 Quality report written to: {report_path}")

        # Final summary
        success = sum(1 for r in records if r["scrape_status"] == "success")
        partial = sum(1 for r in records if r["scrape_status"] == "partial")
        failed  = sum(1 for r in records if r["scrape_status"] == "failed")
        print(f"\n{'='*60}")
        print(f"VALIDATION COMPLETE")
        print(f"  Total: {len(records)}  |  ✅ {success}  |  ⚠️ {partial}  |  ❌ {failed}")
        print(f"  Time: {elapsed:.0f}s ({elapsed/60:.1f} min)")
        print(f"{'='*60}")

        await context.close()

    s.write_session_marker(logger, "VALIDATION SESSION ENDED")


if __name__ == "__main__":
    asyncio.run(run_validation())
