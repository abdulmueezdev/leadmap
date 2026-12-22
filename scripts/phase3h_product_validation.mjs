#!/usr/bin/env node
/**
 * Disposable, local, live-provider Phase 3H validation.
 *
 * Requires the Phase 3G private database environment and disposable test auth
 * variables. Prints only status, aggregate counts, and timing measurements.
 * Never writes screenshots or prints business-level values.
 */
import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const backend = path.join(root, 'backend');
const python = path.join(backend, '.venv311', 'bin', 'python');
const frontend = process.env.LEADMAP_FRONTEND_ORIGIN || 'http://127.0.0.1:4173';
const api = process.env.LEADMAP_API_URL || 'http://127.0.0.1:58380';
const auth = process.env.LEADMAP_AUTH_URL || 'http://127.0.0.1:58381';
const runtime = process.env.PHASE3H_LOG_DIR;
const chrome = process.env.PUPPETEER_EXECUTABLE_PATH;
const testPassword = process.env.LEADMAP_TEST_AUTH_PASSWORD;
const emailA = process.env.LEADMAP_TEST_USER_A_EMAIL;
const emailB = process.env.LEADMAP_TEST_USER_B_EMAIL;
const REDACTED = '[local test failure]';

if (!runtime || !testPassword || !emailA || !emailB || !process.env.LEADMAP_APP_DATABASE_URL) {
  console.error(JSON.stringify({ status: 'blocked', reason: 'disposable_runtime_configuration_missing' }));
  process.exit(2);
}
fs.mkdirSync(runtime, { recursive: true, mode: 0o700 });
try { fs.chmodSync(runtime, 0o700); } catch {}

let apiProcess = null;
let workerProcess = null;
let serial = 0;
const activeBrowsers = new Set();
let shutdownPromise = null;

const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const preflightOnly = process.argv.includes('--preflight-only');
const progress = (phase, event, ordinal = null) => {
  const allowedPhases = new Set(['startup', 'login', 'discover', 'fresh', 'warm', 'restart', 'detail', 'tenancy', 'cancellation']);
  const allowedEvents = new Set(['started', 'ready', 'login_form_ready', 'credentials_entered',
    'submit_clicked', 'session_ready', 'route_ready', 'options_ready', 'service_selected',
    'category_selected', 'provider_selected', 'location_selected', 'controls_ready',
    'navigation_ready', 'navigation_clicked',
    'scan_submitted', 'scan_completed', 'completed']);
  if (!allowedPhases.has(phase) || !allowedEvents.has(event)
      || (ordinal !== null && (!Number.isInteger(ordinal) || ordinal < 1 || ordinal > 5))) return;
  process.stderr.write(`PROGRESS | ${phase} | ${event}${ordinal === null ? '' : ` | trial=${ordinal}`}\n`);
};

async function closeBrowser(browser) {
  if (!browser) return;
  activeBrowsers.delete(browser);
  await browser.close().catch(() => {});
}

function handleTermination() {
  if (shutdownPromise) return;
  shutdownPromise = (async () => {
    await stopApplication().catch(() => {});
    await Promise.all([...activeBrowsers].map((browser) => closeBrowser(browser)));
    process.exit(143);
  })();
}
process.once('SIGTERM', handleTermination);
process.once('SIGINT', handleTermination);
const parseTime = (value) => value ? Date.parse(value) : null;
const median = (values) => {
  const sorted = [...values].sort((a, b) => a - b);
  if (!sorted.length) return null;
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[middle] : Math.round((sorted[middle - 1] + sorted[middle]) / 2);
};

const serviceEnv = {
  ...process.env,
  DATABASE_URL: process.env.LEADMAP_APP_DATABASE_URL,
  SUPABASE_URL: process.env.SUPABASE_URL,
  SUPABASE_JWT_SECRET: process.env.SUPABASE_JWT_SECRET,
  REDIS_URL: process.env.LEADMAP_REDIS_URL || 'redis://127.0.0.1:56379/0',
  ENVIRONMENT: 'integration',
  CORS_ORIGINS: frontend,
  LEADMAP_ASYNC_DB_NULL_POOL: 'true',
  PYTHONPATH: backend,
};

function spawnLogged(name, args) {
  serial += 1;
  const fd = fs.openSync(path.join(runtime, `${name}-${serial}.log`), 'a', 0o600);
  const child = spawn(python, args, { cwd: backend, env: serviceEnv, stdio: ['ignore', fd, fd] });
  fs.closeSync(fd);
  return child;
}

async function waitForExit(child, ms = 5000) {
  if (!child || child.exitCode !== null) return;
  await Promise.race([
    new Promise((resolve) => child.once('exit', resolve)),
    delay(ms),
  ]);
  if (child.exitCode === null) child.kill('SIGKILL');
  await Promise.race([new Promise((resolve) => child.once('exit', resolve)), delay(1000)]);
}

async function stopApplication() {
  for (const child of [workerProcess, apiProcess]) {
    if (child && child.exitCode === null) child.kill('SIGTERM');
  }
  await Promise.all([waitForExit(workerProcess), waitForExit(apiProcess)]);
  workerProcess = null;
  apiProcess = null;
}

async function startApplication() {
  apiProcess = spawnLogged('api', ['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '58380']);
  workerProcess = spawnLogged('worker', ['-m', 'celery', '-A', 'app.tasks.celery_app.celery_app', 'worker',
    '--pool=solo', '--concurrency=1', '--loglevel=ERROR', '--queues=celery,website_audits']);
  for (let attempt = 0; attempt < 80; attempt += 1) {
    if (apiProcess.exitCode !== null || workerProcess.exitCode !== null) throw new Error('application_process_exited_during_start');
    try {
      const response = await fetch(`${api}/ready`, { signal: AbortSignal.timeout(1500) });
      if (response.status === 200) {
        await delay(1800);
        return;
      }
    } catch {}
    await delay(250);
  }
  throw new Error('application_services_not_ready');
}

async function request(url, token, method = 'GET', body = undefined) {
  const response = await fetch(url.startsWith('http') ? url : `${api}${url}`, {
    method,
    headers: {
      authorization: `Bearer ${token}`,
      ...(body === undefined ? {} : { 'content-type': 'application/json' }),
    },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    signal: AbortSignal.timeout(20000),
  });
  let payload = null;
  try { payload = await response.json(); } catch {}
  return { status: response.status, payload };
}

async function getBrowserToken(page) {
  return page.evaluate(() => {
    for (let i = 0; i < localStorage.length; i += 1) {
      const key = localStorage.key(i);
      try {
        const value = JSON.parse(localStorage.getItem(key));
        if (value?.access_token) return value.access_token;
      } catch {}
    }
    return null;
  });
}

async function openBrowser() {
  const browser = await puppeteer.launch({
    headless: true,
    ...(chrome ? { executablePath: chrome } : {}),
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
  });
  activeBrowsers.add(browser);
  const page = await browser.newPage({ viewport: { width: 1365, height: 900 } });
  page.setDefaultTimeout(30000);
  page.setDefaultNavigationTimeout(20000);
  await page.goto(`${frontend}/login`, { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('input[type="email"]', { visible: true, timeout: 30000 });
  await page.waitForSelector('input[type="password"]', { visible: true, timeout: 30000 });
  await page.waitForSelector('button[type="submit"]', { visible: true, timeout: 30000 });
  progress('login', 'login_form_ready');
  await page.type('input[type="email"]', emailA);
  await page.type('input[type="password"]', testPassword);
  progress('login', 'credentials_entered');
  await page.click('button[type="submit"]');
  progress('login', 'submit_clicked');
  await page.waitForFunction(() => location.pathname === '/', { timeout: 30000 });
  await page.waitForFunction(() => document.body.innerText.includes('YOUR WORKSPACE')
    && Boolean(document.querySelector('a[href="/discover"]')), { timeout: 30000 });
  progress('login', 'session_ready');
  const token = await getBrowserToken(page);
  if (!token) throw new Error('disposable_ui_login_did_not_issue_session');
  return { browser, page, token };
}

async function prepareDiscovery(page) {
  const pathName = await page.evaluate(() => location.pathname);
  if (pathName !== '/discover') {
    await page.waitForSelector('a[href="/discover"]', { visible: true, timeout: 30000 });
    progress('discover', 'navigation_ready');
    await page.click('a[href="/discover"]');
    progress('discover', 'navigation_clicked');
  }
  await page.waitForSelector('select[aria-label="Data source"]');
  progress('discover', 'route_ready');
  await page.evaluate(() => {
    const label = [...document.querySelectorAll('label')]
      .find((item) => item.innerText.includes('Find research candidates for a service I offer'));
    const input = label?.querySelector('input[type="checkbox"]');
    if (!input) throw new Error('opportunity_discovery_control_missing');
    if (!input.checked) input.click();
  });
  await page.waitForFunction(() => document.querySelectorAll('select[aria-label="Add target category"] option').length > 1);
  progress('discover', 'options_ready');
  await page.select('select[aria-label="Service you offer"]', 'new_website_development');
  progress('discover', 'service_selected');
  await page.select('select[aria-label="Add target category"]', 'restaurants');
  progress('discover', 'category_selected');
  await page.select('select[aria-label="Data source"]', 'overture_places');
  progress('discover', 'provider_selected');
  await page.select('select[aria-label="Maximum results"]', '20');
  await page.select('select[aria-label="Supported location"]', 'lahore_pk');
  progress('discover', 'location_selected');
  await page.waitForFunction(() => {
    const button = [...document.querySelectorAll('button')].find((item) => item.innerText.includes('START OVERTURE SCAN'));
    return button && !button.disabled;
  });
  progress('discover', 'controls_ready');
}

async function readScanAndLeads(token, scanId) {
  const [scanResponse, leadsResponse] = await Promise.all([
    request(`/v1/scans/${scanId}`, token),
    request(`/v1/leads?scan_id=${encodeURIComponent(scanId)}&limit=20`, token),
  ]);
  if (scanResponse.status !== 200 || leadsResponse.status !== 200) throw new Error('authenticated_scan_readback_failed');
  return { scan: scanResponse.payload.data, leads: leadsResponse.payload.data || [] };
}

async function uiScan(page, token, processMode, ordinal) {
  progress(processMode === 'fresh_api_worker_and_browser' ? 'fresh' : 'warm', 'started', ordinal);
  await prepareDiscovery(page);
  const requestedAt = Date.now();
  const responsePromise = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return response.request().method() === 'POST' && url.pathname === '/v1/scans';
  }, { timeout: 30000 });
  await page.evaluate(() => [...document.querySelectorAll('button')]
    .find((item) => item.innerText.includes('START OVERTURE SCAN')).click());
  const response = await responsePromise;
  const apiSubmitMs = Date.now() - requestedAt;
  const created = await response.json();
  if (response.status() !== 200 || created?.data?.mode !== 'live') throw new Error('live_scan_submission_failed');
  const scanId = created.data.id;
  progress(processMode === 'fresh_api_worker_and_browser' ? 'fresh' : 'warm', 'scan_submitted', ordinal);
  await page.waitForFunction(() => document.body.innerText.includes('SCAN COMPLETE')
    || document.body.innerText.includes('SCAN FAILED'), { timeout: 90000 });
  const scanFailed = await page.evaluate(() => document.body.innerText.includes('SCAN FAILED'));
  if (scanFailed) throw new Error('live_scan_failed_in_discover_ui');
  const renderStartedAt = Date.now();
  await page.evaluate(() => [...document.querySelectorAll('button')]
    .find((item) => item.innerText.includes('VIEW LEADS'))?.click());
  await page.waitForFunction(() => document.querySelectorAll('a.lead-link').length >= 20, { timeout: 30000 });
  const displayedAt = Date.now();
  const browserRenderMs = displayedAt - renderStartedAt;
  const endToEndDisplayMs = displayedAt - requestedAt;
  const displayedRows = await page.$$eval('a.lead-link', (items) => items.length);
  const readStartedAt = Date.now();
  const { scan, leads } = await readScanAndLeads(token, scanId);
  const readbackMs = Date.now() - readStartedAt;
  const createdAt = parseTime(scan.created_at);
  const startedAt = parseTime(scan.started_at);
  const completedAt = parseTime(scan.completed_at);
  if (scan.status !== 'completed' || scan.mode !== 'live' || scan.provider !== 'overture_places'
      || scan.location_id !== 'lahore_pk' || scan.category !== 'restaurants'
      || scan.total_places !== 20 || displayedRows !== 20 || leads.length !== 20
      || leads.some((lead) => lead.source_provider !== 'overture_places')) {
    throw new Error('real_scan_acceptance_assertion_failed');
  }
  const metric = {
    process_mode: processMode,
    ordinal,
    api_submit_ms: apiSubmitMs,
    queue_delay_ms: createdAt !== null && startedAt !== null ? startedAt - createdAt : null,
    worker_execution_ms: startedAt !== null && completedAt !== null ? completedAt - startedAt : null,
    worker_reported_index_query_seconds: scan.provider_metadata?.query_seconds ?? null,
    result_count_ui: displayedRows,
    result_count_persisted_api: leads.length,
    browser_render_after_navigation_ms: browserRenderMs,
    end_to_end_to_20_displayed_ms: endToEndDisplayMs,
    meets_10_second_target: endToEndDisplayMs <= 10000,
    post_completion_authenticated_readback_ms: readbackMs,
    attribution_present: leads.every((lead) => Boolean(lead.attribution && lead.license_id && lead.source_data_version)),
    scan_id: scanId,
    profile_id: scan.opportunity_profile_id,
  };
  progress(processMode === 'fresh_api_worker_and_browser' ? 'fresh' : 'warm', 'scan_completed', ordinal);
  return metric;
}

async function waitScan(token, scanId, timeoutMs = 90000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    const response = await request(`/v1/scans/${scanId}`, token);
    if (response.status !== 200) throw new Error('scan_status_read_failed');
    const scan = response.payload.data;
    if (['completed', 'failed', 'cancelled'].includes(scan.status)) return scan;
    await delay(50);
  }
  throw new Error('scan_status_timeout');
}

async function apiScan(token, maxResults = 20, serviceAware = false) {
  const opportunity = serviceAware ? {
    service: 'new_website_development', categories: ['restaurants'], indicators: [], preferred_channels: [],
  } : null;
  const response = await request('/v1/scans', token, 'POST', {
    query: 'Restaurants', city: 'Lahore', max_results: maxResults, mock_data_mode: false,
    provider: 'overture_places', category: 'restaurants', location_id: 'lahore_pk', opportunity,
  });
  if (response.status !== 200) throw new Error('api_scan_submission_failed');
  return response.payload.data.id;
}

async function authToken(email) {
  const response = await fetch(`${auth}/auth/v1/token?grant_type=password`, {
    method: 'POST', headers: { 'content-type': 'application/json', apikey: process.env.VITE_SUPABASE_ANON_KEY },
    body: JSON.stringify({ email, password: testPassword }), signal: AbortSignal.timeout(10000),
  });
  if (response.status !== 200) throw new Error('disposable_auth_login_failed');
  return (await response.json()).access_token;
}

async function testTenancyAndSuppression(tokenA, tokenB, sourceScanId) {
  const sourceResponse = await request(`/v1/leads?scan_id=${sourceScanId}&limit=20`, tokenA);
  const sourceLeads = sourceResponse.payload?.data || [];
  if (sourceResponse.status !== 200 || sourceLeads.length !== 20) throw new Error('tenant_a_source_results_missing');
  const lead = sourceLeads[0];
  const [ownerRead, foreignRead, foreignScanRead] = await Promise.all([
    request(`/v1/leads/${lead.id}?scan_id=${sourceScanId}`, tokenA),
    request(`/v1/leads/${lead.id}?scan_id=${sourceScanId}`, tokenB),
    request(`/v1/scans/${sourceScanId}`, tokenB),
  ]);
  const suppression = await request('/v1/suppression', tokenA, 'POST', {
    place_id: lead.id, reason: 'Disposable Phase 3H tenant isolation check',
  });
  if (suppression.status !== 200) throw new Error('tenant_suppression_write_failed');
  const replenishedScanId = await apiScan(tokenA, 20, true);
  const replenishedStatus = await waitScan(tokenA, replenishedScanId);
  const replenishedRows = await request(`/v1/leads?scan_id=${replenishedScanId}&limit=20`, tokenA);
  const tokenBScanId = await apiScan(tokenB, 20, true);
  const tokenBScan = await waitScan(tokenB, tokenBScanId);
  const tokenBRows = await request(`/v1/leads?scan_id=${tokenBScanId}&limit=20`, tokenB);
  const bSuppressions = await request('/v1/suppression', tokenB);
  const bRecords = tokenBRows.payload?.data || [];
  const aRecords = replenishedRows.payload?.data || [];
  const suppressionCleanup = await request(`/v1/suppression/${suppression.payload?.data?.id}`, tokenA, 'DELETE');
  return {
    owner_read_status: ownerRead.status,
    cross_tenant_lead_denied: foreignRead.status === 404,
    cross_tenant_scan_denied: foreignScanRead.status === 404,
    suppression_created: suppression.status === 200,
    suppression_cleanup: suppressionCleanup.status === 200,
    suppressed_result_absent_for_owner: !aRecords.some((item) => item.external_provider_id === lead.external_provider_id),
    result_replenishment_count: aRecords.length,
    suppressed_record_available_to_other_tenant: bRecords.some((item) => item.external_provider_id === lead.external_provider_id),
    other_tenant_suppression_count: bSuppressions.payload?.data?.length ?? null,
    other_tenant_scan_completed: tokenBScan.status === 'completed' && bRecords.length === 20,
    replenished_scan_completed: replenishedStatus.status === 'completed' && aRecords.length === 20,
  };
}

async function testActiveWorkerCancellation(token) {
  const scanId = await apiScan(token, 60, false);
  const deadline = Date.now() + 5000;
  let activeStatus = null;
  while (Date.now() < deadline) {
    const response = await request(`/v1/scans/${scanId}`, token);
    if (response.status !== 200) break;
    const status = response.payload.data.status;
    if (['gathering', 'enriching', 'scoring'].includes(status)) {
      activeStatus = status;
      break;
    }
    if (['completed', 'failed', 'cancelled'].includes(status)) break;
    await delay(5);
  }
  if (!activeStatus || !workerProcess || workerProcess.exitCode !== null) {
    return { active_worker_observed: false, scan_terminal: false, worker_queue_cleanup: null };
  }
  let paused = false;
  try {
    workerProcess.kill('SIGSTOP');
    paused = true;
    await delay(30);
    const cancellation = await request(`/v1/scans/${scanId}/cancel`, token, 'POST');
    if (cancellation.status !== 200) throw new Error('active_scan_cancel_request_failed');
  } finally {
    if (paused && workerProcess && workerProcess.exitCode === null) workerProcess.kill('SIGCONT');
  }
  const final = await waitScan(token, scanId, 30000);
  await delay(300);
  let cleanup = null;
  const inspection = spawnSync(python, ['-c',
    'from app.tasks.celery_app import celery_app; i=celery_app.control.inspect(timeout=2); a=i.active() or {}; r=i.reserved() or {}; print(sum(len(v) for v in a.values())+sum(len(v) for v in r.values()))'],
    { cwd: backend, env: serviceEnv, encoding: 'utf8', timeout: 8000, stdio: ['ignore', 'pipe', 'ignore'] });
  if (inspection.status === 0) cleanup = Number(inspection.stdout.trim());
  return {
    active_worker_observed: Boolean(activeStatus),
    worker_status_at_cancel: activeStatus,
    cancellation_completed: final.status === 'cancelled' && final.cancel_requested === true,
    cancellation_error_code: final.error_code,
    persisted_partial_count: final.total_places,
    worker_queue_cleanup: cleanup,
  };
}

async function inspectLeadFlow(page, token, scanId, profileId) {
  const response = await request(`/v1/leads?scan_id=${scanId}&limit=20`, token);
  const leads = response.payload?.data || [];
  if (response.status !== 200 || !leads.length) throw new Error('detail_flow_leads_missing');
  const target = leads.find((lead) => Boolean(lead.website)) || leads[0];
  const href = await page.evaluate((id) => [...document.querySelectorAll('a.lead-link')]
    .find((anchor) => anchor.getAttribute('href')?.includes(id))?.getAttribute('href') || null, target.id);
  if (href) await page.evaluate((value) => [...document.querySelectorAll('a.lead-link')]
    .find((anchor) => anchor.getAttribute('href') === value)?.click(), href);
  else await page.goto(`${frontend}/leads/${target.id}?scan_id=${scanId}`, { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => document.body.innerText.includes('WEBSITE INTELLIGENCE'), { timeout: 30000 });
  await page.waitForFunction(() => document.body.innerText.includes('Buying interest: not assessed.')
    || document.body.innerText.includes('Qualification is temporarily unavailable.'), { timeout: 30000 });
  const detail = await request(`/v1/leads/${target.id}?scan_id=${scanId}`, token);
  const qualification = profileId
    ? await request(`/v1/qualification/profiles/${profileId}/leads/${target.id}`, token)
    : { status: 0, payload: null };
  let auditStatus = 'candidate_website_unavailable';
  let auditIdentityStatus = null;
  if (target.website && process.env.LEADMAP_SKIP_LIVE_WEBSITE_AUDIT !== 'true') {
    const auditPromise = page.waitForResponse((item) => {
      const url = new URL(item.url());
      return item.request().method() === 'POST' && url.pathname.endsWith(`/leads/${target.id}/website-audits`);
    }, { timeout: 30000 });
    const button = await page.evaluate(() => [...document.querySelectorAll('button')]
      .find((item) => item.innerText.includes('START WEBSITE AUDIT') || item.innerText.includes('RE-AUDIT WEBSITE'))?.innerText || null);
    if (button) {
      await page.evaluate((label) => [...document.querySelectorAll('button')]
        .find((item) => item.innerText === label)?.click(), button);
      const auditResponse = await auditPromise;
      if (auditResponse.status() === 202) {
        const initial = await auditResponse.json();
        const auditId = initial.data.id;
        const deadline = Date.now() + 45000;
        while (Date.now() < deadline) {
          const state = await request(`/v1/website-audits/${auditId}`, token);
          if (state.status !== 200) break;
          auditStatus = state.payload.data.status;
          auditIdentityStatus = state.payload.data.identity_status;
          if (['completed', 'partial', 'failed', 'cancelled'].includes(auditStatus)) break;
          await delay(250);
        }
      } else auditStatus = 'audit_not_accepted';
    } else auditStatus = 'audit_control_unavailable';
  } else if (target.website) auditStatus = 'not_run_discovery_timing_excluded';
  const uiFacts = await page.evaluate(() => ({
    detail_visible: document.body.innerText.includes('WEBSITE INTELLIGENCE'),
    attribution_section_visible: document.body.innerText.includes('DATA ATTRIBUTION'),
    provider_website_uncertainty_visible: document.body.innerText.includes('Provider data not independently verified')
      || document.body.innerText.includes('Candidate · association uncertain'),
    qualification_visible: document.body.innerText.includes('Lead qualification'),
    buying_interest_not_assessed: document.body.innerText.includes('Buying interest: not assessed.'),
  }));
  const data = detail.payload?.data || {};
  const q = qualification.payload?.data?.current;
  return {
    ...uiFacts,
    website_available: Boolean(data.website),
    website_status: data.website_status,
    website_association_status: data.website_association_status,
    source_provider: data.source_provider,
    source_release_present: Boolean(data.source_data_version),
    source_license_present: Boolean(data.license_id),
    source_attribution_present: Boolean(data.attribution),
    qualification_http_status: qualification.status,
    qualification_status: q?.status ?? null,
    qualification_buying_interest: q?.buying_interest ?? null,
    human_reviews_created: 0,
    website_audit_status: auditStatus,
    website_audit_identity_status: auditIdentityStatus,
  };
}

async function main() {
  const freshMetrics = [];
  const warmMetrics = [];
  let lastWarmScan = null;
  let warmBrowser = null;
  let warmPage = null;
  let warmToken = null;
  let detailEvidence = null;
  let tenantEvidence = null;
  let cancellationEvidence = null;
  let restartEvidence = null;
  let preflightBrowser = null;

  try {
    if (preflightOnly) {
      progress('startup', 'started');
      await startApplication();
      progress('login', 'started');
      const opened = await openBrowser();
      preflightBrowser = opened.browser;
      progress('login', 'ready');
      progress('discover', 'started');
      await prepareDiscovery(opened.page);
      progress('discover', 'ready');
      await closeBrowser(preflightBrowser);
      preflightBrowser = null;
      console.log(JSON.stringify({
        status: 'preflight_completed',
        authenticated_disposable_session: true,
        discovery_controls_ready: true,
        source: 'existing_authorized_lahore_index',
        scan_started: false,
      }));
      return;
    }

    for (let index = 1; index <= 5; index += 1) {
      progress('fresh', 'started', index);
      await stopApplication();
      await startApplication();
      const { browser, page, token } = await openBrowser();
      try {
        const metric = await uiScan(page, token, 'fresh_api_worker_and_browser', index);
        freshMetrics.push(metric);
        if (index === 5) lastWarmScan = metric;
      } finally { await closeBrowser(browser); }
      progress('fresh', 'completed', index);
    }

    await stopApplication();
    await startApplication();
    ({ browser: warmBrowser, page: warmPage, token: warmToken } = await openBrowser());
    for (let index = 1; index <= 5; index += 1) {
      progress('warm', 'started', index);
      const metric = await uiScan(warmPage, warmToken, 'warm_api_worker_and_browser', index);
      warmMetrics.push(metric);
      lastWarmScan = metric;
      progress('warm', 'completed', index);
    }

    progress('restart', 'started');
    await stopApplication();
    await startApplication();
    const [restartRead, restartLeads] = await Promise.all([
      request(`/v1/scans/${lastWarmScan.scan_id}`, warmToken),
      request(`/v1/leads?scan_id=${lastWarmScan.scan_id}&limit=20`, warmToken),
    ]);
    await warmPage.goto(`${frontend}/leads?scan_id=${encodeURIComponent(lastWarmScan.scan_id)}`, { waitUntil: 'domcontentloaded' });
    await warmPage.waitForFunction(() => document.querySelectorAll('a.lead-link').length >= 20, { timeout: 30000 });
    const restartUiCount = await warmPage.$$eval('a.lead-link', (items) => items.length);
    restartEvidence = {
      api_scan_status: restartRead.payload?.data?.status,
      persisted_api_count: restartLeads.payload?.data?.length ?? 0,
      persisted_ui_count_after_reload: restartUiCount,
      passed: restartRead.status === 200 && restartRead.payload?.data?.status === 'completed'
        && restartLeads.payload?.data?.length === 20 && restartUiCount === 20,
    };
    progress('restart', 'completed');

    progress('detail', 'started');
    detailEvidence = await inspectLeadFlow(warmPage, warmToken, lastWarmScan.scan_id, lastWarmScan.profile_id);
    progress('detail', 'completed');
    const tokenB = await authToken(emailB);
    progress('tenancy', 'started');
    tenantEvidence = await testTenancyAndSuppression(warmToken, tokenB, lastWarmScan.scan_id);
    progress('tenancy', 'completed');
    progress('cancellation', 'started');
    cancellationEvidence = await testActiveWorkerCancellation(warmToken);
    progress('cancellation', 'completed');

    const summarize = (items) => ({
      completed_trials: items.length,
      results_per_trial: items.map((item) => item.result_count_persisted_api),
      end_to_end_display_ms: items.map((item) => item.end_to_end_to_20_displayed_ms),
      api_submit_ms: items.map((item) => item.api_submit_ms),
      queue_delay_ms: items.map((item) => item.queue_delay_ms),
      worker_execution_ms: items.map((item) => item.worker_execution_ms),
      browser_render_after_navigation_ms: items.map((item) => item.browser_render_after_navigation_ms),
      post_completion_authenticated_readback_ms: items.map((item) => item.post_completion_authenticated_readback_ms),
      median_end_to_end_ms: median(items.map((item) => item.end_to_end_to_20_displayed_ms)),
      under_10_seconds: items.filter((item) => item.meets_10_second_target).length,
      all_live_and_provenanced: items.every((item) => item.attribution_present),
    });
    const output = {
      status: 'completed',
      provider: 'existing_authorized_lahore_index',
      source_index_reingested: false,
      fresh_process_trials: summarize(freshMetrics),
      warm_process_trials: summarize(warmMetrics),
      restart_recovery: restartEvidence,
      lead_detail_website_and_qualification: detailEvidence,
      tenant_isolation_and_suppression: tenantEvidence,
      active_worker_cancellation: cancellationEvidence,
      limitations: [
        'The persistence timing is measured as authenticated API readback after completion; the write transaction is not independently instrumented.',
        'Website audits operate on provider-supplied candidate URLs and retain candidate_uncertain identity unless independently corroborated.',
        'Commercial enrollment, independent labels, and evaluation scoring are not performed by this runner.',
      ],
    };
    console.log(JSON.stringify(output, null, 2));
    const failed = [...freshMetrics, ...warmMetrics].length !== 10
      || [...freshMetrics, ...warmMetrics].some((item) => item.result_count_persisted_api !== 20)
      || !restartEvidence?.passed
      || !detailEvidence?.detail_visible
      || !tenantEvidence?.cross_tenant_lead_denied
      || !tenantEvidence?.replenished_scan_completed
      || !tenantEvidence?.suppressed_record_available_to_other_tenant
      || !tenantEvidence?.suppression_cleanup
      || !cancellationEvidence?.active_worker_observed
      || !cancellationEvidence?.cancellation_completed
      || cancellationEvidence?.worker_queue_cleanup !== 0;
    if (failed) process.exitCode = 1;
  } catch (error) {
    console.error(JSON.stringify({ status: 'failed', error: REDACTED, type: error?.name || 'Error' }));
    process.exitCode = 1;
  } finally {
    await stopApplication();
    if (preflightBrowser) await closeBrowser(preflightBrowser);
    if (warmBrowser) await closeBrowser(warmBrowser);
    await Promise.all([...activeBrowsers].map((browser) => closeBrowser(browser)));
  }
}

await main();
