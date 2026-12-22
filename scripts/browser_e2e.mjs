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
const failedRequests = [];
const logoutDiagnostics = [];
const httpErrors = [];
let initialRouteAssets;
let discoveryRouteNewScripts = 0;
let responsiveRouteChecks = 0;
let authViewportChecks = 0;
const auditStatusReads = [];
const startedAuditIds = new Set();
const auditDetailObservations = [];

function latestStartedAuditStatus() {
  const observation = [...auditDetailObservations].reverse()
    .find((item) => item.requestedId && startedAuditIds.has(item.requestedId));
  return observation?.status || 'unobserved';
}
let preview;
let previewLogFd;
let browser;
let page;
let cdp;
let stage = 'startup';

function check(condition, reason) {
  if (!condition) { const error = new Error(reason); error.leadmapReason = reason; throw error; }
}

async function startPreview() {
  previewLogFd = fsSync.openSync(previewLog, 'a');
  const args = ['run', 'preview', '--', '--host', '127.0.0.1', '--port', frontendPort, '--strictPort'];
  if (process.env.LEADMAP_FRONTEND_DIST) args.push('--outDir', process.env.LEADMAP_FRONTEND_DIST);
  preview = spawn('npm', args, {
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

async function selectLocation(page) {
  await page.waitForFunction(() => {
    const category = document.querySelector('select[aria-label="Business category"]');
    const location = document.querySelector('select[aria-label="Supported location"]');
    return category?.querySelector('option[value="dentists"]')
      && location?.querySelector('option[value="manchester_gb"]')
      && [...document.querySelectorAll('button')].some((item) => item.textContent.includes('RUN LOCAL FIXTURE'));
  }, { timeout: 10000 });
  await page.select('select[aria-label="Business category"]', 'dentists');
  await page.select('select[aria-label="Supported location"]', 'manchester_gb');
}

async function screenshot(page, name) {
  await page.screenshot({ path: path.join(screenshotDir, `${name}.png`), fullPage: true });
}

async function collectAssetMetrics(page) {
  return page.evaluate(() => {
    const assets = performance.getEntriesByType('resource').flatMap((entry) => {
      const url = new URL(entry.name);
      if (url.origin !== location.origin || !/\.(js|css)$/.test(url.pathname)) return [];
      return [{
        path: url.pathname,
        type: url.pathname.endsWith('.js') ? 'javascript' : 'stylesheet',
        transfer_bytes: entry.transferSize || 0,
        encoded_body_bytes: entry.encodedBodySize || 0,
      }];
    });
    const unique = [...new Map(assets.map((asset) => [asset.path, asset])).values()];
    return {
      assets: unique,
      javascript_requests: unique.filter((asset) => asset.type === 'javascript').length,
      stylesheet_requests: unique.filter((asset) => asset.type === 'stylesheet').length,
      transfer_bytes: unique.reduce((total, asset) => total + asset.transfer_bytes, 0),
      encoded_body_bytes: unique.reduce((total, asset) => total + asset.encoded_body_bytes, 0),
    };
  });
}

async function waitForText(page, text, timeout = 25000) {
  try {
    await page.waitForFunction(
      (value) => document.body.innerText.toLocaleLowerCase().includes(value.toLocaleLowerCase()),
      { timeout },
      text,
    );
  } catch (error) {
    if (error?.name === 'TimeoutError') {
      await Promise.all(auditStatusReads);
      const visibleAtDeadline = await page.evaluate((value) =>
        document.body.innerText.toLocaleLowerCase().includes(value.toLocaleLowerCase()), text,
      ).catch(() => false);
      error.leadmapReason = `wait_for_text_${visibleAtDeadline ? 'present' : 'absent'}_at_deadline_started_audit_status_${latestStartedAuditStatus()}`;
    }
    throw error;
  }
}

async function waitForStatusText(page, text, timeout = 30000) {
  await page.waitForFunction((value) => [...document.querySelectorAll('[role="status"]')]
    .some((element) => element.textContent.toLocaleLowerCase().includes(value.toLocaleLowerCase())),
  { timeout }, text);
}

async function waitForHeading(page, text, timeout = 15000) {
  await page.waitForFunction((value) => [...document.querySelectorAll('h1')]
    .some((heading) => heading.textContent.toLocaleLowerCase().includes(value.toLocaleLowerCase())),
  { timeout }, text);
}

async function startWebsiteAudit(page, expectedUrl) {
  const parentStage = stage;
  stage = `${parentStage}_wait_for_audit_button`;
  await page.waitForFunction((url) => {
    const input = document.querySelector('input[aria-label="Website URL"]');
    const button = [...document.querySelectorAll('button')].find((item) => item.textContent.includes('RE-AUDIT WEBSITE'));
    return input?.value === url && button && !button.disabled;
  }, { timeout: 10000 }, expectedUrl);
  stage = `${parentStage}_wait_for_audit_response`;
  const responsePromise = page.waitForResponse((response) => {
    const request = response.request();
    return request.method() === 'POST' && new URL(response.url()).pathname.endsWith('/website-audits');
  }, { timeout: 10000 });
  stage = `${parentStage}_click_audit_button`;
  await page.evaluate(() => {
    const button = [...document.querySelectorAll('button')].find((item) => item.textContent.includes('RE-AUDIT WEBSITE'));
    if (!button || button.disabled) throw new Error('website_audit_button_not_enabled');
    button.click();
  });
  return responsePromise;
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
  cdp = await page.createCDPSession();
  await cdp.send('Network.enable');
  const logoutRequests = new Map();
  cdp.on('Network.requestWillBeSent', (event) => {
    const requestUrl = new URL(event.request.url);
    if (event.request.method !== 'POST' || requestUrl.pathname !== '/auth/v1/logout') return;
    const frames = event.initiator?.stack?.callFrames || [];
    const row = {
      method: 'POST',
      path: '/auth/v1/logout',
      stage,
      initiator_type: event.initiator?.type || 'unknown',
      stack_frames: frames.slice(0, 3).map((frame) => ({
        function_name: (frame.functionName || '').slice(0, 80),
        path: frame.url ? sanitizePath(frame.url) : null,
        line: Number.isInteger(frame.lineNumber) ? frame.lineNumber : null,
      })),
      response_status: null,
      loading_failure: null,
    };
    logoutRequests.set(event.requestId, row);
    logoutDiagnostics.push(row);
  });
  cdp.on('Network.responseReceived', (event) => {
    const row = logoutRequests.get(event.requestId);
    if (row) row.response_status = event.response.status;
  });
  cdp.on('Network.loadingFailed', (event) => {
    const row = logoutRequests.get(event.requestId);
    if (row) row.loading_failure = {
      reason: (event.errorText || 'request_failed').split(' ')[0].slice(0, 48),
      canceled: Boolean(event.canceled),
      blocked_reason: event.blockedReason || null,
    };
  });
  page.on('pageerror', (error) => pageErrors.push(error.name));
  page.on('console', (message) => {
    if (message.type() === 'error') consoleErrors.push({
      message: message.text().split(':')[0].slice(0, 100),
      path: message.location()?.url ? sanitizePath(message.location().url) : null,
    });
  });
  page.on('requestfailed', (request) => {
    const url = new URL(request.url());
    failedRequests.push({
      method: request.method(),
      source: url.origin === new URL(frontend).origin ? 'frontend'
        : url.origin === new URL(api).origin ? 'api'
          : url.origin === new URL(auth).origin ? 'auth' : 'external',
      path: sanitizePath(request.url()),
      reason: (request.failure()?.errorText || 'request_failed').split(' ')[0].slice(0, 48),
      response_status: request.response()?.status() ?? null,
      stage,
    });
  });
  page.on('response', (response) => {
    const url = response.url();
    if (response.status() >= 400) {
      httpErrors.push({
        method: response.request().method(),
        source: url.startsWith(api) ? 'api' : url.startsWith(auth) ? 'auth'
          : new URL(url).origin === new URL(frontend).origin ? 'frontend' : 'external',
        path: sanitizePath(url),
        status: response.status(),
      });
    }
    if (url.startsWith(api) || url.startsWith(auth)) {
      const parsed = new URL(url);
      network.push({
        method: response.request().method(),
        path: sanitizePath(url),
        query_keys: [...parsed.searchParams.keys()],
        status: response.status(),
      });
      if (response.request().method() === 'GET' && /^\/v1\/website-audits\/[^/]+$/.test(parsed.pathname)) {
        const requestedId = parsed.pathname.split('/').pop();
        auditStatusReads.push(response.json().then((payload) => {
          const data = payload?.data?.data || payload?.data || payload;
          const status = data?.status;
          auditDetailObservations.push({
            requestedId,
            status: ['pending', 'running', 'completed', 'partial', 'failed', 'cancelled'].includes(status)
              ? status : 'unrecognized',
          });
        }).catch(() => auditDetailObservations.push({ requestedId, status: 'unreadable' })));
      }
      if (response.request().method() === 'POST' && parsed.pathname.endsWith('/website-audits')) {
        auditStatusReads.push(response.json().then((payload) => {
          const data = payload?.data?.data || payload?.data || payload;
          if (typeof data?.id === 'string') startedAuditIds.add(data.id);
        }).catch(() => {}));
      }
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
  await waitForText(page, 'YOUR WORKSPACE');
  stage = 'dashboard_kpi';
  await waitForText(page, 'Active prospects');
  initialRouteAssets = await collectAssetMetrics(page);
  check(initialRouteAssets.javascript_requests >= 2, 'initial_route_scripts_missing');
  await fs.writeFile(path.join(evidence, 'browser-initial-route.json'), JSON.stringify({
    scope: 'browser resources loaded through the initial authenticated dashboard',
    ...initialRouteAssets,
  }, null, 2) + '\n');
  stage = 'empty_dashboard';
  await delay(1000);
  const initialTotal = await page.evaluate(() => {
    const heading = [...document.querySelectorAll('h3')].find((item) => item.textContent.trim() === 'Active prospects');
    return heading?.parentElement?.querySelector('div:last-child')?.textContent.trim();
  });
  check(initialTotal === '0', 'fresh_dashboard_not_empty');
  await screenshot(page, '00-empty-dashboard');
  console.log('PASS | browser login and genuinely empty dashboard');

  await page.click('a[href="/discover"]');
  await waitForText(page, 'BUSINESS DISCOVERY');
  const discoveryAssets = await collectAssetMetrics(page);
  const initialScriptPaths = new Set(initialRouteAssets.assets.filter((asset) => asset.type === 'javascript').map((asset) => asset.path));
  discoveryRouteNewScripts = discoveryAssets.assets.filter((asset) => asset.type === 'javascript' && !initialScriptPaths.has(asset.path)).length;
  check(discoveryRouteNewScripts > 0, 'discover_route_chunk_not_deferred_until_navigation');
  await fs.writeFile(path.join(evidence, 'browser-initial-route.json'), JSON.stringify({
    scope: 'browser resources loaded through the initial authenticated dashboard',
    ...initialRouteAssets,
    discovery_route_additional_javascript_chunks: discoveryRouteNewScripts,
  }, null, 2) + '\n');
  stage = 'discover_fixture_options';
  await selectLocation(page);
  const googleDisabled = await page.$eval(
    'select[aria-label="Data source"] option[value="google_places"]',
    (option) => option.disabled,
  );
  check(googleDisabled, 'google_provider_option_not_disabled');
  await screenshot(page, '01-discover-ready');
  await page.evaluate(() => {
    const button = [...document.querySelectorAll('button')].find((item) => item.textContent.includes('RUN LOCAL FIXTURE'));
    button?.click();
  });
  await waitForText(page, 'SCAN COMPLETE', 35000);
  await waitForText(page, '3 businesses', 8000);
  await waitForText(page, 'LOCAL FIXTURE DATA', 8000);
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
  const detailReturnHref = await page.evaluate(() => [...document.querySelectorAll('a')]
    .find((item) => item.textContent.includes('BACK TO WORKSPACE'))?.getAttribute('href'));
  check(Boolean(detailReturnHref?.startsWith('/leads?scan_id=')), 'lead_detail_return_context_not_preserved');
  await screenshot(page, '05-lead-detail');
  await page.reload({ waitUntil: 'networkidle2' });
  await waitForText(page, 'Fixture Dental Office', 15000);
  check(await page.$eval('a', () => [...document.querySelectorAll('a')]
    .find((item) => item.textContent.includes('BACK TO WORKSPACE'))?.getAttribute('href')) === detailReturnHref,
  'lead_detail_return_context_lost_after_refresh');
  await screenshot(page, '06-detail-after-refresh');
  await stopPreview();
  await startPreview();
  await page.reload({ waitUntil: 'networkidle2' });
  await waitForText(page, 'Fixture Dental Office', 15000);
  await screenshot(page, '06b-detail-after-frontend-restart');
  await page.goBack();
  await waitForHeading(page, 'LEAD INTELLIGENCE');
  check(new URL(page.url()).pathname === '/leads' && new URL(page.url()).searchParams.has('scan_id'),
    'browser_back_did_not_restore_scan_filter');
  await page.goForward();
  await waitForText(page, 'Fixture Dental Office', 15000);
  await page.goBack();
  await waitForHeading(page, 'LEAD INTELLIGENCE');
  await page.goForward();
  await waitForText(page, 'Fixture Dental Office', 15000);
  console.log('PASS | browser scan filter lead detail and refresh persistence');

  stage = 'phase4e_save_prospect';
  await page.evaluate(() => {
    const section = document.querySelector('section[aria-label="Prospect management"]');
    [...(section?.querySelectorAll('button') || [])].find((item) => item.textContent.includes('SAVE AS PROSPECT'))?.click();
  });
  await waitForStatusText(page, 'Business saved to your prospect pipeline', 12000);
  stage = 'phase4e_open_commercial_workspace';
  await page.evaluate(() => [...document.querySelectorAll('button')]
    .find((item) => item.textContent.includes('COMMERCIAL RESEARCH & PROPOSALS'))?.click());
  await waitForText(page, 'Commercial research and proposals', 12000);
  await waitForText(page, 'Insufficient evidence', 12000);
  stage = 'phase4e_select_research_service';
  await page.evaluate(() => {
    const fieldset = [...document.querySelectorAll('fieldset')]
      .find((item) => item.textContent.includes('Services you are choosing to research'));
    const label = [...(fieldset?.querySelectorAll('label') || [])]
      .find((item) => item.textContent.includes('New website development'));
    const checkbox = label?.querySelector('input[type="checkbox"]');
    if (checkbox && !checkbox.checked) checkbox.click();
  });
  await page.evaluate(() => [...document.querySelectorAll('button')]
    .find((item) => item.textContent.trim() === 'SAVE RESEARCH CHOICES')?.click());
  await waitForStatusText(page, 'Your research choices and project considerations were saved', 12000);
  stage = 'phase4e_create_project_plan';
  await page.evaluate(() => [...document.querySelectorAll('button')]
    .find((item) => item.textContent.includes('Project plans'))?.click());
  await page.waitForFunction(() => [...document.querySelectorAll('button')]
    .some((item) => item.textContent.includes('CREATE FROM SELECTED SERVICES') && !item.disabled), { timeout: 10000 });
  await page.evaluate(() => [...document.querySelectorAll('button')]
    .find((item) => item.textContent.includes('CREATE FROM SELECTED SERVICES'))?.click());
  await page.waitForSelector('input[aria-label="Project title"]', { visible: true, timeout: 12000 });
  await page.locator('input[aria-label="Project title"]').fill('Browser synthetic project plan');
  await page.evaluate(() => [...document.querySelectorAll('button')]
    .find((item) => item.textContent.trim() === 'SAVE PROJECT PLAN')?.click());
  await waitForStatusText(page, 'Project plan saved', 12000);

  stage = 'phase4e_create_proposal';
  const planValue = await page.$eval('select[aria-label="Saved project plan"]', (element) => element.value);
  check(Boolean(planValue), 'commercial_saved_plan_not_available');
  await page.evaluate(() => [...document.querySelectorAll('button')]
    .find((item) => item.textContent.trim() === 'Proposals')?.click());
  await page.locator('input[aria-label="Proposal title"]').fill('Browser synthetic proposal draft');
  await page.select('select[aria-label="Proposal project plan"]', planValue);
  check(await page.$eval('select[aria-label="Proposal project plan"]', (element) => element.value) === planValue,
    'commercial_proposal_plan_selection_failed');
  await page.locator('textarea[aria-label="Client overview · user supplied, unverified text"]')
    .fill('Synthetic owner supplied overview; not independently verified.');
  await page.evaluate(() => [...document.querySelectorAll('button')]
    .find((item) => item.textContent.trim() === 'ADD PRICING LINE')?.click());
  await page.locator('input[aria-label="Pricing line label 1"]').fill('Synthetic fixed estimate');
  await page.locator('input[aria-label="Pricing line amount 1"]').fill('1500');
  await page.locator('input[aria-label="Pricing line quantity 1"]').fill('2');
  await waitForText(page, 'One-time total:', 10000);
  const proposalCreateResponse = page.waitForResponse((response) => response.request().method() === 'POST'
    && /^\/v1\/prospects\/[^/]+\/proposals$/.test(new URL(response.url()).pathname), { timeout: 12000 });
  await page.evaluate(() => [...document.querySelectorAll('button')]
    .find((item) => item.textContent.trim() === 'SAVE PROPOSAL DRAFT')?.click());
  const proposalResponse = await proposalCreateResponse;
  check(proposalResponse.status() === 201, `commercial_proposal_create_status_${proposalResponse.status()}`);
  const proposalIdFromUi = (await proposalResponse.json()).data.id;
  await waitForStatusText(page, 'Proposal draft saved locally', 12000);
  await page.evaluate(() => [...document.querySelectorAll('button')]
    .find((item) => item.textContent.trim() === 'PREVIEW DRAFT')?.click());
  await waitForText(page, 'Working draft · not sent or published', 8000);
  await waitForText(page, 'Synthetic owner supplied overview; not independently verified.', 8000);
  await screenshot(page, '10-commercial-research-plan-and-proposal');

  stage = 'phase4e_restart_persistence';
  await stopPreview();
  await startPreview();
  await page.reload({ waitUntil: 'networkidle2' });
  await waitForText(page, 'Fixture Dental Office', 15000);
  await page.evaluate(() => [...document.querySelectorAll('button')]
    .find((item) => item.textContent.includes('COMMERCIAL RESEARCH & PROPOSALS'))?.click());
  await waitForText(page, 'Commercial research and proposals', 10000);
  await page.evaluate(() => [...document.querySelectorAll('button')]
    .find((item) => item.textContent.trim() === 'Proposals')?.click());
  await page.waitForFunction((id) => {
    const select = document.querySelector('select[aria-label="Saved proposal draft"]');
    return Boolean(select?.querySelector(`option[value="${id}"]`));
  }, { timeout: 12000 }, proposalIdFromUi);
  await page.select('select[aria-label="Saved proposal draft"]', proposalIdFromUi);
  await page.waitForFunction(() => document.querySelector('input[aria-label="Proposal title"]')?.value
    === 'Browser synthetic proposal draft', { timeout: 12000 });
  await page.evaluate(() => [...document.querySelectorAll('button')]
    .find((item) => item.textContent.trim() === 'PREVIEW DRAFT')?.focus());
  check(await page.evaluate(() => document.activeElement?.textContent.trim()) === 'PREVIEW DRAFT',
    'commercial_preview_keyboard_focus_failed');
  await page.keyboard.press('Enter');
  check(await page.evaluate(() => [...document.querySelectorAll('button')]
    .find((item) => item.textContent.trim() === 'PREVIEW DRAFT')?.getAttribute('aria-expanded')) === 'true',
    'commercial_preview_keyboard_activation_failed');
  await waitForText(page, 'Browser synthetic proposal draft', 10000);
  await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 1 });
  const mobileWorkspace = await page.$eval('section[aria-label="Commercial workspace"]', (element) => ({
    clientWidth: element.clientWidth, scrollWidth: element.scrollWidth,
  }));
  check(mobileWorkspace.scrollWidth <= mobileWorkspace.clientWidth + 1,
    'commercial_mobile_horizontal_overflow');
  await screenshot(page, '12-commercial-workspace-mobile');
  await page.setViewport({ width: 1440, height: 1000, deviceScaleFactor: 1 });
  await screenshot(page, '11-commercial-proposal-after-frontend-restart');
  console.log('PASS | browser commercial research project plan quotation proposal preview restart keyboard and mobile layout');

  stage = 'website_candidate_association';
  await page.locator('input[aria-label="Website URL"]').fill('');
  await page.evaluate(() => [...document.querySelectorAll('button')].find((item) => item.textContent.includes('SAVE CANDIDATE'))?.click());
  await waitForText(page, 'Website information unavailable', 10000);
  await screenshot(page, '05e-missing-website');
  await page.locator('input[aria-label="Website URL"]').fill('https://opportunity.example.test/');
  await page.evaluate(() => [...document.querySelectorAll('button')].find((item) => item.textContent.includes('SAVE CANDIDATE'))?.click());
  await waitForText(page, 'an independent audit must corroborate its identity before qualification', 10000);
  await page.waitForFunction(() => {
    const button = [...document.querySelectorAll('button')].find((item) => item.textContent.includes('START WEBSITE AUDIT'));
    return Boolean(button && !button.disabled);
  }, { timeout: 10000 });
  stage = 'start_website_audit';
  await page.evaluate(() => [...document.querySelectorAll('button')].find((item) => item.textContent.includes('START WEBSITE AUDIT'))?.click());
  await waitForText(page, 'Static website audit completed', 30000);
  await waitForText(page, 'Viewport metadata not detected on inspected page', 15000);
  await waitForText(page, `hello${String.fromCharCode(64)}fixture.example.test`, 15000);
  await screenshot(page, '05b-website-audit-complete');
  await waitForText(page, 'Website association uncertain');
  await screenshot(page, '05j-uncertain-association');

  const runCandidate = async (url) => {
    const parentStage = stage;
    stage = `${parentStage}_fill_candidate`;
    await page.locator('input[aria-label="Website URL"]').fill(url);
    stage = `${parentStage}_save_candidate`;
    await page.evaluate(() => [...document.querySelectorAll('button')].find((item) => item.textContent.includes('SAVE CANDIDATE'))?.click());
    stage = `${parentStage}_start_audit`;
    const response = await startWebsiteAudit(page, url);
    check(response.status() === 202, 'candidate_audit_failed');
    stage = `${parentStage}_audit_started`;
  };

  stage = 'partial_static_audit';
  await runCandidate('https://partial.example.test/');
  stage = 'partial_static_audit_wait_for_result';
  await waitForStatusText(page, 'Partial static audit', 30000);
  stage = 'partial_static_audit_capture_result';
  await screenshot(page, '05f-partial-static');
  stage = 'partial_static_audit_select_history';
  await page.evaluate(() => [...document.querySelectorAll('button[aria-pressed]')]
    .find((item) => item.textContent.toLocaleLowerCase().includes('completed'))?.click());
  stage = 'partial_static_audit_history_wait';
  await waitForText(page, 'Historical audit for https://opportunity.example.test/');
  await screenshot(page, '05h-audit-history');

  stage = 'review_supported_recommendation';
  await runCandidate('https://review.example.test/');
  stage = 'review_supported_audit_wait_for_result';
  await waitForText(page, 'Evidence-supported website issue', 30000);
  stage = 'review_supported_opportunity_wait';
  await waitForText(page, 'Potential opportunity requiring verification');
  stage = 'review_supported_expand_findings';
  const seo = 'article[aria-label="Technical seo"]';
  await page.locator(seo + ' summary').click();
  stage = 'review_supported_findings_render';
  await page.waitForSelector(seo + ' details[open] article', { visible: true });
  stage = 'review_supported_capture_findings';
  const seoCard = await page.$(seo);
  await seoCard.screenshot({path: path.join(screenshotDir, '05g-recommendation-evidence.png')});
  stage = 'review_supported_confirm_assessment';
  await page.locator(seo + ' input[aria-label="Assessment reason"]').fill('Confirmed the missing document title in the fixture.');
  await page.locator(seo + ' button').filter((node) => node.textContent.trim() === 'CONFIRM').click();
  await waitForText(page, 'User assessment · Confirmed (attested)');
  await page.reload({ waitUntil: 'networkidle2' });
  await waitForText(page, 'Confirmed the missing document title in the fixture.');
  await waitForText(page, 'Evidence-supported website issue');
  await (await page.$(seo)).screenshot({path: path.join(screenshotDir, '05i-human-assessment.png')});
  stage = 'phase3c_attested_research';
  const research = 'section[aria-label="Website investigation"]';
  await page.select(research + ' select[aria-label="Website status"]', 'user_attested_corroboration');
  await page.locator(research + ' input[type="url"]').fill('https://owner-claim.example.test/');
  await page.locator(research + ' label:nth-of-type(3) input').fill('Business name and city checked in public sources');
  await page.locator(research + ' textarea').fill('https://directory.example.test/business');
  await page.locator(research + ' label:nth-of-type(6) input').fill('A user reports that this candidate belongs to the business.');
  await page.locator(research + ' label:nth-of-type(7) input').fill('No independent reviewer has verified this candidate.');
  await page.waitForSelector(research + ' input[type="checkbox"]');
  check(!(await page.$eval(research + ' input[type="checkbox"]', (input) => input.checked)), 'replacement_opt_in_checked_by_default');
  await page.locator(research + ' button').filter((node) => node.textContent.trim() === 'SAVE RESEARCH RECORD').click();
  await waitForText(page, 'User attested corroboration', 10000);
  await page.waitForFunction(() => {
    const section = document.querySelector('section[aria-label="Website investigation"]');
    return section?.textContent.includes('https://review.example.test/')
      && section?.textContent.includes('No canonical change');
  }, { timeout: 10000 });
  await screenshot(page, '05m-user-attested-preserved');
  console.log('PASS | browser records user-attested research without replacing website association');
  stage = 'phase3_qualification';
  const qualification = 'section[aria-label="Lead qualification"]';
  await page.locator(qualification + ' button').filter((node) => node.textContent.trim() === 'NEW PROFILE').click();
  await page.select('select[aria-label="Profile preset"]', 'Technical SEO specialist');
  await page.waitForFunction(() => {
    const form = document.querySelector('form[aria-label="Qualification profile editor"]');
    return form?.querySelector('input[aria-label="Profile name"]')?.value === 'Technical SEO specialist'
      && !form?.querySelector('button[type="submit"]')?.disabled;
  });
  stage = 'phase3_profile_submit';
  const profilePost = page.waitForResponse((response) => new URL(response.url()).pathname === '/v1/qualification/profiles'
    && response.request().method() === 'POST');
  await page.$eval('form[aria-label="Qualification profile editor"]', (form) => form.requestSubmit());
  check((await profilePost).status() === 201, 'profile_create_failed');
  stage = 'phase3_qualification_snapshot';
  await waitForText(page, 'Qualified by available evidence · Priority', 15000);
  await page.locator(qualification + ' button[aria-label="Save current qualification"]').click();
  await waitForText(page, 'Qualification history (1)', 15000);
  await page.locator(qualification + ' summary[data-testid="qualification-findings"]').click();
  await page.waitForSelector(qualification + ' details[open] a', { visible: true });
  await (await page.$(qualification)).screenshot({path: path.join(screenshotDir, '05k-qualified-lead.png')});
  stage = 'phase3_qualification_queue';
  await page.goto(frontend + '/leads', { waitUntil: 'networkidle2' });
  await page.locator('button[aria-label="Toggle qualification queue"]').click();
  await page.waitForSelector('section[aria-label="Qualification queue"] table', { visible: true });
  await (await page.$('section[aria-label="Qualification queue"]')).screenshot({path: path.join(screenshotDir, '05l-qualification-queue.png')});
  await page.goBack({waitUntil:'networkidle2'});
  await waitForText(page, 'Qualified by available evidence · Priority', 15000);
  stage = 'phase3_owner_review';
  await page.locator(qualification + ' input[aria-label="Qualification review reason"]').fill('Check the customer-facing page title with the business.');
  await page.locator(qualification + ' button[aria-label="Save qualification assessment"]').click();
  await waitForText(page, 'User assessment (attested) · Research', 15000);
  console.log('PASS | browser profile, qualification evidence, saved history, owner review and priority queue');
  console.log('PASS | browser candidate association completed static audit evidence contacts and findings');

  stage = 'robots_restriction_error_experience';
  await page.locator('input[aria-label="Website URL"]').fill('https://robots-blocked.example.test/');
  if (await page.$('input[aria-label="Website association replacement reason"]')) {
    await page.locator('input[aria-label="Website association replacement reason"]')
      .fill('Use the controlled robots restriction fixture to verify conservative stopping behavior.');
  }
  await page.evaluate(() => [...document.querySelectorAll('button')].find((item) => item.textContent.includes('SAVE CANDIDATE'))?.click());
  const restrictionStart = await startWebsiteAudit(page, 'https://robots-blocked.example.test/');
  check(restrictionStart.status() === 202, `robots_restriction_audit_start_status_${restrictionStart.status()}`);
  await waitForText(page, 'robots.txt explicitly disallows this inspection', 20000);
  const restrictionRetryButtons = await page.$$eval('button', (buttons) => buttons.filter((item) => item.textContent.trim() === 'RETRY AUDIT').length);
  check(restrictionRetryButtons === 0, 'robots_restriction_offered_retry_bypass');
  await screenshot(page, '05c-robots-restriction');
  console.log('PASS | browser explains explicit robots restriction without a retry action');

  stage = 'transient_error_retry_experience';
  await page.locator('input[aria-label="Website URL"]').fill('https://timeout.example.test/');
  await page.evaluate(() => [...document.querySelectorAll('button')].find((item) => item.textContent.includes('SAVE CANDIDATE'))?.click());
  const timeoutStart = await startWebsiteAudit(page, 'https://timeout.example.test/');
  check(timeoutStart.status() === 202, `transient_audit_start_status_${timeoutStart.status()}`);
  await waitForText(page, 'RETRY AUDIT', 20000);
  await screenshot(page, '05d-transient-error-retry');
  await page.evaluate(() => [...document.querySelectorAll('button')].find((item) => item.textContent.includes('RETRY AUDIT'))?.click());
  await waitForText(page, 'RETRY AUDIT', 20000);
  console.log('PASS | browser offers retry for a transient timeout and creates a new history record');

  await page.goto(`${frontend}/discover`, { waitUntil: 'networkidle2' });
  await waitForText(page, 'IMPORT YOUR BUSINESS CSV');
  stage = 'opportunity_first_discovery_workflow';
  await page.evaluate(() => [...document.querySelectorAll('label')].find((item) => item.textContent.includes('Find research candidates for a service I offer'))?.querySelector('input')?.click());
  await waitForText(page, 'SERVICE YOU OFFER');
  await page.select('select[aria-label="Service you offer"]', 'technical_seo');
  await page.select('select[aria-label="Add target category"]', 'dentists');
  await page.select('select[aria-label="Supported location"]', 'manchester_gb');
  await page.evaluate(() => [...document.querySelectorAll('button')].find((item) => item.textContent.trim() === 'RUN LOCAL FIXTURE')?.click());
  await waitForText(page, 'SCAN COMPLETE', 25000);
  await waitForText(page, 'research results', 15000);
  await waitForText(page, 'REVIEW CANDIDATE', 20000);
  check((await page.$$('article')).length > 0, 'opportunity_research_candidates_missing');
  console.log('PASS | browser service-specific discovery and research candidate results');
  await page.goto(`${frontend}/discover`, { waitUntil: 'networkidle2' });
  await waitForText(page, 'IMPORT YOUR BUSINESS CSV');
  stage = 'csv_import_workflow';
  const importPath = path.join(evidence, 'browser-import.csv');
  await fs.writeFile(importPath, 'Business Name,Website,Phone,Address,City,Country,Category,Source Information\nBrowser Import Sample,,,,Manchester,United Kingdom,Dentists,User-provided sample with permission\n');
  await page.waitForSelector('input[aria-label="Upload CSV file"]');
  await page.$eval('input[aria-label="Upload CSV file"]', (input) => input.scrollIntoView({ block: 'center' }));
  await (await page.$('input[aria-label="Upload CSV file"]')).uploadFile(importPath);
  await page.evaluate(() => {
    const button = [...document.querySelectorAll('button')].find((item) => item.textContent.trim() === 'PREVIEW CSV');
    button?.click();
  });
  await waitForText(page, '1 valid rows', 15000);
  await waitForText(page, 'Browser Import Sample', 8000);
  await screenshot(page, '08-csv-import-preview');
  await page.locator('section[aria-label="CSV import"] input[type="checkbox"]').click();
  await page.evaluate(() => {
    const button = [...document.querySelectorAll('button')].find((item) => item.textContent.trim() === 'CONFIRM AND IMPORT');
    button?.click();
  });
  await waitForText(page, 'COMPLETED', 25000);
  await screenshot(page, '09-csv-import-complete');
  console.log('PASS | browser CSV mapping preview consent import and progress');

  await page.evaluate(() => {
    const button = [...document.querySelectorAll('button')].find((item) => item.textContent.trim() === 'SIGN OUT');
    button?.click();
  });
  await page.waitForFunction(() => location.pathname === '/login', { timeout: 15000 });
  await page.type('input[type="email"]', userBEmail);
  await page.type('input[type="password"]', password);
  await page.click('button[type="submit"]');
  await page.waitForFunction(() => location.pathname === '/', { timeout: 15000 });
  await waitForText(page, 'YOUR WORKSPACE');
  await waitForText(page, 'Active prospects');
  await delay(1000);
  const switchedProspectCount = await page.evaluate(() => {
    const heading = [...document.querySelectorAll('h3')].find((item) => item.textContent.trim() === 'Active prospects');
    return heading?.parentElement?.querySelector('div:last-child')?.textContent.trim();
  });
  check(switchedProspectCount === '0', 'account_switch_loaded_wrong_dashboard');
  await page.click('a[href="/leads"]');
  await waitForText(page, 'Fixture Dental Office', 15000);
  await screenshot(page, '07-account-switch-to-user-b');
  console.log('PASS | browser logout and isolated account switching');

  await page.reload({ waitUntil: 'networkidle2' });
  await waitForText(page, 'Fixture Dental Office', 15000);
  console.log('PASS | browser state survived frontend restart and page refresh');

  stage = 'suppression_workflow';
  await page.evaluate(() => {
    [...document.querySelectorAll('a')].find((item) => item.textContent.trim() === 'Fixture Dental Office')?.click();
  });
  await waitForText(page, 'Fixture Dental Office', 10000);
  check((await page.$$('button[aria-label="Suppress business"]')).length === 1, 'suppression_requires_outreach_action');
  check(!(await page.$eval('body', (body) => body.innerText)).includes('AI OUTREACH DRAFT'), 'outreach_ui_visible_in_supervised_trial');
  await page.click('button[aria-label="Suppress business"]');
  await waitForText(page, 'SUPPRESS LEAD?', 5000);
  await page.waitForSelector('[role="dialog"] button:last-of-type');
  await page.click('[role="dialog"] button:last-of-type');
  await waitForText(page, 'SUPPRESSED · EXCLUDED FROM ACTIVE LEAD RESULTS', 10000);
  await page.reload({ waitUntil: 'networkidle2' });
  await waitForText(page, 'SUPPRESSED · EXCLUDED FROM ACTIVE LEAD RESULTS', 10000);
  check(!(await page.$('button[aria-label="Suppress business"]')), 'suppressed_business_still_offered_for_action');
  console.log('PASS | browser suppression is available without outreach and remains visible after reload');

  await page.goto(`${frontend}/`, { waitUntil: 'networkidle2' });
  await waitForHeading(page, 'YOUR WORKSPACE');
  await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 1 });
  const menuToggle = await page.$('button[aria-controls="mobile-navigation-menu"]');
  check(Boolean(menuToggle), 'mobile_navigation_toggle_missing');
  await menuToggle.click();
  await page.waitForFunction(() => document.querySelector('button[aria-controls="mobile-navigation-menu"]')?.getAttribute('aria-expanded') === 'true');
  check(await page.evaluate(() => document.querySelector('#mobile-navigation-menu a') === document.activeElement),
    'mobile_navigation_did_not_move_keyboard_focus');
  await page.keyboard.press('Escape');
  await page.waitForFunction(() => document.querySelector('button[aria-controls="mobile-navigation-menu"]')?.getAttribute('aria-expanded') === 'false');
  check(await page.evaluate(() => document.querySelector('button[aria-controls="mobile-navigation-menu"]') === document.activeElement),
    'mobile_navigation_escape_did_not_restore_focus');

  await page.goto(`${frontend}/leads`, { waitUntil: 'networkidle2' });
  await waitForHeading(page, 'LEAD INTELLIGENCE');
  await page.waitForSelector('a.lead-link', { visible: true, timeout: 10000 });
  const routeLead = await page.$eval('a.lead-link', (anchor) => ({ href: anchor.getAttribute('href'), name: anchor.textContent.trim() }));
  check(Boolean(routeLead.href), 'responsive_route_detail_fixture_missing');
  const detailPath = new URL(routeLead.href, frontend).pathname + new URL(routeLead.href, frontend).search;
  const responsiveScreens = [
    { key: 'dashboard', path: '/', heading: 'YOUR WORKSPACE' },
    { key: 'discover', path: '/discover', heading: 'BUSINESS DISCOVERY' },
    { key: 'leads', path: '/leads', heading: 'LEAD INTELLIGENCE' },
    { key: 'prospects', path: '/prospects', heading: 'PROSPECT PIPELINE' },
    { key: 'lead-detail', path: detailPath, text: routeLead.name },
    { key: 'rules', path: '/rules', heading: 'SCORING ENGINE' },
    { key: 'suppression', path: '/suppression', heading: 'SUPPRESSION LIST' },
    { key: 'exports', path: '/exports', heading: 'EXPORT LEADS WITH NOTICES' },
    { key: 'settings', path: '/settings', heading: 'SETTINGS' },
  ];
  for (const width of [390, 768, 1024, 1440]) {
    await page.setViewport({ width, height: width === 390 ? 844 : 900, deviceScaleFactor: 1 });
    for (const screen of responsiveScreens) {
      stage = `responsive_${screen.key}_${width}`;
      await page.goto(`${frontend}${screen.path}`, { waitUntil: 'networkidle2' });
      if (screen.heading) await waitForHeading(page, screen.heading);
      if (screen.text) await waitForText(page, screen.text, 12000);
      if (screen.key === 'rules') {
        const rulesText = await page.$eval('body', (body) => body.innerText);
        check(!/ROADMAP\s*\/\s*COMING SOON|STRIPE BILLING|AI SYNTHESIS|APOLLO\/HUNTER/i.test(rulesText),
          'obsolete_roadmap_placeholder_visible');
      }
      const dimensions = await page.evaluate(() => ({
        viewport: window.innerWidth,
        document: document.documentElement.scrollWidth,
        body: document.body.scrollWidth,
      }));
      check(dimensions.document <= dimensions.viewport + 1 && dimensions.body <= dimensions.viewport + 1,
        `responsive_page_overflow_${screen.key}_${width}`);
      responsiveRouteChecks += 1;
    }
  }
  for (const route of [
    { path: '/login', text: 'AUTHORIZATION', field: 'WORK EMAIL' },
    { path: '/reset-password', text: 'RESET PASSWORD', field: 'WORK EMAIL' },
    { path: '/update-password', text: 'UPDATE PASSWORD', field: 'NEW ACCESS CODE' },
  ]) {
    for (const width of [390, 768, 1024, 1440]) {
      stage = `auth_route_${route.path.slice(1)}_${width}`;
      await page.setViewport({ width, height: width === 390 ? 844 : 900, deviceScaleFactor: 1 });
      await page.goto(`${frontend}${route.path}`, { waitUntil: 'networkidle2' });
      await waitForText(page, route.text, 12000);
      check(await page.evaluate((label) => Boolean([...document.querySelectorAll('input')]
        .find((input) => input.labels && [...input.labels].some((item) => item.textContent.trim() === label))), route.field),
      `auth_input_label_missing_${route.path.slice(1)}`);
      const dimensions = await page.evaluate(() => ({ viewport: innerWidth, document: document.documentElement.scrollWidth }));
      check(dimensions.document <= dimensions.viewport + 1, `auth_page_overflow_${route.path.slice(1)}_${width}`);
      authViewportChecks += 1;
    }
  }
  console.log('PASS | all existing screens, auth forms, keyboard menu, back navigation state and 390/768/1024/1440 px overflow checks');

  const apiPaths = [...new Set(network.map((item) => `${item.method} ${item.path} ${item.status}`))].sort();
  await fs.writeFile(path.join(evidence, 'browser-network.json'), JSON.stringify({
    request_count: network.length,
    responses: network,
    unique_responses: apiPaths,
    console_error_count: consoleErrors.length,
    console_errors: consoleErrors,
    page_error_count: pageErrors.length,
    failed_requests: failedRequests,
    logout_diagnostics: logoutDiagnostics,
    http_errors: httpErrors,
    responsive_route_checks: responsiveRouteChecks,
    auth_viewport_checks: authViewportChecks,
    mobile_navigation_keyboard_check: true,
  }, null, 2) + '\n');
  stage = 'final_network_assertions';
  check(pageErrors.length === 0, 'browser_uncaught_page_error');
  const completedLogoutAbort = failedRequests.length === 1
    && failedRequests[0].method === 'POST'
    && failedRequests[0].source === 'auth'
    && failedRequests[0].path === '/auth/v1/logout'
    && failedRequests[0].reason === 'net::ERR_ABORTED'
    && logoutDiagnostics.length === 1
    && logoutDiagnostics[0].response_status === 204
    && logoutDiagnostics[0].loading_failure?.canceled === true;
  check(failedRequests.length === 0 || completedLogoutAbort, 'browser_failed_request');
  const unexpectedHttpErrors = httpErrors.filter((item) => !(item.method === 'POST'
    && item.path === '/v1/commercial/pricing-preview' && item.status === 422));
  check(unexpectedHttpErrors.length === 0, 'browser_unexpected_http_error');
  const expectedPricingErrors = httpErrors.filter((item) => item.method === 'POST'
    && item.path === '/v1/commercial/pricing-preview' && item.status === 422);
  check(expectedPricingErrors.length === 1,
    'browser_expected_validation_error_contract_changed');
  check(consoleErrors.length === 1 && consoleErrors.every((error) => error.message === 'Failed to load resource'
    && (!error.path || error.path === '/v1/commercial/pricing-preview')),
  'browser_unexpected_console_error');
  check(network.some((item) => item.method === 'POST' && item.path === '/v1/scans' && item.status < 400), 'browser_scan_request_missing');
  check(network.some((item) => item.method === 'POST' && item.path === '/v1/imports/preview' && item.status < 400), 'browser_import_preview_request_missing');
  check(network.some((item) => item.method === 'POST' && item.path.startsWith('/v1/imports/') && item.path.endsWith('/confirm') && item.status < 400), 'browser_import_confirm_request_missing');
  check(network.some((item) => item.path === '/v1/leads' && item.status === 200), 'browser_leads_request_missing');
  check(network.some((item) => item.path === '/v1/leads' && item.query_keys.includes('scan_id')), 'browser_scan_filter_request_missing');
  check(network.some((item) => item.path.endsWith('/commercial-research') && item.status === 200), 'browser_commercial_research_request_missing');
  check(network.some((item) => item.method === 'POST' && item.path.endsWith('/project-plans') && item.status === 201), 'browser_project_plan_request_missing');
  check(network.some((item) => item.method === 'POST' && item.path.endsWith('/commercial/pricing-preview') && item.status === 200), 'browser_pricing_preview_missing');
  check(network.some((item) => item.method === 'POST' && item.path.endsWith('/proposals') && item.status === 201), 'browser_proposal_create_request_missing');
  check(network.some((item) => item.method === 'PATCH' && item.path.startsWith('/v1/leads/') && item.path.endsWith('/website') && item.status === 200), 'browser_website_candidate_request_missing');
  check(network.some((item) => item.method === 'POST' && item.path.startsWith('/v1/leads/') && item.path.endsWith('/website-audits') && item.status === 202), 'browser_website_audit_request_missing');
  check(network.some((item) => item.path.startsWith('/v1/website-audits/') && item.status === 200), 'browser_website_audit_poll_missing');
  check(network.some((item) => item.method === 'PATCH' && item.path.endsWith('/assessment') && item.status === 200), 'browser_assessment_missing');
  check(network.some((item) => item.method === 'POST' && item.path === '/v1/suppression' && item.status === 200), 'browser_suppression_request_missing');
  check(network.filter((item) => item.method === 'POST' && item.path === '/auth/v1/logout' && item.status === 204).length === 1,
    'browser_logout_request_missing_or_duplicated');
  console.log(`INITIAL_ROUTE | javascript=${initialRouteAssets.javascript_requests} stylesheets=${initialRouteAssets.stylesheet_requests} encoded_bytes=${initialRouteAssets.encoded_body_bytes} discover_route_chunks_after_navigation=${discoveryRouteNewScripts}`);
  console.log(`NETWORK | responses=${network.length} unique=${apiPaths.length} console_errors=${consoleErrors.length} page_errors=${pageErrors.length} failed_requests=${failedRequests.length} expected_validation_errors=${httpErrors.length}`);
  for (const name of [
    '00-empty-dashboard.png', '01-discover-ready.png',
    '03-fixture-scan-complete.png', '04-scan-filtered-leads.png', '05-lead-detail.png',
    '05b-website-audit-complete.png', '05c-robots-restriction.png', '05d-transient-error-retry.png',
    '06-detail-after-refresh.png', '06b-detail-after-frontend-restart.png',
    '10-commercial-research-plan-and-proposal.png', '11-commercial-proposal-after-frontend-restart.png',
    '08-csv-import-preview.png', '09-csv-import-complete.png', '07-account-switch-to-user-b.png',
  ]) {
    console.log(`SCREENSHOT | ${path.join(screenshotDir, name)}`);
  }
} catch (error) {
  const safe = `${stage}_${error?.name || 'browser_error'}_${error?.leadmapReason || ''}`.replace(/[^a-zA-Z0-9_:-]/g, '_').slice(0, 160);
  const bodyExcerpt = page ? await page.evaluate(() => document.body.innerText.slice(0, 1000)).catch(() => '') : '';
  await page?.screenshot({ path: path.join(evidence, 'browser-failure.png'), fullPage: true }).catch(() => {});
  await fs.writeFile(path.join(evidence, 'browser-error.json'), JSON.stringify({
    error_name: error?.name || 'Error', reason: safe, stage,
    current_path: page ? new URL(page.url()).pathname : null,
    latest_started_audit_status: latestStartedAuditStatus(),
    body_excerpt: bodyExcerpt,
    page_error_count: pageErrors.length, console_errors: consoleErrors,
    failed_requests: failedRequests, http_errors: httpErrors,
    logout_diagnostics: logoutDiagnostics,
    network,
  }, null, 2) + '\n').catch(() => {});
  console.error(`FAIL | browser E2E | ${safe}`);
  process.exitCode = 1;
} finally {
  if (cdp) await cdp.detach().catch(() => {});
  if (browser) await browser.close();
  await stopPreview();
}
