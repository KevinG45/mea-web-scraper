"""Debug script to dump external embassy website DOM for ambassador sidebar parsing."""
import asyncio
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup

OUTPUT_FILE = "debug_external.txt"

async def main():
    out = []
    def log(msg=""):
        out.append(msg)

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=False)
        page = await browser.new_page()
        
        # Test with Austria (eoivienna) - the one the user showed
        url = "https://www.eoivienna.gov.in"
        log(f"Loading {url}...")
        try:
            await page.goto(url, wait_until="networkidle", timeout=30000)
        except Exception as e:
            log(f"Error loading page: {e}")
            # Try with domcontentloaded
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(3)
        
        html = await page.content()
        soup = BeautifulSoup(html, "lxml")
        
        # 1. Search for ambassador/high commissioner labels
        log("\n=== TAGS CONTAINING 'ambassador' OR 'high commissioner' ===")
        for tag in soup.find_all(True):
            text = tag.get_text(strip=True)
            if not text:
                continue
            lower_text = text.lower()
            if len(text) < 200 and ("ambassador" in lower_text or "high commissioner" in lower_text):
                log(f'  <{tag.name}> id="{tag.get("id","")}" class="{tag.get("class","")}" text="{text[:150]}"')

        # 2. Find image tags near ambassador section
        log("\n=== ALL IMG TAGS ===")
        for img in soup.find_all("img"):
            src = img.get("src", "")
            alt = img.get("alt", "")
            parent_id = img.parent.get("id", "") if img.parent else ""
            parent_class = img.parent.get("class", "") if img.parent else ""
            if src and ("ambassador" in src.lower() or "profile" in src.lower() or 
                       "photo" in src.lower() or "hom" in src.lower() or
                       alt.lower().strip() not in ("", "logo", "flag")):
                log(f'  <img> src="{src[:100]}" alt="{alt}" parent=<{img.parent.name if img.parent else "?"}> id="{parent_id}" class="{parent_class}"')

        # 3. Specifically look for the sidebar pattern from the screenshot
        # The user screenshot shows: photo, name, "Ambassador", "Profile" link
        log("\n=== LOOKING FOR PROFILE LINK ===")
        for a in soup.find_all("a"):
            text = a.get_text(strip=True).lower()
            if "profile" in text:
                container = a.parent
                while container and container.name not in ("div", "section", "aside", "body"):
                    container = container.parent
                if container:
                    log(f'  Profile link found in: <{container.name}> id="{container.get("id","")}" class="{container.get("class","")}"')
                    log(f'  Container HTML (first 2000 chars):')
                    log(container.prettify()[:2000])

        # 4. Look for common sidebar class patterns
        log("\n=== SIDEBAR / RIGHT COLUMN CONTAINERS ===")
        for tag in soup.find_all(["div", "aside", "section"]):
            classes = " ".join(tag.get("class", []))
            tag_id = tag.get("id", "")
            combined = f"{classes} {tag_id}".lower()
            if any(k in combined for k in ("sidebar", "right", "widget", "hom_ambas", "ambass", "profile")):
                text = tag.get_text(strip=True)
                if len(text) < 500:
                    log(f'  <{tag.name}> id="{tag_id}" class="{classes}" text="{text[:200]}"')

        # 5. Also try algiers embassy
        url2 = "https://www.indianembassyalgiers.gov.in"
        log(f"\n\n=== LOADING {url2} ===")
        try:
            await page.goto(url2, wait_until="networkidle", timeout=30000)
        except:
            await page.goto(url2, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(3)
        
        html2 = await page.content()
        soup2 = BeautifulSoup(html2, "lxml")
        
        log("\n=== AMBASSADOR TAGS ON ALGIERS EMBASSY ===")
        for tag in soup2.find_all(True):
            text = tag.get_text(strip=True)
            if not text:
                continue
            lower_text = text.lower()
            if len(text) < 200 and ("ambassador" in lower_text or "high commissioner" in lower_text):
                log(f'  <{tag.name}> id="{tag.get("id","")}" class="{tag.get("class","")}" text="{text[:150]}"')

        log("\n=== PROFILE LINK ON ALGIERS ===")
        for a in soup2.find_all("a"):
            text = a.get_text(strip=True).lower()
            if "profile" in text:
                container = a.parent
                while container and container.name not in ("div", "section", "aside", "body"):
                    container = container.parent
                if container:
                    log(f'  Profile link in: <{container.name}> id="{container.get("id","")}" class="{container.get("class","")}"')
                    log(container.prettify()[:2000])

        await browser.close()

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print(f"Done. Results written to {OUTPUT_FILE}")

asyncio.run(main())
