const puppeteer = require('puppeteer');

(async () => {
  const browser = await puppeteer.launch({ headless: "new", args: ['--no-sandbox'] });
  try {
    const page = await browser.newPage();
    const errors = [];
    
    page.on('pageerror', err => errors.push(err.toString()));
    page.on('console', msg => {
      if (msg.type() === 'error') {
        errors.push(msg.text());
      }
    });

    console.log("Navigating to production URL: https://leadmap-seven.vercel.app");
    await page.goto('https://leadmap-seven.vercel.app', { waitUntil: 'networkidle0' });
    
    const title = await page.title();
    console.log("Page Title:", title);
    console.log("Console Errors:", errors.length);
    if (errors.length > 0) {
      console.log(errors.join("\n"));
    }
  } catch (err) {
    console.error("Test failed:", err);
  } finally {
    await browser.close();
  }
})();
