"""Quick test: run scraper on just the first 3 countries to verify extraction works."""
import asyncio
import sys
from pathlib import Path

# Patch the main function to only scrape 3 countries
import scraper as s

original_main = s.main

async def test_main():
    Path(s.OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
    Path(s.IMAGES_DIR_MISSIONS).mkdir(parents=True, exist_ok=True)
    Path(s.IMAGES_DIR_AMBASSADORS).mkdir(parents=True, exist_ok=True)

    logger, _log_path = s.setup_logging()
    s.write_session_marker(logger, "TEST SESSION STARTED (3 countries)")

    from playwright.async_api import async_playwright
    async with async_playwright() as playwright:
        profile_dir = Path(s.OUTPUT_DIR) / "browser_profile"
        profile_dir.mkdir(parents=True, exist_ok=True)
        context = await playwright.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
        )
        page = await context.new_page()
        page.set_default_timeout(s.ELEMENT_WAIT_TIMEOUT)
        page.set_default_navigation_timeout(s.PAGE_LOAD_TIMEOUT)

        countries = await s.discover_countries(page, logger)
        print(f"\n=== Discovered {len(countries)} countries, testing first 3 ===\n")
        
        records = []
        for country in countries[:3]:
            print(f"\n--- Scraping: {country['country_name']} ---")
            record = await s.scrape_country(page, logger, country)
            records.append(record)
            
            # Print key fields
            print(f"  mission_name: {record['mission_name']}")
            print(f"  address_line1: {record['address_line1']}")
            print(f"  address_line2: {record['address_line2']}")
            print(f"  phone_numbers: {record['phone_numbers']}")
            print(f"  fax: {record['fax']}")
            print(f"  emails_raw: {record['emails_raw'][:80]}...")
            print(f"  emails_decoded: {record['emails_decoded'][:80]}...")
            print(f"  ambassador_title: {record['ambassador_title']}")
            print(f"  ambassador_name_mea: {record['ambassador_name_mea']}")
            print(f"  external_website_url: {record['external_website_url']}")
            print(f"  building_image_url: {record['mission_building_image_url'][:80]}...")
            print(f"  scrape_status: {record['scrape_status']}")
            print(f"  error_notes: {record['error_notes']}")
            
            await asyncio.sleep(2)

        s.export_csv(records, s.OUTPUT_DIR)
        s.export_json(records, s.OUTPUT_DIR)
        
        await context.close()

    s.write_session_marker(logger, "TEST SESSION ENDED")
    print("\n=== Test complete. Check output/ for results. ===")

asyncio.run(test_main())
