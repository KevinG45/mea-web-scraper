"""Quick diagnostic: dump the Playwright-rendered DOM for Algeria to see what's available."""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

URL = "https://www.mea.gov.in/indian-mission.htm?61/Algeria"
OUTPUT = "diagnose_output.txt"

async def main():
    out = []
    def log(msg=""):
        print(msg)
        out.append(msg)

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        page = await browser.new_page()

        log(f"Navigating to {URL} ...")
        await page.goto(URL, wait_until="networkidle", timeout=60000)

        # Wait a bit more for AJAX
        log("Waiting 5s extra for AJAX content ...")
        await asyncio.sleep(5)

        html = await page.content()

        # Check for old ASP.NET IDs
        old_ids = [
            "ContentPlaceHolder1_MissionPost1_contacth3",
            "ContentPlaceHolder1_MissionPost1_lbl1stMissionPostAddress1",
            "ContentPlaceHolder1_MissionPost1_lbl1stMissionPostPhone",
            "ContentPlaceHolder1_MissionPost1_lbl1stMissionPostWorkingHours",
            "ContentPlaceHolder1_MissionPost1_lbl1stMissionPostEMail",
            "ContentPlaceHolder1_MissionPost1_lbl1stMissionPostName",
            "ContentPlaceHolder1_MissionPost1_lbl1stMissionPostPersonName",
            "ContentPlaceHolder1_MissionPost1_aContactWebsite",
            "ContentPlaceHolder1_MissionPost1_imgBanner",
        ]
        log("\n=== OLD ASP.NET ID CHECK ===")
        for oid in old_ids:
            found = oid in html
            log(f"  {oid}: {'FOUND' if found else 'MISSING'}")

        # Dump all element IDs found on page
        all_ids = await page.evaluate("""
            () => {
                return Array.from(document.querySelectorAll('[id]'))
                    .map(el => ({
                        id: el.id,
                        tag: el.tagName,
                        text: (el.textContent || '').trim().substring(0, 100),
                        classes: el.className
                    }))
                    .filter(el => el.id && !el.id.startsWith('_'));
            }
        """)
        log(f"\n=== ALL ELEMENT IDs ON PAGE ({len(all_ids)} total) ===")
        for el in all_ids:
            log(f"  <{el['tag']}> id=\"{el['id']}\" class=\"{el['classes']}\" text=\"{el['text'][:80]}\"")

        # Search for contact/mission content
        log("\n=== HEADINGS ON PAGE ===")
        headings = await page.evaluate("""
            () => Array.from(document.querySelectorAll('h1,h2,h3,h4,h5'))
                .map(h => ({tag: h.tagName, text: h.textContent.trim(), id: h.id, cls: h.className}))
        """)
        for h in headings:
            log(f"  <{h['tag']}> id=\"{h['id']}\" class=\"{h['cls']}\" text=\"{h['text'][:100]}\"")

        # Look for phone/email/ambassador text
        log("\n=== TEXT SEARCH: phone, email, ambassador ===")
        full_text = await page.evaluate("() => document.body.innerText")
        for keyword in ["00-213", "ambassador", "working hours", "fax", "[dot]", "[at]", "indianembassyalgiers"]:
            found = keyword.lower() in full_text.lower()
            log(f"  '{keyword}': {'FOUND in body text' if found else 'NOT FOUND'}")

        # Dump the main content area
        log("\n=== MAIN CONTENT AREA ===")
        content_area = await page.evaluate("""
            () => {
                // Try various selectors for the main content
                const selectors = [
                    '#contentStart',
                    '.content-area',
                    '.mission-post',
                    '#ContentPlaceHolder1_MissionPost1_upMissionPost',
                    '.main-content',
                    '#main-content',
                    'main',
                    '#content',
                ];
                for (const sel of selectors) {
                    const el = document.querySelector(sel);
                    if (el) {
                        return {selector: sel, html: el.innerHTML.substring(0, 5000)};
                    }
                }
                // Fallback: find the h3 with mission name and get its parent
                const h3s = document.querySelectorAll('h3');
                for (const h3 of h3s) {
                    if (h3.textContent.includes('Embassy') || h3.textContent.includes('High Commission') || h3.textContent.includes('Consulate')) {
                        const parent = h3.parentElement;
                        return {selector: 'h3.parent', html: parent.innerHTML.substring(0, 5000)};
                    }
                }
                return {selector: 'none', html: ''};
            }
        """)
        log(f"  Found via: {content_area['selector']}")
        log(f"  HTML (first 5000 chars):")
        log(content_area['html'][:5000])

        await browser.close()

    Path(OUTPUT).write_text("\n".join(out), encoding="utf-8")
    log(f"\nDone. Full output saved to {OUTPUT}")

asyncio.run(main())
