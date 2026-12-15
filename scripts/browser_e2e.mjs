import fs from 'node:fs/promises';
import fsSync from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { setTimeout as delay } from 'node:timers/promises';
import puppeteer from 'puppeteer';

const root = process.cwd();
const evidence = process.env.LEADMAP_EVIDENCE_DIR;
const frontend = process.env.LEADMAP_FRONTEND_URL || 'http://127.0.0.1:4173';
const frontendPort = new URL(frontend).port || '80';
const api = process.env.LEADMAP_API_URL || 'http://127.0.0.1:8000';
const auth = process.env.LEADMAP_AUTH_URL || 'http://127.0.0.1:4174';
const userAEmail = process.env.LEADMAP_TEST_USER_D_EMAIL;
const userBEmail = process.env.LEADMAP_TEST_USER_B_EMAIL;
const password = process.env.LEADMAP_TEST_AUTH_PASSWORD;
const browserPath = process.env.PUPPETEER_EXECUTABLE_PATH || puppeteer.executablePath();
const screenshotDir = path.join(evidence, 'browser-screenshots');
const previewLog = path.join(evidence, 'frontend-preview.log');
const consoleErrors = [];
const pageErrors = [];
const network = [];
let preview;
let previewLogFd;
let browser;
let page;
let stage = 'startup';

function check(condition, reason) {
  if (!condition) throw new Error(reason);
}

async function startPreview() {
  previewLogFd = fsSync.openSync(previewLog, 'a');
  preview = spawn('npm', ['run', 'preview', '--', '--host', '127.0.0.1', '--port', frontendPort, '--strictPort'], {
    cwd: root,
    env: process.env,
    detached: true,
    stdio: ['ignore', previewLogFd, previewLogFd],
  });
  const until = Date.now() + 20000;
  while (Date.now() < until) {
    if (preview.exitCode !== null) throw new Error('frontend_preview_exited');
    try {
      const response = await fetch(frontend);
      if (response.ok) return;
    } catch {}
    await delay(150);
  }
  throw new Error('frontend_preview_not_ready');
}

async function stopPreview() {
  if (!preview || preview.exitCode !== null) return;
  try { process.kill(-preview.pid, 'SIGTERM'); } catch { preview.kill('SIGTERM'); }
  await Promise.race([
    new Promise((resolve) => preview.once('exit', resolve)),
    delay(5000).then(() => preview.kill('SIGKILL')),
  ]);
  if (previewLogFd !== undefined) {
    fsSync.closeSync(previewLogFd);
    previewLogFd = undefined;
  }
}

async function clickLeafText(page, text) {
  const matched = await page.evaluate((target) => {
    const candidates = [...document.querySelectorAll('button,div')]
      .filter((element) => {
        const label = element.textContent.trim().replace(/\s+/g, ' ');
        return getComputedStyle(element).cursor === 'pointer'
          && (label === target || label.endsWith(target));
      })
      .sort((left, right) => left.textContent.trim().length - right.textContent.trim().length);
    if (!candidates.length) return false;
    candidates[0].click();
    return true;
  }, text);
  check(matched, `text_not_found:${text}`);
}

async function selectLocation(page) {
  await page.evaluate(() => {
    const target = [...document.querySelectorAll('*')].find((element) =>
      element.children.length === 0 && element.textContent.trim() === 'Select a niche...',
    );
    target?.click();
  });
  await clickLeafText(page, 'Dentists');
  await page.evaluate(() => {
    const target = [...document.querySelectorAll('*')].find((element) =>
      element.children.length === 0 && element.textContent.trim() === 'Select a country...',
    );
    target?.click();
  });
  await clickLeafText(page, 'United States');
  const cityInput = await page.waitForSelector('input[placeholder="Search city..."]', { timeout: 5000 });
  await cityInput.click();
  await cityInput.type('Austin');
  await clickLeafText(page, 'Austin, TX');
}

async function screenshot(page, name) {
  await page.screenshot({ path: path.join(screenshotDir, `${name}.png`), fullPage: true });
}

async function waitForText(page, text, timeout = 25000) {
  await page.waitForFunction(
    (value) => document.body.innerText.toLocaleLowerCase().includes(value.toLocaleLowerCase()),
    { timeout },
    text,
  );
}

function sanitizePath(url) {
  return new URL(url).pathname.replace(/[0-9a-f]{8}-[0-9a-f-]{27,}/gi, ':id');
}

try {
  check(Boolean(userAEmail && userBEmail && password && evidence), 'browser_fixture_environment_missing');
  await fs.mkdir(screenshotDir, { recursive: true });
  await fs.rm(path.join(evidence, 'browser-profile'), { recursive: true, force: true });
  await startPreview();
  browser = await puppeteer.launch({
    executablePath: browserPath,
    headless: true,
    userDataDir: path.join(evidence, 'browser-profile'),
    args: ['--no-first-run', '--disable-background-networking'],
  });
  page = await browser.newPage();
  await page.setViewport({ width: 1440, height: 1000, deviceScaleFactor: 1 });
  page.on('pageerror', (error) => pageErrors.push(error.name));
  page.on('console', (message) => {
    if (message.type() === 'error') consoleErrors.push(message.text().split(':')[0].slice(0, 100));
  });
  page.on('response', (response) => {
    const url = response.url();
    if (url.startsWith(api) || url.startsWith(auth)) {
      const parsed = new URL(url);
      network.push({
        method: response.request().method(),
        path: sanitizePath(url),
        query_keys: [...parsed.searchParams.keys()],
        status: response.status(),
      });
    }
  });

  await page.goto(`${frontend}/`, { waitUntil: 'networkidle2' });
  stage = 'login_route';
  await page.waitForFunction(() => location.pathname === '/login', { timeout: 10000 });
  stage = 'submit_login';
  await page.type('input[type="email"]', userAEmail);
  await page.type('input[type="password"]', password);
  await page.click('button[type="submit"]');
  stage = 'dashboard_after_login';
  await page.waitForFunction(() => location.pathname === '/', { timeout: 15000 });
  stage = 'dashboard_heading';
  await waitForText(page, 'PIPELINE KINETICS');
  stage = 'dashboard_kpi';
  await waitForText(page, 'Total Leads Discovered');
  stage = 'empty_dashboard';
  await delay(1000);
  const initialTotal = await page.evaluate(() => {
    const heading = [...document.querySelectorAll('h3')].find((item) => item.textContent.trim() === 'Total Leads Discovered');
    return heading?.parentElement?.querySelector('div:last-child')?.textContent.trim();
  });
  check(initialTotal === '0', 'fresh_dashboard_not_empty');
  await screenshot(page, '00-empty-dashboard');
  console.log('PASS | browser login and genuinely empty dashboard');

  await page.click('a[href="/discover"]');
  await waitForText(page, 'SCAN ANY CITY. DECODE EVERY LEAD.');
  await selectLocation(page);
  await screenshot(page, '01-discover-ready');

  await page.evaluate(() => {
    const button = [...document.querySelectorAll('button')].find((item) => item.textContent.includes('START LIVE SCAN'));
    button?.click();
  });
  await waitForText(page, 'SCAN FAILED', 20000);
  await waitForText(page, 'Live scanning is paused until Google Places storage and export rules are reviewed.', 10000);
  await screenshot(page, '02-live-provider-policy-error');
  console.log('PASS | browser displays the live-provider policy error');

  await clickLeafText(page, 'BACK');
  await selectLocation(page);
  await page.evaluate(() => {
    const button = [...document.querySelectorAll('button')].find((item) => item.textContent.includes('RUN FIXTURE SCAN'));
    button?.click();
  });
  await waitForText(page, 'SCAN COMPLETE', 35000);
  await waitForText(page, 'Found 3 businesses', 8000);
  await screenshot(page, '03-fixture-scan-complete');
  console.log('PASS | browser fixture scan queued polled and completed');

  await page.evaluate(() => {
    const button = [...document.querySelectorAll('button')].find((item) => item.textContent.includes('VIEW LEADS'));
    button?.click();
  });
  await waitForText(page, 'LEAD INTELLIGENCE');
  await waitForText(page, 'Fixture Dental Office', 15000);
  check(new URL(page.url()).searchParams.has('scan_id'), 'scan_filter_missing_from_route');
  await screenshot(page, '04-scan-filtered-leads');
  await page.evaluate(() => {
    const link = [...document.querySelectorAll('a')].find((item) => item.textContent.trim() === 'Fixture Dental Office');
    link?.click();
  });
  await waitForText(page, 'ONLINE PRESENCE', 15000);
  await waitForText(page, 'Fixture Dental Office');
  await screenshot(page, '05-lead-detail');
  await page.reload({ waitUntil: 'networkidle2' });
  await waitForText(page, 'Fixture Dental Office', 15000);
  await screenshot(page, '06-detail-after-refresh');
  await stopPreview();
  await startPreview();
  await page.reload({ waitUntil: 'networkidle2' });
  await waitForText(page, 'Fixture Dental Office', 15000);
  await screenshot(page, '06b-detail-after-frontend-restart');
  console.log('PASS | browser scan filter lead detail and refresh persistence');

  await page.evaluate(() => {
    const button = [...document.querySelectorAll('button')].find((item) => item.textContent.trim() === 'SIGN OUT');
    button?.click();
  });
  await page.waitForFunction(() => location.pathname === '/login', { timeout: 15000 });
  await page.type('input[type="email"]', userBEmail);
  await page.type('input[type="password"]', password);
  await page.click('button[type="submit"]');
  await page.waitForFunction(() => location.pathname === '/', { timeout: 15000 });
  await waitForText(page, 'PIPELINE KINETICS');
  await delay(1000);
  const switchedTotal = await page.evaluate(() => {
    const heading = [...document.querySelectorAll('h3')].find((item) => item.textContent.trim() === 'Total Leads Discovered');
    return heading?.parentElement?.querySelector('div:last-child')?.textContent.trim();
  });
  check(switchedTotal === '3', 'account_switch_loaded_wrong_dashboard');
  await page.click('a[href="/leads"]');
  await waitForText(page, 'Fixture Dental Office', 15000);
  await screenshot(page, '07-account-switch-to-user-b');
  console.log('PASS | browser logout and isolated account switching');

  await page.reload({ waitUntil: 'networkidle2' });
  await waitForText(page, 'Fixture Dental Office', 15000);
  console.log('PASS | browser state survived frontend restart and page refresh');

  const apiPaths = [...new Set(network.map((item) => `${item.method} ${item.path} ${item.status}`))].sort();
  await fs.writeFile(path.join(evidence, 'browser-network.json'), JSON.stringify({
    request_count: network.length,
    responses: network,
    unique_responses: apiPaths,
    console_error_count: consoleErrors.length,
    console_errors: consoleErrors,
    page_error_count: pageErrors.length,
  }, null, 2) + '\n');
  check(pageErrors.length === 0, 'browser_uncaught_page_error');
  check(network.some((item) => item.method === 'POST' && item.path === '/v1/scans' && item.status < 400), 'browser_scan_request_missing');
  check(network.some((item) => item.path === '/v1/leads' && item.status === 200), 'browser_leads_request_missing');
  check(network.some((item) => item.path === '/v1/leads' && item.query_keys.includes('scan_id')), 'browser_scan_filter_request_missing');
  check(network.some((item) => item.path.startsWith('/auth/v1/logout') && item.status === 204), 'browser_logout_request_missing');
  console.log(`NETWORK | responses=${network.length} unique=${apiPaths.length} console_errors=${consoleErrors.length} page_errors=${pageErrors.length}`);
  for (const name of [
    '00-empty-dashboard.png', '01-discover-ready.png', '02-live-provider-policy-error.png',
    '03-fixture-scan-complete.png', '04-scan-filtered-leads.png', '05-lead-detail.png',
    '06-detail-after-refresh.png', '06b-detail-after-frontend-restart.png', '07-account-switch-to-user-b.png',
  ]) {
    console.log(`SCREENSHOT | ${path.join(screenshotDir, name)}`);
  }
} catch (error) {
  const safe = `${stage}_${error?.name || 'browser_error'}`.slice(0, 100);
  const bodyExcerpt = page ? await page.evaluate(() => document.body.innerText.slice(0, 1000)).catch(() => '') : '';
  await page?.screenshot({ path: path.join(evidence, 'browser-failure.png'), fullPage: true }).catch(() => {});
  await fs.writeFile(path.join(evidence, 'browser-error.json'), JSON.stringify({
    error_name: error?.name || 'Error', reason: safe, stage,
    current_path: page ? new URL(page.url()).pathname : null,
    body_excerpt: bodyExcerpt,
    page_error_count: pageErrors.length, console_errors: consoleErrors,
    network,
  }, null, 2) + '\n').catch(() => {});
  console.error(`FAIL | browser E2E | ${safe}`);
  process.exitCode = 1;
} finally {
  if (browser) await browser.close();
  await stopPreview();
}
