import asyncio
from playwright.async_api import async_playwright

async def run_test():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        
        print("1. Login")
        await page.goto("http://localhost:8080/login.html")
        # Assuming frontend mocks the login or we need real credentials
        # We will type something to see if JS throws errors
        await page.fill("input[type='email']", "test@test.com")
        await page.fill("input[type='password']", "password")
        await page.click("button[type='submit']")
        
        # Wait for redirect
        await page.wait_for_url("**/index.html", timeout=5000)
        print("Logged in successfully.")
        
        print("2. Settings")
        await page.click("a[href='/settings.html']")
        await page.wait_for_selector("#niche")
        await page.fill("#niche", "dentists")
        await page.fill("#targetCity", "Dallas, TX")
        await page.check("#mockDataMode")
        await page.click("button[type='submit']")
        # Wait for some success indication or just wait a bit
        await page.wait_for_timeout(1000)
        
        print("3. Discover")
        await page.click("a[href='/discover.html']")
        await page.wait_for_selector("#searchQuery")
        await page.fill("#searchQuery", "dentists")
        await page.fill("#city", "Dallas, TX")
        await page.click("button[type='submit']")
        
        # 4. Scan progress
        print("Waiting for scan progress...")
        await page.wait_for_selector("#progressContainer", state="visible")
        # Wait until progress reaches 100% or finishes
        # This might take a few seconds
        try:
            await page.wait_for_selector("#viewLeadsBtn", state="visible", timeout=30000)
            print("Scan completed.")
        except Exception as e:
            print("Scan did not complete in 30s", e)
            
        print("5. Leads Table")
        await page.click("#viewLeadsBtn")
        await page.wait_for_url("**/leads.html", timeout=5000)
        # Wait for rows
        await page.wait_for_selector("table tbody tr")
        print("Leads loaded.")
        
        print("6. Lead Detail")
        await page.click("table tbody tr:first-child a")
        # Wait for lead detail page
        await page.wait_for_url("**/lead-detail.html*", timeout=5000)
        await page.wait_for_selector("#leadName")
        print("Lead Detail loaded.")
        
        print("7. Outreach Draft")
        await page.click("#generateDraftBtn")
        await page.wait_for_function("document.getElementById('draftContent').value !== ''")
        print("Draft generated.")
        
        print("8. Suppression")
        await page.click("#suppressBtn")
        # Wait for redirect to leads.html or success message
        await page.wait_for_timeout(1000)
        print("Suppressed.")
        
        print("9. Export CSV")
        await page.goto("http://localhost:8080/exports.html")
        await page.wait_for_selector("#exportAllBtn")
        await page.click("#exportAllBtn")
        # Wait for download or success
        await page.wait_for_timeout(1000)
        print("Exported.")
        
        await browser.close()
        print("E2E Test completed successfully!")

if __name__ == "__main__":
    asyncio.run(run_test())
